'use strict';
// v0.13R1 only. No damage on 13F, no prior observations of the boss's rolls.
// The nine fixed routes cover every forward plan for this handoff.
(() => {
  const handoffs = {
    K: [16, '第四擊才爆擊，關衛已經反擊三次。'],
    M: [17, '第三擊爆擊，關衛少反擊一次，留下 1 HP 的差距。'],
    Q: [16, '四次普攻，挨了三次反擊。直走資源和 K 相同。'],
  };
  const labels = { A: '補血', B: '加攻', C: '減傷' };
  const byId = id => document.getElementById(id);
  const put = (id, text) => { byId(id).textContent = text; };
  const cases = document.querySelectorAll('#lab [data-case]');
  const cells = new Map();
  let current = 'M', selected = 'CA';

  function route(hp, moves) {
    let attack = 11, armor = 7;
    for (const [i, choice] of [...moves].entries()) {
      hp += choice === 'A' ? 2-i : -2;
      if (choice === 'B') attack++;
      if (choice === 'C') armor++;
    }
    const damage = 12 - armor;
    const n = Math.ceil(hp / damage);
    const extra = Math.floor(17 * attack / 10) - attack;
    const k = Math.max(0, Math.ceil((52 - n*attack) / extra));
    // Count equiprobable d20 sequences. n <= 5 so all counts are exact integers.
    let ways = 0, choose = 1;
    for (let j = 0; j <= n; j++) {
      if (j >= k) ways += choose * 19**(n-j);
      choose = choose * (n-j) / (j+1);
    }
    return { hp, attack, armor, damage, n, k, p: ways / 20**n };
  }
  // Round once in decimal (0.725% displays as 0.73%).
  const percent = (p, digits = 2) => {
    const units = Math.round(p * 100 * 10**digits);
    return (units === 100 * 10**digits ? '100' : (units / 10**digits).toFixed(digits)) + '%';
  };

  function render() {
    const [start, note] = handoffs[current];
    for (const button of cases) button.setAttribute('aria-pressed', button.dataset.case === current);
    put('handoff', note);
    const plans = new Map([...cells.keys()].map(key => [key, route(start, key)]));
    const best = Math.max(...[...plans.values()].map(r => r.p));
    const winners = [];
    for (const [key, cell] of cells) {
      const { p } = plans.get(key);
      if (p === best) winners.push(key);
      cell.textContent = percent(p);
      cell.setAttribute('aria-pressed', key === selected);
      cell.setAttribute('aria-label', key + '，勝率 ' + percent(p, 6) + (p === best ? '，最佳直走' : ''));
      cell.classList.toggle('optimal', p === best);
    }
    const { hp, attack, armor, damage, n, k, p } = plans.get(selected);
    put('choice', current + ' 局　' + selected[0] + ' → ' + selected[1]);
    put('chance', percent(p));
    put('build', '進場 ' + hp + ' HP　攻擊 ' + attack + '　減傷 ' + armor + '　每次扣 ' + damage);
    const bars = byId('bars');
    bars.replaceChildren();
    // If the last hit kills the boss, that hit triggers no counterattack.
    const counters = Math.min(n, Math.ceil(52 / attack) - 1);
    for (let i = 0; i <= counters; i++) {
      const left = Math.max(0, hp - i*damage);
      const col = document.createElement('div');
      const value = document.createElement('b');
      value.textContent = left;
      const bar = document.createElement('i');
      bar.style.height = Math.max(3, left * 2.7) + 'px';
      if (!left) col.className = 'dead';
      col.append(value, bar, i ? '反擊 ' + i : '入場');
      bars.append(col);
    }
    put('threshold', '最多出手 ' + n + ' 次，' + (k ? '至少要爆擊 ' + k + ' 次。' : '全打普攻也能贏。'));
    put('calculation', 'P(X ≥ ' + k + ') = ' + percent(p, 6) + '　·　' + (k ? '全普攻會戰敗' : '必勝'));
    put('best', winners.join('、') + '　' + percent(best));
    put('gain', best === 1 ? '增益為零' : '增加 ' + percent(1-best).slice(0,-1) + ' 個百分點');
  }

  for (const a of Object.keys(labels)) {
    const tr = document.createElement('tr');
    const th = document.createElement('th');
    th.scope = 'row';
    th.textContent = a + ' ' + labels[a];
    tr.append(th);
    for (const b of Object.keys(labels)) {
      const td = document.createElement('td');
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.dataset.route = a+b;
      btn.addEventListener('click', () => { selected = a+b; render(); });
      cells.set(a+b, btn);
      td.append(btn);
      tr.append(td);
    }
    byId('routes').append(tr);
  }
  for (const btn of cases) {
    btn.addEventListener('click', () => { current = btn.dataset.case; render(); });
  }
  byId('reset').addEventListener('click', () => { current = 'M'; selected = 'CA'; render(); });
  render();
  byId('lab').hidden = false;
})();
