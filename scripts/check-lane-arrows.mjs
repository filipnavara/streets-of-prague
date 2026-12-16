import assert from 'node:assert/strict';
import { ARROW, arrowShape, fittedArrow, turnArrows } from '../src/laneArrows.ts';
import { cutOut } from '../src/streetPaint.ts';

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
// Traffic lights: a stop line across the lanes where the cars stop (11 m short of the end,
// 1.25 m before the zebra), the arrows behind it and the solid line ending at it.
const extent = (ring, k) => Math.max(...ring.map((p) => p[k])) - Math.min(...ring.map((p) => p[k]));
const isBar = ([ring]) => extent(ring, 0) < 0.6 && extent(ring, 1) > 2;
const lit = turnArrows(edges.map((e, i) => ({ ...e, id: 'e' + i })), turns, [-200, -200, 200, 200], { crossings: [zebra], stops: new Map([['e0', 11]]) });
const bars = lit.filter(isBar);
assert.equal(bars.length, 1, 'one stop line');
const bar = bars[0][0], barX = bar.reduce((a, [x]) => a + x, 0) / bar.length;
assert.ok(Math.abs(barX - 109) < 0.05 && Math.abs(extent(bar, 0) - 0.5) < 0.01, `the stop line where the cars stop, 0.5 m wide (${barX.toFixed(2)})`);
assert.ok(Math.abs(Math.min(...bar.map(([, y]) => y)) + 3.15) < 0.01 && Math.abs(Math.max(...bar.map(([, y]) => y)) - 3.15) < 0.01, 'kerb to kerb on a one-way street, short of each kerb');
for (const [ring] of lit.filter((p) => !isBar(p) && !long(p))) for (const [x] of ring) assert.ok(x <= 109 - 0.25 - 1.5 + 1e-6, `the arrows behind the stop line (${x.toFixed(2)})`);
assert.ok(Math.max(...lit.filter(long)[0][0].map(([x]) => x)) <= 109 - 0.25 + 1e-6, 'the line between the lanes ends at the stop line');
// Beyond the stop line the street's own line between the lanes ends; the edge lines go on.
const cuts = [];
turnArrows(edges.map((e, i) => ({ ...e, id: 'e' + i })), turns, [-200, -200, 200, 200], { crossings: [zebra], stops: new Map([['e0', 11]]), cuts });
assert.equal(cuts.length, 1, 'one stretch beyond the stop line');
const kept = cutOut([[[0, 0], [120, 0]], [[0, -3.1], [120, -3.1]]], cuts);
assert.ok(Math.max(...kept.filter((l) => l[0][1] === 0).flatMap((l) => l.map(([x]) => x))) <= 109.31, 'the divider ends at the stop line');
assert.ok(kept.some((l) => l[0][1] === -3.1 && l.at(-1)[0] === 120), 'the edge line runs on');
// A cyclists' box 4 m deep: the cars' stop line 4 m back (105), the box's front line where
// the stop line was (109), red in each lane, the arrows behind and the lane line on to the front.
const red = [], boxCuts = [];
const boxed = turnArrows(edges.map((e, i) => ({ ...e, id: 'e' + i })), turns, [-200, -200, 200, 200],
  { crossings: [zebra], stops: new Map([['e0', 15]]), boxes: new Map([['e0', 4]]), red, cuts: boxCuts });
