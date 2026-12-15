#!/usr/bin/env node
// Pure placement regressions; no browser, map rebuild or new dependency.
import assert from 'node:assert/strict';
import { furnitureSpots, PARK, GARDEN, YARD, FURNITURE_SIZE, KIND } from '../src/map/furniture.ts';
import { furnitureSurvey } from '../src/furnitureSurvey.ts';
const box = [-100, -100, 100, 100];
const context = { zone: () => PARK, clear: () => true, height: () => 0, path: (x, y) => ({ x, y: y + 4, distance: 4, halfWidth: 1 }) };
const spots = furnitureSpots(box, context);
assert(spots.length > 20 && spots.some(p => p.kind === 0) && spots.some(p => p.kind === 1));
assert.deepEqual(furnitureSpots(box, context), spots, 'repeated builds are identical');
assert.deepEqual(furnitureSpots(box, { ...context, zone: () => 0 }), [], 'unmapped gaps stay empty');
assert.deepEqual(furnitureSpots(box, { ...context, zone: () => 255 }), [], 'unknown/outside grid stays empty');
assert.deepEqual(furnitureSpots(box, { ...context, path: () => null }), [], 'park benches need mapped footways');
for (const distance of [0, 1, 9, 15]) assert.deepEqual(furnitureSpots(box, { ...context, path: (x, y) => ({ x, y, distance, halfWidth: 1 }) }), [], 'path clearance/useful distance');
assert.deepEqual(furnitureSpots(box, { ...context, clear: () => false }), [], 'obstacles exclude padded footprints');
assert.deepEqual(furnitureSpots(box, { ...context, height: () => NaN }), [], 'missing terrain is rejected');
assert.deepEqual(furnitureSpots(box, { ...context, height: x => x }), [], 'steep slopes are rejected');
const yard = furnitureSpots(box, { ...context, zone: () => YARD, path: () => null });
assert(yard.length > 5 && yard.every(p => p.kind === 2), 'closed courtyards only receive sparse planters');
assert(yard.length < spots.length, 'courtyard density is lower');
assert(furnitureSpots(box, { ...context, zone: () => GARDEN }).length > 5);
const beside = furnitureSpots(box, { ...context, path: (x, y) => ({ x, y: 0, distance: Math.abs(y), halfWidth: 1 }) });
assert(beside.length > 0, 'real path-edge candidates survive');
for (const p of beside) {
  const edge = Math.abs(p.y) - 1;
  assert(edge >= (p.kind === 0 ? 1.9 : 1.7) && edge <= (p.kind === 0 ? 2.2 : 2), 'objects stay at modest path edge setback');
  assert(Math.cos(p.angle) * -Math.sign(p.y) > 0.99, 'bench front faces the path');
}
const left = furnitureSpots([-100, -100, 3, 100], context), right = furnitureSpots([3, -100, 100, 100], context);
assert.deepEqual(furnitureSpots([3, -100, 100, 100], context), right, 'tile construction order does not matter');
const ids = p => `${p.x}/${p.y}`;
assert.equal(new Set([...left, ...right].map(ids)).size, left.length + right.length, 'no seam duplicates');
assert([...left, ...right].every(p => spots.some(q => ids(q) === ids(p))), 'map-fixed placement across shifted tile edges');
for (const p of [...left, ...right]) assert(Math.abs(p.x - 3) >= 12, 'inset protects footprint and neighbouring crowns at seams');
// An obstacle under the centre or a tiny interior strip must reject the whole item.
const target = spots[0];
const blocked = furnitureSpots(box, { ...context, clear: (x, y) => Math.hypot(x - target.x, y - target.y) > 0.35 });
assert(!blocked.some(p => ids(p) === ids(target)), 'footprint interiors checked');
const holes = furnitureSpots(box, { ...context, zone: (x, y) => Math.hypot(x - target.x, y - target.y) < 0.6 ? 0 : PARK });
assert(!holes.some(p => ids(p) === ids(target)), 'land-use holes rejected');
for (let a = 0; a < spots.length; a++) for (let b = a + 1; b < spots.length; b++) {
  const radius = p => Math.hypot(...FURNITURE_SIZE[p.kind]);
  assert(Math.hypot(spots[a].x - spots[b].x, spots[a].y - spots[b].y) > radius(spots[a]) + radius(spots[b]) + 1.6, 'lattice keeps furniture apart');
}
console.log(JSON.stringify({ assertions: 'passed', park: spots.length, yard: yard.length, seam: left.length + right.length }));
const bytes = new Uint8Array(13); new DataView(bytes.buffer).setUint32(0, 1, true); new Float32Array(bytes.buffer, 4, 2).set([5, 6]);
const okay = async () => new Response(bytes);
assert.deepEqual(Array.from(await furnitureSurvey('test', 100, okay)), [5, 6], 'survey parsing');
assert.equal(await furnitureSurvey('test', 100, async () => new Response(new Uint8Array(2))), null, 'malformed evidence disables furniture');
let signal, release;
const hanging = (_url, opts) => { signal = opts.signal; return new Promise(resolve => release = resolve); };
const pending = furnitureSurvey('test', 20, hanging);
assert.equal(await pending, null, 'hung evidence is bounded by deadline');
assert(signal.aborted, 'timeout aborts fetch');
release(new Response(bytes));
assert.equal(await pending, null, 'late evidence cannot change outcome for later tiles');
console.log('Survey parsing, deadline, abort and immutable unavailable outcome passed');

