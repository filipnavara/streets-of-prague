#!/usr/bin/env node
// Run with node scripts/test-rail-seams.mjs
import assert from 'node:assert/strict';
import { carriedRails } from '../src/ground.ts';

// A 40 m bed between two decks. At the higher end the first 2 m sample
// is within the easing tolerance, but the first 4 m sample is outside it.
const ground = x => 10 + Math.max(x, 0) * 0.07;
const deck = x => Math.abs(x) === 20 ? ground(x) : NaN;
const reach = sign => ({
  deck: true,
  pts: Array.from({ length: 6 }, (_, i) => [sign * i * 4, 0, ground(sign * i * 4)]),
});
const west = carriedRails([[[-20, 0], [0, 0]]], ground, deck, [reach(1)]);
const east = carriedRails([[[0, 0], [20, 0]]], ground, deck, [reach(-1)]);
assert.deepEqual(west.carried.at(-1)?.pts.at(-1), [0, 0]);
assert.deepEqual(east.carried[0]?.pts[0], [0, 0]);
const seam = east.carried[0].h[0];
assert.ok(Math.abs(seam - 10.7) < 1e-6);
assert.ok(Math.abs(seam - west.carried.at(-1).h.at(-1)) < 1e-6);

// No matching local deck means an ordinary stretch keeps its ground.
const open = carriedRails([[[0, 0], [20, 0]]], ground, undefined, [reach(-1)]);
assert.equal(open.carried.length, 0);
