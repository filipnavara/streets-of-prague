import { fitGrades, groupGrades } from './road-grades.mjs';
import { fittedHeight } from '../src/terrain-banks.ts';
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { withMagistrala } from "../src/magistrala.ts";
import { groundLayers, COLORS } from '../src/ground.ts';
import { readRoadProfile, withRoadProfile } from '../src/roadProfiles.ts';

const roadProfile = {
  from: [2, 5.2], to: [30, 7.2], half: 2.5, shoulder: 2, taper: 4,
  elevation: [100, -1.6, 0.2, -0.8], cross: -0.02,
};
const plain = (x, y, side) => 100.2 - 0.08 * x + 0.03 * y + (side ? 5 : 0);

test('optional profile matches its map and only changes at-grade points within its support', () => {
  const file = { version: 1, area: 'praha', built: 'build', tiles: ['1_2'], profile: roadProfile };
  assert.equal(readRoadProfile(file, 'praha', 'build'), file);
  for (const change of [{ built: 'old' }, { area: 'ujezd' }, { tiles: [null] }, { profile: { ...roadProfile, taper: 20 } }]) {
    assert.equal(readRoadProfile({ ...file, ...change }, 'praha', 'build'), null);
  }
  assert.equal(withRoadProfile(plain, undefined, 0), plain);
  const at = withRoadProfile(plain, roadProfile, 0);
  assert.equal(at(16, 6.2), 99.15);
  assert.equal(at(16, 6.2, 0), 99.15);
  for (const side of [true, 2, 3]) assert.equal(at(16, 6.2, side), plain(16, 6.2, side));
  for (const [x, y] of [[1, 5.2], [30, 12], [16, 12], [16, 0]]) assert.equal(at(x, y), plain(x, y));
  assert.ok(Math.abs(at(2.001, 5.2) - plain(2.001, 5.2)) < 1e-6);
});

const polygon = ([x0, y0, x1, y1]) => [[[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]]];
function build(box, at) {
  const [x0, , x1] = box;
  const roads = { road: polygon([x0, 4.3, x1, 8.1]) };
  return groundLayers({ roads, areas: {}, rails: [] }, { box, height: at, roadProfile })
    .layers.find((l) => l.color === COLORS.asphalt).geometry;
}

// Heights read from the actual uploaded road mesh edges along a shared tile edge.
function seamHeight({ position: p, index: idx }, x, y) {
  for (let t = 0; t < idx.length; t += 3) {
    for (let k = 0; k < 3; k++) {
      const a = idx[t + k] * 3, b = idx[t + (k + 1) % 3] * 3;
      if (p[a] !== Math.fround(x) || p[b] !== Math.fround(x)) continue;
      const ya = -p[a + 2], yb = -p[b + 2];
      if (ya === yb || y < Math.min(ya, yb) || y > Math.max(ya, yb)) continue;
      return p[a + 1] + (p[b + 1] - p[a + 1]) * (y - ya) / (yb - ya);
    }
  }
  assert.fail(`No shared mesh edge at ${x},${y}`);
}

test('two independently built road tiles agree at the seam and track vehicle height', () => {
  const at = withRoadProfile(plain, roadProfile, 0), x = 16.37;
  const left = build([0, 0.37, x, 12.37], at), right = build([x, 0.37, 32, 12.37], at);
  for (let y = 4.33; y < 8.09; y += 0.031) {
    const a = seamHeight(left, x, y), b = seamHeight(right, x, y);
    assert.ok(Math.abs(a - b) < 1e-5, `mesh seam at ${x},${y}`);
    assert.ok(Math.abs(a - at(x, y)) < 0.01, `vehicle differs from seam at ${x},${y}`);
  }
});

