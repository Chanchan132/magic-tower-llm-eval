// Preserve shared section links and query parameters from the old combined board.
(() => {
  const pages = {
    rc1: ['models', 'six-title', 'findings', 'format-note', 'probe', 'controls'],
    rc2: ['rc2', 'wcr', 'wcr-title'],
    compare: ['radar', 'radar-title', 'radar-ui', 'radar-a', 'radar-b', 'radar-counts', 'radar-repair'],
    rc4: ['rc4', 'rc4-title', 'rc4-b2', 'r4-story', 'rc4-tables', 'rc4-choices', 'rc4-out', 'rc4-seeds']
  };
  function follow() {
    const hash = location.hash.slice(1);
    let dest = document.querySelector('[data-relocated="rc5"]') ? '../../leaderboard/rc5/' : '';
    for (const [slug, ids] of Object.entries(pages)) {
      if (!dest && ids.includes(hash)) dest = slug + '/';
    }
    if (!hash && !dest) {
      const q = new URLSearchParams(location.search);
      if (q.has('seed') || q.has('b2')) dest = 'rc4/';
      else if (q.has('a') || q.has('b') || q.has('counts')) dest = 'compare/';
    }
    if (dest) location.replace(dest + location.search + location.hash);
  }
  follow();
  window.addEventListener('hashchange', follow);
})();
