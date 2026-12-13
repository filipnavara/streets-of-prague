import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildTin, tinSampler } from '../src/tin.ts';
import { bankGrid } from '../src/terrain-banks.ts';
import { roadGrade, withRoadGrade } from '../src/road-grade.ts';
import { recoverDeck, approachHeight } from '../src/deck-approach.ts';
import { heightSampler } from '../src/terrain.ts';

const close = (a, b, tol = .001) => assert.ok(Math.abs(a - b) < tol, `${a} vs ${b}`);
const street = { id: 'a>b>0', u: 'a', v: 'b', width: 7, pts: [[0, 60], [120, 60]] };
const box = [0, 0, 120, 120];

function hillside({ cross = .25, drive = [street], tracks, ref = 180, spike = 0, terraces, decks, heights, skew = false } = {}) {
  const xy = [], h = [];
  for (const x of [0, 46, 48, 50.5, 51, 53, 56, 120]) for (const y of [0, 55, 60, 62, 62.7, 64, 68, 120]) {
    const bad = x >= (skew ? 48 : 51) && x <= 53 && y >= 62.7 && y <= 64;
    xy.push([x, y]);
    h.push([[0, 210 + .06 * x + cross * (y - 60) + (bad ? spike : 0)]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, ref, () => NaN).sample;
  const grade = roadGrade(mesh, { drive, rails: tracks, terraces, structures: decks }, bankGrid(mesh), raw, ref, heights);
  return { raw, grade, at: withRoadGrade(raw, structuredClone(grade), ref) };
}

test('a hillside crossing the whole street keeps the climb, limits crossfall and meets the unmodified tile edges', () => {
  const { raw, at, grade } = hillside();
  assert.equal(grade.strips.length, 1);
  close(at(60, 60), raw(60, 60));
  close(at(65, 60) - at(55, 60), .6);
  close(at(60, 63) - at(60, 57), .24);
  for (const x of [0, 120]) for (const y of [57, 60, 63]) close(at(x, y), raw(x, y));
  for (const side of [1, 4, true]) close(at(60, 63, side), raw(60, 63, side));
  close(hillside({ ref: 100 }).at(60, 63), at(60, 63) + 80);
});

test('both directions share the same fit, and a normal camber needs none', () => {
  const reverse = { ...street, u: 'b', v: 'a', id: 'b>a>0', pts: [...street.pts].reverse() };
  const f = hillside({ drive: [street, reverse] });
  assert.equal(f.grade.strips.length, 1);
  close(f.at(60, 62), hillside({ drive: [reverse, street] }).at(60, 62));
  assert.equal(hillside({ cross: .03 }).grade, undefined);
});

test('ground crossings, rail tracks and changes of level interrupt the fit', () => {
  const crossing = { ...street, id: 'c>d>0', u: 'c', v: 'd', pts: [[60, 0], [60, 120]] };
  for (const options of [{ drive: [street, crossing] }, { tracks: [crossing] },
    { drive: [{ ...street, levels: [[0, 0], [52, 1], [70, 0]] }] }]) {
    const { raw, at } = hillside(options);
    close(at(60, 63), raw(60, 63));
  }
  for (const flag of ['bridge', 'tunnel', 'level']) assert.equal(hillside({ drive: [{ ...street, [flag]: 1 }] }).grade, undefined);
});

test('a short kerb spike uses the two sound cross-sections, respecting a mapped terrace on the high side', () => {
  const terraces = [{ label: 3, polys: [[[[48, 63.2], [56, 63.2], [56, 66], [48, 66]]]] }];
  const { raw, at } = hillside({ cross: 0, spike: 5, terraces });
  assert.ok(raw(52, 63) > raw(52, 60) + 4);
  close(at(52, 63), raw(52, 60));
  close(at(52, 63.5), raw(52, 63.5));
  close(at(52, 63.2, 0), raw(52, 60));
  close(at(52, 63.2, 3), raw(52, 63.2, 3));
});

test('the approach reaches a skew deck without filling the ground beneath the crossing', () => {
  const drive = [{ ...street, levels: [[0, 0], [51, 1], [80, 0]] }];
  const decks = [{ kind: 'bridge', polys: [[[[51, 55], [80, 55], [80, 65], [51, 65]]]] }];
  const { raw, at } = hillside({ drive, decks, cross: 0, spike: -4 });
  close(at(51, 63), raw(51, 60));
  close(at(60, 63), raw(60, 63));
  const noDeck = hillside({ drive, cross: 0, spike: -4 });
  close(noDeck.at(51, 63), noDeck.raw(51, 63));
});

test('a longer skew cut needs a short crossing and an independent deck height at the lip', () => {
  const decks = [{ kind: 'bridge', level: 1, polys: [[[[51, 55], [80, 55], [80, 65], [51, 65]]]] }];
  const fit = (height, end = 80) => hillside({
    drive: [{ ...street, levels: [[0, 0], [51, 1], [end, 0]] }],
    decks, heights: [new Float32Array(31 * 31).fill(height - 180)], cross: 0, skew: true, spike: -4,
  });
  const { raw, at } = fit(213.12);
  close(at(51, 63), raw(51, 60));
  close(at(60, 63), raw(60, 63));
  for (const other of [fit(218), fit(NaN), fit(213.12, 100)]) close(other.at(51, 63), other.raw(51, 63));
});

test('two sunken bridge ends can recover a continuous grade, a single ramp cannot', () => {
  const box = [0, 0, 160, 160], n = 41;
  const decks = [{ kind: 'bridge', level: 1, polys: [[[[60, 66], [150, 66], [150, 94], [60, 94]]]] }];
  const ways = [75, 85].flatMap(y => [
    { width: 8, pts: [[5, y], [60, y]] },
    { width: 8, pts: [[60, y], [145, y]], bridge: true, level: 1 },
  ]);
  const raw = x => 20 + Math.max(0, Math.min(7, (60 - x) * .35));
  const hm = Float32Array.from({ length: n * n }, (_, k) => Math.min(27, 20 + (4 * (k % n) - 60) * .12));
  const before = hm.slice();
  assert.equal(recoverDeck(ways.slice(0, 2), decks, [hm], box, raw, 180), undefined);
  assert.deepEqual(hm, before);
  // The anchors 26 m and 36 m back agree even with a bad sample between them.
  const dip = x => Math.abs(x - 28) < .1 ? raw(x) - .8 : raw(x);
  close(recoverDeck(ways, decks, [hm.slice()], box, dip, 180).z, 207);
  const p = recoverDeck(ways, decks, [hm], box, raw, 180);
  assert.ok(p);
  close(approachHeight(p, 60, 75, raw(60), 180), 27);
  close(approachHeight(p, 72, 75, raw(72), 180), raw(72));
  close(heightSampler(hm, box, n, 4)(60, 75), 27);
  for (const [i, j] of [[15, 0], [15, 40], [16, 8], [31, 20]]) close(hm[i + n * j], before[i + n * j]);
});