test('the magistrála follows its own deck and the continuing carriageway at a width change', () => {
  const base = () => -1;
  const wide = [1, 9, 0, 0, 20000, 0, 8, 0, 20000, 0];
  const narrow = [1, 4, 8, 0, 20000, 0, 16, 0, 20080, 0];
  const at = withMagistrala(base, [wide, narrow], 1, 190);
  assert.ok(Math.abs(at(11, 3) - 10.3) < 1e-9);
  assert.equal(at(11, 3, true), -1);
  assert.equal(at(60, 60), -1);
  assert.equal(withMagistrala(base, [wide, narrow], 0, 190), base);
});


test('a short cutting at a tile seam cannot pull down the outside tyre line', () => {
  const clean = x => 20 + .06 * x;
  const raw = (x, y) => clean(x) - (Math.abs(x - 50) <= 1 && y < -1 ? 3 : 0);
  const points = Array.from({ length: 101 }, (_, x) => {
    const hs = [-2,-1,0,1,2].map(y => raw(x,y));
    return { x, y: 0, s: x, ux: 1, uy: 0, left: 2, width: 4, road: true, hs,
      on: {l:true,r:true}, ons: hs.map(() => true), l: hs[4], r: hs[0] };
  });
  const parts = fitGrades(points, 6, 100);
  const tiles = groupGrades(parts, {tile: 50, origin: [0,25]});
  for (const key of ['0_0', '1_0']) {
    const sample = fittedHeight(raw, {roadGrades: structuredClone(tiles[key]), portals: [], ramps: []}, 100);
    // Keep the centre on grade. Allow up to 1.5% residual crossfall.
    assert.ok(Math.abs(sample(50, 0) - clean(50)) < .005);
    assert.ok(Math.abs(sample(50, -2) - sample(50, 0)) / 2 < .015);
    assert.equal(sample(50,-2,true), raw(50,-2));
    assert.equal(sample(50,-2,1), raw(50,-2));
    assert.equal(sample(50,-7), raw(50,-7));
    assert.equal(sample(12,0), clean(12));
  }
  assert.deepEqual(fitGrades(points.map(p => ({...p,level:1})),6,100), []);
});

test('an uphill parallel street keeps its own surface outside the fitted lane', () => {
  const lower = [0, 3, 0, 0, 12000, 0, 1, 0, 12000, 0, 100, 100];
  const upper = [0, 3, 0, 6, 0, 0, 1, 6, 0, 0, -1, -1];
  const sample = withMagistrala(() => 25, [lower, upper], 0, 100);
  assert.equal(sample(.5, 0), 20);
  assert.equal(sample(.5, 4), 25);
  assert.ok(sample(.5, 3) > 20 && sample(.5, 3) < 25);
});

test('a parallel street still protects the outer bank across a grade cell boundary', () => {
  for (const sign of [-1, 1]) {
    const at = (centre, guarded) => {
      const gap = 1 / 32;
      const lane = sign * (centre + 3.25), guard = sign * (centre - 4 - gap);
      const grades = [[0, 1, 0, lane, 12000, 0, 1, lane, 12000, 0, 100, 100]];
      if (guarded) grades.push([0, 1, 0, guard, 0, 0, 1, guard, 0, 0, -1, -1]);
      return withMagistrala(() => 25, grades, 0, 100)(.5, sign * (centre + gap));
    };
    // The guard's ordinary shoulder stops just short of the 8 m boundary.
    // Its contribution must match the same layout entirely within one cell.
    assert.ok(at(8, true) > at(8, false));
    assert.equal(at(8, true), at(12.5, true));
  }
});

test('a hillside road keeps its crossfall to the kerb on both sides', () => {
  const raw = (x, y) => 20 + Math.max(0, Math.abs(y) - 2) * 2;
  const fitted = withMagistrala(raw, [[0, 2.12, 0, 0, 12000, -40, 1, 0, 12000, -40, 100, 100]], 0, 100);
  for (const sign of [-1, 1]) {
    const at = d => fitted(.5, sign * d);
    assert.ok(Math.abs(at(2.75) - (20 + sign * .11)) < 1e-6);
    assert.ok(at(3.5) > at(2.75) && at(3.5) < raw(.5, 3.5));
    assert.equal(at(5), raw(.5, 5));
  }
});

