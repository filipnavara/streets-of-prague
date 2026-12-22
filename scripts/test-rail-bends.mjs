import assert from 'node:assert/strict';
import test from 'node:test';
import { railBends } from './rail-bends.mjs';

test('a corner at a deck end is visible across reversed ways and duplicate pieces', () => {
  const approach = [[-12, 0], [0, 0]];
  const deck = [[12, 4], [6, 2], [0, 0]];
  const [corner, ...others] = railBends([deck, approach, deck]);
  assert.deepEqual(others, []);
  assert.equal(corner.x, 0);
  assert.equal(corner.y, 0);
  assert.ok(Math.abs(corner.angle - Math.atan(1 / 3) * 180 / Math.PI) < 1e-8);
  assert.ok(corner.sag > .8 && corner.sag < .81);
});

test('the metric is independent of the number of segments on each side', () => {
  const approach = [[-20, 0], [-9, 0], [-1, 0], [-.3, 0], [0, 0]];
  const deck = [[0, 0], [.2, .1], [.8, .4], [8, 4]];
  const coarse = railBends([[[-20, 0], [0, 0], [8, 4]]]);
  assert.equal(coarse.length, 1);
  const fine = railBends([approach, deck]);
  assert.equal(fine.length, 1);
  assert.ok(Math.abs(fine[0].angle - coarse[0].angle) < 1e-8);
});

test('a mapped switch is not a two-track corner', () => {
  assert.deepEqual(railBends([
    [[-10, 0], [0, 0], [10, 0]], [[0, 0], [10, 2]],
  ]), []);
});

test('short centimetre cuts on a straight track do not trigger bends', () => {
  assert.deepEqual(railBends([
    [[-8, 0], [-.02, 0], [0, .01]], [[0, .01], [.01, .01], [7, 0]],
  ]), []);
});
