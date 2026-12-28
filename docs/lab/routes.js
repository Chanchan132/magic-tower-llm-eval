// Interpret the referee's child-first decision graph. No combat rules live here.
const Routes = (() => {
  'use strict';
  function graph(board) {
    const {nodes, menus, slots, cut} = board;
    const totals = [], maxHP = [], next = [];
    const active = ref => typeof ref === 'number';
    const won = ref => ref.startsWith('W');
    const count = ref => active(ref) ? totals[ref] : Number(won(ref));
    const best = ref => active(ref) ? maxHP[ref] : won(ref) ? Number(ref.slice(1)) : -1;
    for (const [, ...children] of nodes) {
      totals.push(children.reduce((n, child) => n + count(child), 0));
      const scores = children.map(best);
      const hp = Math.max(...scores);
      maxHP.push(hp);
      next.push(scores.indexOf(hp));
    }

    function evaluate(input) {
      let ref = board.root;
      const path = [], steps = [];
      while (active(ref)) {
        const [menu, ...children] = nodes[ref];
        const i = path.length;
        const moves = menus[menu];
        // A missing EX is forced. An offered EX or changed allocation budget
        // requires a legal answer, even if the old suffix is still present.
        const move = moves[0] === '' ? '' : input[i];
        const choice = moves.indexOf(move);
        steps.push({moves, counts:children.map(count), before:count(ref), choice});
        if (choice === -1) break;
        path.push(move);
        ref = children[choice];
      }
      const open = active(ref);
      return {path, steps, remaining:count(ref), hp:open ? null : Number(ref.slice(1)),
        result:open ? 'play' : {D:'dead', W:'win', L:'locked'}[ref[0]]};
    }

    function highestHP() {
      const path = [];
      for (let ref = board.root; active(ref);) {
        const i = next[ref];
        path.push(menus[nodes[ref][0]][i]);
        ref = nodes[ref][i + 1];
      }
      return path;
    }

    function cost(old, path) {
      if (old.length !== cut || path.length < cut) return null;
      let edits = 0, replay = 0, changed = false;
      for (let i = 0; i < cut; i++) {
        const a = old[i], b = path[i];
        if (a !== b) changed = true;
        if (changed && !slots[i].endsWith('E')) replay++;
        if (a === b) continue;
        // RC5 oracle.cost only charges points moved between stats. The
        // forced change in the bell budget is free, as are skipped events.
        if (slots[i] === '5' && a.startsWith('P ')) {
          const [, x, y] = a.split(' ').map(Number);
          const [, u, v] = b.split(' ').map(Number);
          if ((x - u) * (y - v) < 0) edits++;
        } else if (!(slots[i] === '7E' && (!b || (!a && b === 'N')))) edits++;
      }
      return {edits, replay};
    }
    return {evaluate, highestHP, cost};
  }

  function landmarks(frames) {
    const rewind = frames.findIndex(([, cmd]) => cmd.startsWith('R'));
    const checkpoint = frames.findIndex(([slot, cmd]) => slot === '10' && /^[ABC]$/.test(cmd));
    const drops = [];
    frames.forEach(([, , , left], i) => {
      if (left === 0 && frames[i-1]?.[3] > 0) drops.push(i);
    });
    return {rewind, checkpoint, drops};
  }

  function category(row, frames) {
    if (row.outcome !== 'dead') return row.outcome;
    const {rewind} = landmarks(frames);
    if (rewind < 0) return 'none';
    return frames[rewind][3] ? 'again' : 'stuck';
  }

  function beforeRewind(trace, slots) {
    const path = Array(slots.length).fill('');
    let size = 0;
    for (const [slot, cmd] of trace.frames) {
      if (cmd.startsWith('R')) break;
      if (!slot || cmd.startsWith('ASK ') || cmd === 'INVALID') continue;
      size = slots.indexOf(slot) + 1;
      path[size - 1] = cmd;
    }
    return path.slice(0, size);
  }
  return {graph, landmarks, category, beforeRewind};
})();
if (typeof module !== 'undefined') module.exports = Routes;
