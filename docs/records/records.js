// The entire data set is the same versioned CSV that readers can download.
(() => {
  'use strict';
  const params = new URLSearchParams(location.search);
  if (params.get('rc') === '7') {
    params.delete('rc');
    location.replace('rc7/' + (params.size ? '?' + params : '') + location.hash);
    return;
  }
  const $ = id => document.getElementById(id);
  const t = (zh, en) => document.documentElement.lang === 'en' ? en : zh;
  const fields = ['rc', 'model', 'seed', 'track', 'condition', 'result'];
  const perPage = 24;
  const repo = 'https://github.com/Chanchan132/magic-tower-llm-eval/blob/main/';
  const labels = {
    self: t('盲玩', 'Blind'), handoff: t('接盤', 'Handoff'), mirror: t('鏡像', 'Mirror'),
    diagnosis: t('診斷', 'Diagnosis'), simulation: t('模擬', 'Simulation'),
    edits: t('最少改動', 'Fewest edits'), replay: t('最短重走', 'Shortest replay'),
    first: t('首測', 'First trial'), repeat: t('重測', 'Repeat'),
    hint: 'Hint', 'hint+': 'Hint+', full: 'Full', menu: 'Menu-3', 'menu-effect': 'Effect',
    win: t('通關', 'Win'), dead: t('戰敗', 'Loss'), invalid: t('無效中止', 'Invalid stop'),
    joint: t('診斷全對', 'Joint pass'), missed: t('診斷未全對', 'Joint miss'),
    exact: t('模擬吻合', 'Exact'), inexact: t('模擬有誤', 'Mismatch'),
  };
  const modelName = name => name.replace('5-5', '5.5').split('-').map(
    part => part === 'gpt' ? 'GPT' : part[0].toUpperCase() + part.slice(1)
  ).join(' ').replace(/^GPT /, 'GPT-');
  const label = (field, value) => field === 'rc' ? 'RC' + value :
    field === 'model' ? modelName(value) : labels[value] || value;
  const el = (tag, text = '', cls = '') => {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text) node.textContent = text;
    return node;
  };
  const link = (href, text) => {
    const a = el('a', text);
    a.href = href;
    return a;
  };
  let header, all, matches, page;
  const groups = new Map();

  function parseCSV(text) {
    // The published projection has only single-line identifiers, numbers and
    // booleans. Fail visibly if an export ever needs quoted CSV fields.
    if (text.includes('"')) throw new Error('Unexpected quoted field');
    const lines = text.trimEnd().split(/\r?\n/);
    header = lines.shift();
    const keys = header.split(',');
    return lines.map((line, i) => {
      const values = line.split(',');
      if (keys.length !== values.length) throw new Error('Incomplete row');
      const row = Object.fromEntries(keys.map((key, j) => [key, values[j]]));
      row.rc = row.version.match(/-RC([1-6])(?:-|$)/)[1];
      row.kind = row.outcome ? 'game' : row.track;
      row.result = row.outcome || (row.track === 'diagnosis'
        ? (row.diagnosis_joint === 'True' ? 'joint' : 'missed')
        : (row.simulation_exact === 'True' ? 'exact' : 'inexact'));
      if (row.rc === '3') row.condition = row.trial === '2' ? 'repeat' : 'first';
      return {...row, id: i, line};
    }).sort((a, b) => b.rc - a.rc || b.seed - a.seed);
  }

  // A square is one record. Variable widths keep both small studies and RC4
  // visible. Heights alone are not counts. Records never change position.
  function drawTowers() {
    const svgNS = 'http://www.w3.org/2000/svg';
    for (const rc of [...new Set(all.map(r => r.rc))].sort()) {
      const types = ['game', 'diagnosis', 'simulation'];
      const rows = all.filter(r => r.rc === rc).sort((a, b) => types.indexOf(a.kind) - types.indexOf(b.kind));
      const columns = Math.max(3, Math.round(Math.sqrt(rows.length * 0.68)));
      const button = el('button');
      button.type = 'button';
      button.dataset.rc = rc;
      const svg = document.createElementNS(svgNS, 'svg');
      svg.setAttribute('viewBox', '0 0 18 26');
      svg.setAttribute('aria-hidden', 'true');
      const positions = [];
      for (let x = 0; x < columns; x++) {
        // Transfer one cell from every odd column to its neighbour.
        const base = Math.floor(rows.length / columns) + Number(x < rows.length % columns);
        const height = base + (x % 2 ? -1 : Number(x < columns - 1));
        for (let y = 0; y < height; y++) positions.push({x, y});
      }
      positions.sort((a, b) => a.y - b.y);
      const tiles = rows.map((row, i) => {
        const {x, y} = positions[i];
        const rect = document.createElementNS(svgNS, 'rect');
        rect.setAttribute('x', (18 - columns) / 2 + x + 0.08);
        rect.setAttribute('y', 25 - y + 0.08);
        rect.setAttribute('width', '.84');
        rect.setAttribute('height', '.84');
        rect.setAttribute('class', row.kind);
        svg.append(rect);
        return rect;
      });
      const count = el('span');
      button.append(svg, el('strong', 'RC' + rc), count);
      button.addEventListener('click', () => {
        $('rc').value = $('rc').value === rc ? '' : rc;
        changeVersion();
      });
      $('towers').append(button);
      groups.set(rc, {button, rows, tiles, count});
    }
  }

  function options(field, rows, value) {
    const select = $(field);
    const values = [...new Set(rows.map(r => r[field]).filter(Boolean))];
    if (field === 'model' || field === 'seed') values.sort((a, b) => a.localeCompare(b, 'en', {numeric:true}));
    select.replaceChildren(new Option(t('全部', 'All'), ''));
    for (const item of values) select.add(new Option(label(field, item), item));
    select.value = values.includes(value) ? value : '';
    select.disabled = !values.length;
  }

  function filters() {
    return fields.filter(k => $(k).value).map(k => [k, $(k).value]);
  }

  function changeVersion(params = new URLSearchParams(filters())) {
    options('rc', all, params.get('rc'));
    const scope = all.filter(r => !$('rc').value || r.rc === $('rc').value);
    for (const f of fields.slice(1)) options(f, scope, params.get(f));
    page = Number(params.get('page')) || 1;
    render();
  }

  function chart() {
    const selected = new Set(matches);
    for (const [rc, group] of groups) {
      const active = $('rc').value === rc;
      group.button.setAttribute('aria-pressed', String(active));
      group.count.textContent = group.rows.length;
      group.tiles.forEach((tile, i) => tile.classList.toggle('dim', !selected.has(group.rows[i])));
    }
    $('games').textContent = matches.filter(r => r.kind === 'game').length;
    $('diagnoses').textContent = matches.filter(r => r.kind === 'diagnosis').length;
    $('simulations').textContent = matches.filter(r => r.kind === 'simulation').length;
  }

  function source(row) {
    const path = row.source_file.split('/').map(encodeURIComponent).join('/');
    return repo + path + (row.rc === '3' ? '?plain=1#L' + (Number(row.source_row) + 1) : '');
  }

  function versionURL(row) {
    const supplement = row.rc === '4' && row.seed === '5303';
    return `../leaderboard/rc${row.rc}/` + (supplement ? '?seed=5303#rc4' : '');
  }

  function details(row) {
    const box = el('div', '', 'inspector');
    const items = [
      [t('提交次數', 'Submissions'), row.submissions],
      [t('無效輸入', 'Rejected'), row.invalid_inputs],
      [t('改動次數', 'Edits'), row.edits],
      [t('目標改動', 'Target edits'), row.minimum_edits],
      [t('重走步數', 'Replayed'), row.replay],
      [t('目標重走', 'Target replay'), row.minimum_replay],
      [t('提問額度', 'Question budget'), row.budget],
      [t('試次', 'Trial'), row.trial],
      [t('執行方式', 'Provider'), row.provider],
    ];
    const list = el('dl');
    for (const [term, value] of items) {
      if (!value) continue;
      const item = el('div');
      item.append(el('dt', term), el('dd', value));
      list.append(item);
    }
    const links = el('div', '', 'actions-row');
    const ref = ['3', '5', '6'].includes(row.rc) ? ' · #' + row.source_row : '';
    const profile = new URLSearchParams({model:row.model, rc:row.rc, seed:row.seed});
    links.append(link(versionURL(row), 'RC' + row.rc + t(' 研究說明 →', ' study →')),
                 link('../profiles/?' + profile, t('模型能力檔案 →', 'Model profile →')));
    if (row.outcome) links.append(link('../lab/?run=' + (row.id + 1), t('逐步試改 →', 'Explore moves →')));
    links.append(link(source(row), t('原始紀錄', 'Source') + ref + ' ↗'));
    box.append(list, links);
    return box;
  }

  function appendRow(row, body) {
    const tr = el('tr', '', 'record');
    const name = modelName(row.model);
    const toggle = el('button', name, 'toggle');
    const extra = el('tr', '', 'expanded');
    extra.id = 'detail-' + row.id;
    extra.hidden = true;
    toggle.setAttribute('aria-expanded', 'false');
    toggle.setAttribute('aria-controls', extra.id);
    toggle.setAttribute('aria-label', [name, 'RC' + row.rc, row.seed, row.case,
      labels[row.track], labels[row.condition]].filter(Boolean).join(' · '));
    toggle.addEventListener('click', () => {
      extra.hidden = !extra.hidden;
      toggle.setAttribute('aria-expanded', String(!extra.hidden));
      tr.classList.toggle('open', !extra.hidden);
    });
    const model = el('th');
    model.scope = 'row';
    model.append(toggle, el('small', row.effort));
    const version = el('td', '', 'version');
    version.append(link(versionURL(row), 'RC' + row.rc), el('small', row.seed +
      (row.rc === '4' && row.seed === '5303' ? t(' 補測', ' extra') : '')));
    const task = el('td', labels[row.track] + ' · ' + row.case, 'task');
    const condition = el('td', labels[row.condition] || '—', 'condition');
    const result = el('td', '', 'result');
    const ok = ['win', 'joint', 'exact'].includes(row.result);
    result.append(el('strong', labels[row.result], ok ? 'pass' : 'miss'));
    if (row.hp) result.append(el('small', row.hp + ' HP'));
    const rewind = el('td', '', 'rewind');
    const floor = row.rewind ? row.rewind + (/^\d+$/.test(row.rewind) ? 'F' : '') : '—';
    rewind.append(el('span', t('回溯 ', 'Rewind ')), document.createTextNode(floor));
    const action = el('td', '', 'open-source');
    const watch = row.replay_id !== '';
    const url = watch ? `../replay/?left=${row.replay_id}&solo=1&step=0` : source(row);
    const title = watch ? t('▶ 重播', '▶ Replay') : t('原檔 ↗', 'Source ↗');
    const a = link(url, title);
    a.setAttribute('aria-label', [title, name, 'RC' + row.rc, row.seed, row.case,
      labels[row.track], labels[row.condition]].filter(Boolean).join(' · '));
    action.append(a);
    tr.append(model, version, task, condition, result, rewind, action);
    const cell = el('td');
    cell.colSpan = 7;
    cell.append(details(row));
    extra.append(cell);
    body.append(tr, extra);
  }

  function render() {
    const selected = filters();
    $('selection').textContent = selected.map(([k, v]) => label(k, v)).join(' · ');
    matches = all.filter(row => selected.every(([k, v]) => row[k] === v));
    const pages = Math.ceil(matches.length / perPage);
    page = Math.max(1, Math.min(pages, Math.trunc(page)));
    const offset = (page - 1) * perPage;
    const params = new URLSearchParams(selected);
    if (page > 1) params.set('page', page);
    const url = new URL(location.href);
    url.search = params;
    history.replaceState(null, '', url);
    window.dispatchEvent(new Event('tower:filters'));
    chart();
    const fragment = document.createDocumentFragment();
    for (const row of matches.slice(offset, offset + perPage)) appendRow(row, fragment);
    $('rows').replaceChildren(fragment);
    $('summary').textContent = t(`符合 ${matches.length} / ${all.length} 份紀錄`,
                                `${matches.length} of ${all.length} records`);
    $('message').textContent = '';
    $('share-url').hidden = true;
    $('results').hidden = !matches.length;
    $('empty').hidden = Boolean(matches.length);
    $('download').disabled = !matches.length;
    $('pages').hidden = pages <= 1;
    $('page').textContent = `${page} / ${pages}`;
    $('prev').disabled = page <= 1;
    $('next').disabled = page >= pages;
    const rc = $('rc').value;
    $('context').textContent = rc === '4'
      ? t('4203、4259 收錄於主表。5303 是同五組模型的獨立補測。', 'Seeds 4203 and 4259 form the main study. Seed 5303 is a separate supplement with the same five settings.')
      : rc === '3' ? t('16 局首測和 8 局重測分開標記。', 'The 16 initial trials and eight repeats are labelled separately.')
      : rc === '5' || rc === '6' ? t('選「重播」逐步查看這一局的盤面與指令。', 'Select Replay to inspect the board and commands at each step.')
      : t('先列新版紀錄。請在相同版本、任務與條件下比較。', 'Latest studies first. Compare records within the same version, task and condition.');
  }

  function turn(delta) {
    page += delta;
    render();
    $('summary').focus({preventScroll:true});
    $('summary').scrollIntoView({block:'start'});
  }

  function download() {
    const csv = [header, ...matches.map(r => r.line)].join('\n') + '\n';
    const href = URL.createObjectURL(new Blob([csv], {type:'text/csv;charset=utf-8'}));
    const a = link(href);
    a.download = `magic-tower-${matches.length}.csv`;
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(href), 1000);
  }

  async function share() {
    try {
      await navigator.clipboard.writeText(location.href);
      $('message').textContent = t('已複製目前篩選條件的連結。', 'Link copied with your filters.');
    } catch {
      const input = $('share-url');
      input.value = location.href;
      input.hidden = false;
      input.select();
      $('message').textContent = t('請複製下方網址。', 'Copy the selected URL below.');
    }
  }

  // language.js restores the URL first. Reopen only rows on the restored page.
  window.addEventListener('tower:save', ({detail}) => {
    detail.expanded = [...document.querySelectorAll('.expanded:not([hidden])')].map(row => row.id);
    detail.filtersOpen = $('filters').classList.contains('visible');
  });
  window.addEventListener('tower:restore', ({detail}) => {
    const expanded = new Set(detail.expanded);
    for (const button of document.querySelectorAll('.toggle')) {
      if (expanded.has(button.getAttribute('aria-controls'))) button.click();
    }
    if (detail.filtersOpen) $('filter-toggle').click();
  });

  async function start() {
    $('loading').hidden = false;
    const response = await fetch($('full-download').href);
    if (!response.ok) throw new Error('CSV unavailable');
    all = parseCSV(await response.text());
    if (!all.length) throw new Error('Empty archive');
    drawTowers();
    const restore = () => changeVersion(new URLSearchParams(location.search));
    restore();
    window.addEventListener('popstate', restore);
    $('filter-toggle').addEventListener('click', event => {
      const button = event.currentTarget;
      const show = button.getAttribute('aria-expanded') !== 'true';
      button.setAttribute('aria-expanded', String(show));
      $('filters').classList.toggle('visible', show);
    });
    $('filters').addEventListener('change', event => {
      if (event.target === $('rc')) changeVersion();
      else {
        page = 1;
        render();
      }
    });
    $('filters').addEventListener('reset', event => {
      event.preventDefault();
      changeVersion(new URLSearchParams());
      const target = $('rc').offsetWidth ? $('rc') : $('filter-toggle');
      target.focus({preventScroll:true});
    });
    $('next').addEventListener('click', () => turn(1));
    $('prev').addEventListener('click', () => turn(-1));
    $('share').addEventListener('click', share);
    $('download').addEventListener('click', download);
    $('loading').hidden = true;
    $('overview').hidden = false;
    $('comparison').hidden = false;
    window.dispatchEvent(new Event('tower:ready'));
  }

  start().catch(() => {
    $('loading').hidden = false;
    $('loading').textContent = t('讀取失敗。請重新整理頁面，或從上方下載完整 CSV。',
      'Could not load the records. Refresh this page or download the complete CSV above.');
  });
})();
