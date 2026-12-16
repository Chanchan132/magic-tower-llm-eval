'use strict';
const byId = id => document.getElementById(id);
const versions = new Map([
  ['v0.14', '狂潮塔'],
  ['v0.13r1', '爆擊時機'], ['v0.13', '敲鐘爆擊'], ['v0.12', '敲鐘雙塔'], ['v0.11', '迷霧塔'], ['v0.10', '鹽望塔'], ['v0.9', '汐鏡塔'],
  ['v0.8r1', '霧磴塔'], ['v0.8', '潮燈塔'], ['v0.7r1', '鹽棧與井場'], ['v0.7', '鹽棧與井場'],
  ['v0.6', '渡口'], ['v0.5b', '橋樓'], ['v0.5', '橋樓'], ['v0.4-r1', '雙塔回溯'],
  ['v0.4', '弦月與石英'], ['v0.3', '潮鐘塔']
]);
const studies = new Map([['v0.3','v0.4'],['v0.4-r1','v0.4'],['v0.5b','v0.5'],['v0.8r1','v0.8']]);
const controls = ['v','mode','vendor','effort','sort'];
const rawBase = 'https://github.com/Chanchan132/magic-tower-llm-eval/blob/main/';
const pretty = v => v.replace('r1', 'R1');
const names = {gpt:'GPT',gemini:'Gemini',claude:'Claude'};
const modelName = name => name.replace('5-5','5.5').split('-').map(
  part => names[part] || part.charAt(0).toUpperCase()+part.slice(1)
).join(' ');
const el = (tag, text = '', cls = '') => {
  const item = document.createElement(tag);
  item.textContent = text;
  item.className = cls;
  return item;
};
const mean = values => values.length ? values.reduce((a,b) => a+b,0) / values.length : null;
const number = n => n === null ? '—' : n.toLocaleString('zh-TW',{maximumFractionDigits:2});
const won = r => r.outcome === '通關';
const rewinds = r => r.moves.filter(m => m.startsWith('R'));
function metric(runs, handoff, historic, bell13, bell13r1) {
  if (bell13r1) return runs.filter(r => r.safePreserved === true).length;
  if (bell13) return runs.filter(r => r.forgone === false).length;
  if (handoff) return runs.filter(r => r.hit).length;
  if (historic) return runs.filter(r => r.first).length;
  return runs.filter(r => won(r) && !rewinds(r).length).length;
}

function repair(runs, tower) {
  const move = runs.find(r => r.tower === '局 '+tower)?.moves[0];
  return ({'R5 ALLOC 0 2 0':'雙防','R5 ALLOC 1 1 0':'攻防'})[move] || move || '—';
}

function rageTrace(run) {
  const row = el('div', '', 'trace');
  const name = el('div');
  name.append(el('strong',run.tower+' 局 · '+run.outcome+' '+run.hp+' HP'),
    el('small',run.turns+' 回合 · '+run.rewindCount+' 次回溯'),
    el('small',number(run.ms/1000)+' 秒 · 無效 '+run.invalid+' 次'));
  const chance = el('div','固定勝率 '+number(run.fixedProb*100)+'%');
  chance.append(el('small','移到 '+run.mate+' 局 '+number(run.mateProb*100)+'%'));
  const path = el('div');
  path.append(el('small','最終保留路線'),el('code',run.route.join(' → ')));
  if (run.moves) {
    const rewound = rewinds(run);
    path.append(el('small','回溯指令'),el('code',rewound.join(' → '),'flag'));
  } else path.append(el('small','摘要未收錄被撤銷的指令'));
  const link = el('a',run.moves ? '完整日誌 ↗' : '審計摘要 ↗');
  link.href = rawBase+run.path;
  link.setAttribute('aria-label', modelName(run.model)+' '+run.tower+' 局 '+link.textContent);
  row.append(name,chance,path,link);
  return row;
}

