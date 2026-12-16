// The locale is part of the URL. Transfer UI state only on a deliberate switch.
(() => {
  'use strict';
  const link = document.getElementById('language-link');
  const target = new URL(link.href);
  function sync() {
    target.search = location.search;
    target.hash = location.hash;
    link.href = target.href;
  }
  sync();
  for (const event of ['hashchange', 'pageshow', 'tower:filters']) window.addEventListener(event, sync);

  const key = 'magic-tower:language';
  const panels = () => Array.from(document.querySelectorAll('main details'));
  const sections = () => Array.from(document.querySelectorAll('main section,main [id],main .study,main details'));
  link.addEventListener('click', e => {
    sync();
    if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    const nodes = sections();
    const top = nodes.filter(n => n.offsetHeight && n.getBoundingClientRect().top <= 110).at(-1);
    const state = {
      url: link.href, time: Date.now(), scroll: window.scrollY,
      section: nodes.indexOf(top), offset: top?.getBoundingClientRect().top,
      open: panels().map(n => n.open),
      checked: Array.from(document.querySelectorAll('input[type=radio]:checked'), n => n.id),
      handoff: document.querySelector('#lab [data-case][aria-pressed=true]')?.dataset.case,
      route: document.querySelector('#lab [data-route][aria-pressed=true]')?.dataset.route
    };
    window.dispatchEvent(new CustomEvent('tower:save', {detail: state}));
    try { sessionStorage.setItem(key, JSON.stringify(state)); } catch { /* Storage is optional. */ }
  });
  let state;
  try {
    state = JSON.parse(sessionStorage.getItem(key));
    sessionStorage.removeItem(key);
  } catch { return; }
  if (!state || state.url !== location.href || Date.now()-state.time > 60000) return;
  function resume() {
    for (const radio of document.querySelectorAll('input[type=radio]')) {
      if (state.checked.includes(radio.id)) radio.checked = true;
    }
    for (const name of ['case', 'route']) {
      const value = name === 'case' ? state.handoff : state.route;
      for (const button of document.querySelectorAll('#lab [data-'+name+']')) {
        if (button.dataset[name] === value) button.click();
      }
    }
    window.dispatchEvent(new CustomEvent('tower:restore', {detail: state}));
    panels().forEach((n,i) => { if (i < state.open.length) n.open = state.open[i]; });
    requestAnimationFrame(() => requestAnimationFrame(() => {
      const anchor = sections()[state.section];
      const y = state.scroll && anchor ? scrollY + anchor.getBoundingClientRect().top - state.offset : state.scroll;
      window.scrollTo(0, y);
    }));
  }
  if (document.querySelector('#comparison[hidden],#replay-ui[hidden]')) {
    window.addEventListener('tower:ready', resume, {once:true});
  } else resume();
})();