test('on a raised fork the fitted lane blends into the old profile at its boundary', () => {
  const prior = [2, 5, 0, 0, 20500, 0, 20, 0, 20500, 0];
  const lane = [2, 3, 0, 0, 20400, 0, 20, 0, 20400, 0, 100, 100];
  for (const parts of [[prior, lane], [lane, prior]]) {
    const sample = withMagistrala(() => 10, parts, 2, 180);
    assert.equal(sample(10, 0), 24);
    assert.equal(sample(10, 5.5), withMagistrala(() => 10, [prior], 2, 180)(10, 5.5));
    assert.ok(sample(10, 4.5) > 24 && sample(10, 4.5) < 25);
  }
});

test('a surveyed landing preserves only its own carriageway across the deck edge', () => {
  const approach = [0, 4, -10, 0, 20500, 0, 0, 0, 20500, 0];
  const deck = [2, 4, 0, 0, 20500, 0, 45, 0, 20500, 0];
  const fit = [2, 4, 0, 0, 20400, 0, 45, 0, 20400, 0, 100, 100];
  const other = [2, 4, 0, 12, 20800, 0, 45, 12, 20800, 0, 100, 100];
  const sample = withMagistrala(() => 10, [approach, deck, fit, other], 2, 180);
  assert.equal(sample(1, 0), 25);
  assert.equal(sample(1, 12), 28);
  assert.ok(sample(14, 0) > 24 && sample(14, 0) < 25);
  assert.equal(sample(30, 0), 24);
  approach[8] = 19800;
  assert.equal(withMagistrala(() => 10, [approach, deck, fit], 2, 180)(1, 0), 24);
});

test('surveyed terrace keeps its height behind the wall on just one side of the road', () => {
  const base = (x,y) => y>4 ? 25 : y>=3 ? 19.9 : 18;
  for (const [a,b,limits] of [[0,20,[null,3]],[20,0,[3,null]]]) {
    const grade = [0,6,a,0,20000,0,b,0,20000,0,100,100,null,false,false,1,limits];
    const sample = withMagistrala(base, [grade], 0, 180);
    assert.equal(sample(10,-5),20); // wide carriageway
    assert.equal(sample(10,0),20);  // the travel lanes still correct large errors
    assert.equal(sample(10,4),20);  // road right up to the edge
    assert.equal(sample(10,4.01),25);
    assert.equal(sample(10,6),25);
  }
});

test('a footpath under a deck stays open without a second carriageway', () => {
  const approach = [0, 5, -6, 0, 20000, 0, 0, 0, 20000, 0, 100, 100];
  const landing = [0, 4, 0, 0, 20000, 0, 6, 0, 20000, 0, 100, 100, 10, false, true];
  for (const grades of [[landing], [landing, approach], [approach, landing]]) {
    const read = withMagistrala(x => x < 0 ? 19.9 : 14, grades, 0, 180, x => x >= 1, (x, y) => x >= 0 && y < 1);
    assert.ok(read(-.05, 0) > 19.99);
    assert.equal(read(.05, 0), 14);
    assert.equal(read(3, 0), 14);
    assert.ok(read(2, 1.5) > 18); // road at the same slab, outside the lower path
  }
});

test('a remote slab or the tile clip cannot change the floor of a through lane', () => {
  const street = [0, 5, -12, 0, 19400, 0, 12, 0, 19400, 0, 100, 100];
  const approach = [0, 5, 0, -12, 20000, 0, 0, -2, 20000, 0, 100, 100];
  const distant = [[[[41, 41], [41, 45], [45, 45], [45, 41]]]];
  for (const deckFootprints of [undefined, [], distant]) {
    const fit = { roadGrades: [street, approach], portals: [], ramps: [], deckFootprints };
    const read = fittedHeight(() => 14.1, fit, 180);
    for (const x of [-.001, .001]) assert.equal(read(x, 0), 14);
    // The projected end may also be lower. A coarse ground return in
    // the valley is not evidence that the high road should dip into it.
    const over = { ...fit, roadGrades: [street, [0, 5, 0, -12, 18800, 0, 0, -3, 18800, 0, 100, 100]] };
    const high = fittedHeight(() => 8, over, 180);
    for (const x of [-.001, .001]) assert.equal(high(x, 0), 14);
  }
});

