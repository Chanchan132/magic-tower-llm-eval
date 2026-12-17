'use strict';
(() => {
  // Older papers and posts point to anchors on the former single-page report.
  if (document.body.classList.contains('home')) {
    const destinations = {
      'duel-0': 'experiments/v0.14/', 'duel-1': 'experiments/v0.14/', 'duel-2': 'experiments/v0.14/',
      preview: 'experiments/v0.12/', 'v11-board': 'experiments/v0.11/',
      v13r1: 'experiments/v0.13r1/', v13: 'experiments/v0.13/',
      v11: 'experiments/v0.11/', v12: 'experiments/v0.12/',
      'v12-board': 'experiments/v0.12/', 'pilot-notes': 'experiments/v0.12/',
      leader: 'experiments/v0.7/', prompts: 'experiments/v0.7/',
      phase: 'experiments/v0.6/', versions: 'models/archive/', rubric: 'method/',
      v08: 'experiments/v0.8/', v09: 'experiments/v0.9/', v10: 'experiments/v0.10/'
    };
    const follow = () => {
      const id = location.hash.slice(1);
      const name = id.replace(/-(title|board|runs|analysis|definitions|diag)$/, '');
      const key = Object.hasOwn(destinations, id) ? id : name;
      if (Object.hasOwn(destinations, key)) {
        location.replace(destinations[key] + location.search + location.hash);
      }
    };
    follow();
    window.addEventListener('hashchange', follow);
  }
  const toggle = document.querySelector('#nav-toggle');
  const links = document.querySelector('#sections');
  function open(show) {
    toggle.setAttribute('aria-expanded', String(show));
    links.classList.toggle('is-open', show);
  }
  document.documentElement.classList.add('js');
  toggle.addEventListener('click', () => {
    const show = !links.classList.contains('is-open');
    open(show);
    if (show) links.querySelector('a').focus({preventScroll:true});
  });
  document.addEventListener('click', e => {
    if (!toggle.contains(e.target)) open(false);
  });
  document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && links.classList.contains('is-open')) {
      open(false);
      toggle.focus();
    }
  });
  document.addEventListener('focusin', e => {
    if (!e.target.closest('.mast')) open(false);
  });
})();