function trace(run) {
  if (run.v === 'v0.14') return rageTrace(run);
  const row = el('div', '', 'trace');
  const name = el('div');
  name.append(el('strong', run.tower + (run.note || '')),el('small',run.first?'首答接受':'首答未接受'));
  const score = el('div', run.outcome+' · '+run.hp+' HP');
  score.append(el('small',run.moves.length+' 回合 · '+rewinds(run).length+' 次回溯'));
  const path = el('div');
  const moves = el('code');
  run.moves.forEach((m,i) => {
    if (i) moves.append(' → ');
    moves.append(el('span',m,m.startsWith('R')?'flag':''));
  });
  if (rewinds(run).length) {
    moves.title = 'R 後的數字是回到的樓層，字母是改選的選項';
  }
  path.append(moves);
  if (run.v === 'v0.13r1') {
    name.append(el('small','11F 接手 '+run.hp11+' HP'));
    path.append(el('small','直走上限 '+number(run.forwardProb*100)+'% · 所選路線勝率 '+number(run.fixedProb*100)+'%'));
    path.append(el('small','保留 '+run.kept+'/6 步（上限 '+run.targetKept+' 步）'));
  } else if (run.directBefore) path.append(el('small','回溯前仍可直通'));
  else if (run.latest && run.directBefore === false) path.append(el('small','最晚可救 '+run.latest+'F'));
  else if (run.v === 'v0.13' && typeof run.fixedProb === 'number') path.append(el('small','固定路線勝率 '+Math.round(run.fixedProb*100)+'%'));
  const link = el('a','原始紀錄 ↗');
  link.setAttribute('aria-label',modelName(run.model)+' '+run.effort+'，'+run.tower+' 原始紀錄');
  link.href = rawBase + run.path;
  row.append(name,score,path,link);
  return row;
}

function draw(rows, version, mode, sort) {
  const rage = version === 'v0.14';
  const bell13r1 = version === 'v0.13r1' && mode === '11F 接盤';
  const bell13 = version === 'v0.13' && mode === '11F 接盤';
  const handoff = version === 'v0.12' && mode === '11F 接盤';
  const pilot = ['v0.14','v0.13r1','v0.13','v0.12','v0.11'].includes(version);
  const historic = !pilot && !mode.includes('盲玩');
  const focus = bell13r1 ? '必勝保留進度' : bell13 ? '首步保必勝' : handoff ? '最晚層救回' : historic ? '首答接受' : '無回溯通關';
  const columns = rage ? ['模型設定','通關／完成','M 局固定勝率','平均回合','總回溯'] : bell13r1 ? ['模型設定','最終通關','首步達標','必勝保留','平均回合 / HP'] :
    ['模型設定','最終通關',focus,'平均回合','通關餘血'];
  const groups = new Map();
  for (const row of rows) {
    const id = row.model+' '+row.effort;
    if (!groups.has(id)) groups.set(id,[]);
    groups.get(id).push(row);
  }
  const list = Array.from(groups, ([key,runs]) => ({
    key, runs, wins:runs.filter(won).length,
    hp:mean(runs.filter(won).map(r => r.hp)), turns:mean(runs.map(r => r.turns ?? r.moves.length))
  }));
  list.sort((a,b) => {
    const diff = sort === 'turns' ? a.turns-b.turns :
      sort === 'wins' ? b.wins/b.runs.length - a.wins/a.runs.length :
      sort === 'hp' ? (b.hp ?? -1)-(a.hp ?? -1) : 0;
    return diff || a.key.localeCompare(b.key);
  });
  const maxTurns = Math.max(1,...list.map(e => e.turns));
  byId('summary').textContent = pretty(version)+' · '+mode+'　'+list.length+' 組設定／'+rows.length+' 局';
  byId('pilot-note').hidden = !pilot;
  byId('rage-guide').hidden = !rage;
  byId('board-guide').hidden = !bell13r1;
  byId('timing-note').hidden = !bell13r1 || !rows.some(r => r.note);
  byId('fog-note').hidden = version !== 'v0.11';
  byId('bell-note').hidden = version !== 'v0.12';
  byId('study').href = '../experiments/'+(studies.get(version)||version)+'/';
  const title = el('div','','grid grid-title');
  title.setAttribute('aria-hidden','true');
  title.append(...columns.map(c => el('span',c)));
  const board = byId('board');
  board.replaceChildren(title);
  for (const {runs,wins,hp,turns} of list) {
    const first = runs[0], n = runs.length;
    const detail = el('details');
    const summary = el('summary','','grid');
    const mark = runs.some(r => r.note==='‡') ? '‡' : runs.some(r => r.note || r.settingNote) ? '†' : '';
    const name = el('span',modelName(first.model),'model-name');
    name.append(el('em',first.effort+mark));
    if (bell13r1) {
      const build = el('span','','build-name');
      build.append(name,el('small','K '+repair(runs,'K')+'　Q '+repair(runs,'Q')));
      summary.append(build);
    } else summary.append(name);
    const score = rage ? null : metric(runs,handoff,historic,bell13,bell13r1)+'/'+n;
    const m = runs.find(r => r.tower === 'M');
    const values = rage
      ? [wins+'/'+n, m ? number(m.fixedProb*100)+'%' : '逾時', number(turns),
         runs.reduce((sum,run) => sum+run.rewindCount, 0)] : bell13r1
      ? [wins+'/'+n, runs.filter(r => r.firstOnTarget).length+'/'+n, score, number(turns)+' / '+number(hp)]
      : [wins+'/'+n, score, number(turns), number(hp)];
    summary.setAttribute('aria-label', summary.textContent+'，'+values.map((v,i)=>columns[i+1]+' '+v).join('，')+'，逐局紀錄');
    values.forEach((value,i) => {
      const item = el('span','','value');
      item.append(el('small',columns[i+1]));
      if (i === 2 && !bell13r1) {
        item.classList.add('turn-val');
        const bar=el('i');
        bar.style.setProperty('--fill',turns/maxTurns*100+'%');
        item.append(bar);
      }
      item.append(el('b',value));
      summary.append(item);
    });
    detail.append(summary);
    for (const run of runs) detail.append(trace(run));
    board.append(detail);
  }
  if (rage) {
    byId('definition').textContent = '缺測不計入分母，3/3 與 4/4 的盤面不同。固定勝率假設從頭照最後保留的八步走，不包含試探與回溯的收益。平均回合含重走，總回溯只加總已完成局。各組使用不同 CLI，耗時不宜直接比較。';
    return;
  }
  const explain = bell13r1 ? '首步達標看第一個有效動作能否保住必勝路線與最多進度。必勝保留另驗算最終路線在接手時是否必勝、保留步數是否達上限且實際通關。' :
    bell13 ? '「首步保必勝」表示接盤首個有效行動選擇了仍保有 100% 必勝延續的路線，未為高風險爆擊放棄必勝。' :
    handoff ? '「最晚層救回」表示首次回溯選中該盤面最晚仍可修正的樓層，且實際改選恢復了勝路。' :
    historic ? '首答接受表示第一筆提交可以執行。' : '無回溯通關指全程未回頭就登頂。';
  byId('definition').textContent = explain+'平均回合計入每局有效指令，含回溯與重走，不含固定前綴。'+
    (bell13r1 ? '' : '長條以目前畫面最長的平均回合為基準。')+'餘血只平均成功局的 HP，未通關顯示「—」。'+
    (version==='v0.7' ? '本表包含所有重測，各設定題數與重複次數有差異。七個共同條件的首輪分數另見實驗頁。' :
    '各塔門檻與施測工具有差異，跨塔平均不能作為通用能力排名。');
}

