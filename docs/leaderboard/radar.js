// The build supplies the same fractions to both languages. Never treat
// an unobserved blind run as a zero or a repair without a dead end as a win.
(() => {
  'use strict';
  const ui = document.getElementById('radar-ui');
  const a = document.getElementById('radar-a');
  const b = document.getElementById('radar-b');
  const counts = document.getElementById('radar-counts');
  const svg = ui.querySelector('svg');
  const labels = ui.querySelectorAll('.axis span');
  const rows = ui.querySelectorAll('.radar-readout[data-board=legacy] tbody tr');
  const missing = document.getElementById('radar-missing').textContent;
  const none = document.getElementById('radar-none').textContent;
  const params = new URLSearchParams(location.search);
  const study = document.getElementById('radar-study');
  const condition = document.getElementById('radar-condition');
  const rc5 = window.RC5;
  const legacy = Array.from(a.options);
  const en = document.documentElement.lang === 'en';
  const axesText = Array.from(ui.querySelectorAll('.axis'), el => [el.children[0].textContent, el.children[1].textContent]);
  const actionText = en
    ? [['11F', 'Immediate'], ['Target', 'Matched'], ['Rewind', 'Restored'], ['Recovery', 'Held'], ['Outcome', 'Won'], ['Cost', 'Optimal']]
    : [['11F', '立即回溯'], ['目標', '失路點吻合'], ['改選', '恢復勝路'], ['修復後', '守住勝路'], ['結果', '通關'], ['成本', '最優通關']];
  // Old links with model parameters must retain the original study.
  if (params.get('study') === 'legacy' || (!params.has('study') &&
      (['a', 'b', 'counts'].some(k => params.has(k)) || location.hash === '#radar-repair'))) {
    study.value = 'legacy';
  }
  if (params.get('study') === 'rc6') study.value = 'rc6';
  const dataset = () => study.value === 'rc6' ? rc5.rc6 : rc5;
  counts.checked = params.has('counts') ? params.get('counts') === '1' : study.value !== 'legacy';

  function loadOptions(first, second) {
    const recent = study.value !== 'legacy';
    for (const el of document.querySelectorAll('[data-board]')) {
      el.hidden = el.dataset.board === 'recent' ? !recent : el.dataset.board !== study.value;
    }
    if (recent) {
      condition.replaceChildren(new Option(en ? 'All conditions' : '全部條件', 'All'),
        ...dataset().conditions.map(name => new Option(name, name)));
      if (dataset().conditions.includes(params.get('condition'))) condition.value = params.get('condition');
    }
    const options = recent ? Object.entries(rc5.models).map(([id,name]) => new Option(name,id)) : legacy;
    const ids = options.map(o => o.value);
    a.replaceChildren(...options);
    b.replaceChildren(...options.map(o => o.cloneNode(true)));
    a.value = ids.includes(first) ? first : recent ? 'gpt-6.3-astra' : 'gemini-helium';
    b.value = ids.includes(second) ? second : recent ? 'gemini-4-hydrogen' : 'gpt-6.2-sol';
    if (a.value === b.value) b.value = ids.find(id => id !== a.value);
    labels.forEach((label, i) => {
      const [group, name] = (recent ? actionText : axesText)[i];
      label.parentNode.children[0].textContent = group;
      label.parentNode.children[1].textContent = name;
    });
  }
  loadOptions(params.get('a'), params.get('b'));

  function shape(parent, tag, attrs) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, val] of Object.entries(attrs)) node.setAttribute(key, val);
    parent.append(node);
    return node;
  }
  const axes = Array.from(labels, (_, i) => Math.PI * i / 3);
  const point = (r, i) => [r * Math.sin(axes[i]), -r * Math.cos(axes[i])];
  const coords = points => points.map(p => p.join(',')).join(' ');
  for (const level of [25, 50, 75, 100]) {
    shape(svg, 'polygon', {points: coords(axes.map((_, i) => point(level, i)))});
  }
  axes.forEach((_, i) => {
    const [x2, y2] = point(100, i);
    shape(svg, 'line', {x2, y2});
  });
  const traces = shape(svg, 'g', {});
  const markers = shape(svg, 'g', {});

  function draw(values, series) {
    const points = values.map((n, i) => n === null ? null : point(n, i));
    // No line crosses a missing opportunity.
    const line = shape(traces, 'g', {class: series});
    const dots = shape(markers, 'g', {class: series});
    if (points.every(Boolean)) {
      shape(line, 'polygon', {points:coords(points)});
    } else {
      points.forEach((p,i) => {
        const q = points[(i+1) % points.length];
        if (p && q) shape(line, 'polyline', {points:coords([p,q])});
      });
    }
    for (const [x, y] of points.filter(Boolean)) {
      if (series === 'series-a') {
        shape(dots, 'circle', {cx: x, cy: y, r: 5.2});
      } else {
        shape(dots, 'path', {d: `M${x} ${y-3.9}l3.9 3.9-3.9 3.9-3.9-3.9Z`});
      }
    }
  }

  function render() {
    const selected = [a.selectedOptions[0], b.selectedOptions[0]];
    traces.replaceChildren();
    markers.replaceChildren();
    labels.forEach(label => label.replaceChildren());
    selected.forEach((option, k) => {
      const series = k === 0 ? 'series-a' : 'series-b';
      let {scores, pair, rescue} = option.dataset;
      if (study.value !== 'legacy') {
        const pairs = dataset().profiles[option.value][condition.value];
        const table = ui.querySelector('.rc5-readout table');
        table.rows[0].cells[k+1].textContent = (k ? '◆ ' : '● ') + option.text;
        scores = pairs.map(([n,d], i) => {
          const frac = d ? n + '/' + d : '-';
          table.rows[i+1].cells[k+1].textContent = d ? frac : '—';
          return frac;
        }).join(' ');
        document.getElementById('rc5-scope').textContent = study.value.toUpperCase() + ' · ' +
          condition.selectedOptions[0].text + ' · ' + pairs[4][1] + (en ? ' runs each' : ' 局／模型');
      }
      const values = scores.split(' ').map((raw, i) => {
        const [n, total] = raw.split('/').map(Number);
        const score = raw === '-' ? null : 100 * n / total;
        const value = document.createElement('span');
        value.className = series;
        value.textContent = score === null ? '—' : counts.checked ? raw : String(+score.toFixed(2));
        const name = document.createElement('span');
        name.className = 'radar-sr';
        name.textContent = option.text + ' ' + (score === null ? missing : '');
        value.prepend(name);
        if (score === null) value.classList.add('no-value');
        labels[i].append(value);
        return score;
      });
      draw(values, series);
      if (study.value !== 'legacy') return;
      const cells = rows[k].cells;
      cells[0].textContent = option.text;
      [cells[1].textContent, cells[2].textContent] = pair ? pair.split(' ') : ['—', '—'];
      cells[3].textContent = rescue === 'none' ? none : rescue || missing;
    });
    if (study.value !== 'legacy') return;
    for (const note of ui.querySelectorAll('[data-note]')) {
      note.hidden = !selected.some(o => note.dataset.note === 'missing'
        ? o.dataset.scores.startsWith('-') : o.value === note.dataset.note);
    }
  }

  let previous = [a.value, b.value];
  for (const input of [a, b, counts, study, condition]) {
    input.addEventListener('change', () => {
      if (input === study) loadOptions(a.value, b.value);
      if (a.value === b.value) {
        if (input === a) b.value = previous[0];
        else a.value = previous[1];
      }
      previous = [a.value, b.value];
      render();
      // Share the selected models and keep them when switching languages.
      const url = new URL(location.href);
      url.searchParams.set('a', a.value);
      url.searchParams.set('b', b.value);
      url.searchParams.set('study', study.value);
      if (study.value !== 'legacy') url.searchParams.set('condition', condition.value);
      else url.searchParams.delete('condition');
      url.searchParams.set('counts', counts.checked ? '1' : '0');
      url.hash = 'radar';
      history.replaceState(history.state, '', url);
      window.dispatchEvent(new Event('tower:filters'));
    });
  }
  render();
  ui.hidden = false;
})();
