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
let ahead = -Infinity;
for (const [ring] of polys) for (const [x, y] of ring) {
  assert.ok(Math.abs(y) <= 3.5 - 0.3 + 1e-6, `inside the carriageway (${y.toFixed(2)})`);
  if (x < 100) continue;
  ahead = Math.max(ahead, x);
}
assert.ok(ahead < 112 - 1.5 - 1, `the nearest arrow ends ${(112 - ahead).toFixed(1)} m before the zebra's middle`);
console.log(`Lane arrows passed: none in lanes ${narrowest} m wide, nearest ${(112 - ahead).toFixed(1)} m behind the zebra`);
