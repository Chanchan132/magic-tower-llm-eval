// Common labels, navigation and provenance for the RC6.2 archive views.
const Archive = (() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const t = (zh, en) => document.documentElement.lang === 'en' ? en : zh;
  const labels = {
    self: t('盲玩', 'Blind'), handoff: t('接盤', 'Handoff'), mirror: t('鏡像', 'Mirror'),
    diagnosis: t('獨立診斷', 'Diagnosis'), simulation: t('模擬', 'Simulation'),
    edits: t('最少改動', 'Fewest edits'), replay: t('最短重走', 'Shortest replay'),
    first: t('首測', 'First trial'), repeat: t('重測', 'Repeat'),
    hint: 'Hint', 'hint+': 'Hint+', full: 'Full', menu: 'Menu-3', 'menu-effect': 'Effect',
    win: t('通關', 'Win'), dead: t('戰敗', 'Loss'), invalid: t('無效中止', 'Invalid stop'),
    play: t('待選', 'Pending'), locked: t('缺鑰匙', 'Locked'),
    joint: t('診斷全對', 'Joint pass'), missed: t('診斷未全對', 'Joint miss'),
    exact: t('模擬吻合', 'Exact'), inexact: t('模擬有誤', 'Mismatch'),
  };
  const modelName = name => name.replace('5-5', '5.5').split('-').map(
    part => part === 'gpt' ? 'GPT' : part[0].toUpperCase() + part.slice(1)
  ).join(' ').replace(/^GPT /, 'GPT-');
  const condition = r => r.rc === 3 ? (r.trial === 2 ? 'repeat' : 'first') : r.condition;
  const group = r => [labels[r.track], labels[condition(r)]].filter(Boolean).join(' · ');
  const floor = slot => String(slot).endsWith('E') ? String(slot).slice(0, -1) + 'F EX' : slot + 'F';
  const result = r => r.outcome || (r.track === 'diagnosis' ? (r.joint ? 'joint' : 'missed') :
    (r.exact ? 'exact' : 'inexact'));
  const link = (href, text, cls = '') => {
    const a = el('a', text, cls);
    a.href = href;
    return a;
  };
  function el(tag, text, cls) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text != null) node.textContent = text;
    return node;
  }
  function source(r) {
    const path = r.file.split('/').map(encodeURIComponent).join('/');
    const suffix = r.rc === 3 ? '?plain=1#L' + (r.line + 1) : '';
    const ref = [3, 5, 6].includes(r.rc) ? ' #' + r.line : '';
    return link('https://github.com/Chanchan132/magic-tower-llm-eval/blob/main/' + path + suffix,
      t('原始紀錄', 'Source') + ref + ' ↗');
  }
  function filters(params) {
    const url = new URL(location.href);
    url.search = new URLSearchParams(params);
    history.replaceState(null, '', url);
    window.dispatchEvent(new Event('tower:filters'));
  }
  async function load(url) {
    const res = await fetch(url);
    if (!res.ok) throw new Error('HTTP ' + res.status);
    return res.json();
  }
  function ready() {
    $('loading').hidden = true;
    $('comparison').hidden = false;
    window.dispatchEvent(new Event('tower:ready'));
  }
  function error(err) {
    console.error(err);
    $('comparison').hidden = true;
    $('loading').hidden = false;
    $('loading').textContent = t('無法讀取資料。請重新整理，或從下方開啟公開紀錄庫。',
      'Could not load the data. Refresh or open the archive below.');
  }
  return {$, t, labels, modelName, condition, group, floor, result, link, el, source, filters, load, ready, error};
})();