// OSM's street furniture (mappedSpots): a post box mapped by a wall hangs on it facing out,
// one out on the pavement stands on its post; nothing stands inside a building or on the road.
{
  const { mappedSpots } = await import('../src/map/furniture.ts');
  const { mappedFurniture } = await import('../src/mappedFurniture.ts');
  const house = [{ rings: [[[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]] }];
  const road = (x, y) => y < -6;
  const m = Float32Array.of(KIND.postBox, 5, -0.5, 0, KIND.postBox, 5, -3, 0, KIND.bin, 5, 5, 0, KIND.bollard, 2, -8, 0, KIND.bikeStand, 2, -2, 0.3);
  const spots = mappedSpots(m, house, road, () => 0);
  assert.deepEqual(spots.map(s => s.kind), [KIND.wallPostBox, KIND.postBox, KIND.bikeStand], 'wall box, box on its post, bike stand; nothing in the house or on the road');
  const boards = Float32Array.of(KIND.billboard, -1, 3, 0, KIND.doubleBillboard, -4, -4, Math.PI / 2, KIND.billboard, -5, 3, 0);
  assert.deepEqual(mappedSpots(boards, house, road, () => 0).map(p => p.x), [-5],
    'a board with a clear pole still needs room for its face beside the house and road');
  const wall = spots[0];
  assert(Math.abs(wall.y + 0.13) < 1e-6 && Math.abs(Math.sin(wall.angle) * 0 - Math.cos(wall.angle) - -1) < 1e-6,
    `the wall box stands just off the wall with its front (+z) facing out of the house: ${wall.y}, ${wall.angle}`);
  assert.equal(FURNITURE_SIZE.length, Object.keys(KIND).length, 'every kind has a footprint');
  const file = { kinds: ['bin', 'bollard', 'nonsense'], points: [[1, 2, 0, 90], [3, 4, 1, 0], [5, 6, 2, 0]] };
  const read = await mappedFurniture('x', 1000, async () => new Response(JSON.stringify(file)));
  assert.deepEqual([...read].map(v => Math.round(v * 100) / 100), [KIND.bin, 1, 2, 1.57, KIND.bollard, 3, 4, 0], 'kinds by name, unknown ones left out, degrees to radians');
  assert.equal(await mappedFurniture('x', 1000, async () => new Response('', { status: 404 })), null, 'no file, no mapped furniture');
  console.log('Mapped street furniture: wall post boxes, buildings and roads, the file passed');
}

// A street tree in paving gets a grate round its foot; one on a lawn or out in the open doesn't.
{
  const { treeGrates, furnitureMatrices } = await import('../src/map/furniture.ts');
  const lawn = [[[[20, -5], [40, -5], [40, 5], [20, 5], [20, -5]]]];
  const road = (x, y) => y < -3;
  const g = treeGrates([[0, 0], [30, 0], [0, 40], [-200, 0]], { lawn }, road, [-100, -100, 100, 100], () => 0);
  assert.deepEqual(g.map(s => [s.x, s.y, s.kind]), [[0, 0, KIND.treeGrate]], 'only the tree in the paving by the road: ' + JSON.stringify(g));
  // A step under one edge leaves it hanging, even when the centre is paved.
  const plane = (x, y) => 0.05 * x - 0.02 * y;
  assert.equal(treeGrates([[0, 0]], {}, road, box, (x, y) => plane(x, y) - (y > 0.5 ? 0.12 : 0)).length, 0);
  assert.equal(treeGrates([[19.3, 0]], { lawn }, (x, y) => x + y > 3, box, plane).length, 0, 'rotated corner over lawn');
  assert.equal(treeGrates([[0, -2.5]], {}, road, box, plane).length, 0, 'edge over road');
  const [tilted] = treeGrates([[0, 0]], {}, road, box, plane);
  assert.deepEqual(tilted.slope.map(v => Math.round(v * 1000) / 1000), [0.05, -0.02]);
  const m = furnitureMatrices([tilted])[KIND.treeGrate];
  for (const [u, w] of [[0.6, 0], [0, 0.6], [-0.6, -0.6]]) {
    const x = m[0] * u + m[8] * w + m[12], up = m[1] * u + m[9] * w + m[13], north = -(m[2] * u + m[10] * w + m[14]);
    assert.ok(Math.abs(up - (0.05 * x - 0.02 * north - 0.04)) < 1e-6, 'grate off the ground plane');
  }
  assert(Math.sin(g[0].angle) < 0, 'turned towards the road it found');
  console.log('Tree grates: paving by a road, not lawns, not far from roads, not outside the tile');
}

// A shared clock model first loaded at 03:15 reads from left to right on every face.
// Within one displayed minute no vertex buffer upload is requested.
{
  const { BufferAttribute, BufferGeometry } = await import('three');
  const { registerClockHands, setStreetClockTime } = await import('../src/streetClockHands.ts');
  const pos = new BufferAttribute(new Float32Array((6 + 36) * 3), 3);
  setStreetClockTime(195 * 60);
  registerClockHands(new BufferGeometry().setAttribute('position', pos), 3, 3.45, .25);
  for (let face = 0; face < 3; face++) {
    const yaw = face * 2 * Math.PI / 3;
    for (const [offset, angle, length] of [[0, 97.5, .205], [6, 90, .293]]) {
      const i = 6 + face * 12 + offset;
      const x = (pos.getX(i) + pos.getX(i + 2)) / 2, z = (pos.getZ(i) + pos.getZ(i + 2)) / 2;
      assert(Math.abs(x * Math.cos(yaw) - z * Math.sin(yaw) - length * Math.sin(angle * Math.PI / 180)) < .00001);
      assert(Math.abs((pos.getY(i) + pos.getY(i + 2)) / 2 - 3.45 - length * Math.cos(angle * Math.PI / 180)) < .00001);
    }
  }
  const version = pos.version;
  setStreetClockTime(195 * 60 + 59);
  assert.equal(pos.version, version);
  setStreetClockTime(0);
  assert.equal(pos.version, version + 1);
  assert.deepEqual(pos.updateRanges, [{ start: 18, count: 108 }]);
  assert(Math.abs(pos.getY(12) - 3.743) < .00001, 'midnight minute hand points to twelve');
  console.log('Clock hands: first load, facing, minute ticks and midnight passed');
}

// A shop point in a big building belongs to its façade. Only replace a simple,
// freestanding extrusion after its fitted kiosk and hatch clear every obstruction.
{
  const { placeNewsstands } = await import('../src/map/newsstands.ts');
  const { furnitureMatrices } = await import('../src/map/furniture.ts');
  const rect = (w, d) => [[[-w, -d], [w, -d], [w, d], [-w, d]]];
  const host = { id: 'booth', kind: 'retail', h: 2.9, minh: 0, own: true, noIpr: true, rings: rect(2.2, 1.4) };
  const tile = { buildings: [], solid: [], roads: {}, areas: {}, rails: [], walls: [], trees: [], box: [-15, -15, 15, 15] };
  const place = (overrides = {}, candidates = [0, 0, 0], mapped = []) =>
    placeNewsstands({ ...tile, ...overrides }, candidates, mapped, [], [], true, () => 0);
  assert.equal(place().spots.length, 1);
  const fitted = place({ buildings: [host] }, [0, 0, 0, .2, .2, 0]);
  assert.deepEqual([...fitted.replaced], ['booth']);
  assert.deepEqual(fitted.spots.map(p => p.size), [[2.2, 1.4]], 'the shop point and outline produce one fitted stand');
  const m = furnitureMatrices(fitted.spots)[KIND.newsstand];
  assert(Math.abs(m[0] * 1.6 - 2.2) < 1e-5 && Math.abs(m[10] * 1.02 - 1.4) < 1e-5, 'render follows solid footprint');
  for (const overrides of [
    { buildings: [{ ...host, rings: rect(8, 7) }] }, { buildings: [{ ...host, noIpr: false }] },
    { buildings: [{ ...host, shelter: 1 }] }, { solid: [rect(2, 2)] },
    { buildings: [host], roads: { road: [rect(8, .025)] } },
    { box: [-1, -8, 8, 8] }, { trees: [[0, -1.6]] }, { walls: [{ pts: [[0, -9], [0, 9]] }] },
    { walk: [{ hw: 'footway', pts: [[-5, -1], [5, -1]] }] },
  ]) {
    const blocked = place(overrides);
    assert.equal(blocked.spots.length + blocked.replaced.size, 0, 'a rejected site keeps its building');
  }
  assert.equal(place({}, [0, 0, 0], [KIND.parkingMachine, 1, 0, 0]).spots.length, 0);
  console.log('Newsstands: fitted footprint, intact storefronts, duplicate POIs, clearance and seams passed');
}

// Door banks must fit across their width and leave working space at the front.
// Mixed recycling sites keep their other containers, even when the new bin cannot fit.
{
  const { mappedSpots } = await import('../src/map/furniture.ts');
  const spots = (rows, road = () => false, blocked = () => false, buildings = []) =>
    mappedSpots(Float32Array.from(rows.flat()), buildings, road, () => 0, blocked);
  const locker = [KIND.zBox, 0, 0, 0], other = [KIND.alzaBox, .1, 0, 0], textile = [KIND.textileContainer, 2.8, 0, 0];
  assert.deepEqual(spots([locker, other, textile]).map(p => p.kind), [KIND.zBox, KIND.textileContainer]);
  assert.equal(spots([locker], x => x > 1.2).length, 0, 'bank end on road');
  assert.equal(spots([locker], () => false, (_, y) => y < -.65).length, 0, 'no room to open the doors');
  const paper = [KIND.paper, .3, 0, 0];
  assert.deepEqual(spots([locker, paper]).map(p => p.kind), [KIND.paper]);
  const house = { rings: [[[-8, .2], [8, .2], [8, 6], [-8, 6]]] };
  const atWall = spots([[KIND.zBox, 0, 0, Math.PI / 2]], undefined, undefined, [house])[0];
  assert(atWall && Math.cos(atWall.angle) > .99 && atWall.y < -.15, 'bank lies along the wall with its doors facing out');
}

{
  const { furniturePoints } = await import('../src/mappedFurniture.ts');
  const { mappedSpots, furnitureMatrices, FLAT_FURNITURE } = await import('../src/map/furniture.ts');
  const { swing, springRider, slide, sandpit, boatRider } = await import('../src/playgroundModels.ts');
  const sizes = new Map(), file = { kinds: ['unknown', 'sandpit', 'swing'], points: [
    [0, 0, 0, 0], [0, 0, 1, 90, 6, 4], [10, 0, 2, 0], [20, 0, 2, 0]] };
  const points = furniturePoints(file, sizes);
  assert.deepEqual([...sizes], [[0,[3,2]]], 'a traced pit keeps its measured size after unknown rows are skipped');
  const play = mappedSpots(points, [], x => x > 10.99 && x < 12, (x, y) => x * .02 + y * .025, () => false, sizes);
  assert.deepEqual(play.map(p => p.kind), [KIND.sandpit, KIND.swing], 'the full swing frame must clear the road');
  assert.deepEqual(play[0].slope, [.02, .025]);
  assert(FLAT_FURNITURE.has(play[0].kind), 'the shallow sandpit is walkable');
  const pitMatrix = furnitureMatrices(play)[KIND.sandpit];
  assert.ok(Math.abs(pitMatrix[2] * FURNITURE_SIZE[KIND.sandpit][0] + 3) < 1e-5, 'traced width follows the mapped bearing');
  for (const make of [swing, springRider, slide, sandpit, boatRider]) {
    const far = make(false), near = make(true);
    assert.ok(near.attributes.position.count > far.attributes.position.count);
    assert.ok(far.attributes.position.count / 3 <= 320, 'overhead equipment budget');
    for (const g of [near, far]) {
      assert(g.attributes.position.array.every(Number.isFinite));
      assert(g.attributes.normal.array.every(Number.isFinite));
      assert.equal(g.attributes.color.count,g.attributes.position.count);
      g.dispose();
    }
  }
  console.log('Mapped playground positions, pit sizing, clearance, slope and both model detail levels passed');
}
