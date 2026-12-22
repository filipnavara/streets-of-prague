import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildTin, tinSampler } from '../src/tin.ts';
import { bankGrid, fittedHeight, steepGround } from '../src/terrain-banks.ts';
import { roadSections, withRoadSections, roadJoints, roadGrade, withRoadGrade } from '../src/road-grade.ts';
import { boxPasses, boxWalls, boxHeight, inBoxPass, overlappingRamps, sunkenJoins, motorwayClearance, tunnelTurns, landingHeight, bridgeShoulders, shortBridges, flyover, ringPlane, flyoverHeight, flyoverWall, deckEdges, recoverDeck, approachHeight, deckLandings, dividedLandings, underpassSeams, seamHeight, seamWalls, railCrossings } from '../src/deck-approach.ts';
import { bridgeAprons, buriedEdge, deckSides } from '../src/ground.ts';
import { heightSampler, withRamps } from '../src/terrain.ts';

const close = (a, b, tol = .001) => assert.ok(Math.abs(a - b) < tol, `${a} vs ${b}`);
const street = { id: 'a>b>0', u: 'a', v: 'b', width: 7, pts: [[0, 60], [120, 60]] };
const box = [0, 0, 120, 120];

function hillside({ cross = .25, drive = [street], tracks, ref = 180, spike = 0, terraces, decks, heights, skew = false, lattice = false } = {}) {
  const xy = [], h = [];
  for (const x of [0, 46, 48, 50.5, 51, 53, 56, 120]) for (const y of [0, 55, 60, 62, 62.7, 64, 68, 120]) {
    const bad = x >= (skew ? 48 : 51) && x <= 53 && y >= 62.7 && y <= 64;
    xy.push([x, y]);
    h.push([[0, 210 + .06 * x + cross * (y - 60) + (bad ? spike : 0)]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, ref, () => NaN).sample;
  const grade = roadGrade(mesh, { drive, rails: tracks, terraces, structures: decks }, bankGrid(mesh), raw, ref, heights, lattice ? raw : undefined);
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

test('a notch before the landing needs a matching deck and leaves the lower road alone', () => {
  const decks = [{ kind: 'bridge', level: 1, polys: [[[[58, 55], [80, 55], [80, 65], [58, 65]]]] }];
  const fit = h => hillside({
    drive: [{ ...street, levels: [[0, 0], [58, 1]] }],
    decks, heights: [new Float32Array(31 * 31).fill(h - 180)], cross: 0, spike: -1,
  });
  const { raw, at } = fit(213.48);
  close(at(53, 63), raw(53, 60));
  close(at(65, 63), raw(65, 63));
  const other = fit(220);
  close(other.at(53, 63), other.raw(53, 63));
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

test('a short hollow across all lanes is distinct from a valley or a crossing', () => {
  function road(width, crossing) {
    const xy = [], h = [];
    for (const x of [0, 60 - width, 60, 60 + width, 120]) for (const y of [0, 60, 120]) {
      xy.push([x, y]);
      h.push([[0, 220 + .02 * x - (x === 60 ? 1.4 : 0)]]);
    }
    const mesh = buildTin({ box, xy, h, segs: [] });
    const raw = tinSampler(mesh, 180, () => NaN).sample;
    const drive = crossing ? [street, { ...street, u: 'c', v: 'd', id: 'c>d>0', pts: [[60, 0], [60, 120]] }] : [street];
    const grade = roadGrade(mesh, { drive }, bankGrid(mesh), raw, 180);
    return withRoadGrade(raw, grade, 180);
  }
  for (const y of [58, 60, 62]) close(road(3)(60, y), 41.2, .03);
  close(road(3, true)(60, 60), 39.8);
  close(road(24)(60, 60), 39.8);
});

const span = { bridge: true, width: 7, level: 1, pts: [[10, 60], [60, 60]] };
const decks = [{ kind: 'bridge', level: 1, polys: [[[[10, 55], [60, 55], [60, 65], [10, 65]]]] }];
const onward = { width: 7, pts: [[60, 60], [100, 60]] };

test('a collapsed approach needs a compatible deck and an upper road beyond the hole', () => {
  const grid = new Float32Array(61 * 61).fill(25);
  const raw = x => 20 + 5 * Math.min(1, Math.max(0, (x - 60) / 17));
  const fit = road => deckLandings([span, onward], decks, [grid], box, road, 180);
  assert.deepEqual(fit(() => 20), []);
  const landings = fit(raw);
  assert.equal(landings.length, 1);
  const at = fittedHeight(raw, { landings, portals: [], ramps: [] }, 180);
  for (const side of [false, 0, 5]) close(at(61, 60, side), 25);
  close(at(61, 60, true), raw(61));
  close(at(61, 60, 1), raw(61));
  close(at(61, 68), raw(61));
  close(at(55, 60), raw(55));
  const track = { pts: [[65, 64.5], [65, 77]] };
  const tracks = deckLandings([span, onward], decks, [grid], box, raw, 180, [track]);
  const protectedAt = fittedHeight(raw, { landings: tracks, portals: [], ramps: [] }, 180);
  close(protectedAt(65, 60), 25);
  close(protectedAt(65, 64.5), raw(65));
});

test('a diving bridge end can recover from its span without raising the street under it', () => {
  const grid = Float32Array.from({ length: 61 * 61 }, (_, i) => 20 + Math.min(5, Math.max(0, (60 - (i % 61) * 2) / 6)));
  const before = grid.slice();
  const raw = x => x >= 60 ? 25 : 17;
  const [landing] = deckLandings([onward, { ...span, pts: [...span.pts].reverse() }], decks, [grid], box, raw, 0);
  assert.ok(landing);
  close(heightSampler(grid, box, 61, 2)(60, 60), 25);
  close(fittedHeight(raw, { landings: [landing], portals: [], ramps: [] }, 0)(48, 60), 17);
  for (const k of [0, 30, 30 * 61 + 8, 24 * 61 + 30]) close(grid[k], before[k]);
});

test('both tiles infer the same underpass only from a shared crossing and the seam heights', () => {
  const through = { width: 8, pts: [[60, 82], [60, 139]] };
  const above = { bridge: true, level: 1, width: 12, pts: [[25, 117], [95, 123]] };
  const south = [0, 0, 120, 120], north = [0, 120, 120, 240];
  const sample = (x, y) => {
    assert.equal(y, 120);
    return Math.abs(x - 60) > 6 ? 26 : 22 + .5 * (x - 60);
  };
  const [p] = underpassSeams([through, above], south, sample, 180);
  assert.ok(p);
  assert.deepEqual(underpassSeams([above, through], north, sample, 180), [p]);
  assert.deepEqual(underpassSeams([through], north, sample, 180), []);
  assert.deepEqual(underpassSeams([through, above], north, () => 20, 180), []);
  close(seamHeight(p, 64, 120, 24, 180), 20.15);
  close(seamHeight(p, 68, 120, 26, 180), 26);
  close(seamHeight(p, 60, 96, 24, 180), 24);
  const cuts = box => seamWalls(p, box).map(([ring]) => ring.filter(([, y]) => y === 120));
  assert.deepEqual(cuts(south), cuts(north));
  assert.equal(cuts(north).length, 2);
  const [x, y] = cuts(south)[0][0];
  close(seamHeight(p, x, y, 22, 180, true), 26);
  close(seamHeight(p, x, y, 22, 180, false), 20.15);
});

test('a hole over a railway needs facing rail ends, a street above and high shoulders', () => {
  const rails = [ [[60, 0], [60, 45]], [[60, 75], [60, 120]] ].map(pts => ({ kind: 'rail', pts }));
  const raw = (x, y) => Math.abs(x - 60) < 4 && Math.abs(y - 60) >= 3 ? 20 : 26;
  const landings = railCrossings([street], rails, box, raw, 180);
  assert.equal(landings.length, 1);
  const at = fittedHeight(raw, { landings, portals: [], ramps: [] }, 180);
  close(at(60, 56), 26);
  close(at(60, 56, 3), 20);
  close(at(60, 45), 20);
  close(at(60, 75), 20);
  assert.deepEqual(railCrossings([], rails, box, raw, 180), []);
  assert.deepEqual(railCrossings([street], rails.slice(1), box, raw, 180), []);
  assert.deepEqual(railCrossings([street], rails, box, (x, y) => x < 56 ? 20 : raw(x, y), 180), []);
});

test('a divided road can recover a collapsed approach on both sides of the tile edge', () => {
  const approach = { hw: 'trunk', oneway: true, width: 12, pts: [[60, 106], [60, 124]] };
  const sibling = { ...approach, pts: [[46, 125], [46, 103]] };
  const crossing = { ...approach, bridge: true, level: 1, pts: [[60, 124], [60, 136]] };
  const near = [0, 0, 120, 120], far = [0, 120, 120, 240];
  const hm = new Float32Array(61 * 61).fill(22);
  const ground = (x, y) => x < 52 || y < 110 || y > 148 ? 25 : 21;
  const a = dividedLandings([approach, sibling], [], [], near, ground, 180);
  const b = dividedLandings([crossing, sibling, approach], decks, [hm], far, ground, 180);
  assert.equal(a.length, 1);
  assert.equal(b.length, 2);
  assert.deepEqual(a[0], b[0]);
  const fit = fittedHeight(ground, { landings: b, portals: [], ramps: [] }, 180);
  close(fit(60, 120), 25);
  // A lower lane alongside the abutment must stay flat from kerb to kerb.
  for (const x of [57, 60, 63]) {
    close(fit(x, 125), 21);
    close(fit(x, 135), 21);
  }
  close(fit(60, 130), 21, .001);
  close(heightSampler(hm, far, 61, 2)(60, 130), 25);
  close(fit(60, 137), 25);
  assert.equal(dividedLandings([approach], [], [], near, ground, 180).length, 0);
  assert.equal(dividedLandings([approach, sibling], [], [], near, x => x < 52 ? 25 : 21, 180).length, 0);
  assert.equal(dividedLandings([approach, sibling], [], [], far, ground, 180).length, 0);
});

test('a narrow road profile blends back to its own span without lifting a neighbouring lane', () => {
  const fitted = withRamps(() => 20, [{ w: 4, feather: .7, pts: [[10, 0, 202], [30, 0, 204]] }], 180);
  close(fitted(20, 1.2), 23);
  close(fitted(20, 1.7), 21.5);
  close(fitted(20, 3), 20);
  close(fitted(10, 0), 20);
  close(fitted(30, 0), 20);
});

test('a short road between junctions keeps its centre and tapers the crossfall repair to both ends', () => {
  const way = { ...street, pts: [[45, 60], [75, 60]] };
  const { at, raw } = hillside({ drive: [way] });
  close(at(60, 60), raw(60, 60));
  close(at(60, 63) - at(60, 57), .24);
  for (const x of [45, 75]) close(at(x, 63), raw(x, 63));
  close(at(60, 63, 1), raw(60, 63, 1));
  assert.ok(at(50, 63) < raw(50, 63) && at(50, 63) > at(50, 60) + .12);
});

test('round a sudden change in pitch across all lanes, leaving steady slopes and crossings alone', () => {
  const xy = [], h = [];
  for (const x of [0, 60, 120]) for (const y of [0, 60, 120]) {
    xy.push([x, y]);
    h.push([[0, 200 + .35 * Math.max(0, x - 60)]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, 180, () => NaN).sample;
  const fit = rails => withRoadGrade(raw, roadGrade(mesh, { drive: [street], rails }, bankGrid(mesh), raw, 180), 180);
  const at = fit([]);
  assert.ok(at(60, 60) > 20.1 && at(60, 60) < 21);
  close(at(60, 63), at(60, 60));
  close(at(85, 60), raw(85, 60));
  close(fit([{ width: 3, pts: [[60, 0], [60, 120]] }])(60, 60), 20);
});

test('join a depressed mesh to the shared lattice only on clear ground roads', () => {
  const way = { ...street, pts: [[-20, 60], [50, 60]] };
  const tile = { drive: [way] };
  const raw = x => 20 - .78 * Math.max(0, 1 - x / 6), lattice = () => 20;
  const joints = roadJoints(tile, box, raw, lattice, 180);
  const at = fittedHeight(raw, { joints, portals: [], ramps: [] }, 180);
  for (const y of [57, 60, 63]) close(at(0, y), 20);
  close(at(0, 66), raw(0));
  close(at(0, 60, 1), raw(0));
  close(at(12, 60), raw(12));
  assert.equal(roadJoints(tile, box, raw, raw, 180), undefined);
  assert.equal(roadJoints(tile, box, () => 19.3, x => x < 5 ? 20 : 19.3, 180), undefined);
  assert.equal(roadJoints({ ...tile, rails: [{ pts: [[5, 0], [5, 120]] }] }, box, raw, lattice, 180), undefined);
  assert.equal(roadJoints({ drive: [{ ...way, bridge: true }] }, box, raw, lattice, 180), undefined);
});

test('only an isolated, level deck can carry its grade out to a jagged kerb', () => {
  const road = { ...street, width: 10, bridge: true, oneway: true, level: 1 };
  const hm = new Float32Array(61 * 61).fill(20);
  for (let i = 0; i < 61; i += 3) hm[i + 32 * 61] = 21;
  const raw = heightSampler(hm, box, 61, 2);
  const fit = (ways, ramps) => {
    const deck = { kind: 'bridge', level: 1, ramps };
    deckEdges(ways, [deck], [hm], box, 180);
    return withRamps(raw, deck.ramps, 180);
  };
  const at = fit([road]);
  close(at(60, 64), 20);
  close(at(60, 60), 20);
  close(at(0, 64), 21);
  close(raw(60, 64), 21);
  close(fit([road, { ...road, pts: [[0, 69], [120, 69]] }])(60, 64), 21);
  close(fit([road], [{ w: 2, pts: [[0, 40, 201], [120, 40, 201]] }])(60, 64), 21);
});

test('the inside of a climbing bend blends both legs without joining separate streets', () => {
  const line = [];
  for (let s = -25; s <= 25; s++) {
    line.push({ x: 60 + Math.max(0, s), y: 60 + Math.min(0, s), h: 200 + .15 * s,
      slope: 0, shoulder: 3, weight: 1, bend: Math.max(0, Math.min(1, (7 - Math.abs(s)) / 6)) });
  }
  const strip = { line, left: 3, right: 3 };
  const at = withRoadGrade(() => 10, { box, strips: [strip] }, 180);
  // Equidistant from both legs. A nearest-segment fit alone jumps 60 cm here.
  assert.ok(Math.abs(at(62.01, 58) - at(61.99, 58)) < .15);
  close(at(60, 45), 17.75);
  close(at(75, 60), 22.25);
  close(at(62, 58, 2), 10);
  const other = { ...strip, line: line.map(p => ({ ...p, x: p.x + 5, h: 250 })) };
  close(withRoadGrade(() => 10, { box, strips: [strip, other] }, 180)(62, 58), at(62, 58));
});

test('a short ridge at an edge of a climbing street leaves the centre and crossings intact', () => {
  const options = { cross: .1, spike: .4, drive: [{ ...street, pts: [[44, 60], [120, 60]] }] };
  const { raw, at } = hillside(options);
  assert.ok(raw(52, 63) - at(52, 63) > .25);
  close(at(52, 60), raw(52, 60), .03);
  const crossing = hillside({ ...options, tracks: [{ width: 3, pts: [[52, 0], [52, 120]] }] });
  close(crossing.at(52, 63), raw(52, 63));
});

test('a hillside intruding at an asymmetric kerb blends beyond both road edges', () => {
  const xy = [], h = [];
  for (const x of [0, 40, 60, 80, 120]) for (const y of [0, 54, 56, 58, 60, 61, 63, 65, 68, 120]) {
    const bank = Math.min(2.5, Math.max(0, y - 61) * .55);
    xy.push([x, y]);
    h.push([[0, 210 + .04 * x + bank - (y === 56 && x === 60 ? .45 : 0)]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, 180, () => NaN).sample;
  const lane = { ...street, oneway: true, width: 8, kerb: [2.3, 3.15] };
  const grade = rails => roadGrade(mesh, { drive: [lane], rails }, bankGrid(mesh), raw, 180);
  const fit = rails => withRoadGrade(raw, grade(rails), 180);
  assert.ok(grade([]).strips[0].line.some(p => p.verge === 1));
  const at = fit([]);
  close(at(60, 60), raw(60, 60), .02);
  assert.ok(at(60, 63) < raw(60, 60) + .15);
  assert.ok(at(60, 56) > raw(60, 56) + .2);
  close(at(60, 75), raw(60, 75));
  close(at(60, 63, 3), raw(60, 63, 3));
  close(fit([{ width: 3, pts: [[60, 0], [60, 120]] }])(60, 63), raw(60, 63));
});

test('a narrow lane keeps the same bank section on both sides of a tile boundary', () => {
  const lane = { ...street, oneway: true, width: 8, kerb: [1.5, 1.6], pts: [[0, 60], [240, 60]] };
  function tile(x0, ref, road = lane, rails = []) {
    const xy = [], h = [];
    for (const x of [x0, x0 + 60, x0 + 120]) for (const y of [0, 59, 61, 65, 120]) {
      xy.push([x - x0, y]);
      h.push([[0, 210 + .04 * x + Math.min(2, Math.max(0, y - 61) * .5)]]);
    }
    const mesh = buildTin({ box: [x0, 0, x0 + 120, 120], xy, h, segs: [] });
    const raw = tinSampler(mesh, ref, () => NaN).sample;
    const grade = roadGrade(mesh, { drive: [road], rails }, bankGrid(mesh), raw, ref);
    const at = withRoadGrade(raw, structuredClone(grade), ref);
    return (x, y) => at(x, y) + ref;
  }
  const west = tile(0, 180), east = tile(120, 200);
  for (let y = 55; y <= 70; y += .25) close(west(120, y), east(120, y));
  for (let x = 112; x <= 128; x++) close((x <= 120 ? west : east)(x, 63), 210 + .04 * x, .15);
  close(west(120, 70), 216.8);
  close(tile(0, 180, { ...lane, oneway: false })(120, 63), 215.8);
  close(tile(0, 180, lane, [{ width: 3, pts: [[0, 65], [240, 65]] }])(120, 63), 215.8);
});

test('surveyed one-way bridge kerbs fit the slab and preserve explicit approach tapers', () => {
  const way = { ...street, bridge: true, oneway: true, lanes: 1, width: 3.75, kerb: [4.4, 2.9] };
  const slab = (x, y) => y >= 55 && y <= 64;
  assert.deepEqual(deckSides(way, [], slab), [[4.4, 2.9], [4.4, 2.9]]);
  const nominal = [[1.875, 1.875], [1.875, 1.875]];
  assert.deepEqual(deckSides(way, [], (x, y) => y > 56), nominal);
  assert.deepEqual(deckSides({ ...way, kerb: [4.4, null] }, [], slab), nominal);
  assert.deepEqual(deckSides({ ...way, oneway: false }, [], slab), nominal);
  const deck = [[0, 60, 2, 2], [120, 60, 3, 2]];
  assert.deepEqual(deckSides({ ...way, deck }, [], slab), [[2, 2], [3, 2]]);
});

test('a tilted deck end needs a sound landing and a level continuation', () => {
  const road = { ...street, pts: [[30, 60], [90, 60]], width: 3.75, kerb: [4, 3], bridge: true, oneway: true, level: 1 };
  const hm = new Float32Array(61 * 61).fill(20);
  hm[15 + 29 * 61] = 19;
  const raw = heightSampler(hm, box, 61, 2);
  const fit = (ground, ways = [road]) => {
    const deck = { kind: 'bridge', level: 1 };
    deckEdges(ways, [deck], [hm], box, 180, ground);
    return withRamps(raw, deck.ramps, 180);
  };
  close(fit(() => 20)(30, 58), 20);
  close(fit(() => 14)(30, 58), 19);
  close(fit(() => 20, [road, { ...road, pts: [[30, 56], [90, 56]] }])(30, 58), 19);
  close(raw(30, 58), 19);
  hm[19 + 29 * 61] = 19;
  close(fit(() => 20)(30, 58), 19);
});

test('shared edge roll uses independent elevation evidence on both tiles', () => {
  const road = { ...street, pts: [[0, 60], [240, 60]] };
  function tile(x0, ref, coarse, rails = []) {
    const xy = [], h = [];
    for (const x of [0, 120]) for (const y of [0, 120]) {
      xy.push([x, y]);
      h.push([[0, 200 + .03 * (x + x0) + .21 * (y - 60)]]);
    }
    const mesh = buildTin({ box: [x0, 0, x0 + 120, 120], xy, h, segs: [] });
    const raw = tinSampler(mesh, ref, () => NaN).sample;
    const fit = roadGrade(mesh, { drive: [road], rails }, bankGrid(mesh), raw, ref, undefined, coarse ?? raw);
    const at = withRoadGrade(raw, structuredClone(fit), ref);
    return (x, y) => at(x, y) + ref;
  }
  const flat = x => 200 + .03 * x;
  const west = tile(0, 180, flat), east = tile(120, 200, flat);
  for (let y = 52; y <= 68; y += .25) close(west(120, y), east(120, y));
  close(west(120, 63), flat(120) + .12);
  close(tile(0, 180)(120, 63), flat(120) + .63);
  close(tile(0, 180, flat, [{ pts: [[0, 65], [240, 65]] }])(120, 63), flat(120) + .63);
});

test('a downhill fork keeps the shared node and reduces roll on the upper branch', () => {
  const upper = { ...street, width: 4, oneway: true, pts: [[40, 60], [80, 60]] };
  const lower = { ...upper, id: 'a>c>0', v: 'c', pts: [[40, 60], [50, 52]] };
  const { at, raw } = hillside({ drive: [upper, lower], cross: .25 });
  close(at(40, 60), raw(40, 60));
  assert.ok(Math.abs(at(46, 61) - at(46, 59)) < .2);
  // The uphill kerb and the next two metres of pavement should rise together.
  for (let y = 62; y < 64; y += .25) assert.ok(Math.abs(at(46, y + .25) - at(46, y)) < .04);
  close(at(46, 68), raw(46, 68));
  close(at(50, 52), raw(50, 52));
});

test('a short ridge between two banks blends outside the narrow kerbs', () => {
  const xy = [], h = [];
  for (const x of [0, 47, 48, 49, 50, 120]) for (const y of [0, 56, 57, 59, 60, 60.4, 61.35, 63, 64, 120]) {
    const bank = Math.abs(y - 60) >= 3 ? 1.5 : x === 48 && y === 61.35 ? .4 : 0;
    xy.push([x, y]);
    h.push([[0, 200 + x * .06 + bank]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, 180, () => NaN).sample;
  const lane = { ...street, pts: [[30, 60], [110, 60]], width: 8, kerb: [1.6, 2] };
  const grade = roadGrade(mesh, { drive: [lane] }, bankGrid(mesh), raw, 180);
  const at = withRoadGrade(raw, grade, 180);
  close(at(48, 60), raw(48, 60), .02);
  for (const y of [57, 63]) assert.ok(at(48, y) - at(48, 60) < .35);
  close(at(48, 73), raw(48, 73));
});

test('a broad bank below a bridge needs independent evidence of a flatter road', () => {
  const xy = [], h = [];
  for (const x of [0, 120]) for (const y of [0, 120]) {
    xy.push([x, y]);
    h.push([[0, 200 + .03 * x + .24 * (y - 60)]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, 180, () => NaN).sample;
  const structures = [{ kind: 'bridge', polys: [[[[0, 0], [120, 0], [120, 120], [0, 120]]]] }];
  const fit = lattice => withRoadGrade(raw, roadGrade(mesh, { drive: [{ ...street, pts: [[30, 60], [110, 60]] }], structures }, bankGrid(mesh), raw, 180, undefined, lattice), 180);
  const roll = at => at(45, 62) - at(45, 58);
  assert.ok(roll(fit(raw)) > .45);
  assert.ok(roll(fit(x => 20 + .03 * x)) < .25);
});

test('a closed ring between spans stays above the crossing road and joins both decks', () => {
  const point = i => [60 + 8 * Math.cos(i * Math.PI / 3), 60 + 8 * Math.sin(i * Math.PI / 3)];
  const link = (a, b) => ({ oneway: true, pts: [a, b] });
  const ring = Array.from({ length: 6 }, (_, i) => ({ oneway: true, pts: [point(i), point(i + .5), point(i + 1)] }));
  const stub = [60, 45], join = [60, 37], split = [30, 60];
  const crossing = { width: 7, pts: [[0, 40], [120, 40]] };
  const ways = [
    ...ring, link(stub, point(5)), link(point(4), stub), link(point(3), split), link(split, point(2)),
    { width: 7, pts: [split, [-40, 60]] },
    { bridge: true, level: 1, pts: [stub, join] },
    { bridge: true, level: 1, pts: [[60, 75], [60, 115]] },
    { bridge: true, level: 2, pts: [join, [60, 0]] },
  ];
  const ramp = { w: 7, pts: [[...join, 207], [...stub, 200]] };
  const spans = [
    { level: 1, kind: 'bridge', ramps: [ramp], polys: [[[[56, 37], [64, 37], [64, 45], [56, 45]]]] },
    { level: 2, kind: 'bridge', polys: [[[[54, 0], [66, 0], [66, 52], [54, 52]]]] },
  ];
  const grids = [28, 27].map(z => new Float32Array(61 * 61).fill(z));
  const read = (x, y) => y >= 75 ? 28 : y <= 45 ? 20 : 26;
  const fit = (roads, decks = spans) => flyover(roads, decks, grids, box, read, 180, [{ pts: [[0, 80], [120, 80]] }]);
  assert.equal(fit(ways), undefined);
  assert.equal(fit([...ways.slice(1), crossing]), undefined);
  assert.equal(fit([...ways, crossing], spans.slice(0, 1)), undefined);
  assert.equal(ramp.pts[1][2], 200);
  // The builder can remove the duplicated footprint and move its
  // connector to the onward level. Neither change on its own suffices.
  const cleaned = structuredClone(spans);
  cleaned[0].polys = [];
  assert.equal(fit([...ways, crossing], cleaned), undefined);
  const merged = ways.map(w => w.pts[0] === stub && w.bridge ? {...w, level: 2} : w);
  const restored = fit([...merged, crossing], cleaned);
  assert.equal(restored.overlap, -1);
  assert.equal(ringPlane(restored, x => x < 60 ? NaN : 28, 180), undefined);
  assert.equal(ringPlane(restored, x => x < 60 ? 26.5 : 28, 180), undefined);
  const plane = (x, y) => 28 + .02*(x-60) - .01*(y-60);
  restored.centre = ringPlane(restored, plane, 180);
  close(flyoverHeight(restored, 61, 62, 20, 180), plane(61,62));
  close(flyoverHeight(restored, 60, 40, 20, 180), 20);
  const p = fit([...ways, crossing]);
  assert.ok(p);
  close(p.radius, 8);
  close(flyoverHeight(p, 60, 60, 20, 180), 27.5);
  close(flyoverHeight(p, 60, 40, 20, 180), 20);
  close(flyoverHeight(p, 60, 80, 19, 180), 19);
  const y = flyoverWall(p)[0][0][0][1];
  close(flyoverHeight(p, 60, y, 20, 180, false), 20);
  close(flyoverHeight(p, 60, y, 20, 180, true), 27, .02);
  close(ramp.pts[1][2], 207);
  close(heightSampler(grids[1], box, 61, 2)(60, 45), 27);
  close(heightSampler(grids[0], box, 61, 2)(60, 75), 28);
});

test('a short flat slab follows a continuous hillside and leaves a real underpass open', () => {
  const ways = [
    { ...street, pts: [[0, 60], [50, 60]] },
    { ...street, pts: [[50, 60], [68, 60]], bridge: true, level: 1 },
    { ...street, pts: [[68, 60], [120, 60]] },
  ];
  const deck = { kind: 'bridge', level: 1 };
  const grid = new Float32Array(61 * 61).fill(28);
  const hill = (x, y) => 28 + .18 * (x - 68) + .1 * (y - 60);
  const fit = (roads, raw = hill) => shortBridges(roads, [deck], [grid], box, raw, 180);
  assert.deepEqual(fit(ways.slice(0, 2)), []);
  assert.deepEqual(fit([...ways, { width: 5, pts: [[59, 0], [59, 120]] }]), []);
  assert.deepEqual(fit(ways, (x, y) => hill(x, y) - (x > 53 && x < 65 ? 5 : 0)), []);
  assert.equal(deck.ramps, undefined);
  const ends = fit(ways);
  assert.equal(ends.length, 2);
  const ride = withRamps(heightSampler(grid, box, 61, 2), deck.ramps, 180);
  for (const p of ends) for (const y of [57, 60, 63])
    close(ride(p.x, y), landingHeight(p, p.x, y, hill(p.x, y), 180));
  close(ride(59, 60), hill(59, 60));
});

test('residual crossfall follows the climb without moving water, another level or the tile edge', () => {
  const raw = (x, y) => 30 + .03 * x + .24 * (y - 60);
  const fit = edge => roadSections({ drive: [edge] }, box, raw, 180);
  const sections = fit(street);
  const at = withRoadSections(raw, structuredClone(sections), box, 180);
  assert.ok(at(60, 62) - at(60, 58) < .6);
  close(at(65, 60) - at(55, 60), .3);
  close(at(60, 62, true), raw(60, 62));
  close(at(60, 62, 1), raw(60, 62));
  close(at(0, 62), raw(0, 62));
  assert.equal(fit({ ...street, level: 1, bridge: true }), undefined);
  assert.equal(fit({ ...street, levels: [[0, -1]] }), undefined);
  assert.equal(roadSections({ drive: [street] }, box, x => x * .1, 180), undefined);
});

const joinDeck = { kind: 'bridge', level: 1, polys: [[[[0, 40], [120, 40], [120, 80], [0, 80]]]] };
const gridAt = fn => Float32Array.from({ length: 61 * 61 }, (_, i) => fn(i % 61 * 2, Math.floor(i / 61) * 2));

test('a sunken joint requires both shoulders on a through route', () => {
  const a = { ...street, bridge: true, level: 1, pts: [[20, 60], [60, 60]] };
  const b = { ...a, pts: [[60, 60], [100, 60]] };
  const grid = gridAt(x => 25 + Math.min(5, Math.abs(x - 60) / 4));
  const repair = (other, heights = grid) => {
    const deck = structuredClone(joinDeck);
    sunkenJoins([a, other], [deck], [heights], box, () => 25, 180);
    return deck.ramps;
  };
  assert.equal(repair({ ...b, level: 2 }), undefined);
  assert.equal(repair({ ...b, pts: [[60, 60], [60, 100]] }), undefined);
  assert.equal(repair(b, gridAt(x => x > 60 ? 25 : 25 + Math.min(5, (60 - x) / 4))), undefined);
  const ride = withRamps(heightSampler(grid, box, 61, 2), repair(b), 180);
  close(ride(60, 60), 30);
  close(ride(60, 62), 30);
  close(ride(60, 80), 25);
});

test('a second slab along both merging ramps can support the road only when it carries no other route', () => {
  const link = { ...street, hw: 'motorway_link', bridge: true, level: 1 };
  const ways = [50, 70].map(y => ({ ...link, pts: [[10, y], [60, 60]] }));
  ways.push({ ...link, pts: [[60, 60], [80, 60]] });
  const upper = gridAt(() => 30), lower = gridAt(x => x < 50 ? 25 : 30);
  const other = { ...joinDeck, level: 3 };
  overlappingRamps([...ways, { ...link, level: 3 }], [joinDeck, other], [upper, lower], box, 180);
  assert.equal(other.ramps, undefined);
  overlappingRamps(ways, [joinDeck, other], [upper, lower], box, 180);
  const h = withRamps(heightSampler(lower, box, 61, 2), other.ramps, 180);
  close(h(30, 54), 29.82);
  close(h(30, 66), 29.82);
  close(h(30, 30), 25);
});

test('motorway clearance agrees across tiles and leaves an adequate span alone', () => {
  const crossing = { hw: 'motorway', width: 10, pts: [[115, 10], [125, 110]] };
  const bridge = { ...street, level: 1, bridge: true, pts: [[70, 60], [170, 60]] };
  const run = (bounds, z) => {
    const heights = gridAt(() => z);
    motorwayClearance([bridge, crossing], [joinDeck], [heights], bounds, () => 20);
    return heightSampler(heights, bounds, 61, 2);
  };
  const left = run(box, 22), right = run([120, 0, 240, 120], 22);
  close(left(120, 60), right(120, 60));
  close(left(120, 60), 25.5);
  close(left(70, 60), 22);
  close(run(box, 26)(120, 60), 26);
});

test('a tunnel mouth widens only over a continuous floor', () => {
  const way = { tunnel: true, level: -1, width: 8, pts: [[40, 55], [40, 60], [90, 60]] };
  const ring = [[35, 62], [49, 62], [49, 66], [100, 66], [100, 54], [35, 54]];
  const tunnel = { kind: 'tunnel', level: -1, polys: [[ring]] };
  tunnelTurns([way], [tunnel], [gridAt((x, y) => y)], box);
  assert.deepEqual(ring[1], [49, 62]);
  tunnelTurns([way], [tunnel], [gridAt(() => 25)], box);
  assert.deepEqual(ring[1], [44, 64.3]);
});

test('opposing approaches share a datum where a single slab crosses two tiles', () => {
  const edges = [
    { ...street, oneway: true, pts: [[110, 56], [135, 56]] },
    { ...street, oneway: true, pts: [[135, 64], [110, 64]] },
  ];
  const ground = (x, y) => y < 60 ? 28.5 : 30;
  for (const bounds of [box, [120, 0, 240, 120]]) {
    const deck = { ...joinDeck, polys: [[[[80, 45], [140, 45], [140, 75], [80, 75]]]] };
    const grid = gridAt((x, y) => y < 60 ? 26 : 30);
    const fit = roads => sunkenJoins(roads, [deck], [grid], bounds, ground, 180);
    assert.deepEqual(fit(edges.slice(0, 1)), []);
    assert.deepEqual(fit([edges[0], { ...edges[1], level: 2 }]), []);
    const [landing] = fit(edges);
    const ride = withRamps(heightSampler(grid, bounds, 61, 2), deck.ramps, 180);
    close(ride(120, 56), 30);
    close(landingHeight(landing, 120, 56, 28.5, 180), 30);
    close(landingHeight(landing, 120, 75, 12, 180), 12);
  }
});

test('a sunken road can follow the old grid under a bridge without lowering a rising approach', () => {
  const road = { ...street, pts: [[30, 60], [90, 60]] };
  const raw = x => x >= 48 && x <= 72 ? 26 : 20;
  const tile = { drive: [road], structures: [joinDeck] };
  const at = grid => withRoadSections(raw, roadSections(tile, box, raw, 180, grid), box, 180);
  close(at(() => 20)(60, 60), 20);
  close(at(raw)(60, 60), 26);
  close(at(() => 20)(60, 74), 26);
});

test('bridge asphalt fills an uncovered approach only on the same road level', () => {
  const boxAt = (a, b) => [[[ [a, 56], [a, 64], [b, 64], [b, 56] ]]];
  const roads = { bridge: boxAt(38, 82), road: boxAt(0, 39) };
  const raised = { ...street, bridge: true, level: 1, pts: [[40, 60], [80, 60]] };
  const approach = { ...street, pts: [[0, 60], [40, 60]] };
  const fit = (z, links = [approach]) => bridgeAprons(roads, [raised], links, () => z, () => 10, x => x >= 40 && x <= 80);
  const patches = fit(10);
  assert.equal(patches.length, 1);
  assert.deepEqual(patches[0][0].map(([x]) => x).sort(), [37, 37, 41, 41]);
  assert.deepEqual(fit(5), []);
  assert.deepEqual(fit(10, []), []);
  roads.road = boxAt(0, 40);
  assert.deepEqual(fit(10), []);
});

test('flush approaches hide the end face but falling banks and gaps still close the slab', () => {
  const buried = ground => buriedEdge([0, 0], [4, 0], 10, 10, 0, 1, ground);
  assert.equal(buried(() => 10), true);
  assert.equal(buried((x, y) => 10 - y), false);
  assert.equal(buried(x => x === 2 ? 9 : 10), false);
});

test('two tiles share the crossfall repair while the road keeps climbing', () => {
  const way = { ...street, pts: [[0, 60], [240, 60]] };
  function tile(x0, ref, cross, rails = [], route = way) {
    const box = [x0, 0, x0 + 120, 120];
    const xy = [], h = [];
    const elevation = (x, y) => 210 + .07 * x + cross * (y - 60);
    for (const x of [0, 60, 120]) for (const y of [0, 55, 60, 65, 120]) {
      xy.push([x, y]);
      h.push([[0, elevation(x + x0, y)]]);
    }
    const mesh = buildTin({ box, xy, h, segs: [] });
    const grid = (x, y) => elevation(x, y) - ref;
    const raw = tinSampler(mesh, ref, grid).sample;
    const grade = roadGrade(mesh, { drive: [route], rails }, bankGrid(mesh), raw, ref, undefined, grid);
    const at = withRoadGrade(raw, structuredClone(grade), ref);
    return (x, y) => at(x, y) + ref;
  }
  for (const slope of [-.35, .35]) {
    const west = tile(0, 180, slope), east = tile(120, 200, slope);
    for (let y = 52; y <= 68; y += .25) close(west(120, y), east(120, y));
    assert.ok(Math.abs(west(120, 62) - west(120, 58)) < .48);
    close(east(125, 60) - west(115, 60), .7, .01);
    close(east(120, 68), 218.4 + slope * 8);
  }
  close(tile(0, 180, .06)(120, 62), 218.52);
  close(tile(0, 180, .35, [{ pts: [[0, 65], [240, 65]] }])(120, 62), 219.1);
  close(tile(0, 180, .35, [], { ...way, levels: [[0, 1]] })(120, 62), 219.1);
});

test('a hillside approach levels before the bend while the shared junction stays fixed', () => {
  const way = { ...street, pts: [[20, 60], [100, 60]] };
  const reverse = { ...way, id: 'b>a>0', u: 'b', v: 'a', pts: way.pts.slice().reverse() };
  const joining = { u: 'a', v: 'c', width: 6, pts: [[20, 60], [20, 25]] };
  const fit = (road, options = {}) => hillside({ cross: .35, drive: [road, joining], lattice: true, ...options });
  for (const road of [way, reverse]) {
    const { at, raw } = fit(road);
    close(at(20, 62), raw(20, 62));
    close(at(40, 60) - at(20, 60), 1.2);
    assert.ok(at(40, 62) - at(40, 58) < .3);
    const track = { width: 3, pts: [[29, 0], [29, 120]] };
    for (const options of [{ tracks: [track] }, { drive: [road, joining, track] },
      { decks: [{ kind: 'bridge', polys: [[[[26, 56], [32, 56], [32, 64], [26, 64]]]] }] }]) {
      const other = fit(road, options).at;
      const original = fit(road, { ...options, lattice: false }).at;
      close(other(40, 62), original(40, 62));
      close(other(40, 58), original(40, 58));
    }
  }
});

test('only the fitted shoulder needs extra bend checks on a flat mesh', () => {
  const mesh = buildTin({ box: [200, -60, 320, 60], xy: [[0, 0], [120, 0], [0, 120], [120, 120]],
    h: Array.from({ length: 4 }, () => [[0, 200]]), segs: [] });
  const point = { x: 255, y: 0, weight: 1, shoulder: 4 };
  const grade = { strips: [{ left: 3, right: 3, line: [point, { ...point, x: 300, weight: 0 }] }] };
  assert.equal(steepGround(mesh), null);
  const cells = steepGround(mesh, grade);
  assert.equal(cells.near(255, -6), true);
  assert.equal(cells.near(255, 7), true);
  assert.equal(cells.near(255, 20), false);
  assert.equal(cells.near(300, 0), false);
});

test('a short tunnel under a separate deck keeps its fitted walls when the walker enters', () => {
  const way = { tunnel: true, level: -2, width: 8, pts: [[40, 60], [80, 60]] };
  const reverse = { ...way, pts: [...way.pts].reverse() };
  const rect = (a, b) => [[[[a, 54], [b, 54], [b, 66], [a, 66]]]];
  const tunnel = { kind: 'tunnel', level: -2, polys: rect(40, 80) };
  const bridge = { kind: 'bridge', level: 1, polys: rect(44, 76) };
  const grid = h => new Float32Array(61 * 61).fill(h);
  const raw = (_, y) => Math.abs(y - 60) > 3 ? 25 : 20.5;
  const fit = (above = bridge, ground = raw, h = 26) =>
    boxPasses([way, reverse], [tunnel, above], [grid(20), grid(h)], box, ground, 180);
  const passes = fit(), p = passes[0];
  assert.equal(passes.length, 1);
  assert.equal(boxWalls(p).length, 2);
  close(boxHeight(p, 60, 64, 25, 180), 20);
  close(boxHeight(p, 60, 60 + p.half, 25, 180, true), 26);
  close(boxHeight(p, 60, 60 + p.half, 25, 180, false), 20);
  close(boxHeight(p, 40, 64, 25, 180), 25);
  close(boxHeight(p, 60, 68, 25, 180), 25);
  const continuation = { pts: [[80, 60], [110, 60]] };
  const [joined] = boxPasses([way, continuation], [tunnel, bridge], [grid(20), grid(26)], box, raw, 180);
  close(boxHeight(joined, 80, 64, 25, 180), 20);
  close(boxHeight(joined, 88, 64, 25, 180), 25);
  assert.ok(inBoxPass(p, 60, 60, -2));
  assert.ok(!inBoxPass(p, 60, 60, -1));
  assert.ok(!inBoxPass(p, 82, 60, -2));
  assert.deepEqual(fit({ ...bridge, polys: rect(44, 50) }), []);
  assert.deepEqual(fit(bridge, () => 20), []);
  assert.deepEqual(fit(bridge, () => 26), []);
  assert.deepEqual(fit(bridge, raw, 22), []);
});

test('a skew partial bridge supports the uncovered kerb but leaves the channel open', () => {
  const way = { ...street, levels: [[0, 0], [40, 1], [70, 0]] };
  const deck = { kind: 'bridge', level: 1, polys: [[[[43, 55], [70, 55], [70, 65], [37, 65]]]] };
  const ground = (x, y) => x > 45 && x < 65 ? 14 : x >= 38 && x < 45 && y < 59 ? 18 : 20;
  const fit = (road, raw) => bridgeShoulders([road], [deck], [gridAt(() => 20)], box, raw, 180);
  const [p] = fit(way, ground);
  close(landingHeight(p, 41, 57, 18, 180), 20);
  close(landingHeight(p, 46, 57, 14, 180), 14);
  close(landingHeight(p, 41, 50, 15, 180), 15);
  assert.deepEqual(fit(way, () => 14), []);
  assert.deepEqual(fit(way, (x, y) => y < 59 ? 13 : 20), []);
  assert.deepEqual(fit({ ...way, levels: [[0, 0], [40, -1]] }, ground), []);
});

test('a hollow needs a straight, level continuation beyond the bridge', () => {
  const deck = { kind: 'bridge', level: 1, polys: [[[[40, 55], [80, 55], [80, 65], [40, 65]]]] };
  const span = { ...street, bridge: true, level: 1, pts: [[40, 60], [80, 60]] };
  const road = { ...street, pts: [[80, 60], [115, 60]] };
  const ground = x => x >= 86 && x <= 96 ? 19 : 20;
  const fit = ways => bridgeShoulders(ways, [deck], [gridAt(() => 20)], box, ground, 180);
  assert.deepEqual(fit([span]), []);
  assert.deepEqual(fit([span, { ...road, pts: [[80, 60], [80, 105]] }]), []);
  const [p] = fit([span, road]);
  close(landingHeight(p, 90, 60, 19, 180), 20);
  close(landingHeight(p, 90, 60, 21, 180), 21);
});

test('staggered tram landings share support without filling the underpass', () => {
  const deck = { kind: 'bridge', level: 1, polys: [[[[40, 55], [80, 55], [80, 65], [40, 65]]]] };
  const tracks = [59, 62].map((y, i) => ({ level: 1, pts: [[40, y], [80 - i*4, y]] }));
  const rails = tracks.map(({ pts }) => ({ kind: 'tram', pts: [pts[1], [115, pts[1][1]]] }));
  const raw = x => x < 84 ? 17 : 20;
  const fit = lines => bridgeShoulders([], [deck], [gridAt(() => 20)], box, raw, 180, [], tracks, lines);
  assert.deepEqual(fit([]), []);
  const landings = fit(rails);
  assert.equal(landings.length, 2);
  for (const order of [landings, [...landings].reverse()]) {
    const read = fittedHeight(raw, { landings: order, portals: [], ramps: [] }, 180);
    close(read(80, 62), 20);
    close(read(60, 62), 17);
  }
});

test('a sunken parallel pavement meets its approach without moving the tile seam', () => {
  const deck = { kind: 'bridge', level: 1, polys: [[[[40, 55], [80, 55], [80, 67], [40, 67]]]] };
  const span = { ...street, bridge: true, level: 1, pts: [[40, 60], [80, 60]] };
  const road = { ...street, pts: [[80, 60], [115, 60]] };
  const walk = { ...span, hw: 'footway', pts: [[40, 66], [82, 66]] };
  const grid = gridAt((x, y) => y >= 64 ? 19 : 20);
  const raw = x => x >= 86 && x <= 96 ? 19 : 20;
  const landings = bridgeShoulders([span, road], [deck], [grid], box, raw, 180, [walk]);
  const top = heightSampler(grid, box, 61, 2);
  const ground = fittedHeight(raw, { landings, portals: [], ramps: [] }, 180);
  close(top(82, 66), 20);
  close(ground(90, 66), 20);
  close(top(82, 120), 19);
  close(top(40, 66), 19);
});

test('a surveyed tram cut can land inside a continuous track but not across another line', () => {
  const deck = { kind: 'bridge', level: 1, polys: [[[[40, 55], [80, 55], [80, 65], [40, 65]]]] };
  const tracks = [{ level: 1, cut: true, pts: [[40, 60], [80, 60]] }];
  const raw = x => Math.abs(x - 80) < 3 ? 18.8 : 20;
  const fit = pts => bridgeShoulders([], [deck], [gridAt(() => 20)], box, raw, 180,
    [], tracks, [{ kind: 'tram', pts }]);
  assert.deepEqual(fit([[80, 20], [80, 90]]), []);
  const [landing] = fit([[20, 60], [82, 60], [110, 60]]);
  close(landingHeight(landing, 80, 60, 18.8, 180), 20);
  close(landingHeight(landing, 75, 60, 15, 180), 15);
});

test('bridge landing spans the kerbs, tapers along the road and leaves the lower street alone', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const profile = [
    [0, 5, 0, 0, 21000, 0, 4, 0, 21000, 0, 100, 100, 1.2],
    [0, 5, 4, 0, 21000, 0, 14, 0, 21000, 0, 100, 0, 1.2],
  ];
  const sample = withMagistrala((x, y) => y < -3 ? 22 : 29.6, profile, 0, 180);
  close(sample(3, 5.5), 30);
  close(sample(3, -4), 22);
  close(sample(9, 0), 29.8);
  close(sample(14, 0), 29.6);
  close(sample(2, 0, 1), 29.6);
  close(withMagistrala(() => 22, profile, 2, 180)(2, 0), 22);
});

test('a fitted exit peels away from the shared deck without inheriting the street below', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const deck = [3, 10, 0, 0, 20400, 0, 20, 0, 20400, 0];
  const exit = [3, 3, 0, 0, 20300, 0, 20, 0, 20300, 0, 0, 100, 4, true];
  for (const parts of [[deck, exit], [exit, deck]]) {
    const sample = withMagistrala(() => 17, parts, 3, 180);
    close(sample(0, 0), 24);
    close(sample(10, 0), 23.5);
    close(sample(20, 0), 23);
    close(sample(20, 7), 24);
    close(withMagistrala(() => 17, parts, 0, 180)(10, 0), 17);
  }
});

test('a portal above another street cannot veto that street or lift it', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const street = [0, 3, 0, 0, 19600, 0, 20, 0, 19600, 0, 100, 100];
  const portal = [0, 4, 10, -5, 20300, 0, 10, 5, 20300, 0, 100, 100, 2];
  for (const parts of [[street, portal], [portal, street]]) {
    close(withMagistrala(() => 15.5, parts, 0, 180)(10, 0), 16);
  }
});

test('a shifted approach carries its outside wheel to the slab without raising the street below', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  for (const sign of [-1, 1]) {
    const side = sign === 1 ? 0 : 1;
    const road = [0, 8, 0, 0, 20600, 0, 10, 0, 20600, 0, 100, 100, null, false, false, 1, [5.75, 5.75]];
    const approach = [...road, false, [side, 7.75]];
    const grade = part => withMagistrala(() => 20, [part], 0, 180, x => x >= 5);
    const before = grade(road), after = grade(approach);
    const flared = grade([...road, false, [side, 7.75, 7]]);
    close(flared(4.99, 6.75 * sign), 26);
    close(flared(5, 6.75 * sign), 20);
    close(flared(4, 8 * sign), 20);
    for (const lateral of [6.75, 7, 7.5]) {
      const y = -sign * lateral;
      close(before(4, y), 20);
      close(after(4.99, y), 26);
      close(after(5, y), before(5, y));
      close(after(4, -y), before(4, -y));
    }
  }
});

test('overlapping abutment and quay planes retain both levels and cover a recessed bank', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const approach = [0, 4, -6, 0, 20000, 0, 0, 0, 20000, 0, 100, 100];
  const landing = [0, 4, 0, 0, 20000, 0, 6, 0, 20000, 0, 100, 100, 10, false, true];
  const quay = [0, 4, 3, -6, 19400, 0, 3, 6, 19400, 0, 100, 100];
  for (const parts of [[approach, landing, quay], [quay, landing, approach]]) {
    const read = withMagistrala(x => x < -1 ? 20 : 14, parts, 0, 180, x => x >= 0);
    close(read(-1.5, 0), 20);
    close(read(-0.2, 0), 20);
    close(read(0.5, 0), 14);
    close(read(3, 0), 14);
    close(read(-0.2, 0, 1), 14);
  }
});

test('a tunnel roof uses its own height gate even in a tile with bridges', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const roof = [0, 5, 0, 0, 20600, 0, 10, 0, 20600, 0, 100, 100, 10];
  const road = [0, 3, 0, 4, 20000, 0, 10, 4, 20000, 0, 100, 100];
  const read = withMagistrala(() => 22, [roof, road], 0, 180, () => false);
  assert.ok(read(5, 0) > 25);
});

function fittedArm(angle, grade, half, roll, level, apron = false) {
  const station = i => [2*i*Math.cos(angle), 2*i*Math.sin(angle), 20000 + grade*2*i, roll*Math.min(i, 2)];
  return Array.from({length: 6}, (_, i) =>
    [level, half, ...station(i), ...station(i+1), 100, 100, ...(apron ? [10, false, true] : [])]);
}

function checkWheelLine(heights) {
  for (let i = 1; i < heights.length - 1; i++) {
    assert.ok(Math.abs(heights[i-1] - 2*heights[i] + heights[i+1]) < .025);
  }
}

test('outside wheel line across a banked bend agrees on the deck and projected approach', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const surface = level => withMagistrala(() => 20, [
    ...fittedArm(0, 6, 8, 17, level, !level),
    ...fittedArm(Math.PI + .15, -6, 8, -17, level),
  ], level, 180);
  const approach = surface(0), deck = surface(1);
  checkWheelLine(Array.from({length: 17}, (_, i) => {
    const x = .5*i - 4;
    close(approach(x, 6), deck(x, 6), 1e-6);
    return deck(x, 6);
  }));
});

test('grade of a narrow uphill branch eases out across the wider through road', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const fork = withMagistrala(() => 20, [
    ...fittedArm(0, 0, 5, 0, 0),
    ...fittedArm(.85, 5, 2, 0, 0),
  ], 0, 180);
  checkWheelLine(Array.from({length: 20}, (_, i) => fork(.5*i, 3)));
});

test('the projected approach cannot extend a deck-height lip past its end', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const approach = withMagistrala(() => 19, fittedArm(0, 0, 5, 0, 0, true), 0, 180);
  close(approach(12, 0), 20);
  close(approach(13, 0), 19.5);
  close(approach(14, 0), 19);
});

test('fork confidence affects competing planes without exposing raw ground', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const main = [0, 4, -5, 0, 20000, 0, 5, 0, 20000, 0, 100, 100];
  const arm = [0, 4, 0, -5, 19950, 0, 0, 5, 19950, 0, 100, 100, null, false, false, .25];
  const read = parts => withMagistrala(() => 11, parts, 0, 180)(0, 0);
  close(read([arm]), 19.5);
  close(read([main, arm]), 19.9);
  close(read([arm, main]), 19.9);
  close(read([main, arm.slice(0, 12)]), 19.75);
});

test('a measured lower lane eases out an overlapping projected bridge before three metres', async () => {
  const { withMagistrala } = await import('../src/magistrala.ts');
  const street = [0, 4, 0, -5, 19400, 0, 0, 5, 19400, 0, 100, 100];
  const landing = [0, 4, -5, 0, 19640, 0, 5, 0, 19760, 0, 100, 100, 10, false, true];
  for (const parts of [[street,landing],[landing,street]]) {
    const sample = withMagistrala(() => 14.15, parts, 0, 180, () => true);
    for (let i=-40; i<=40; i++) {
      const x = i/10;
      assert.ok(Math.abs(sample(x,0)-sample(x-.1,0)) < .1);
    }
    close(sample(.1,0),14);
    close(sample(0,0,1),14.15);
  }
});
