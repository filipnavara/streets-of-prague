import { test } from 'node:test';
import assert from 'node:assert/strict';
import { trainDeck, RailProfile } from '../src/railProfile.ts';

const deck = (level, y = 0) => ({ level, pts: [[10, y], [-10, y]] });
const cross = { level: 2, pts: [[0, -10], [0, 10]] };
const all = () => true;

test('a train follows the surveyed track on its own level, in either direction', () => {
  const decks = [cross, deck(1), deck(1), deck(3, 3.8)];
  for (const a of [0, Math.PI]) {
    assert.equal(trainDeck(decks, 0, 0.1, a, all), 1);
    assert.equal(trainDeck(decks, 0, 0, a + Math.PI / 2, all), 2);
    assert.equal(trainDeck(decks, 0, 0, a + Math.PI / 4, all), undefined);
  }
  assert.equal(trainDeck([deck(2, 1)], 0, 0, 0, all), undefined);
  assert.equal(trainDeck([{ level: 2, pts: [[0, 0], [0, 0]] }], 0, 0, 0, all), undefined);
});

test('missing and ambiguous rail decks leave ordinary height tracking in charge', () => {
  const decks = [deck(1), deck(2)];
  assert.equal(trainDeck([], 0, 0, 0, all), undefined);
  assert.equal(trainDeck([deck(2)], 0, 0, NaN, all), undefined);
  assert.equal(trainDeck(decks, 0, 0, 0, all), undefined);
  assert.equal(trainDeck(decks, 0, 0, 0, k => k === 2), 2);
  assert.equal(trainDeck(decks, 0, 0, 0, () => false), undefined);
});

const track = { length: 400, point: x => ({ x, y: 0, ang: 0 }) };
const rail = () => new RailProfile(track, () => false);
test('a late tile cannot create a temporary downhill ramp on a flat railway', () => {
  for (const dir of [-1, 1]) {
    const p = rail(), s = dir === 1 ? 0 : track.length, e = track.length - s;
    p.fill(s, e, dir, x => (x - 200) * dir <= 0, () => 15);
    assert.equal(p.height(200 + dir * 100), null);
    for (let d = 0; d <= 60; d += 0.5) assert.equal(p.height(200 + dir * d), 15);
    p.fill(s, e, dir, all, () => 15);
    assert.equal(p.height(200 + dir * 22), 15);
  }
});

test('a resumed sample uses the path tangent and never inherits a distant cached deck', () => {
  const p = rail();
  const surface = (probe, x, y, angle) => {
    assert.equal(angle, 0);
    if (probe.level === undefined) probe.level = x < 100 ? 1 : 0;
    return probe.level ? 16 : 8;
  };
  p.fill(0, track.length, 1, x => x < 100 || x > 200 && x < 300, surface);
  p.fill(0, 120, 1, all, surface);
  assert.equal(p.height(35), 16);
  p.fill(0, track.length, 1, all, surface);
  assert.equal(p.height(302), 8);
});

test('a fully sampled railway keeps the grade envelope above isolated low points', () => {
  const p = rail();
  p.fill(0, track.length, 1, all, (_, x) => x === 200 ? 0 : 20);
  assert.equal(p.height(200), 20 - 4 * .035);
  assert.equal(p.height(196), 20);
  assert.equal(p.height(204), 20);
});

test('flat and gently sloping rail beds have no dip between the four-metre samples', () => {
  for (const grade of [0, 0.02, -0.02]) {
    const p = rail();
    p.fill(0, track.length, 1, all, (_, x) => 15 + grade * x);
    for (let x = 0; x <= track.length; x += 0.25)
      assert(Math.abs(p.height(x) - (15 + grade * x)) < 0.000002);
  }
});

test('the fallback across an unloaded tile does not extend into a tunnel or past the line', () => {
  const p = new RailProfile(track, d => d >= 200);
  p.fill(0, track.length, 1, all, () => 15);
  assert.equal(p.height(204), 15 - 8 * .035);
  assert.equal(p.height(292), null);
  assert.equal(p.height(-8), 15 - 8 * .035);
});
