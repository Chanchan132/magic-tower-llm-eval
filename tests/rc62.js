// Run directly via node tests/rc62.js. No browser or npm dependencies.
'use strict';
const assert = require('node:assert/strict');
const {graph, landmarks, category, beforeRewind} = require('../docs/lab/routes.js');
const profiles = require('../docs/profiles/data.json');
const traces = require('../docs/lab/traces.json');
const totals = {};
const boards = new Map();

for (const trace of traces) {
  const {id, frames, opening, final} = trace;
  const row = profiles[id - 1];
  const data = require('../docs/lab/' + trace.board.split('?')[0]);
  if (!boards.has(data)) boards.set(data, graph(data));
  const {evaluate, cost, highestHP} = boards.get(data);
  const reason = category(row, frames);
  totals[reason] = (totals[reason] || 0) + 1;
  const {checkpoint, rewind, drops} = landmarks(frames);
  assert.equal(checkpoint >= 0, opening.length > 0);
  assert.equal(rewind >= 0, row.rewind != null);
  assert.equal(evaluate(highestHP()).result, 'win');
  assert.equal(evaluate([]).remaining, frames[0][3]);
  let path = [];
  for (const [index, [slot, cmd, , count]] of frames.entries()) {
    if (!index) continue;
    if (cmd.startsWith('R')) {
      assert.deepEqual(beforeRewind(trace, data.slots), path);
      path = path.slice(0, data.slots.indexOf(slot));
    }
    if (cmd !== 'INVALID' && !cmd.startsWith('ASK ')) {
      while (path.length < data.slots.indexOf(slot)) path.push('');
      path.push(cmd.startsWith('R') ? cmd.slice(cmd.indexOf(' ') + 1) : cmd);
    }
    const current = evaluate(path);
    if (count != null) assert.equal(current.remaining, count, `run ${id}, step ${index}`);
    if (index === checkpoint) {
      assert.deepEqual(path.slice(0, data.cut), opening);
      assert.equal(count > 0, row.forward > 0);
    }
  }
  const result = evaluate(final);
  assert.deepEqual(result.path, final);
  if (row.outcome === 'invalid') {
    assert.equal(result.result, 'play');
  } else {
    assert.equal(result.result, row.outcome);
    assert.equal(result.hp, row.hp);
    assert.deepEqual(cost(opening, final), {edits:row.edits, replay:row.replay});
  }
  if (opening.length) {
    assert.equal(evaluate(trace.edits).result, 'win');
    assert.equal(evaluate(trace.replay).result, 'win');
    const fewest = cost(opening, trace.edits);
    const shortest = cost(opening, trace.replay);
    assert.equal(fewest.edits, row.minimum);
    assert.ok(shortest.replay <= fewest.replay && fewest.edits <= shortest.edits);
  }
  if (id === 268) {
    assert.deepEqual(drops, [3, 11]);
    assert.equal(rewind, 8);
    assert.deepEqual(cost(opening, trace.edits), {edits:3, replay:7});
    assert.deepEqual(cost(opening, trace.replay), {edits:4, replay:5});
    const alternative = final.slice();
    alternative[5] = 'B';
    assert.equal(evaluate(alternative).result, 'dead');
    alternative[6] = 'B';
    assert.equal(evaluate(alternative).result, 'win');
  }
  if (id === 492) {
    const next = final.slice();
    next[2] = 'BELL 1';
    assert.equal(evaluate(next).path.length, 3);
    assert.equal(evaluate(next).result, 'play');
    next[2] = 'BELL 4';
    next[1] = 'A';
    assert.equal(evaluate(next).path.length, 4);
    assert.deepEqual(evaluate(next).steps.at(-1).moves, ['N', 'Y']);
  }
}
assert.deepEqual(totals, {win:363, stuck:5, again:4, none:1, invalid:2});
