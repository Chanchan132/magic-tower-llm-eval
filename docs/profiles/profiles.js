(() => {
  'use strict';
  const {$, t, labels, modelName, condition, group, floor, result, el, link, source, filters} = Archive;
  const count = (rows, test) => rows.filter(test).length;
  const win = r => r.outcome === 'win';
  const stuck = r => r.forward === 0;
  const valid = r => r.outcome ? r.invalid_inputs === 0 : r.valid;
  const minimum = r => win(r) && r.edits === r.minimum;
  const sections = ['self', 'handoff', 'mirror', 'diagnosis', 'simulation'];
  const titles = ['', t('接盤與診斷', 'Handoffs and diagnosis'), t('開局規劃', 'Opening plans'),
    t('長王戰', 'Long boss fights'), t('兩種修正目標', 'Two repair objectives'),
    t('提前揭露線索', 'Advance clues'), t('三次提問', 'Three questions')];
  let all, models, model, rc, seed;

  function volumes(rows) {
    const shelf = $('volumes');
    shelf.replaceChildren();
    for (let i = 1; i <= 6; i++) {
      const version = rows.filter(r => r.rc === i);
      const button = el('button');
      button.setAttribute('aria-pressed', i === rc);
      button.disabled = !version.length;
      const stack = el('span', null, 'stack');
      stack.setAttribute('aria-hidden', true);
      for (const kind of ['game', 'diagnosis', 'simulation']) {
        for (const row of version) {
          if ((row.outcome ? 'game' : row.track) === kind) stack.append(el('i', null, kind));
        }
      }
      button.append(stack, el('b', 'RC' + i), el('span', version.length || '—'));
      button.onclick = () => {
        rc = i;
        render();
        shelf.children[i-1].focus({preventScroll:true});
      };
      shelf.append(button);
    }
  }

  function metrics(rows) {
    const list = el('div', null, 'metrics');
    function meter(label, pass, eligible = () => true) {
      const cases = rows.filter(eligible);
      if (!cases.length) return;
      const hits = count(cases, pass);
      const line = el('div', null, 'measure');
      const bar = el('span');
      bar.append(el('i'));
      bar.firstChild.style.width = (hits * 100 / cases.length) + '%';
      line.append(el('span', label), bar, el('b', hits + '/' + cases.length));
      list.append(line);
    }
    if (rows[0].outcome) {
      meter(t('通關', 'Won'), win);
      if (rows[0].track === 'self') {
        meter(t('初抵 11F 有勝路', 'Viable on reaching 11F'), r => r.forward > 0, r => r.forward != null);
      }
      meter(t('死局立即回溯', 'Immediate rewind'), r => r.rewind != null && r.delay === 0, stuck);
      meter(t('死局救回並通關', 'Dead end to win'), win, stuck);
      meter(t('死局最少改動通關', 'Fewest edits to recover'), minimum, stuck);
      if (rows[0].optimal != null) meter(t('達成本局最優目標', 'Met study objective'), r => r.optimal);
      meter(t('指令全數有效', 'No rejected input'), valid);
      if (rows[0].budget) {
        meter(t('首問終王', 'Asked about boss first'), r => r.asks?.[0][1] === 'ASK BOSS');
        meter(t('用完提問額度', 'Used full question budget'), r => r.asks?.length === r.budget);
      }
    } else {
      const tests = rows[0].track === 'diagnosis' ? {
        detected:t('判斷能否直走', 'Forward viability'), localized:t('定位勝路消失處', 'Located first loss'),
        resource:t('判斷限制資源', 'Limiting resource'), plan_wins:t('提出可行路線', 'Winning plan'),
        joint:t('嚴格診斷全對', 'Joint pass')
      } : {exact:t('模擬完全吻合', 'Exact simulation')};
      for (const [key, text] of Object.entries(tests)) meter(text, r => r[key]);
      meter(t('格式有效', 'Valid format'), valid);
    }
    return list;
  }

  function evidence(r) {
    const item = el('div', null, 'proof');
    const passed = win(r) || r.joint || r.exact;
    const head = el('div', null, 'proof-title');
    head.append(el('b', r.case + ' · ' + labels[result(r)], passed ? '' : 'miss'));
    if (r.outcome) head.append(link('../lab/?run=' + r.id, t('逐步試改 →', 'Explore →')));
    head.append(source(r));
    item.append(head);
    if (r.outcome) {
      const origin = r.track === 'self' ? '11F' : t('接手時', 'At handoff');
      const lines = [r.forward == null ? t('未抵達 11F', 'Did not reach 11F') :
        origin + t(' 可贏結尾 ', ' viable endings ') + r.forward + '/27'];
      if (r.rewind != null) lines.push(t('回到 ', 'Rewound to ') + floor(r.rewind) +
        t('（先走 ', ' (after ') + r.delay + t(' 步）', ' actions)'));
      else lines.push(t('未回溯', 'No rewind'));
      if (r.edits != null) lines.push(t('改動 ', 'Edits ') + r.edits + t('，重走 ', ', replay ') + r.replay);
      lines.push(r.hp + ' HP', t('無效指令 ', 'Rejected ') + r.invalid_inputs + '/' + r.submissions);
      item.append(el('p', lines.join(' · ')));
      if (r.budget) {
        item.append(el('b', t('有效提問 ', 'Questions ') + (r.asks?.length || 0) + '/' + r.budget));
        for (const [slot, cmd, step, after] of r.asks || []) {
          item.append(link(`../lab/?run=${r.id}&step=${step}`,
            '#' + step + ' · ' + floor(slot) + ' · ' + cmd +
            (after ? t(' · 回溯後', ' · after rewind') : ''), 'ask'));
        }
      }
    } else if (!r.valid) item.append(el('p', t('格式無效', 'Invalid format'), 'miss'));
    else if (r.track === 'diagnosis') {
      const names = [t('判斷', 'Viability'), t('定位', 'Location'), t('資源', 'Resource'), t('路線', 'Plan')];
      item.append(el('p', ['detected', 'localized', 'resource', 'plan_wins'].map(
        (key, i) => names[i] + (r[key] ? ' ✓' : ' ×')).join(' · ')));
    }
    return item;
  }

  function panel(rows) {
    const r = rows[0];
    const box = el('article', null, 'panel');
    const title = el('h3', group(r));
    title.append(el('small', 'n = ' + rows.length));
    box.append(title, metrics(rows));
    const details = el('details');
    details.append(el('summary', r.budget ? t('逐局提問與結果', 'Questions and outcomes') :
      t('查看逐筆結果', 'Show individual records')));
    if (r.outcome) {
      details.append(el('p', t('死局指首次抵達 11F 時沒有直走勝路。立即回溯指中間未再走一步，提問不算移動。最少改動以首次 11F 路線為準。',
        'A dead end has no forward win on first reaching 11F. Immediate means no intervening moves. Questions cost no moves. Edits use the first 11F route as baseline.'), 'note62'));
      if (r.budget) details.append(el('p', t('可查閱提問次序與後續動作，無法由此推定答案改變了決策。',
        'Question order and later moves are observable. The logs cannot establish that an answer caused a choice.'), 'note62'));
    }
    rows.forEach(row => details.append(evidence(row)));
    box.append(details);
    if (r.budget) details.open = true;
    return box;
  }

  function examples(rows) {
    const box = $('examples');
    box.replaceChildren();
    const games = rows.filter(r => r.outcome);
    const first = games.find(r => !win(r)) || games.find(r => stuck(r) && !r.optimal)
      || games.find(stuck) || games[0];
    const paired = games.filter(r => r !== first && r.track === first.track && r.case === first.case && win(r));
    const other = paired.find(r => r.optimal !== first.optimal) || paired[0];
    for (const r of [first, other].filter(Boolean)) {
      const a = link('../lab/?run=' + r.id, '', 'example' + (win(r) ? '' : ' alert'));
      const title = el('span', r.case + ' · ' + group(r));
      let text = labels[r.outcome] + ' · ' + r.hp + ' HP';
      if (r.outcome === 'invalid') text = t('三次無效指令中止', 'Stopped after three rejected inputs');
      else if (r.rewind != null) text = t('回到 ', 'Rewound to ') + floor(r.rewind) + ' · ' + text;
      a.append(title, el('strong', text), el('b', '→'));
      if (r.edits != null) a.append(el('small', t('改動 ', 'Edits ') + r.edits + t(' · 重走 ', ' · Replay ') + r.replay));
      box.append(a);
    }
  }

  function render() {
    const rows = all.filter(r => r.model === model);
    if (!rows.some(r => r.rc === rc)) rc = Math.max(...rows.map(r => r.rc));
    const study = rows.filter(r => r.rc === rc);
    const seeds = [...new Set(study.map(r => r.seed))].sort((a, b) => a - b);
    if (!seeds.includes(seed)) seed = seeds[0];
    const sample = study.filter(r => r.seed === seed);
    $('model').value = model;
    $('model-title').textContent = modelName(model);
    const totals = [rows.length, count(rows, r => r.outcome), count(rows, r => r.joint != null),
      count(rows, r => r.exact != null)];
    $('totals').textContent = totals.map((n, i) => n + t(
      [' 份紀錄', ' 局遊戲', ' 份診斷', ' 份模擬'][i], [' records', ' games', ' diagnoses', ' simulations'][i]
    )).join(' · ');
    volumes(rows);
    $('study').textContent = 'RC' + rc + ' · ' + titles[rc];
    const picker = $('seeds');
    picker.replaceChildren();
    for (const n of seeds) {
      const b = el('button', n + (rc === 4 && n === 5303 ? t(' 補測', ' add-on') : ''));
      b.setAttribute('aria-pressed', n === seed);
      b.onclick = () => {
        seed = n;
        render();
        picker.children[seeds.indexOf(n)].focus({preventScroll:true});
      };
      picker.append(b);
    }
    picker.hidden = seeds.length < 2;
    $('scope').textContent = t('種子 ', 'Seed ') + seed + ' · ' + sample[0].effort + ' · ' +
      sample.length + t(' 份紀錄', ' records') + (rc === 4 ? t('。接盤與鏡像的起始路線由題目提供。',
        '. Handoff and mirror openings are supplied by the task.') : '');
    $('records-link').href = '../records/?' + new URLSearchParams({model, rc, seed});
    $('study-link').href = `../leaderboard/rc${rc}/` + (rc === 4 && seed === 5303 ? '?seed=5303#rc4' : '');
    examples(sample);
    const panels = $('panels');
    panels.replaceChildren();
    for (const track of sections) {
      const section = sample.filter(r => r.track === track);
      for (const mode of new Set(section.map(condition))) {
        panels.append(panel(section.filter(r => condition(r) === mode)));
      }
    }
    filters({model, rc, seed});
  }

  Archive.load($('profile-data').href).then(data => {
    all = data;
    models = [...new Set(data.map(row => row.model))].sort();
    const params = new URLSearchParams(location.search);
    model = models.includes(params.get('model')) ? params.get('model') : 'gpt-6.3-astra';
    rc = Number(params.get('rc')) || 4;
    seed = Number(params.get('seed'));
    for (const name of models) $('model').add(new Option(modelName(name), name));
    $('model').onchange = () => { model = $('model').value; render(); };
    for (const [id, delta] of [['prev-model', -1], ['next-model', 1]]) {
      $(id).onclick = () => { model = models[(models.indexOf(model) + delta + models.length) % models.length]; render(); };
    }
    render();
    Archive.ready();
  }).catch(Archive.error);
})();
