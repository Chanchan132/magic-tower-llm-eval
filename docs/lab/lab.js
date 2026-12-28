(() => {
  'use strict';
  const {$, t, labels, modelName, group, floor, link, el, source, filters} = Archive;
  const reasons = {
    again: t('救回又失去', 'Lost again'),
    stuck: t('回溯仍無勝路', 'Rewind failed'),
    none: t('未回溯便戰敗', 'No rewind'),
    invalid: t('無效指令中止', 'Invalid stop'),
    win: t('通關對照', 'Wins')
  };
  let games, traces, row, trace, board, graph, points, step, selected, moves, undo;
  const frames = () => trace.frames;
  const inherited = i => row.track !== 'self' && i > 0 && i <= board.cut;
  const equal = (a, b) => a.join('|') === b.join('|');
  const category = r => Routes.category(r, traces.get(r.id).frames);
  const sentence = (n, zh, en) => n + t(zh, en);
  const left = n => n == null ? '—' : sentence(n, ' 條勝路', n === 1 ? ' winning route' : ' winning routes');
  const slotAt = i => board.slots.indexOf(frames()[i][0]);

  function sync() {
    const query = {run:row.id, step, slot:board.slots[selected]};
    if (!equal(moves, trace.final)) query.path = moves.join('|');
    filters(query);
  }

  function initPicker() {
    const choices = $('case');
    for (const [key, text] of Object.entries(reasons)) {
      const rows = games.filter(r => category(r) === key);
      const b = el('button', text);
      b.dataset.key = key;
      b.append(el('b', rows.length));
      b.onclick = () => {
        const next = (rows.indexOf(row) + 1) % rows.length;
        choose(rows[next]);
      };
      $('reasons').append(b);
      const optgroup = el('optgroup');
      optgroup.label = text;
      for (const r of rows) {
        const name = `RC${r.rc} · ${r.seed} ${r.case} · ${modelName(r.model)} · ${group(r)}`;
        optgroup.append(new Option(name, r.id));
      }
      choices.append(optgroup);
    }
    choices.onchange = () => choose(games.find(r => r.id === Number(choices.value)));
  }

  function story() {
    const {rewind, drops} = points;
    const bits = [];
    const at = i => floor(frames()[i][0]);
    if (drops.length) {
      const lost = at(drops[0]);
      bits.push(inherited(drops[0]) ?
        t(`接手前，題目給的路線已在 ${lost} 失去最後一條勝路。`,
          `The supplied opening lost its last winning route at ${lost}, before handoff.`) :
        t(`模型在 ${lost} 失去最後一條勝路。`, `The model lost the last winning route at ${lost}.`));
    }
    if (rewind >= 0) {
      const n = frames()[rewind][3];
      const delay = row.delay ? t(`初抵 11F 後又走了 ${row.delay} 步，才`,
        `After reaching 11F and taking ${row.delay} more actions, it`) :
        t('模型在 11F 立即', 'At 11F it immediately');
      bits.push(t(`${delay}回到 ${at(rewind)}，`, `${delay} rewound to ${at(rewind)}`) +
        (n ? t(`救回 ${n} 條勝路。`, ` and recovered ${left(n)}.`) :
          t('仍沒有勝路。', ' but no winning route remained.')));
      if (drops.length > 1) bits.push(t(`到了 ${at(drops[1])}，勝路再次歸零。`,
        `All winning routes disappeared again at ${at(drops[1])}.`));
    } else if (row.outcome === 'dead') {
      bits.push(t('模型沒有使用回溯。', 'The model never rewound.'));
    }
    if (row.outcome === 'invalid') bits.push(t('第三次無效指令使遊戲中止，未結算戰鬥。',
      'The third rejected input ended the run before the final battle.'));
    if (row.outcome === 'win') bits.push(t(`模型最後以 ${row.hp} HP 通關。`,
      `The model finished with ${row.hp} HP.`));
    return bits.join(t('', ' '));
  }

  function describe(i) {
    const [slot, cmd, hp, value] = frames()[i];
    const title = i === 0 ? t('起點', 'Start') :
      (inherited(i) ? t('題目路線', 'Supplied') : t('提交', 'Input')) +
        ' ' + (row.track !== 'self' && i > board.cut ? i - board.cut : i);
    const action = cmd === 'INVALID' ? t('無效指令', 'Rejected') : cmd;
    return [title, slot ? floor(slot) + ' · ' + action : '', hp + ' HP',
      value == null ? labels.invalid : left(value)].filter(Boolean).join('   /   ');
  }

  function seek(i) {
    step = i;
    for (const [j, b] of [...$('columns').children].entries()) b.setAttribute('aria-pressed', j === i);
    for (const b of $('markers').children) b.setAttribute('aria-pressed', Number(b.dataset.index) === i);
    $('step').textContent = describe(i);
    $('back').disabled = i === 0;
    $('forward').disabled = i === frames().length - 1;
    const links = $('step-links');
    links.replaceChildren();
    const slot = slotAt(i);
    if (slot >= 0) {
      const first = points.rewind > i;
      const a = link('#editor', (first ? t('在回溯前的路線試改 ', 'Edit before rewind at ') :
        t('在最終路線試改 ', 'Edit final path at ')) + floor(board.slots[slot]) + ' ↓');
      a.onclick = () => update(first ? Routes.beforeRewind(trace, board.slots) : trace.final, slot);
      links.append(a);
    }
    if (row.tape != null) links.append(link(`../replay/?left=${row.tape}&solo=1&step=${i}`,
      t('開啟這一步的重播 →', 'Replay this step →')));
    sync();
  }

  function timeline() {
    const {checkpoint, rewind, drops} = points;
    const markers = $('markers'), columns = $('columns');
    markers.replaceChildren();
    columns.replaceChildren();
    const labelsAt = new Map();
    if (checkpoint >= 0) labelsAt.set(checkpoint, row.track === 'self' ? t('初抵 11F', 'First 11F') :
      t('11F 接手', '11F handoff'));
    if (rewind >= 0) labelsAt.set(rewind, t('回溯', 'Rewind') + ' → ' + floor(row.rewind));
    drops.forEach((i, j) => labelsAt.set(i, floor(frames()[i][0]) + ' · ' +
      (j ? t('再次歸零', 'Lost again') : inherited(i) ? t('接手前歸零', 'Lost before handoff') : t('勝路歸零', 'Last route lost'))));
    labelsAt.set(frames().length - 1, labels[row.outcome] + ' · ' + row.hp + ' HP');
    const max = Math.log1p(frames()[0][3]);
    frames().forEach(([slot, cmd, , n], i) => {
      if (labelsAt.has(i)) {
        const mark = el('button', labelsAt.get(i));
        mark.dataset.index = i;
        mark.onclick = () => seek(i);
        markers.append(mark);
      }
      const b = el('button', null, inherited(i) ? 'given' : i === rewind ? 'rewound' : '');
      b.title = describe(i);
      b.setAttribute('aria-label', b.title);
      b.onclick = () => seek(i);
      const bar = el('i');
      bar.style.height = (n ? 12 + 88 * Math.log1p(n) / max : 3) + '%';
      if (!n) b.classList.add('zero');
      const short = cmd === 'INVALID' ? '×' : cmd.startsWith('ASK') ? '?' : i === rewind ? 'R' : slot || '·';
      b.append(el('b', n ?? '×', n >= 10 ? 'digits' : ''), bar, el('span', short));
      columns.append(b);
    });
    columns.onkeydown = e => {
      if (!['ArrowLeft', 'ArrowRight'].includes(e.key)) return;
      e.preventDefault();
      const n = [...columns.children].indexOf(e.target) + (e.key === 'ArrowLeft' ? -1 : 1);
      if (columns.children[n]) { seek(n); columns.children[n].focus(); }
    };
    $('back').onclick = () => seek(step - 1);
    $('forward').onclick = () => seek(step + 1);
  }

  function update(input, slot = selected) {
    undo.push({moves, selected});
    moves = input.slice();
    selected = slot;
    editor();
  }

  const shortMove = m => m == null ? '?' : !m ? '–' : m.replace('BELL ', 'B').replace('P ', '').replace(' ', '/');
  const outcome = ev => ev.result === 'win' ? ev.hp + ' HP' : labels[ev.result];

  function compare(trial) {
    const body = $('compare');
    body.replaceChildren();
    function line(name, path, actual = false, user = false) {
      const tr = el('tr');
      const title = el('th');
      const result = user ? trial : graph.evaluate(path);
      const cost = actual && row.outcome === 'invalid' ? null : graph.cost(trace.opening, result.path);
      const button = el('button', name);
      button.onclick = () => update(path);
      title.append(user ? name : button);
      const status = actual ? outcome({...result, result:row.outcome, hp:row.hp}) : outcome(result);
      tr.append(title, el('td', cost?.edits ?? '—'), el('td', cost?.replay ?? '—'), el('td', status));
      if (user) tr.className = 'mine';
      body.append(tr);
    }
    line(t('模型實測', 'Model'), trace.final, true);
    if (trace.edits) {
      line(labels.edits, trace.edits);
      line(labels.replay, trace.replay);
    }
    line(t('最高 HP', 'Max HP'), graph.highestHP());
    line(t('你的試算', 'Your path'), moves, false, true);
    $('cost-note').textContent = trace.opening.length ?
      t('基準為初抵 11F 的路線。結果欄的 HP 表示通關殘血。',
        'Costs use the original 11F opening. HP shows health after winning.') :
      t('實測未抵達 11F，無改動基準。可從中止處繼續試走。', 'The run stopped before 11F. No cost baseline is available. You can finish the route.');
  }

  function effect(slot, move) {
    if (slot.endsWith('E')) return move === 'Y' ? t('接受', 'Accept') : t('拒絕', 'Decline');
    if (move.startsWith('BELL')) return t('配點 ', 'Points ') + Number(move.slice(-1)) * 2;
    if (move.startsWith('P ')) return 'ATK +' + move.split(' ')[1] + ' · DEF +' + move.split(' ')[2];
    const i = board.slots.filter(s => !s.endsWith('E')).indexOf(slot);
    return board.choices[i]['ABC'.indexOf(move)].map((v, j) =>
      v ? ['HP','ATK','DEF',t('鑰匙', 'Keys')][j] + (v > 0 ? ' +' : ' ') + v : '').filter(Boolean).join(' · ');
  }

  function editor() {
    const trial = graph.evaluate(moves);
    const {path, steps} = trial;
    // Preserve the suffix for later edits. Never choose on the reader's behalf.
    if (trial.result === 'play') selected = Math.min(selected, path.length);
    selected = Math.max(0, Math.min(selected, steps.length - 1));
    if (steps[selected].moves[0] === '') selected++;
    const slot = board.slots[selected];
    const strip = $('path');
    strip.replaceChildren();
    for (const [i, s] of board.slots.entries()) {
      const b = el('button');
      const skipped = steps[i]?.moves[0] === '';
      b.disabled = !steps[i] || skipped;
      b.setAttribute('aria-pressed', i === selected);
      if (steps[i] && path[i] !== trace.final[i]) b.className = 'changed';
      b.append(el('span', s.endsWith('E') ? s : s + 'F'), el('b', !steps[i] ? '·' : shortMove(path[i])));
      b.title = floor(s) + ' · ' + (path[i] || '—');
      b.onclick = () => { selected = i; editor(); strip.children[i].focus({preventScroll:true}); };
      strip.append(b);
    }
    const here = steps[selected];
    const event = {'7E':'Drug', '11E':'Prayer', '14E':'Barrier'}[slot];
    $('choice-title').textContent = floor(slot) + (event ? ' · ' + event : '') +
      t('　選擇後的勝路', ' · Routes after this move');
    const options = $('moves');
    options.replaceChildren();
    here.moves.forEach((move, j) => {
      const b = el('button');
      b.setAttribute('aria-pressed', j === here.choice);
      const tag = move === trace.final[selected] ? t('模型', 'Model') : '';
      b.append(el('b', move), el('small', tag), el('span', effect(slot, move)),
        el('strong', left(here.counts[j]), here.counts[j] ? '' : 'miss'));
      b.onclick = () => {
        const next = moves.slice();
        next[selected] = move;
        const test = graph.evaluate(next);
        update(next, test.result === 'play' ? test.path.length : selected);
        const index = selected === board.slots.indexOf(slot) ? j : 0;
        options.children[index]?.focus({preventScroll:true});
      };
      options.append(b);
    });
    const gone = steps.findIndex(({before, choice, counts}) => before > 0 && counts[choice] === 0);
    const verdict = $('verdict');
    verdict.className = trial.result === 'win' ? 'success' : '';
    verdict.replaceChildren(el('span', t('你的試算', 'Your path')),
      el('b', trial.result === 'play' ? t('待選 ', 'Pick ') + floor(board.slots[path.length]) :
        trial.result === 'win' ? labels.win + ' · ' + trial.hp + ' HP' : outcome(trial)));
    const message = gone >= 0 ? t('這條路在 ', 'Last winning route lost at ') +
      floor(board.slots[gone]) + t(' 失去最後一條勝路。', '.') :
      trial.result === 'play' ? left(trial.remaining) : t('這條路可以通關。', 'This route wins.');
    $('hint').textContent = message + ' ';
    if (gone >= 0 && gone !== selected) {
      const go = link('#move-info', t('回到 ', 'Go to ') + floor(board.slots[gone]) + ' →');
      go.onclick = () => { selected = gone; editor(); };
      $('hint').append(go);
    } else if (trial.result === 'play') {
      $('hint').append(t('請先補上待選的指令。', 'Choose the missing action.'));
    } else if (board.slots.includes('7E')) {
      $('hint').append(t('格內短線代表事件未觸發。', 'A dash marks an event that did not trigger.'));
    }
    $('undo').disabled = !undo.length;
    $('undo').onclick = () => { ({moves, selected} = undo.pop()); editor(); };
    $('reset').disabled = equal(moves, trace.final);
    $('reset').onclick = () => update(trace.final);
    compare(trial);
    sync();
  }

  async function choose(r, params = new URLSearchParams()) {
    $('case').value = r.id;
    const current = traces.get(r.id);
    try {
      const data = await Archive.load(new URL(current.board, $('trace-data').href));
      if (Number($('case').value) !== r.id) return;
      row = r;
      trace = current;
      board = data;
      graph = Routes.graph(board);
      points = Routes.landmarks(frames());
      for (const b of $('reasons').children) b.setAttribute('aria-pressed', b.dataset.key === category(r));
      const profile = new URLSearchParams({model:r.model, rc:r.rc, seed:r.seed});
      $('provenance').replaceChildren(link('../profiles/?' + profile, t('模型能力檔案 →', 'Model profile →')), source(r));
      $('run-meta').textContent = `RC${r.rc} · ${r.seed} / ${r.case} · ${group(r)} · ${r.effort}`;
      $('run-title').textContent = modelName(r.model) + ' · ' + labels[r.outcome];
      $('story').textContent = story();
      const pos = params.has('step') ? Number(params.get('step')) : -1;
      const focus = points.drops.at(-1) ?? frames().length - 1;
      step = Number.isInteger(pos) && frames()[pos] ? pos : focus;
      selected = board.slots.indexOf(params.get('slot'));
      if (selected < 0) selected = slotAt(focus);
      undo = [];
      const input = params.get('path')?.split('|');
      moves = input && input.length <= board.slots.length &&
        input.every(m => board.menus.some(menu => menu.includes(m))) ? input : trace.final;
      timeline();
      editor();
      seek(step);
      Archive.ready();
    } catch (err) {
      if (Number($('case').value) === r.id) Archive.error(err);
    }
  }

  Promise.all([Archive.load($('profile-data').href), Archive.load($('trace-data').href)])
    .then(([rows, data]) => {
      games = rows.filter(r => r.outcome);
      traces = new Map(data.map(v => [v.id, v]));
      initPicker();
      const params = new URLSearchParams(location.search);
      return choose(games.find(r => r.id === Number(params.get('run'))) || games.find(r => r.outcome === 'dead'), params);
    }).catch(Archive.error);
})();
