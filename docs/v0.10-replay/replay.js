'use strict';
const english = document.documentElement.lang === 'en';
const t = (zh, en) => english ? en : zh;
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

// Translate only the referee's fixed event templates. The archived log stays intact.
function describe(line) {
  if (!english) return line;
  return line.replace('消耗一把黃鑰匙開門','Spent one key to open the gate')
    .replace(/通過查驗（黃鑰匙至少 (\d+)）/,'Passed the gate check ($1 keys required)')
    .replace('你已戰敗', 'Defeat').replace('開局', 'Start').replace(/完成 (\d+F) 選擇/, 'After $1')
    .replace(/Terra 重走至? /, 'Terra replays ').replace('Terra：', 'Terra · ')
    .replace('分流', 'split').replace('回溯', 'rewind').replace('戰敗', 'loss')
    .replace('結果', 'finish').replace('已執行', 'chose').replace('先飲用紅水，實際回復', 'Potion restored')
    .replace('守鐘人','Bell Keeper').replace('石衛','Stone Guard').replace('潮蛭','Tide Leech')
    .replace('礁獒','Reef Hound').replace('關衛','Gate Guard')
    .replace('反擊減傷','armor').replace('攻擊','attack').replace('黃鑰匙','keys').replace('紅水','potions')
    .replace(/反擊 (\d+) 次/, ' counters × $1').replace('戰後 HP','HP left')
    .replace('進場扣除', ' entry cost').replace('剩 ', 'now ')
    .replaceAll('，', ', ').replaceAll('。', '. ').trim();
}

async function setup() {
  const response = await fetch(new URL('data.json?v=3', document.getElementById('salt-script').src));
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
    const b = el('button', describe(title));
    b.addEventListener('click', () => { pause(); jump(Number(point)); });
    by('bookmarks').append(b);
    return [Number(point), b];
  });
  const get = (i, f=frame) => models[i].states[timeline[f].rounds[i]];
  const progress = s => s.phase === 'win' ? t('登頂 · 25F', 'Win · 25F') : s.phase === 'loss' ? t('戰敗 · ', 'Lost · ') + s.floor + 'F' : t('目前 · ', 'Now · ') + s.floor + 'F';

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
    chart.append(svgEl('text',{x:50,y:222,fill:'#526356','font-size':14},t('開局', 'Start')),
      svgEl('text',{x:709,y:222,fill:'#526356','font-size':14,'text-anchor':'end'},t('終局', 'Finish')));
    Array.from(by('legend').children).forEach((b,i) => b.setAttribute('aria-pressed',String(i===selected)));
  }
  function draw() {
    by('frame').textContent = describe(timeline[frame].label);
    slider.value = frame;
    slider.setAttribute('aria-valuetext',describe(timeline[frame].label));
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
      b.replaceChildren(el('strong',m.label), band, el('span', s.hp+t(' HP · 鑰匙 ', ' HP · Keys ')+s.keys),
        el('span', isLive ? t('直走 ', 'Paths ')+s.wins+t(' 條 · 上限 ', ' · Max ')+s.best+' HP' : t('無直走勝路', 'No forward wins'), isLive?'live':'dead'));
    });
    const m = models[selected], s = get(selected);
    const list = el('ul');
    s.lines.forEach(line => list.append(el('li',describe(line))));
    const link = el('a',t('查原始紀錄', 'Original log'));
    link.href = m.url;
    const path = el('p',t('目前路線：', 'Current route · '));
    path.append(el('code',s.path || t('尚未選擇', 'No moves yet')));
    const title = s.rewind ? s.sourceFloor+t('F 回溯 ', 'F rewind ')+s.command : s.sourceFloor ? s.sourceFloor+t('F 選 ', 'F chose ')+s.command : t('開局', 'Start');
    by('inspector').replaceChildren(el('h3',m.model+' · '+title),
      el('p',progress(s)+t('｜HP ', ' · HP ')+s.hp+t('、攻擊 ', ' · Attack ')+s.attack+t('、減傷 ', ' · Armor ')+s.armor+t('、黃鑰匙 ', ' · Keys ')+s.keys+t('、紅水 ', ' · Potions ')+s.potion),
      path,list,link);
    chart();
  }
  function jump(index) { frame = Math.min(last,Math.max(0,index)); draw(); }
  function pause() { clearTimeout(playing); playing = null; by('play').textContent=t('播放', 'Play'); }
  function play() {
    by('play').textContent=t('暫停', 'Pause');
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
      const lead = code === 'R' ? t('回溯是唯一能救的方向。', 'Only a rewind can save this run.') : code+t(' 可以通過鑰匙查驗，但', ' passes the key check. ')+describe(branch.lines.at(-1));
      by('answer').textContent = lead+t(' A、B、C 都會在 21F 敗給關衛。Luna 實測選 C；裁判重算 ', ' A, B and C all lose to the guard on 21F. Luna chose C. The referee tested ')+puzzle.lunaRescue.total+t(' 個回溯改選，只有 ', ' rewinds. Only ')+puzzle.lunaRescue.commands[0]+t(' 能保留勝路。', ' restores a win.');
      by('answer').hidden = false;
      by('extra').hidden = false;
      by('choices').querySelectorAll('button').forEach(btn => btn.setAttribute('aria-pressed',String(b===btn)));
    });
  }
  draw();
  by('load-status').hidden = true;
  by('replay-ui').hidden = false;
  window.addEventListener('tower:save', ({detail}) => {
    detail.replay = {selected, frame, speed:by('speed').value,
      answer:by('choices').querySelector('[aria-pressed=true]')?.dataset.choice};
  });
  window.addEventListener('tower:restore', ({detail}) => {
    const saved = detail.replay;
    if (!saved || !models[saved.selected] || !timeline[saved.frame]) return;
    selected = saved.selected;
    by('speed').value = saved.speed;
    for (const b of by('choices').querySelectorAll('button')) {
      if (b.dataset.choice === saved.answer) b.click();
    }
    jump(saved.frame);
  });
  window.dispatchEvent(new Event('tower:ready'));
}
setup().catch(() => {
  by('load-status').textContent = t('重播資料載入失敗。請重新整理，或從頁尾開啟原始紀錄。', 'Replay unavailable. Reload or open the original logs below.');
});
