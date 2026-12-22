import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { compareWalks } from './compare-terrain-walks.mjs';

function walk(heights, arrived = true) {
  const trace = heights.map((z, i) => [i * .36, 0, z, 0]);
  const peak = Math.max(...heights.slice(1).map((z, i) => Math.abs(z - heights[i])));
  return { trace, peak, arrived };
}

function compare(t, first, last, routes = ['a']) {
  const dir = mkdtempSync(join(tmpdir(), 'terrain-walks-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const sides = [first, last].map((row, i) => {
    const root = join(dir, String(i));
    mkdirSync(root);
    if (row) writeFileSync(join(root, 'a.json'), JSON.stringify({ id: 'a', up: walk([0, .1]), down: walk([.1, 0]), ...row }));
    return root;
  });
  return compareWalks(routes, ...sides);
}

test('a failed route can lose one arrival and gain the other', t => {
  const short = walk([0, .1], false);
  const { summary, records: [r] } = compare(t, { up: short }, { down: short });
  assert.equal(r.pass, 'failed');
  assert.equal(r.up.arrival, 'gained');
  assert.equal(r.down.arrival, 'lost');
  assert.equal(summary.arrivals.lost, 1);
  assert.equal(summary.arrivals.gained, 1);
});

test('walking over a tunnel can keep both endpoint arrivals but lose a crossing', t => {
  const under = walk([0, .1, .2]);
  under.trace[1][3] = -1;
  const route = { id: 'a', via: [{ x: .36, y: 0, level: -1 }] };
  const { summary, records: [r] } = compare(t, { up: under, down: under },
    { up: walk([0, .1, .2]), down: under }, [route]);
  assert.equal(summary.arrivals.kept, 2);
  assert.equal(summary.crossings.kept, 1);
  assert.equal(summary.crossings.lost, 1);
  assert.equal(r.pass, 'lost');
  assert.equal(r.up.crossing, 'lost');
  assert.equal(r.up.after.via[0].state, 'wrongLevel');
  assert.deepEqual(r.up.after.flags, ['via']);
});

test('checkpoints reverse on the return trip and reject out-of-order visits', t => {
  const via = [{ x: 0, y: 0, level: 0 }, { x: 1.8, y: 0, level: 0 }];
  const up = walk([0, 0, 0, 0, 0, 0]);
  const down = { ...up, trace: [...up.trace].reverse() };
  const { records: [r] } = compare(t, { up, down }, { up, down: up }, [{ id: 'a', via }]);
  assert.equal(r.down.before.crossed, true);
  assert.equal(r.down.after.via[1].state, 'outOfOrder');
  assert.equal(r.pass, 'lost');
  assert.equal(via[0].x, 0);
});

test('renumbering and passing through a checkpoint within 60 cm preserve the crossing', t => {
  const via = [{ x: 0, y: .60, level: { before: -1, after: -2 } }];
  const trip = level => {
    const leg = walk([0, .1]);
    leg.trace[0][3] = level;
    return { up: leg, down: leg };
  };
  const check = () => compare(t, trip(-1), trip(-2), [{ id: 'a', via }]).records[0];
  assert.equal(check().pass, 'kept');
  via[0].y += .001;
  assert.equal(check().up.after.via[0].state, 'missed');
  via[0].y = .60;
  via.push(via[0]);
  assert.equal(check().up.after.via[1].state, 'outOfOrder');
});

test('a visit followed by an early stop is visible but is not a crossing', t => {
  const route = { id: 'a', via: [{ x: .36, y: 0, level: 0 }] };
  const { records: [r] } = compare(t, {}, { up: walk([0, .1], false) }, [route]);
  assert.equal(r.up.after.via[0].state, 'reached');
  assert.equal(r.up.crossing, 'lost');
  assert.equal(r.up.after.crossed, false);
});

test('spawning inside and staying under the entrances is not a through walk', t => {
  const via = [{ x: 0, y: 0, level: -1 }];
  const route = { id: 'a', via, fromLevel: 0, toLevel: 2 };
  const leg = (startLevel, endLevel) => ({ ...walk([0, .1]), startLevel, endLevel,
    trace: [[0, 0, 0, -1], [.36, 0, .1, endLevel]] });
  const good = { up: leg(0, 2), down: leg(2, 0) };
  const { records: [r] } = compare(t, good, { ...good, down: leg(-1, -1) }, [route]);
  assert.equal(r.pass, 'lost');
  assert.equal(r.down.arrival, 'kept');
  assert.equal(r.down.after.via[0].state, 'reached');
  assert.deepEqual(r.down.after.flags, ['startLevel', 'endLevel']);
  assert.equal(compare(t, good, {}, [route]).summary.paired, 0);
});