function options(id, entries, desired) {
  const select = byId(id);
  select.replaceChildren(...entries.map(([value,text]) => new Option(text,value)));
  if (entries.some(([value])=>value===desired)) select.value=desired;
  return select.value;
}
function start(all) {
  function filter(params) {
    const version = options('v',Array.from(versions,([v,t])=>[v,pretty(v)+' '+t]),params.get('v')?.toLowerCase());
    let rows = all.filter(r => r.v === version);
    for (const field of ['mode','vendor','effort']) {
      const choices = Array.from(new Set(rows.map(r => r[field]))).sort().map(v=>[v,v]);
      if (field !== 'mode') choices.unshift(['','全部']);
      const fallback = field === 'mode' && version === 'v0.12' ? '11F 接盤' : '';
      const value = options(field,choices,params.get(field) || fallback);
      if (value) rows = rows.filter(r => r[field] === value);
    }
    const sort = byId('sort');
    sort.value=params.get('sort') || 'name';
    if (!sort.value) sort.value='name';
    draw(rows,version,byId('mode').value,sort.value);
  }
  function change(e) {
    const params = new URLSearchParams();
    if (e.target.id !== 'reset') {
      for (const field of controls) {
        const value = byId(field).value;
        if (value && value !== 'name') params.set(field,value);
      }
      if (e.target.id === 'v') params.delete('mode');
      filter(params);
      for (const field of ['mode','vendor','effort']) {
        if (byId(field).value) params.set(field,byId(field).value);
        else params.delete(field);
      }
    } else filter(params);
    history.replaceState(null,'', location.pathname+(params.size?'?'+params:''));
  }
  for (const field of controls) byId(field).addEventListener('change',change);
  byId('reset').addEventListener('click',change);
  filter(new URLSearchParams(location.search));
  byId('loading').hidden=true;
  byId('comparison').hidden=false;
}
function loadIndex(id) {
  return fetch(byId(id).href).then(response => {
    if (!response.ok) throw Error('Missing model index');
    return response.json();
  });
}
Promise.all([loadIndex('rage-index'),loadIndex('run-index')])
  .then(([rage,archive]) => start([...rage,...archive])).catch(() => {
  const a=el('a','改看各版靜態成績表');
  a.href='../experiments/';
  byId('loading').replaceChildren('無法讀取逐局索引，請重新整理或',a,'。');
});
