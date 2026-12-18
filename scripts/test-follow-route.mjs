import test from 'node:test';
import assert from 'node:assert/strict';
import { Polyline } from '../src/network.ts';
import { followRoute } from '../src/followRoute.ts';

test('a short bend followed by a long straight keeps the steering target nearby', () => {
  const turn = [[0,0], [4,0], [8,0], [11,4]];
  const sparse = new Polyline([...turn, [11,116]]);
  const dense = new Polyline([...turn, ...Array.from({ length: 28 }, (_, i) => [11,8+4*i])]);
  const a = followRoute(sparse, 6, 8, 0);
  assert.deepEqual(a, followRoute(dense, 6, 8, 0));
  assert.equal(a.target.x, 11);
  assert.equal(a.target.y, 8);
  assert.equal(a.distance, 0);
});

test('measure deviation at the car even if many vertices separate it from the target', () => {
  const path = new Polyline(Array.from({ length: 121 }, (_, i) => [i/4,0]));
  const on = followRoute(path, 7, 8.3, .02);
  assert.equal(on.distance, .02);
  assert.equal(on.progress, 8.3);
  assert.equal(on.target.x, 17.3);
  assert.equal(followRoute(path, on.progress, 10, -4).distance, 4);
});

test('a return leg beside the car cannot skip the rest of the route', () => {
  const loop = new Polyline([[0,0], [50,0], [50,2], [0,2]]);
  const a = followRoute(loop, 1, 2, 1.8);
  assert.equal(a.progress, 2);
  assert.equal(a.distance, 1.8);
  assert.equal(a.arrived, false);
  assert.equal(followRoute(loop, 97, 2, 2).arrived, true);
});

test('repeated points do not change projection or the six metre finish radius', () => {
  const path = new Polyline([[0,0], [0,0], [20,0], [20,0]]);
  assert.equal(followRoute(path, 0, 3, 0).target.x, 12);
  assert.equal(followRoute(path, 13, 14, 0).arrived, false);
  assert.equal(followRoute(path, 13, 14.1, 0).arrived, true);
});
