import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deckEnds, withDeckEnds, pathLandings, landingCrossers, withLandings, landingCanopy } from '../src/map/pathBridges.ts';
import { stepEdges, stampEdges, parapetArrays } from '../src/stepEdges.ts';

const rect = (x, y, u, v) => [[[x, y], [u, y], [u, v], [x, v]]];
const box = [0, 0, 50, 50], pad = { label: 2, h: 205, polys: [rect(16, 22, 22, 28)] };
const path = { id: 1, pts: [[20, 25], [45, 25]], level: 1, hw: 'cycleway', ends: [0] };
const deck = { polys: [rect(20, 23, 45, 27)], height: () => 25, level: 1 };
const ground = (x, y, side) => side === 2 || (side === undefined && x >= 16 && x < 22) ? 25 : x < 16 ? 24.7 : 20;
const fits = pathLandings([path], [deck], [pad], ground, box, 180);

test('only a measured bank at the deck height opens a wide shared landing', () => {
  const shared = { ...deck, polys: [rect(20, 23, 45, 37)] };
  const bank = x => 25 - Math.min(3, Math.max(0, x - 17.6));
  const at = h => pathLandings([{ ...path, surveyedEnds: [[0, h]] }], [shared], [], bank, box, 180);
  assert.equal(at(203).length, 0);
  assert.equal(at(205).length, 1);
  const fit = withLandings(bank, at(205));
  assert.equal(fit(19.9, 25), 25);
  assert.equal(fit(21, 25), bank(21));
  assert.equal(fit(19.9, 30), bank(19.9));
  const lower = pathLandings([{ ...path, surveyedEnds: [[0, 205]] }], [shared], [], () => 19, box, 180);
  assert.equal(lower.length, 0);
});

test('the opening follows the deck across a wider pad and keeps its side guards solid', () => {
  assert.ok(Math.abs(fits[0].half - 2) < .1);
  const old = stepEdges([pad], [], ground, box, []);
  const edges = stepEdges([pad], [], ground, box, landingCrossers(fits));
  assert.ok(old.some(e => e.a[0] === 22 && e.b[0] === 22 && e.a[1] === 25));
  assert.ok(edges.every(e => e.a[0] !== 22 || e.b[0] !== 22 || Math.abs((e.a[1] + e.b[1]) / 2 - 25) >= 2));
  assert.ok(edges.some(e => e.railing));
  assert.equal(parapetArrays(edges.filter(e => e.railing)).position.length, 0);
  const cells = new Uint8Array(100 * 100);
  stampEdges(edges, cells, 100, 100, (x, y) => [x * 2, y * 2]);
  assert.equal(cells[50 * 100 + 44], 0);
  assert.equal(cells[44 * 100 + 40], 255);
});

test('level transitions stay off stairs, water and the ground below the span', () => {
  const smooth = withLandings(ground, fits);
  assert.ok(smooth(15.9, 25) > 24.95);
  assert.equal(smooth(15.9, 25, 1), 24.7);
  assert.equal(smooth(24, 25), 20);
  assert.equal(smooth(15.9, 29), 24.7);
  assert.deepEqual(pathLandings([{ ...path, hw: 'steps' }], [deck], [pad], ground, box, 180), []);
  assert.deepEqual(pathLandings([path], [deck], [], () => 12, box, 180), []);
  const cliff = pathLandings([path], [deck], [pad], () => 12, box, 180);
  assert.equal(cliff[0].approach, false);
  assert.equal(cliff[0].length, 0);
});

test('only a connected ground path provides evidence for a landing below a canopy', () => {
  const canopy = rect(12, 21, 21, 29), walk = { pts: [[20, 25], [12, 25]] };
  assert.deepEqual(landingCanopy(canopy, [path], [walk]), [20, 25]);
  assert.equal(landingCanopy(canopy, [path], [{ ...walk, tunnel: true }]), undefined);
  assert.equal(landingCanopy(canopy, [path], [{ pts: [[19, 25], [11, 25]] }]), undefined);
});