test('a clipped bridge apron does not raise an intersecting through lane', () => {
  const street = [0, 4, -10, 0, 19400, 0, 10, 0, 19400, 0, 100, 100];
  const bank = [0, 5, 0, -10, 20000, 0, 0, -3, 20000, 0, 100, 100];
  const landing = [0, 5, 0, -3, 20000, 0, 0, 6, 20000, 0, 100, 100, 10, false, true];
  for (const grades of [[street, bank, landing], [landing, bank, street]]) {
    const read = withMagistrala(() => 14.1, grades, 0, 180, x => x >= 2);
    for (const x of [-2, 0, 1.99, 2.01, 4]) assert.ok(Math.abs(read(x, 0) - 14) < 1e-8);
    assert.ok(Math.abs(read(0, -3.1) - 20) < 1e-8);
  }
});

test('surveyed through road stays below the span and in gaps between sister decks', () => {
  const under = [0, 5, 0, 0, 19400, 0, 10, 0, 19400, 0, 100, 100, null, false, false, 1, [5, 2], true];
  const landing = [0, 4, 5, -6, 20000, 0, 5, 6, 20000, 0, 100, 100, 10, false, true];
  for (const grades of [[under, landing], [landing, under]]) {
    const read = withMagistrala(() => 20, grades, 0, 180, x => x <= 1 || x >= 3);
    for (const y of [-4.8, 0, 1.99]) assert.ok(Math.abs(read(5, y) - 14) < 1e-8);
    assert.equal(read(5, 3), 20);
    assert.equal(read(5, 2.3), 20);
    assert.equal(read(5, 0, true), 20);
    assert.equal(read(2, 0), 14);
    // Outside the confirmed extent the approach still meets the deck.
    const end = [...under];
    end[2] = 3.5;
    const apron = withMagistrala(() => 20, [end, landing], 0, 180, x => x >= 3);
    assert.equal(apron(2, 0), 20);
  }
});

test('the last broad kerb cannot take a high pavement through the next narrow section', () => {
  const part = (x, end, width) => [0, 5, x, 0, 19000, 0, end, 0, 19000, 0, 100, 100,
    null, false, false, 1, [width, width], true];
  const read = withMagistrala(() => 15, [part(0, 5, 3), part(5, 12, 1.8)], 0, 180);
  assert.equal(read(4, 2.5), 10);
  assert.ok(read(5.75, 2.5) > 10 && read(5.75, 2.5) < 15);
  assert.equal(read(7, 2.5), 15);
  assert.equal(read(7, 1.7), 10);
});

test('a rounded shoulder ends below a raised path when the mesh confirms a wall', () => {
  const section = (start, end, limit) => [0, 5, start, 0, 19000, 0, end, 0, 19000, 0, 100, 100,
    null, false, false, 1, [null, limit]];
  const grades = [section(0, 5, 4), section(5, 12, 2)];
  const bank = (_x, y) => y > 3.8 ? 15 : 10;
  for (const pieces of [grades, grades.toReversed()]) {
    const read = withMagistrala(bank, pieces, 0, 180, undefined, (_x, y) => y > 3.8);
    for (const y of [3.9, 4, 4.2, 4.6]) assert.equal(read(8, y), 15);
    assert.equal(read(8, 1.9), 10);
    // A return from a deck over the whole lane supplies no wall evidence.
    const covered = withMagistrala(() => 15, pieces, 0, 180, undefined, () => true);
    assert.equal(covered(8, 4), 10);
    // A previous approach fit alone cannot supply its own wall evidence.
    const apron = withMagistrala(bank, pieces, 0, 180, undefined, () => true, () => 10);
    assert.equal(apron(8, 4), 10);
    // A road surface has priority even when an abrupt bank is present.
    const lane = withMagistrala(bank, pieces, 0, 180, undefined, () => false);
    assert.equal(lane(8, 4), 10);
  }
});

