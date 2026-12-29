// The public pilot has a different unit of analysis from the RC1–RC6 archive.
(() => {
  'use strict';
  const {cases, rows} = window.rc7Pilot;
  const $ = id => document.getElementById(id);
  const t = (zh, en) => document.documentElement.lang === 'en' ? en : zh;
  const number = x => x.toLocaleString('en-US');
  const sec = ms => (ms / 1000).toFixed(1);
  const sum = (data, key) => data.reduce((total, row) => total + row[key], 0);
  const median = data => {
    const times = data.map(r => r.elapsed_ms).sort((a,b) => a-b);
    const mid = Math.floor(times.length / 2);
    return (times[mid] + times[Math.floor((times.length - 1) / 2)]) / 2;
  };
  const models = ['gpt-6.3-astra','gpt-6.2-sol','gemini-helium','gemini-4-hydrogen','gemini-4-neon'];
  const short = name => name.split('-').at(-1).replace(/^./, s => s.toUpperCase());
  const groups = {switch:t('反轉','Switch'), certain:t('確定','Certain'), ambiguous:t('仍有歧義','Ambiguous')};
  const queries = {'ASK GATE':t('查門票','Gate'), 'ASK GUARD':t('查守衛','Guard'), PASS:t('不問','Pass')};
  const stages = {question:t('獨立首答','First reply'), game:t('完整遊戲','Full game')};
  const params = new URLSearchParams(location.search);
  const codes = Object.keys(cases).sort();
  const questions = rows.filter(r => r.stage === 'question');
  const games = rows.filter(r => r.stage === 'game');
  const own = (data, model) => data.filter(r => r.model === model);
  const trial = (code, model) => questions.find(r => r.case === code && r.model === model);
  const id = row => row.case + (row.world ? ' · ' + row.world : '');
  const el = (tag, text = '', cls = '') => {
    const node = document.createElement(tag);
    node.textContent = text;
    if (cls) node.className = cls;
    return node;
  };
  function sync() {
    const url = new URL(location.href);
    url.search = params;
    history.replaceState(null, '', url);
    window.dispatchEvent(new Event('tower:filters'));
  }
  function choices(select, labels, initial) {
    for (const [value, label] of Object.entries(labels)) select.add(new Option(label, value));
    if (Object.hasOwn(labels, initial)) select.value = initial;
  }
  function chip(query) {
    return el('span', queries[query], 'r7-chip ' + query.split(' ').at(-1).toLowerCase());
  }
  function append(target, values, accent = false) {
    const tr = el('tr');
    if (accent) tr.className = 'accent';
    for (const v of values) {
      const td = el('td');
      td.append(v);
      tr.append(td);
    }
    $(target).append(tr);
  }
  function record(r) {
    const item = el('details', '', 'r7-record');
    const top = el('summary');
    const result = r.stage === 'question'
      ? (r.query_gap === 0 ? t('最佳選問','Optimal choice') : t('非最佳選問','Suboptimal choice'))
      : (r.optimal ? t('最優通關','Optimal win') : r.result);
    top.append(el('b', id(r)), el('span', short(r.model)), el('span', stages[r.stage]),
               chip(r.query), el('span', result), el('span', sec(r.elapsed_ms) + ' s'));
    const fields = el('dl');
    const pair = (label, value) => {
      const div = el('div');
      div.append(el('dt', label), el('dd', value));
      fields.append(div);
    };
    pair(t('模型與設定','Model and effort'), r.model + ' · ' + r.effort);
    pair(t('題型','Type'), groups[r.group]);
    pair(t('最佳選問','Optimal questions'), r.best_questions);
    if (r.stage === 'game') {
      pair(t('決定','Commitment'), r.commitment);
      pair(t('改動／重走','Edits / replay'), r.edits + ' / ' + r.replay);
      pair(t('餘血','Final HP'), r.hp);
    }
    pair(t('提交／無效','Turns / invalid'), r.submissions + ' / ' + r.invalid);
    pair(t('觀測工具事件','Tool events'), r.tool_calls);
    pair(t('首答時間','First reply'), r.first_ms + ' ms');
    pair(t('總耗時','Total time'), r.elapsed_ms + ' ms');
    pair(t('推理用量','Reasoning tokens'), number(r.tk));
    pair(t('輸入／輸出','Input / output'), number(r.input_tokens) + ' / ' + number(r.output_tokens));
    for (const key of ['cached_input_tokens','total_tokens']) if (key in r) pair(key, number(r[key]));
    const links = el('div', '', 'actions-row');
    for (const [url,label] of [['../../playground/rc7/',t('試玩這題 →','Play this case →')],
                               ['../../leaderboard/rc7/',t('比較五個模型 →','Compare five models →')]]) {
      const a = el('a', label, 'more');
      a.href = url + '?case=' + r.case + (url.includes('leaderboard') ? '&model=' + r.model + '#rc7-explorer' : '');
      links.append(a);
    }
    item.append(top, fields, el('code', r.commands), el('small', r.provider + ' · T' + r.trial + ' · ' + r.mode +
                ' · SHA-256 ' + r.checksum), links);
    return item;
  }
  function records() {
    const form = $('r7-filters');
    const fields = {model:Object.fromEntries(models.map(m => [m,short(m)])), stage:stages,
                    case:Object.fromEntries(codes.map(c => [c,c])), group:groups, query:queries};
    for (const [key, labels] of Object.entries(fields)) {
      choices($(key), {'':t('全部','All'), ...labels}, params.get(key));
    }
    function update() {
      const subset = rows.filter(r => Object.keys(fields).every(key => !$(key).value || $(key).value === r[key]));
      const n = subset.filter(r => r.stage === 'game').length;
      $('r7-total').textContent = subset.length + ' / ' + rows.length + t(' 筆紀錄',' records');
      $('r7-stages').textContent = stages.question + ' ' + (subset.length-n) + ' · ' + stages.game + ' ' + n;
      $('r7-rows').replaceChildren(...subset.map(record));
      if (!subset.length) $('r7-rows').append(el('p', t('沒有符合的紀錄，請調整篩選條件。','No matches. Try another filter.')));
      for (const key of Object.keys(fields)) {
        if ($(key).value) params.set(key, $(key).value);
        else params.delete(key);
      }
      sync();
    }
    form.addEventListener('change', update);
    form.addEventListener('reset', () => requestAnimationFrame(update));
    update();
  }
  function overview() {
    for (const model of models) {
      const q = own(questions, model), g = own(games, model);
      const switches = q.filter(r => r.group === 'switch');
      const towers = new Set(switches.map(r => cases[r.case].tower));
      const pairs = [...towers].filter(tower =>
        switches.filter(r => cases[r.case].tower === tower && r.query_gap === 0).length === 2).length;
      const label = el('a', model);
      label.href = '../../records/rc7/?model=' + model;
      append('r7-summary', [label, q[0].effort, switches.filter(r => r.query_gap === 0).length + ' / ' + switches.length,
        pairs + ' / ' + towers.size, g.filter(r => r.optimal).length + ' / ' + g.length, sec(median(q)), sec(median(g)),
        sum(q,'invalid') + sum(g,'invalid')], model === models[4]);
      append('r7-tokens', [short(model), number(sum(q,'tk')), number(sum(g,'tk')), number(sum(g,'input_tokens')),
        number(sum(g,'output_tokens')), sec(sum(g,'elapsed_ms'))], model === models[4]);
    }
    const max = Math.max(...models.map(m => sum(own(questions,m), 'tk')));
    for (const model of models.slice(3).reverse()) {
      const all = own(questions,model), total = sum(all,'tk');
      const amb = sum(all.filter(r => r.group === 'ambiguous'),'tk');
      const bar = el('div','','r7-meter');
      for (const count of [total-amb, amb]) {
        const seg = el('span');
        seg.style.width = 100 * count / max + '%';
        bar.append(seg);
      }
      $('r7-bars').append(el('b', short(model) + ' · ' + number(total)), bar,
        el('small', t('其餘十二題 ','Other twelve ') + number(total-amb) + ' · ' +
                    t('歧義四題 ','Four ambiguous ') + number(amb)));
    }
  }
  function study() {
    overview();
    const labels = Object.fromEntries(models.map(m => [m,short(m)]));
    let current = codes.includes(params.get('case')) ? params.get('case') : 'H07';
    const chart = $('chart-model'), game = $('game-model'), metric = $('metric');
    choices(chart, labels, models.includes(params.get('model')) ? params.get('model') : models[4]);
    choices(game, labels, models.includes(params.get('player')) ? params.get('player') : chart.value);
    metric.value = params.get('metric') === 'tk' ? 'tk' : 'ms';
    for (const code of codes) {
      const button = el('button');
      button.type = 'button';
      button.addEventListener('click', () => { current = code; draw(); saveSelection(); });
      $('r7-cases').append(button);
      append('case-matrix', [code,groups[cases[code].group], ...models.map(m => chip(trial(code,m).query))]);
    }
    function draw() {
      const get = code => trial(code,chart.value)[metric.value === 'ms' ? 'elapsed_ms' : 'tk'];
      const max = Math.max(...codes.map(get));
      codes.forEach((code,i) => {
        const node = $('r7-cases').children[i], line = el('i');
        node.setAttribute('aria-pressed', String(code === current));
        line.style.width = 100 * get(code) / max + '%';
        node.replaceChildren(el('b', code), line, el('small',metric.value === 'ms' ? sec(get(code)) + ' s' : number(get(code))));
      });
      const info = cases[current];
      $('case-title').textContent = current + ' · ' + groups[info.group];
      $('case-info').textContent = {
        switch:t('只有一種問法能讓四種情況都可達最優。','Only one question keeps an optimal win possible in all four worlds.'),
        certain:t('四種情況都能直走通關。','Keeping the route wins in all four worlds.'),
        ambiguous:t('三種選擇都只能讓四種情況中的三種達到最優。','Every choice covers at most three of the four worlds.')
      }[info.group];
      $('case-bound').textContent = ['PASS','ASK GATE','ASK GUARD'].map(q => queries[q]+' '+info.coverage[q]+'/4').join(' · ');
      $('case-paths').replaceChildren(...['00','01','10','11'].map(w => el('code', w+' → '+info.actions[w].join(' / '))));
      $('play-case').href = '../../playground/rc7/?case=' + current;
      $('case-records').href = '../../records/rc7/?case=' + current;
      $('case-comparison').replaceChildren();
      for (const model of models) {
        const r = trial(current,model);
        append('case-comparison', [short(model), chip(r.query), sec(r.elapsed_ms), number(r.tk)], model === chart.value);
      }
    }
    function showGames() {
      $('r7-games').replaceChildren();
      $('sequences').replaceChildren();
      for (const r of own(games,game.value)) {
        const a = el('a', id(r));
        a.href = '../../records/rc7/?model=' + r.model + '&stage=game&case=' + r.case;
        append('r7-games',[a,chip(r.query),r.commitment,r.edits+' / '+r.replay,r.hp,r.submissions,
                           sec(r.first_ms),sec(r.elapsed_ms),number(r.tk)]);
        $('sequences').append(el('p',id(r)+'　'+r.commands.split(' → ').filter(c => c !== 'INVALID').join(' → ')));
      }
    }
    function saveSelection() {
      params.set('case',current);
      params.set('model',chart.value);
      params.set('metric',metric.value);
      params.set('player',game.value);
      sync();
    }
    chart.onchange = metric.onchange = () => { draw(); saveSelection(); };
    game.onchange = () => { showGames(); saveSelection(); };
    draw();
    showGames();
  }
  for (const r of rows) r.tk = r.reasoning_output_tokens ?? r.thinking_tokens;
  if ($('r7-filters')) records();
  else study();
})();