test('only the bank facing an entering deck opens, at deck height and within its width', () => {
  const water = [rect(21, 0, 30, 50)];
  const height = (x, y, side) => side === 1 ? 19 : 25;
  const openings = landingCrossers(pathLandings([path], [deck], [], height, box, 180));
  const edges = stepEdges([], water, height, box, openings);
  const closed = (x, y, list = edges) => list.some(e => e.a[0] === x && Math.abs(e.a[1] - y) < .1);
  assert.equal(closed(21, 25), false);
  assert.ok(closed(21, 30));
  assert.ok(closed(30, 25));
  const high = (x, y, side) => side === 1 ? 19 : 30;
  assert.ok(closed(21, 25, stepEdges([], water, high, box, openings)));
  assert.ok(closed(19, 25, stepEdges([], [rect(19, 0, 30, 50)], height, box, openings)));
});

test('a bridge approach beside a flight cannot change its treads or the far side of the join', () => {
  const lower = () => 21;
  const landing = { x: 10, y: 8, dx: 1, dy: 0, half: 3, z: 20, length: 3 };
  const flight = {
    x: 8.5, y: 7, dx: 0, dy: 1, half: .5, length: 3, margin: .75,
    profile: [[0, 201], [3, 202]], edges: [[-.5, .5], [-.5, .5]],
  };
  const before = withLandings(lower, [landing]);
  const after = withLandings(lower, [landing], [flight]);
  assert.ok(before(8.5, 8) < 21);
  for (const x of [8, 8.5, 9]) assert.equal(after(x, 8), 21);
  assert.ok(after(9.4, 8) < 21 && after(9.4, 8) > before(9.4, 8));
  assert.equal(after(10, 8), 20);
  assert.equal(after(10.01, 8), lower());
  assert.equal(after(10, 8, true), lower());
});

test('a parallel road cannot grade a separate span on the same level', async () => {
  const { withDeckProfile } = await import('../src/magistrala.ts');
  const deck = { w: 4, pts: [[0, 0, 200], [12, 0, 201.2]], detached: true,
    footprint: [rect(0, -1.5, 12, 1.5)] };
  const road = [[1, 5, 0, 4, 20300, 0, 12, 4, 20300, 0, 100, 100]];
  const sample = withDeckProfile(() => 17, [deck], road, 1, 180);
  assert.ok(Math.abs(sample(5, 1.4) - 20.5) < 1e-6);
  assert.equal(sample(5, 1.6), 23);
  assert.equal(sample(5, 4), 23);
  assert.equal(withDeckProfile(() => 17, [{ ...deck, detached: false }], road, 1, 180)(5, 0), 23);
});

test('a footbridge takes its approach height across the mask overlap and rejoins the interior', () => {
  const approach = { hw: 'footway', pts: [[16,25],[20,25]] };
  const raised = { ...deck, height: x => x < 20 ? 25 : 24 };
  const ends = deckEnds([path], raised, () => 25, box, [approach], []);
  assert.equal(ends.length, 1);
  const height = withDeckEnds(raised.height, structuredClone(ends));
  assert.equal(height(19.7,25), 25);
  assert.equal(height(20,25), 25);
  assert.equal(height(26,25), 24);
  assert.equal(height(20,27), 24);
  for (let x=19.7; x<26; x+=.36) assert.ok(Math.abs(height(x+.36,25)-height(x,25)) < .2);
});

test('deck fitting excludes a junction, lower floor, stair approach, tile edge and shared carriageway', () => {
  const approach = { hw: 'footway', pts: [[16,25],[20,25]] };
  const road = { ...approach, level: 1, bridge: true, width: 5, pts: [[10,27],[45,27]] };
  const fit = (walks, roads = [], z = 24, bounds = box) => deckEnds([path], deck, () => z, bounds, walks, roads);
  assert.deepEqual(fit([approach, { ...approach, pts: [[20,10],[20,25]] }]), []);
  assert.deepEqual(fit([approach], [], 19), []);
  assert.deepEqual(fit([{ ...approach, hw: 'steps' }]), []);
  assert.deepEqual(fit([approach], [], 24, [19,0,50,50]), []);
  assert.deepEqual(fit([approach], [road]), []);
  assert.equal(fit([approach], [{ ...road, level: -1 }]).length, 1);
});

test('a split approach or sideways entrance cannot transfer the lower shelf across the span', () => {
  const approach = { hw: 'footway', pts: [[16,25],[20,25]] };
  assert.deepEqual(deckEnds([path], deck, (x,y) => y < 25 ? 25 : 24, box, [approach], []), []);
  const sideways = { ...approach, pts: [[20,21],[20,25]] };
  assert.deepEqual(deckEnds([{ ...path, surveyedEnds: [[0,204]] }], deck, () => 24, box, [sideways], []), []);
});
