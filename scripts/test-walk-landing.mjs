import { test } from 'node:test';
import assert from 'node:assert/strict';
import { walkLanding, viaductWalk } from '../src/map/walkBore.ts';
import { walkBore } from '../src/ground.ts';
import { withRamps } from '../src/terrain.ts';
import { onPolygons } from '../src/map/geo.ts';

const box = [-10, -10, 30, 30];
const bore = [[[0, 4], [4, 4], [4, 16], [0, 16]]];
const walks = [{ level: -1, pts: [[2, 2], [2, 18]] }];
const floor = () => 10;
const above = (x, y) => 10.3 + Math.max(0, Math.min(3.2, 2 * (y - 2), 2 * (18 - y)));
const ref = 200;

test('a short buried mask reaches both landings with the same heights as the lining', () => {
  for (const ring of [bore, [bore[0].slice().reverse()]]) {
    const changed = walkLanding(ring, walks, [], -1, box, floor, above, ref);
    assert.ok(changed);
    const inside = onPolygons([changed.rings]);
    const level = withRamps(floor, [changed.ramp], ref);
    assert.equal(level(2, 10), 10);
    for (const p of walks[0].pts) assert.ok(inside(...p));
    const { sections, n } = changed.profile;
    for (const i of [0, n]) {
      const p = sections[i].at(.5);
      assert.ok(Math.abs(level(...p) - above(...p)) < 1e-6);
    }
    const layers = [];
    assert.ok(walkBore(changed.rings, walks, [], -1, box, level, above, [], layers));
    const pts = layers[0].geometry.position;
    for (let i = 0; i < pts.length; i += 3)
      assert.ok(Math.abs(level(pts[i], -pts[i+2]) - pts[i+1]) < 1e-5);
  }
  assert.deepEqual(bore[0][0], [0, 4], 'the cached structure stays unchanged');
});

test('match a stable apron beyond a level step and leave a flush landing alone', () => {
  const full = [[[0, 0], [4, 0], [4, 20], [0, 20]]];
  const ground = (x, y) => 10 + Math.max(0, Math.min(3.3, .7 + y * .5, (20 - y) * .5));
  const result = walkLanding(full, walks, [], -1, box, floor, ground, ref);
  assert.ok(result);
  const ys = result.rings[0].map(p => p[1]);
  assert.ok(Math.min(...ys) < -1);
  assert.equal(Math.max(...ys), 20);
  assert.equal(walkLanding(full, walks, [], -1, box, floor,
    (x, y) => 10 + Math.max(0, Math.min(3.3, y, 20 - y)), ref), undefined);
});

test('no projected tunnel across a tile edge, vehicle way, transverse path or solid bank', () => {
  assert.equal(walkLanding(bore, walks, [], -1, [-10, 4, 30, 30], floor, above, ref), undefined);
  assert.equal(walkLanding(bore, walks, [[[-2, 3], [6, 3]]], -1, box, floor, above, ref), undefined);
  assert.equal(walkLanding(bore, [{ level: -1, pts: [[0, 10], [4, 10]] }], [], -1, box, floor, above, ref), undefined);
  assert.equal(walkLanding(bore, walks, [], -2, box, floor, above, ref), undefined);
  assert.equal(walkLanding(bore, walks, [], -1, box, floor, () => 13, ref), undefined);
  assert.equal(walkLanding(bore, walks, [], -1, box, (x, y) => y < 2 ? NaN : 10, above, ref), undefined);
});

test('a raised road over just one corner keeps its asphalt without filling the walk below', () => {
  const full = [[[0, 0], [4, 0], [4, 20], [0, 20]]];
  const road = [[[[0, 4.2], [4, 6], [4, 14], [0, 15.8]]]];
  const ground = (x, y) => 10 + Math.max(0, Math.min(3.3, y * .5, (20-y) * .5));
  const cuts = [], layers = [];
  assert.ok(walkBore(full, walks, [], -1, box, floor, ground, cuts, layers, road));
  const cut = (x, y, z) => cuts.some(p => p.sides.every(f => f(x, z, y) >= -1e-6));
  for (const y of [4.5, 15.5]) {
    assert.equal(cut(.25, y, ground(.25, y)), false);
    assert.equal(cut(.25, y, 11.8), true);
    assert.equal(cut(2, y, ground(2, y)), true, 'remove suspended earth alongside the skew road');
  }
  assert.equal(layers.filter(l => l.walkLining).length, 2, "both solid surfaces precede the street depth pass");
  const walls = layers.find(layer => layer.wall).geometry.position;
  for (const y of [5, 15]) {
    assert.ok(walls.some((x, i) => i % 3 === 0 && x === 2 && -walls[i+2] === y && walls[i+1] >= ground(x, y)),
      'the header closes the face between the low ceiling and the road');
  }
  assert.equal(cut(2, 2, 13), true, 'the uncovered approach stays open');
});

test('a sunken footway under a separate viaduct rejoins the low ground across mask gaps', () => {
  const decks = [{ on: (x,y) => y >= 4 && y <= 16, height: () => 17 }];
  const polys = [bore, [[[0,16.5],[4,16.5],[4,17],[0,17]]]];
  const passage = (ground = () => 13, floorRead = floor, spans = decks, paths = walks) =>
    viaductWalk(polys, paths, box, floorRead, ground, spans, ref);
  for (const pts of [walks[0].pts, walks[0].pts.toReversed()]) {
    const fit = passage((x,y) => y > 6 && y < 12 ? 17 : 13, floor, decks, [{pts}]);
    assert.ok(fit);
    assert.ok(onPolygons([fit.rings])(2,16.25));
    const level = withRamps(floor, [fit.ramp], ref);
    for (const x of [-.3,2,4.3]) for (let y=1.7; y<18.4; y+=.1) assert.equal(level(x,y),13);
  }
  assert.equal(passage(undefined, floor, []), undefined);
  assert.equal(passage(undefined, () => 12.9), undefined);
  assert.equal(passage(undefined, floor, decks, walks.concat(walks)), undefined);
  assert.equal(passage((x,y) => y < 4 ? 15 : 13), undefined);
  assert.equal(passage((x,y) => y < 3 ? 17 : 13), undefined);
});
