import assert from 'node:assert/strict';
import { ARROW, arrowShape, fittedArrow, turnArrows } from '../src/laneArrows.ts';

// Every symbol OSM's turn:lanes give, in lanes from roomy to narrow, stays inside its lane
// (0.3 m clear of each line) and within the arrow's 5 m.
const kinds = ['through', 'left', 'right', 'slight_left', 'slight_right', 'left;through', 'through;right',
  'left;right', 'left;through;right', 'slight_left;through', 'through;slight_right', 'reverse', 'none', ''];
let worst = 0, narrowest = Infinity;
for (const tokens of kinds) for (const room of [3.5, 3, 2.75, 2.5, 2.2, 2, 1.8, 1.6, 1.4, 1.2]) {
  const fit = fittedArrow(tokens, room);
  if (!arrowShape(tokens)) { assert.equal(fit, null, `${tokens}: no arrow`); continue; }
  if (!fit) { narrowest = Math.min(narrowest, room); continue; }
  for (const ring of fit.shape) for (const [f, r] of ring) {
    const off = Math.abs(r + fit.shift);
    worst = Math.max(worst, off - (room / 2 - 0.3));
    assert.ok(off <= room / 2 - 0.3 + 1e-6, `${tokens} in a ${room} m lane reaches ${off.toFixed(2)} m from its middle`);
    assert.ok(f >= -1e-6 && f <= ARROW + 1e-6, `${tokens}: ${f.toFixed(2)} m along`);
  }
}
for (const tokens of ['through', 'left', 'right', 'through;right', 'left;through']) assert.ok(fittedArrow(tokens, 2.75), `${tokens} fits a 2.75 m lane`);
assert.equal(fittedArrow('through', 1.2), null, 'no arrow in a lane narrower than a car');

// A one-way street of two lanes into a junction, a zebra across it 8 m short of the end:
// the arrows stand behind the zebra, not on it.
const pts = [[0, 0], [120, 0]];
const edges = [{ u: 'a', v: 'j', pts, width: 7, lanes: 2, oneway: true }, { u: 'j', v: 'b', pts: [[120, 0], [120, 50]], width: 7 }];
const turns = new Map([['j', [[0, 'left|through;right']]]]);
const zebra = [[112, -6], [112, 6]];
const polys = turnArrows(edges, turns, [-200, -200, 200, 200], { crossings: [zebra] });
assert.ok(polys.length > 0, 'arrows drawn');
// (The solid line between the lanes: the one ring longer than an arrow.)
const long = ([ring]) => Math.max(...ring.map(([x]) => x)) - Math.min(...ring.map(([x]) => x)) > ARROW + 1;
const lines = polys.filter(long);
assert.equal(lines.length, 1, 'one solid line between the two lanes');
let ahead = -Infinity;
for (const [ring] of polys.filter((p) => !long(p))) for (const [x, y] of ring) {
  assert.ok(Math.abs(y) <= 3.5 - 0.3 + 1e-6, `inside the carriageway (${y.toFixed(2)})`);
  if (x < 100) continue;
  ahead = Math.max(ahead, x);
}
assert.ok(ahead < 112 - 1.5 - 1, `the nearest arrow ends ${(112 - ahead).toFixed(1)} m before the zebra's middle`);
const [line] = lines[0], ys = line.map(([, y]) => y), xs = line.map(([x]) => x);
assert.ok(Math.abs((Math.min(...ys) + Math.max(...ys)) / 2) < 0.05, 'the line between the lanes is in the middle of the street');
assert.ok(Math.max(...xs) <= 112 - 1.5 + 1e-6, `the line stops before the zebra (${Math.max(...xs).toFixed(1)})`);

// A two-way street with one lane one way and two the other (Lípová before Ječná): the
// two arrows each in their own lane, which share the width with the lane the other way.
const two = [{ u: 'a', v: 'j', pts, width: 9, lanes: 3, split: [2, 1] }, { u: 'j', v: 'a', pts: [[120, 0], [0, 0]], width: 9, lanes: 3, split: [1, 2] },
  { u: 'j', v: 'b', pts: [[120, 0], [120, 50]], width: 7 }];
const parts = turnArrows(two, new Map([['j', [[0, 'through;right|right']]]]), [-200, -200, 200, 200]);
const sideLine = parts.filter(long);
assert.equal(sideLine.length, 1, 'a solid line between the two lanes coming up to the junction');
const lineY = sideLine[0][0].reduce((a, [, y]) => a + y, 0) / sideLine[0][0].length;
assert.ok(Math.abs(lineY + 1.5) < 0.05, `the line a lane in from the kerb (${lineY.toFixed(2)} m)`);
for (const [ring] of parts.filter((p) => !long(p))) for (const [, y] of ring)
  assert.ok(y < 1.5 - 0.3 + 1e-6 && y > -4.5 + 0.3 - 1e-6, `the arrows in the two lanes on the right (${y.toFixed(2)})`);
console.log(`Lane arrows passed: none in lanes ${narrowest} m wide, nearest ${(112 - ahead).toFixed(1)} m behind the zebra, lanes split two to one`);
