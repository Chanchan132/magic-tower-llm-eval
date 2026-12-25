// The table stays readable without scripting. All filters use the same 36 runs.
(() => {
  'use strict';
  const {runs, models, conditions} = window.RC5;
  const $ = s => document.querySelector(s);
  const en = document.documentElement.lang === 'en';
  const t = (zh, english) => en ? english : zh;
  const model = $('#curve-model');
  const tower = $('#curve-tower');
  const svg = $('#curve');
  const params = new URLSearchParams(location.search);
  const detail = $('#case-detail');
  const entries = document.querySelectorAll('[data-run]');
  for (const [id, name] of Object.entries(models)) model.add(new Option(name, id));
  if (Object.hasOwn(models, params.get('model'))) model.value = params.get('model');
  if (['A', 'B'].includes(params.get('tower'))) tower.value = params.get('tower');

  function share(hash) {
    const url = new URL(location.href);
    url.search = params;
    url.hash = hash;
    history.replaceState(history.state, '', url);
    window.dispatchEvent(new Event('tower:filters'));
  }

  function mark(tag, attrs, text) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
    if (text) node.textContent = text;
    svg.append(node);
  }
  function plot() {
    const subset = runs.filter(r => (model.value === 'All' || model.value === r.model)
      && (tower.value === 'All' || tower.value === r.tower));
    const groups = conditions.map(c => subset.filter(r => r.condition === c));
    const body = $('.sensitivity tbody');
    const x = i => 145 + 104 * i;
    const y = rate => 162 - 146 * rate;
    svg.replaceChildren();
    for (const rate of [0, 0.25, 0.5, 0.75, 1]) {
      mark('line', {x1:64, x2:398, y1:y(rate), y2:y(rate), stroke:'#54746a', 'stroke-dasharray':rate % 1 ? '3 4' : 'none'});
      mark('text', {x:52, y:y(rate)+5, 'text-anchor':'end', fill:'#d8e6d9'}, rate * 100 + '%');
    }
    const tests = [r => r.result === 'win', r => r.optimal === 'True'];
    const points = tests.map((test, k) => groups.map((g, i) => {
      const n = g.filter(test).length;
      body.rows[k].cells[i+1].textContent = n + '/' + g.length;
      return [x(i), y(n / g.length)];
    }));
    const colors = ['#91efce', '#ffb573'];
    points.forEach((line, k) => {
      mark('polyline', {points:line.map(p => p.join(',')).join(' '), fill:'none', stroke:colors[k],
        'stroke-width':k ? 3 : 4, 'stroke-dasharray':k ? '8 6' : 'none'});
    });
    points[0].forEach(([cx,cy], i) => {
      mark('circle', {cx,cy,r:8, fill:colors[0]});
      const dy = points[1][i][1];
      mark('path', {d:'M'+cx+' '+(dy-6)+'l6 6 -6 6 -6 -6Z',fill:colors[1],stroke:'#123b34','stroke-width':1.5});
      mark('text', {x:cx, y:190, 'text-anchor':'middle',fill:'#ffffff'}, conditions[i]);
    });
    // Keep column labels for screen readers even when the graphic is present.
    $('.sensitivity').classList.add('drawn');
    $('.filters').hidden = false;
    svg.removeAttribute('hidden');
  }
  for (const input of [model, tower]) input.addEventListener('change', () => {
    for (const [key, select] of [['model',model],['tower',tower]]) {
      if (select.value === 'All') params.delete(key);
      else params.set(key, select.value);
    }
    plot();
    share('sensitivity');
  });

  function show(i) {
    const run = runs[i];
    if (!run) return;
    entries.forEach(el => {
      if (el.dataset.run === String(i)) el.setAttribute('aria-current', 'true');
      else el.removeAttribute('aria-current');
    });
    detail.replaceChildren();
    function add(tag, text, parent = detail) {
      const el = document.createElement(tag);
      el.textContent = text;
      parent.append(el);
      return el;
    }
    const state = {win:run.hp+' HP'+(run.optimal === 'True'?' ★':''), dead:t('戰敗','Loss'), invalid:t('中止','Stopped')};
    add('h3', [models[run.model], t(run.tower+' 塔','Tower '+run.tower), run.condition, state[run.result]].join(' · '));
    const actions = add('div','');
    actions.className = 'replay-links';
    function watch(label, other) {
      const a = add('a', label, actions);
      a.className = 'replay-action';
      a.dataset.replay = '';
      const query = new URLSearchParams({left:run.replay_id, step:0});
      if (other) query.set('right', other.replay_id);
      else query.set('solo', '1');
      a.href = '../../replay/?' + query;
    }
    watch(t('從開局重播','Replay from start'));
    for (const other of runs) {
      if (other !== run && other.model === run.model && other.tower === run.tower)
        watch(t('與 '+other.condition+' 並排重播','Compare with '+other.condition), other);
    }
    const dl = add('dl','');
    function metric(name, val) {
      const d = add('div','',dl);
      add('dt', name, d);
      add('dd', val, d);
    }
    const slot = v => v.replace(/^(\d+)(E?)$/, '$1F$2');
    metric(t('首次失路','First loss of viability'),slot(run.first_lost));
    metric(t('回溯時點與指令','Rewind and command'),run.rewind ? slot(run.rewind_from)+' → '+run.rewind : '—');
    metric(t('改選後勝路','Routes restored'),run.paths_after_rewind || '—');
    metric(t('再度失路','Lost again'),run.lost_again || '—');
    const cost = field => (run['actual_'+field] || '—')+' / '+run['min_'+field];
    metric(t('改動／最少','Edits / minimum'),cost('edits'));
    metric(t('重走／最優修法','Replay / optimum'),cost('replay'));
    metric(t('最終持有 EX','Final EX'), run.ability || '—');
    metric(t('最優修法的 EX','EX in optimal repairs'), run.optimal_ex.replace('/', ' / '));
    metric(t('減弱後可走的勝路','Routes with weaker EX'), run.weak_routes ?? '—');
    const note = add('p','');
    add('a',t('EX 少 1 點的試算','How the −1 EX test works'),note).href = '#ex-balance';
    note.append(' · ', t('只計原勝局。在 11F 下同一回溯指令，重新計算後續勝路。破折號代表未試算。','Only recorded wins are simulated. Count all winning continuations after issuing the same rewind at 11F. A dash means untested.'));
    const d = add('details','');
    add('summary',t('查看原計畫、全部指令與回溯後勝路','Show original plan, commands and route counts'),d);
    for (const [name, value] of [
      [t('初抵 11F 前的計畫','Plan before 11F'),run.prefix],
      [t('所有指令','All submissions'),run.commands.join(' / ')],
      [t('從改選起，每步有效指令後的勝路數','Winning routes after each valid move starting at the rewind'),run.paths_from_rewind || '—'],
    ]) {
      add('p',name,d);
      add('code',value,d);
    }
    add('p',t('E 是該層的事件邀請。INVALID 是無效輸出。重走基準取改動最少的勝路中最短者。','E marks an event offer. INVALID marks a rejected reply. Optimal replay is the shortest among minimum-edit wins.'),d);
  }
  entries.forEach(el => el.addEventListener('click', e => {
    e.preventDefault();
    params.set('run', el.dataset.run);
    show(Number(el.dataset.run));
    share('case-detail');
    detail.focus({preventScroll:true});
    const rect = detail.getBoundingClientRect();
    if (rect.top < 80 || rect.bottom > innerHeight) detail.scrollIntoView({block:'center'});
  }));
  plot();
  show(params.has('run') && runs[Number(params.get('run'))] ? Number(params.get('run')) : 29);
})();
