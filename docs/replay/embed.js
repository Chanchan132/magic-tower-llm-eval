// Plain links work on their own. Enhance unmodified clicks with an in-page player.
(() => {
  'use strict';
  if (!window.HTMLDialogElement || location.protocol === 'file:') return;
  const en = document.documentElement.lang === 'en';
  const title = en ? 'Black Tower Replay' : '黑塔重播室';
  const modal = document.createElement('dialog');
  modal.className = 'replay-window';
  modal.setAttribute('aria-label', title);
  function control(tag, label, symbol) {
    const el = document.createElement(tag);
    el.title = label;
    el.setAttribute('aria-label', label);
    el.textContent = symbol;
    modal.append(el);
    return el;
  }
  const open = control('a', en ? 'Open this step in a new tab' : '在新分頁開啟這一步', '');
  open.innerHTML = '<svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 19 19 5m-11 0h11v11"/></svg>';
  open.target = '_blank';
  open.rel = 'noopener';
  const close = control('button', en ? 'Close replay' : '關閉重播', '×');
  close.type = 'button';
  close.onclick = () => modal.close();
  modal.addEventListener('click', e => {
    if (e.target === modal) modal.close();
  });
  // Destroy the iframe on close to stop the clock and release the canvas.
  modal.addEventListener('close', () => modal.querySelector('iframe')?.remove());
  document.body.append(modal);

  document.addEventListener('click', event => {
    const link = event.target.closest('a[data-replay]');
    if (!link || event.defaultPrevented || event.button !== 0 || event.ctrlKey ||
        event.metaKey || event.shiftKey || event.altKey || modal.open) return;
    event.preventDefault();
    const frame = document.createElement('iframe');
    frame.title = title;
    frame.src = link.href;
    open.href = link.href;
    frame.addEventListener('load', () => {
      const doc = frame.contentDocument;
      if (!doc) return;
      doc.documentElement.classList.add('in-report');
      doc.addEventListener('keydown', e => {
        if (e.key === 'Escape' && !doc.querySelector('dialog[open]')) {
          e.preventDefault();
          modal.close();
        }
      });
      // Reflect the current run and step, even after a language change.
      const sync = () => {
        if (doc.location.origin === location.origin) open.href = doc.location.href;
      };
      doc.addEventListener('replay:seek', sync);
      sync();
      frame.focus({preventScroll:true});
    });
    modal.append(frame);
    modal.showModal();
  });
})();
