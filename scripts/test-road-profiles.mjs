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
