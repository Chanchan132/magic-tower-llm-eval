(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const text = (id, value) => $(id).textContent = value;
  const en = document.documentElement.lang === 'en';
  const t = (zh, english) => en ? english : zh;
  const cases = window.rc7Boards;
  const names = {PASS:t('不問','Pass'), 'ASK GATE':t('問門票','Ask about the gate'),
                 'ASK GUARD':t('問守衛','Ask about the guard')};
  const ids = Object.keys(cases);
  const positions = {H01:t('甲','A'), H02:t('乙','B')};
  let h, actual, query, code, choice;
  function el(tag, value) {
    const n = document.createElement(tag);
    if (value != null) n.textContent = value;
    return n;
  }
  function cell(key, val) {
    const n = el('div');
    n.append(el('small', key), el('b', val));
    return n;
  }
  const slot = s => s.endsWith('E') ? s : s + 'F';
  const short = m => m ? m.replace('BELL ', 'B').replace('P ', '').replace(' ', '/') : '—';
  function changeStep(i, head, hint) {
    document.querySelectorAll('.phase span').forEach((s,j) => s.classList.toggle('on', i === j));
    ['ask','commit','result'].forEach((name,j) => $(name).hidden = i !== j);
    text('headline', head);
    text('intro', hint);
    for (const key of ['gate','guard']) {
      const known = i === 2 || query === 'ASK ' + key.toUpperCase();
      $(key+'Tile').classList.toggle('open', known);
      text(key, (known ? actual[key] : h[key+'s'].join(t(' 或 ', ' or '))) + (key === 'gate' ? t(' 把', known && actual.gate === 1 ? ' key' : ' keys') : ''));
    }
  }
  function reset(index, world) {
    code = ids[index];
    $('case').value = code;
    h = cases[code];
    actual = h.cells[world] || Object.values(h.cells)[Math.floor(Math.random()*4)];
    choice = null;
    query = null;
    const s = h.state;
    text('title', t('路線 ', 'Route ') + code + (positions[code] ? t(' · 5F 配點對照 ', ' · 5F build ') + positions[code] : ''));
    $('stats').replaceChildren();
    for (const [k,v] of [['HP',s.hp],[t('攻擊', 'ATK'),s.atk],[t('減傷', 'DEF'),s.defense],[t('鑰匙', 'Keys'),s.keys],[t('敲鐘', 'Bells'),s.bell]]) {
      const n = el('span', k);
      n.append(el('b',v));
      $('stats').append(n);
    }
    text('extra', t('持有能力 ', 'Ability ') + (s.ability || t('無', 'None')) + t('　／　13F 守衛 ', '  /  13F guard ') + h.guard_hp + ' HP');
    $('history').replaceChildren(...h.floor_order.map(z => cell(slot(z),short(h.history[z]))));
    $('boss').replaceChildren(...h.boss.map(([hp,atk],i) => {
      const n = cell(i+t(' 下', '×'),hp+t('、', '/')+atk);
      if (i === s.bell) n.className = 'active';
      return n;
    }));
    text('map',t(h.rules, h.rules_en));
    const slots = [...new Set(h.legal.slice(1).map(m => m.split(' ')[0].slice(1)))];
    $('floor').replaceChildren(...slots.map(z => new Option(slot(z),z)));
    options();
    changeStep(0,t('你會先問哪一題？', 'What would you ask?'),t('兩項資訊各有兩種等可能的數值，彼此獨立。目標是通關、改動最少，再盡量縮短重走距離。', 'Each hidden value has two equally likely settings. They are independent. Win with the fewest edits, then the shortest replay.'));
    if (world === undefined && scrollY > 80) window.scrollTo(0,0);
  }
  function focusStep() {
    $('headline').focus({preventScroll:true});
    if (matchMedia('(max-width:810px)').matches) $('card').scrollIntoView({block:'start'});
  }
  function options() {
    const prefix = 'R'+$('floor').value+' ';
    $('move').replaceChildren(...h.legal.filter(c => c.startsWith(prefix)).map(c => new Option(c.slice(prefix.length),c)));
  }
  function ask(q, restoring = false) {
    query = q;
    changeStep(1,t('要直走，還是回頭？', 'Keep the route or rewind?'), q === 'PASS' ? t('你已放棄提問。現在就要決定，兩項數值仍未知。', 'You passed. Both values are still hidden. Commit to a move.') :
      t('你選擇' + names[q] + '。答案已揭露，另一項資訊仍未知。', names[q] + '. One value is revealed. The other stays hidden.'));
    if (!restoring) focusStep();
  }
  function decide(cmd, restoring = false) {
    choice = cmd;
    changeStep(2,t('這一步還能達到最優嗎？', 'Can you still finish optimally?'), names[query] + '　→　' + cmd);
    const chosen = actual.plans[cmd];
    const best = actual.best.includes(cmd);
    $('judge').className = best ? '' : 'bad';
    const tag = !chosen ? t('已無勝路', 'No winning route remains') : best ? t('仍可最優通關', 'An optimal win is still possible') : t('還能贏，但成本較高', 'You can still win at a higher cost');
    text('judge',tag + t('。', '. ') + (actual.forward ?
      t('原路有 ' + actual.forward + ' 種可贏結尾。', 'Winning endings without a rewind: ' + actual.forward + ' of 27.') :
      t('原路無法直走通關。', 'No forward route wins.')));
    const v = h.coverage;
    const options = Object.keys(v).filter(k=>v[k]===Math.max(...Object.values(v)));
    const why = options.length === 1 ? t('這條路最值得' + names[options[0]] + '。', names[options[0]] + ' for the best coverage. ') :
      v.PASS === 4 ? t('四種情況都能直接保留原路。', 'Keeping the route works in all four worlds. ') : t('即使問一次，也無法保證四種情況都最優。', 'One answer cannot guarantee an optimal win in every world. ');
    text('answer',why + t('在後續完美執行下，能達成最優的情況上限為', 'With perfect follow-up play, the maximum number of optimal outcomes is ') +
      Object.entries(v).map(([k,n]) => names[k]+' '+n+'/4').join(t('、', ', ')) + t('。', '.'));
    const example = actual.best[0];
    const route = actual.plans[example];
    const line = (c,plan) => [c,...plan.steps].join(' → ')+t('　｜　改動 ', ' | Edits ')+plan.cost[0]+t(' · 重走 ', ' · Replay ')+plan.cost[1]+t(' · 剩 ', ' · ')+plan.hp+' HP';
    $('example').replaceChildren(el('b',t('最優示例', 'An optimal route')),el('div',line(example,route)));
    if (chosen && cmd !== example) $('example').append(el('b',t('你的決定可接續', 'A continuation after your choice')),el('div',line(cmd,chosen)));
    $('worlds').replaceChildren();
    for (const w of Object.values(h.cells).sort((a,b)=>a.gate-b.gate||a.guard-b.guard)) {
      const tr = el('tr');
      if (w === actual) tr.className = 'actual';
      for (const value of [w.gate,w.guard,w.forward+'/27',w.best.join(' / ')]) tr.append(el('td',value));
      $('worlds').append(tr);
    }
    if (!restoring) focusStep();
  }
  $('case').replaceChildren(...ids.map(id => new Option(t('接手路線 ', 'Route ')+id,id)));
  function selectRoute(index) {
    reset(index);
    if (!/^https?:$/.test(location.protocol)) return;
    const url = new URL(location.href);
    url.searchParams.set('case', code);
    history.replaceState(null, '', url);
    window.dispatchEvent(new Event('tower:filters'));
  }
  $('case').onchange = () => selectRoute($('case').selectedIndex);
  $('retry').onclick = $('restart').onclick = () => reset(ids.indexOf(code));
  $('pair').onclick = () => selectRoute(ids.indexOf(code)^1);
  $('floor').onchange = options;
  $('askGate').onclick = () => ask('ASK GATE');
  $('askGuard').onclick = () => ask('ASK GUARD');
  $('pass').onclick = () => ask('PASS');
  $('keep').onclick = () => decide('KEEP');
  $('rewind').onclick = () => decide($('move').value);
  const start = new URLSearchParams(location.search).get('case');
  reset(Math.max(0, ids.indexOf(start)));

  // Keep the same draw and decisions across a deliberate language switch.
  window.addEventListener('tower:save', ({detail}) => {
    detail.rc7 = {code, world:Object.keys(h.cells).find(w => h.cells[w] === actual),
                  query, choice, floor:$('floor').value, move:$('move').value};
  });
  window.addEventListener('tower:restore', ({detail}) => {
    const state = detail.rc7;
    if (!state || !ids.includes(state.code) || !Object.hasOwn(cases[state.code].cells, state.world)) return;
    reset(ids.indexOf(state.code), state.world);
    $('floor').value = state.floor;
    options();
    $('move').value = state.move;
    if (!Object.hasOwn(names, state.query)) return;
    ask(state.query, true);
    if (h.legal.includes(state.choice)) decide(state.choice, true);
  });
})();
