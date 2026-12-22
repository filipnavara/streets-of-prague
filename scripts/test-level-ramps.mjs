// Stairs on a bridge level read from their own profile (src/terrain.ts, withRamps); no browser or map needed.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { withRamps } from '../src/terrain.ts';

const deck = () => 20; // the level's lattice: a deck at 20 m above the game's zero
const ramp = { w: 2, pts: [[0, 0, 200], [10, 0, 195]] }; // stairs along x, 200 m a.s.l. down to 195

test('on the stairs the height is their profile, elsewhere the lattice', () => {
  const h = withRamps(deck, [ramp], 180);
  assert.ok(Math.abs(h(0.001, 0) - 19.9995) < 1e-9);
  assert.equal(h(5, 0), 17.5);
  assert.equal(h(5, 0.9), 17.5);
  assert.equal(h(5, 1.2), 20); // beside them
  assert.equal(h(-0.5, 0), 20); // before their first point: square ends
  assert.equal(h(10.5, 0), 20);
});

test('a bend is followed, and the nearer flight wins where two lie side by side', () => {
  const bent = { w: 2, pts: [[0, 0, 200], [10, 0, 195], [10, 10, 190]] };
  const h = withRamps(deck, [bent, { w: 2, pts: [[0, 3, 190], [10, 3, 185]] }], 180);
  assert.equal(h(10, 5), 12.5);
  assert.equal(h(10.4, -0.4), 15); // round the outside of the bend
  assert.equal(h(5, 0.5), 17.5);
  assert.equal(h(5, 2.5), 7.5);
});

test('a level without stairs is its lattice', () => {
  assert.equal(withRamps(deck, undefined, 180), deck);
  assert.equal(withRamps(deck, [], 180), deck);
});

test('a wide deck joint stays at deck height beyond either end of its short fade', () => {
  const joint = { w: 6, feather: 1.5, pts: [[0, 0, 202], [1.5, 0, 202], [10, 0, 202], [11.5, 0, 202]] };
  const h = withRamps(deck, [joint], 180);
  for (const y of [-1, 0, 1]) {
    assert.equal(h(-.01, y), 20);
    assert.equal(h(.75, y), 21);
    assert.equal(h(2, y), 22);
    assert.equal(h(10.75, y), 21);
    assert.equal(h(11.51, y), 20);
  }
});

test('a clipped joint does not hide a second ramp or remove a square return', () => {
  const joint = { w: 6, feather: 1.5, pts: [[0, 0, 202], [8, 0, 202], [9.5, 0, 202]] };
  const adjacent = { w: 2, pts: [[9, .8, 201], [12, .8, 201]] };
  for (const ramps of [[joint, adjacent], [adjacent, joint]]) {
    assert.equal(withRamps(deck, ramps, 180)(9.6, 0), 21);
  }
  const corner = { w: 3, pts: [[0, 0, 202], [8, 0, 202], [8, .5, 202]] };
  assert.equal(withRamps(() => NaN, [corner], 180)(7.7, .6), 22);
});

test('a bridge landing fills missing deck samples and preserves the surveyed deck and stairs', () => {
  const lip = { fallback: true, w: 8, pts: [[0, 0, 240], [8, 0, 240]] };
  const stairs = { w: 1, pts: [[0, 1, 235], [8, 1, 236]] };
  const at = withRamps(x => x < 4 ? 61 : NaN, [lip, stairs], 180);
  assert.equal(at(2, 0), 61);
  assert.equal(at(5, 0), 60);
  assert.equal(at(4, 1), 55.5);
  assert.ok(Number.isNaN(at(10, 0)));
});

test('a surveyed embankment carries only the additional deck surface', () => {
  const footprint = [[[[1,-2],[9,-2],[9,2],[1,2]], [[4,-1],[4,1],[6,1],[6,-1]]]];
  const h = withRamps(deck, [{ ...ramp, w: 6, footprint }], 180);
  assert.equal(h(.7, 0), 20);
  assert.equal(h(2, 0), 19);
  assert.equal(h(5, 0), 20);
  assert.equal(h(5, 1.5), 17.5);
  assert.equal(h(5, 2.5), 20);
});