const across = boxed.filter(isBar).map(([ring]) => ring.reduce((a, [x]) => a + x, 0) / ring.length).sort((a, b) => a - b);
assert.ok(across.length === 2 && Math.abs(across[0] - 105) < 0.05 && Math.abs(across[1] - 109) < 0.05, `the stop line and the box's front (${across.map((x) => x.toFixed(2))})`);
assert.equal(red.length, 2, 'red in both lanes');
for (const [ring] of red) for (const [x] of ring) assert.ok(x > 105 + 0.25 && x < 109 - 0.125, `the red between the lines (${x.toFixed(2)})`);
for (const [ring] of boxed.filter((p) => !isBar(p) && !long(p))) for (const [x] of ring) assert.ok(x <= 105 - 0.25 - 1.5 + 1e-6 || (x > 105 && x < 109), `arrows behind the stop line, the bicycles in the box (${x.toFixed(2)})`);
assert.ok(Math.abs(Math.max(...boxed.filter(long)[0][0].map(([x]) => x)) - (109 - 0.125)) < 0.01, 'the line between the lanes runs on to the box\'s front');
assert.ok(Math.min(...boxCuts[0][0].map(([x]) => x)) > 109, 'the lane lines end at the front');
// A two-way street with lights and no arrows: from the centre line to the kerb; a stop on
// the zebra goes back off it.
const plain = turnArrows(two.map((e, i) => ({ ...e, id: 'p' + i })), new Map(), [-200, -200, 200, 200], { crossings: [zebra], stops: new Map([['p0', 8]]) });
assert.equal(plain.length, 1, 'just the stop line');
const pb = plain[0][0], pbX = pb.reduce((a, [x]) => a + x, 0) / pb.length;
assert.ok(Math.abs(pbX - (112 - 2.75)) < 0.05, `off the zebra (${pbX.toFixed(2)})`);
assert.ok(Math.max(...pb.map(([, y]) => y)) < 1.5 - 0.06 + 1e-6 && Math.max(...pb.map(([, y]) => y)) > 1.5 - 0.07 && Math.min(...pb.map(([, y]) => y)) > -4.5 + 0.3,
  `from the line between the directions to the kerb (${Math.min(...pb.map(([, y]) => y)).toFixed(2)} to ${Math.max(...pb.map(([, y]) => y)).toFixed(2)})`);
// A two-way street with the tram on a bed of its own down the middle (OSM's one line on
// it, Vinohradská at Legerova): the two lanes this way lie between the bed (2 m right of the
// line) and where the asphalt ends (8 m, short of the surveyed kerb at 9 m), not round the
// line between the directions.
{
  const bed = [[[[-10, -2], [70, -2], [70, 2], [-10, 2]]]];
  const two = [{ id: 'w', u: 'a', v: 'k', pts: [[0, 0], [60, 0]], width: 10, lanes: 3, split: [2, 1], kerb: [9, 5] }, { u: 'k', v: 'c', pts: [[60, 0], [60, 50]], width: 7 }];
  const out = turnArrows(two, new Map([['k', [[0, 'through|through']]]]), [-200, -200, 200, 200], { stops: new Map([['w', 6]]), tramBed: bed, road: [[[[-10, -8], [70, -8], [70, 8], [-10, 8]]], ...bed] });
  const mean = ([ring]) => ring.reduce((a, [, y]) => a + y, 0) / ring.length;
  const divider = out.filter(long);
  assert.equal(divider.length, 1, 'one line between the two lanes');
  assert.ok(Math.abs(mean(divider[0]) + 5) < 0.1, `the line halfway between the bed and the asphalt's edge (${mean(divider[0]).toFixed(2)})`);
  const arrows = out.filter((p) => !long(p) && !isBar(p)).map(mean);
  assert.ok(arrows.every((y) => y < -2.3 && y > -7.7), `the arrows on the asphalt beside the bed (${arrows.map((y) => y.toFixed(1))})`);
  const bar = out.filter(isBar)[0][0];
  assert.ok(Math.max(...bar.map(([, y]) => y)) < -2.3 + 0.01, 'the stop line ends at the bed');
}
// Past the stop line, a short link through the junction carries no lines: the cuts cover
// its kerb-side line (6 m off its line, its kerb), short of where it meets the next street.
{
  const inside = [];
  turnArrows([{ id: 'w', u: 'a', v: 'k', pts: [[0, 0], [60, 0]], width: 7, lanes: 2, oneway: true },
    { u: 'k', v: 'm', pts: [[60, 0], [88, 0]], width: 6.5, oneway: true, hw: 'tertiary_link', kerb: [6.25, 1.5] }],
    new Map([['k', [[0, 'through|through']]]]), [-200, -200, 200, 200], { stops: new Map([['w', 6]]), cuts: inside });
  const kept = cutOut([[[62, -5.85], [86, -5.85]], [[62, 1.1], [86, 1.1]], [[89, -20], [89, 20]]], inside);
  const len = (l) => l.length > 1 ? Math.hypot(l.at(-1)[0] - l[0][0], l.at(-1)[1] - l[0][1]) : 0;
  assert.ok(kept.filter((l) => l[0][1] !== -20 && l.at(-1)[1] !== 20).every((l) => l[0][0] > 83.5 || len(l) < 0.5), 'no lines on the link through the junction');
  assert.ok(kept.some((l) => len(l) > 39), 'the crossing street\'s line beyond it stays');
}
console.log(`Lane arrows passed: none in lanes ${narrowest} m wide, nearest ${(112 - ahead).toFixed(1)} m behind the zebra, lanes split two to one`);