test('checkpoint tests require measured levels and complete checkpoint definitions', t => {
  const p = { x: 0, y: 0, level: 0 };
  for (const via of [null, [], [null], [{ ...p, level: .4 }], [{ ...p, x: undefined }], [{ ...p, level: { before: 0 } }]]) {
    assert.equal(compare(t, {}, {}, [{ id: 'a', via }]).summary.paired, 0);
  }
  const up = walk([0, 0]);
  up.trace[1].pop();
  assert.equal(compare(t, {}, { up }, [{ id: 'a', via: [p] }]).summary.paired, 0);
});

test('a pre-existing larger step hides two local changes in opposite directions', t => {
  const up = walk([0, 2, 1.4, 1.6]);
  const after = walk([0, 2, 1.8, 1.1]);
  after.trace.unshift([-.36, 0, 0, 0]); // Different time to reach the same spot.
  const { summary, records: [r] } = compare(t, { up }, { up: after });
  assert.equal(r.up.before.peak, r.up.after.peak);
  assert.equal(summary.larger, 1);
  assert.equal(summary.smaller, 1);
  assert.equal(r.up.matched, 3);
  assert.deepEqual(r.up.larger.indices, [3, 4]);
  assert.ok(r.up.larger.after < 0);
  assert.ok(r.up.smaller.delta < 0);
});

test('different levels, different lines and missing positions cannot form a step pair', t => {
  for (const [index, value] of [[3, -1], [3, null], [1, .06]]) {
    const up = walk([0, 1]);
    up.trace[0][index] = value;
    const { records: [r] } = compare(t, {}, { up });
    assert.equal(r.pass, 'lost');
    assert.equal(r.up.arrival, 'kept');
    assert.equal(r.up.matched, 0);
    assert.equal(r.up.larger, null);
    assert.equal(r.up.after.step.dz, 1);
  }
});

test('a fall onto another level remains visible under a higher peak, in both directions', t => {
  const before = walk([0, 9, 8.6, 8.5]);
  const after = walk([0, 9, 2, 1.9]);
  after.trace[2][3] = after.trace[3][3] = -1;
  const { summary, records: [r] } = compare(t, { up: before, down: before }, { up: after, down: after });
  assert.equal(r.pass, 'failed');
  assert.equal(r.up.matched, 1);
  assert.equal(r.up.larger, null);
  assert.equal(summary.larger, 0);
  assert.deepEqual(summary.levelChanges, { larger: 1, smaller: 0 });
  for (const leg of [r.up, r.down]) {
    const event = leg.levelChange.larger;
    assert.deepEqual(event.indices, [2, 2]);
    assert.deepEqual(event.levels, [[0, 0], [0, -1]]);
    assert.equal(event.after, -7);
    assert.deepEqual(event.from, after.trace[1]);
    assert.deepEqual(event.to, after.trace[2]);
    assert.equal(leg.levelChange.smaller, null);
  }
});

test('level transitions are aligned in order between unchanged stretches', t => {
  const before = walk([0, 0, 2, .5, .5]);
  before.trace[2][3] = 1;
  const after = walk([0, 0, 0, 3, 3]);
  after.trace.unshift([-.36, 0, 0, 0]);
  const { summary, records: [r] } = compare(t, { up: before }, { up: after });
  assert.equal(r.up.matched, 2);
  assert.deepEqual(summary.levelChanges, { larger: 1, smaller: 1 });
  assert.deepEqual(r.up.levelChange.smaller.indices, [2, 3]);
  assert.deepEqual(r.up.levelChange.larger.indices, [3, 4]);
  assert.equal(r.up.levelChange.larger.before, -1.5);
  assert.equal(r.up.levelChange.larger.after, 3);
});

test('a repeated position already matched on the same level is not reused', t => {
  const before = walk([0, .1]);
  const after = walk([0, .1, 3]);
  after.trace[2] = [0, 0, 3, -1];
  after.trace.push([.36, 0, .1, 0]);
  const up = compare(t, { up: before }, { up: after }).records[0].up;
  assert.equal(up.matched, 1);
  assert.equal(up.levelChange, undefined);
});

test('different floors, missing levels, offsets and renumbering alone do not flag a transition', t => {
  const original = walk([0, 1]);
  original.trace[1][3] = 1;
  const renumbered = walk([0, 1.1]);
  renumbered.trace[1][3] = 2;
  const otherFloor = walk([0, 1]);
  for (const p of otherFloor.trace) p[3] = 2;
  const unknown = walk([0, 1]);
  unknown.trace[0].pop();
  const shifted = walk([0, 1]);
  shifted.trace[1] = [.36, .051, 1, 2];
  const small = walk([0, .35]);
  small.trace[1][3] = 1;
  for (const up of [renumbered, otherFloor, unknown, shifted, small]) {
    const a = up === renumbered ? { up: original } : {};
    const { records: [r] } = compare(t, a, { up });
    assert.equal(r.up.levelChange, undefined);
  }
});

