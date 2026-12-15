import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fitStairs, squareFlight, withStairs } from '../src/map/stairFit.ts';
import { groundLayers } from '../src/ground.ts';

const box = [0, 0, 40, 40];
const path = { hw: 'footway', pts: [[20, 22], [20, 18]], width: 3 };
// A rectangular survey sliced obliquely into two wedges and a middle tread.
const flight = {
  t: [
    [200, 19,18, 21,18, 19,20],
    [200.64, 19,20, 21,18, 21,20, 19,22],
    [201.28, 19,22, 21,20, 21,22],
  ],
  n: [[200.64, 19,20, 21,18], [201.28, 19,22, 21,20]],
};
const raw = (x,y) => 100 + .32*(y-18) + .15*(x-20);
const fit = (paths = [path], blocked) => fitStairs([flight], paths, box, raw, 100, blocked);

test('the path sets the width, the terrain sets uphill and both landings are level', () => {
  const fits = fit();
  assert.equal(fits.length, 1);
  const height = withStairs(raw, fits, 100);
  const { t, n } = squareFlight(fits[0]);
  assert.equal(t.length, 8);
  for (const [h,x,y,u,v] of n) {
    assert.equal(y, v);
    assert.equal(Math.abs(u-x), 3);
    assert.ok(h-100 > height(x,y));
  }
  for (const x of [18.5, 20, 21.5]) {
    assert.equal(height(x,17), 100);
    assert.ok(Math.abs(height(x,23)-101.28) < 1e-6);
    assert.equal(height(x,20,1), raw(x,20));
  }
  assert.equal(height(20,25), raw(20,25));
  assert.equal(height(23,20), raw(23,20));
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [], flights: [{ t,n }], ref: 100 }, { box, height });
  assert.deepEqual(layers.filter(l => l.stair).map(l => l.pattern), ['stairStone', 'concrete']);
});

test('reject offset and elevated paths, nearby roads and competing landings', () => {
  assert.deepEqual(fit([{ ...path, pts: [[21,18],[21,22]] }]), []);
  assert.deepEqual(fit([{ ...path, bridge: true }]), []);
  assert.deepEqual(fit([path], (_,y) => y < 16), []);
  assert.deepEqual(fitStairs([flight, flight], [path], box, raw, 100), []);
});

test('treads meet both drifting pavement edges without widening into junctions', () => {
  const left = y => 18.4 + .05 * (y - 18);
  const right = y => 21.4 + .03 * (y - 18);
  const paved = (x, y) => x >= left(y) && x <= right(y);
  const match = inside => fitStairs([flight], [path], box, raw, 100, undefined, inside)[0];
  const f = match(paved);
  const { t, n } = squareFlight(f);
  for (const [,a,y,b,,c,v,d] of t) {
    assert.ok(Math.abs(a - right(y)) < .001 && Math.abs(b - left(y)) < .001);
    assert.ok(Math.abs(c - left(v)) < .001 && Math.abs(d - right(v)) < .001);
  }
  for (const [,a,y,b] of n) assert.ok(Math.abs(a - right(y)) < .001 && Math.abs(b - left(y)) < .001);
  assert.equal(match((x,y) => y > 21 || paved(x,y)).edges, undefined);
});

test('surveyed stair sides meet the slope at every corner', () => {
  const fits = fit();
  const height = withStairs(raw, fits, 100);
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [], flights: [squareFlight(fits[0])], ref: 100 }, { box, height });
  const { position, normal } = layers.find(l => l.pattern === 'stairStone').geometry;
  let bottoms = 0;
  for (let i = 0; i < position.length; i += 3) {
    if (normal[i+1]) continue;
    const clearance = position[i+1] - height(position[i], -position[i+2]);
    assert.ok(clearance >= -.006, 'stone below the landing would show from the side');
    if (clearance <= 0) bottoms++;
  }
  assert.equal(bottoms, fits[0].count * 8);
});
