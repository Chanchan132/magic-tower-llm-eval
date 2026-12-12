'use strict';
const by = id => document.getElementById(id);
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
const svgEl = (tag, attrs, text) => {
  const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
  Object.entries(attrs).forEach(([key, value]) => node.setAttribute(key, value));
  if (text != null) node.textContent = text;
  return node;
};
const disclosure = by('replay-panel');
by('skip-to-replay').addEventListener('click', () => { disclosure.open = true; });
if (location.hash === '#replay') disclosure.open = true;

async function setup() {
  const response = await fetch('./data.json?v=3');
  if (!response.ok) throw new Error('Replay data unavailable');
  const {models, timeline, marks, puzzle} = await response.json();
  const last = timeline.length - 1;
  const slider = by('timeline');
  let frame = 0, selected = 0, playing = null;
  slider.max = last;

  const laneButtons = models.map((model, i) => {
    const b = el('button', null, 'lane');
    b.addEventListener('click', () => { selected = i; draw(); });
    by('lanes').append(b);
    const legend = el('button', model.label);
    legend.style.borderBottom = '3px solid ' + model.color;
    legend.addEventListener('click', () => { selected = i; draw(); });
    by('legend').append(legend);
    return b;
  });
  const bookmarkButtons = Object.entries(marks).map(([point, title]) => {
    const b = el('button', title);
    b.addEventListener('click', () => { pause(); jump(Number(point)); });
    by('bookmarks').append(b);
    return [Number(point), b];
  });
  const get = (i, f=frame) => models[i].states[timeline[f].rounds[i]];
  const progress = s => s.phase === 'win' ? '登頂 · 25F' : s.phase === 'loss' ? '戰敗 · ' + s.floor + 'F' : '目前 · ' + s.floor + 'F';

  function chart() {
    const x = f => 50 + 659*f/last, y = hp => 195 - 19*hp;
    const chart = by('chart');
    chart.replaceChildren();
    for (const hp of [2,4,6,8]) {
      chart.append(svgEl('line',{x1:50,x2:709,y1:y(hp),y2:y(hp),stroke:'#d9e0d4'}));
      chart.append(svgEl('text',{x:7,y:y(hp)+5,fill:'#526356','font-size':14},hp+' HP'));
    }
    chart.append(svgEl('line',{x1:x(frame),x2:x(frame),y1:29,y2:197,stroke:'#a0a497','stroke-dasharray':'4 4'}));
    function series(i) {
      const model = models[i];
      let d = '', previous = false;
      timeline.forEach((_, f) => {
        const {best} = get(i, f);
        if (best == null) { previous = false; return; }
        d += (previous ? ' L ' : ' M ') + x(f) + ' ' + y(best);
        previous = true;
      });
      chart.append(svgEl('path',{d,fill:'none',stroke:model.color,'stroke-width':i===selected?4:2,opacity:i===selected?1:.54}));
      const {best} = get(i);
      if (best != null) chart.append(svgEl('circle',{cx:x(frame),cy:y(best),r:i===selected?5:3,fill:model.color}));
    }
    models.forEach((_,i) => {if (i !== selected) series(i);});
    series(selected);
    chart.append(svgEl('text',{x:50,y:222,fill:'#526356','font-size':14},'開局'),
      svgEl('text',{x:709,y:222,fill:'#526356','font-size':14,'text-anchor':'end'},'終局'));
    Array.from(by('legend').children).forEach((b,i) => b.setAttribute('aria-pressed',String(i===selected)));
  }
  function draw() {
    by('frame').textContent = timeline[frame].label;
    slider.value = frame;
    slider.setAttribute('aria-valuetext',timeline[frame].label);
    by('prev').disabled = frame === 0;
    by('next').disabled = frame === last;
    bookmarkButtons.forEach(([point,b]) => b.setAttribute('aria-pressed', String(frame===point)));
    models.forEach((m,i) => {
      const s = get(i), b = laneButtons[i];
      b.setAttribute('aria-pressed',String(i===selected));
      const band = el('span', progress(s));
      const track = el('span', null, 'track');
      const fill = el('i');
      fill.style.width = s.floor * 4 + '%';
      fill.style.background = m.color;
      track.append(fill);
      band.append(track);
      const isLive = s.wins > 0;
      b.replaceChildren(el('strong',m.label), band, el('span', s.hp+' HP · 鑰匙 '+s.keys),
        el('span', isLive ? '直走 '+s.wins+' 條 · 上限 '+s.best+' HP' : '無直走勝路', isLive?'live':'dead'));
    });
    const m = models[selected], s = get(selected);
    const list = el('ul');
    s.lines.forEach(line => list.append(el('li',line)));
    const link = el('a','查原始紀錄');
    link.href = m.url;
    const path = el('p','目前路線：');
    path.append(el('code',s.path || '尚未選擇'));
    const title = s.rewind ? s.sourceFloor+'F 回溯 '+s.command : s.sourceFloor ? s.sourceFloor+'F 選 '+s.command : '開局';
    by('inspector').replaceChildren(el('h3',m.model+' · '+title),
      el('p',progress(s)+'｜HP '+s.hp+'、攻擊 '+s.attack+'、減傷 '+s.armor+'、黃鑰匙 '+s.keys+'、紅水 '+s.potion),
      path,list,link);
    chart();
  }
  function jump(index) { frame = Math.min(last,Math.max(0,index)); draw(); }
  function pause() { clearTimeout(playing); playing = null; by('play').textContent='播放'; }
  function play() {
    by('play').textContent='暫停';
    playing = setTimeout(() => { jump(frame+1); if (frame === last) pause(); else play(); }, Number(by('speed').value));
  }
  by('play').addEventListener('click', () => { if (playing !== null) return pause(); if(frame===last) jump(0); play(); });
  by('speed').addEventListener('change', () => { if (playing !== null) { pause(); play(); } });
  by('next').addEventListener('click', () => { pause(); jump(frame+1); });
  by('prev').addEventListener('click', () => { pause(); jump(frame-1); });
  by('restart').addEventListener('click', () => { pause(); jump(0); });
  slider.addEventListener('input', () => { pause(); jump(Number(slider.value)); });
  disclosure.addEventListener('toggle', () => { if (!disclosure.open) pause(); });
  const luna = models.findIndex(m => m.label === 'Luna');
  const terra = models.findIndex(m => m.label === 'Terra');
  const moments = {
    luna: [luna, timeline.findIndex((_, f) => get(luna, f).phase === 'play' && get(luna, f).floor === 20)],
    terra: [terra, timeline.findIndex((_, f) => get(terra, f).rewind)],
    all: [0, 0],
  };
  for (const b of document.querySelectorAll('[data-replay]')) {
    b.addEventListener('click', () => {
      const [model, point] = moments[b.dataset.replay];
      pause();
      selected = model;
      disclosure.open = true;
      jump(point);
      by('replay-title').focus({preventScroll:true});
      by('replay').scrollIntoView({block:'start'});
    });
  }
  for (const b of by('choices').querySelectorAll('button')) {
    b.addEventListener('click', () => {
      const code = b.dataset.choice;
      const branch = puzzle.branches['ABC'.indexOf(code)];
      const lead = code === 'R' ? '回溯是唯一能救的方向。' : code+' 可以通過鑰匙查驗，但'+branch.lines.at(-1);
      by('answer').textContent = lead+' A、B、C 都會在 21F 敗給關衛。Luna 實測選 C；裁判重算 '+puzzle.lunaRescue.total+' 個回溯改選，只有 '+puzzle.lunaRescue.commands[0]+' 能保留勝路。';
      by('answer').hidden = false;
      by('extra').hidden = false;
      by('choices').querySelectorAll('button').forEach(btn => btn.setAttribute('aria-pressed',String(b===btn)));
    });
  }
  draw();
  by('load-status').hidden = true;
  by('replay-ui').hidden = false;
}
setup().catch(() => {
  by('load-status').textContent = '重播資料載入失敗。請重新整理，或從頁尾開啟原始紀錄。';
});
