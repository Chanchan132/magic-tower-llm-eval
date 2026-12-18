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
  const rows = ui.querySelectorAll('tbody tr');
  const missing = document.getElementById('radar-missing').textContent;
  const none = document.getElementById('radar-none').textContent;
  const params = new URLSearchParams(location.search);
  const models = Array.from(a.options, o => o.value);
  if (models.length < 2) return;
  for (const option of a.options) b.add(option.cloneNode(true));
  a.value = models.includes(params.get('a')) ? params.get('a') : 'gemini-helium';
  b.value = models.includes(params.get('b')) ? params.get('b') : 'gpt-6.2-sol';
  if (a.value === b.value) b.value = models.find(id => id !== a.value);
  counts.checked = params.get('counts') === '1';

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
    // Only the first axis (RC2) can be absent. Leave both edges open.
    const open = points[0] === null;
    const line = shape(traces, 'g', {class: series});
    const dots = shape(markers, 'g', {class: series});
    shape(line, open ? 'polyline' : 'polygon', {points: coords(points.filter(Boolean))});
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
      const {scores, pair, rescue} = option.dataset;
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
      const cells = rows[k].cells;
      cells[0].textContent = option.text;
      [cells[1].textContent, cells[2].textContent] = pair ? pair.split(' ') : ['—', '—'];
      cells[3].textContent = rescue === 'none' ? none : rescue || missing;
    });
    for (const note of ui.querySelectorAll('[data-note]')) {
      note.hidden = !selected.some(o => note.dataset.note === 'missing'
        ? o.dataset.scores.startsWith('-') : o.value === note.dataset.note);
    }
  }

  let previous = [a.value, b.value];
  for (const input of [a, b, counts]) {
    input.addEventListener('change', () => {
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
      if (counts.checked) url.searchParams.set('counts', '1');
      else url.searchParams.delete('counts');
      url.hash = 'radar';
      history.replaceState(history.state, '', url);
      window.dispatchEvent(new Event('tower:filters'));
    });
  }
  render();
  ui.hidden = false;
})();