test('a projected upper pavement reaches round a landing only on a compatible deck', () => {
  const part = [2, 5, 0, 0, 19700, 0, 10, 0, 19700, 0, 100, 100, 5];
  const read = withMagistrala(x => x < 5 ? 16.8 : 23, [part], 2, 180);
  assert.equal(read(-3, 0), 17);
  assert.equal(read(8, 0), 23);
});

test('a confirmed elevated junction stays above the shoulder of an adjoining street', () => {
  const ramp = [0, 2, 0, 0, 20300, 0, 10, 0, 20300, 0, 100, 100, null, false, false, 1, [1.9, 1.9], true];
  const street = [0, 4, 0, -7, 19500, 0, 10, -7, 19500, 0, 100, 100];
  for (const grades of [[ramp, street], [street, ramp]]) {
    const read = withMagistrala(() => 15, grades, 0, 180, () => true);
    for (const y of [-1.4, -1.2, 0, 1.2]) assert.ok(Math.abs(read(5, y) - 23) < 1e-8);
    assert.ok(Math.abs(read(5, -4) - 15) < 1e-8);
  }
});

test('the last roof taper follows the hill on one flank without a step at the joint', () => {
  const approach = [0, 6.5, 0, 9, 20000, 0, 0, 14, 20000, 0, 100, 100, 10];
  const returnToHill = [0, 6.5, 0, 14, 20000, 0, 0, 21, 20000, 0, 100, 0, 10];
  const sample = parts => withMagistrala(() => 23, [approach, parts], 0, 180);
  const old = sample(returnToHill);
  const revised = sample([...returnToHill, false, false, 1, [4.5, null]]);
  for (let y = 10; y <= 21; y += .125) {
    for (const x of [-6.5, 0, 4.5]) assert.equal(revised(x, y), old(x, y));
    assert.ok(Math.abs(revised(6.5, y) - revised(6.5, y + .125)) < .2);
  }
  assert.equal(revised(6.5, 14), old(6.5, 14));
  assert.equal(revised(6.5, 18), 23);
  assert.ok(old(6.5, 18) < 22);
});

test('a surveyed approach stops above the verified lower walk without shortening the running lane', () => {
  const part = [0, 4, 0, 0, 20000, 0, 12, 0, 20000, 0];
  const bounded = [[...part, null, null, 2.4]];
  const lower = withMagistrala(() => 194, bounded, 0, 0);
  assert.equal(lower(1, 0), 200);
  assert.equal(lower(12, 0), 200);
  assert.equal(lower(13, 0), 197);
  assert.equal(lower(15, 0), 194);
  assert.equal(withMagistrala(() => 199.6, bounded, 0, 0)(15, 0), 200);
  assert.equal(withMagistrala(() => 194, [part], 0, 0)(15, 0), 200);
});

test('a parallel street ends on its own side of a surveyed cutting', () => {
  const part = [0, 5, 0, 0, 19500, 0, 16, 0, 19500, 0, null, null, null, false, false, 1, [4, null]];
  const h = withMagistrala(() => 10, [part], 0, 180);
  assert.equal(h(8, 4), 15);
  assert.equal(h(8, -3), 15);
  assert.equal(h(8, -3.5), 12.5);
  assert.equal(h(8, -4), 10);
  assert.equal(h(8, -5), 10);
  assert.equal(withMagistrala(() => 10, [part.slice(0, 10)], 0, 180)(8, -5), 15);
});