test('the first change of level needs an origin on both recordings', t => {
  const before = { ...walk([0, .1]), origin: [-.36, 0, .1, 0] };
  const after = { ...walk([0, .1]), peak: 2, origin: [-.36, 0, 2, 1] };
  const up = compare(t, { up: before }, { up: after }).records[0].up;
  assert.deepEqual(up.levelChange.larger.indices, [0, 0]);
  assert.equal(up.levelChange.larger.after, -2);
  assert.equal(compare(t, {}, { up: after }).records[0].up.levelChange, undefined);
});

test('an underpass must stay below a deck even if the player finishes on the ground', t => {
  const up = walk([0, .1, 0]);
  up.trace[1][3] = 2;
  const { records: [r] } = compare(t, {}, { up }, [{ id: 'a', forbidDeck: true }]);
  assert.equal(r.up.after.wrongDeck, true);
  assert.equal(r.up.arrival, 'lost');
  assert.equal(r.down.arrival, 'kept');
  assert.equal(compare(t, {}, { up }).records[0].pass, 'kept');
});

test('a peak at spawn still counts without guessing its direction', t => {
  const up = { ...walk([0, .1]), peak: .36 };
  const { records: [r] } = compare(t, { up: walk([0, .35]) }, { up });
  assert.equal(r.pass, 'lost');
  assert.equal(r.up.after.step, null);
  assert.equal(r.up.larger, null);
});

test('a recorded origin retains the first step, its sign and the separate spawn height', t => {
  const first = { ...walk([0, .1]), origin: [-.36, 0, .2, 0], spawnHeight: .2, peak: .2 };
  const last = { ...first, origin: [-.36, 0, 1, 0], spawnHeight: .75, peak: 1 };
  const { records: [r] } = compare(t, { up: first }, { up: last });
  assert.deepEqual(r.up.after.step, { index: 0, dz: -1 });
  assert.equal(r.up.after.spawnDelta, -.25);
  assert.equal(r.up.larger.after, -1);
  assert.deepEqual(r.up.larger.indices, [0, 0]);
  assert.equal(r.up.matched, 2);
  // An old recording can only match the subsequent step.
  const mixed = compare(t, {}, { up: last }).records[0].up;
  assert.equal(mixed.matched, 1);
  assert.equal(mixed.larger, null);
});

test('arrival, height and level symptoms can overlap on one walk', t => {
  const up = { ...walk([0, 2], false), gap: 1, blockedStart: true, reachedLevel: false };
  const { records: [r] } = compare(t, {}, { up });
  assert.deepEqual(r.up.after.flags, ['blockedStart', 'short', 'level', 'step']);
  assert.deepEqual(r.down.after.flags, []);
  assert.deepEqual(compare(t, {}, { up: walk([0, 2]) }).records[0].up.after.flags, ['step']);
});

test('matching route IDs cannot hide changed paths or a different tunnel start', t => {
  const guide = { line: [[50, 14], [50, 14.001]], tunnelStart: false };
  const other = { ...guide, line: [[50, 14], [50, 14.002]] };
  const manifest = [{ id: 'a', ...guide }];
  const confirmed = compare(t, { guide }, { guide }, manifest);
  assert.equal(confirmed.summary.pathsChecked, 1);
  assert.equal(compare(t, {}, { guide }, manifest).summary.pathsChecked, 0);
  for (const changed of [other, { ...guide, tunnelStart: true }]) {
    const report = compare(t, { guide }, { guide: changed });
    assert.equal(report.summary.paired, 0);
    assert.equal(report.incomplete[0].side, 'pair');
    assert.equal(compare(t, { guide }, { guide: changed }, manifest).incomplete[0].side, 'after');
  }
});

test('inconsistent heights and replay errors are incomplete measurements', t => {
  for (const item of [
    { up: { ...walk([0, 1]), peak: .1 } },
    { up: { ...walk([0, .1]), peak: .8, origin: [-.36, 0, 0, 0] } },
    { up: { ...walk([0, .1]), origin: [0, null, 0, 0] } },
    { guide: { line: [] } }, { pageErrors: ['script error'] }, { pageErrors: true },
  ]) {
    assert.equal(compare(t, {}, item).summary.paired, 0);
  }
  assert.equal(compare(t, {}, { pageErrors: [] }).summary.paired, 1);
});

test('missing files, failed runs, mismatched IDs and truncated data stay outside the denominator', t => {
  for (const item of [null, { error: 'loading' }, { id: 'b' }, { up: { trace: [] } }]) {
    const result = compare(t, {}, item);
    assert.equal(result.summary.expected, 1);
    assert.equal(result.summary.paired, 0);
    assert.equal(result.incomplete[0].side, 'after');
    assert.equal(result.summary.passes.lost, 0);
  }
  assert.throws(() => compare(t, {}, {}, ['a', { id: 'a' }]), /duplicate/);
  assert.throws(() => compare(t, {}, {}, ['../a']), /Invalid/);
});
