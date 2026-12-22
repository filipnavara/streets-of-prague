import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { test } from 'node:test';
import { Scene } from 'three';
import ts from 'typescript';

registerHooks({ load(url, context, next) {
  if (url.endsWith('.json')) return next(url, { ...context, importAttributes: { type: 'json' } });
  if (!url.endsWith('.ts')) return next(url, context);
  return { format: 'module', shortCircuit: true, source: ts.transpileModule(
    readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '({})'),
    { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } },
  ).outputText };
} });
globalThis.location = { search: '?lang=en' };
globalThis.self = globalThis;
globalThis.document = { getElementById: () => null, querySelectorAll: () => [], documentElement: { lang: 'en' } };
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.ProgressEvent = class extends Event { constructor(type, init) { super(type); Object.assign(this, init); } };

const { loadCars } = await import('../src/car.ts');
const { DriveGraph, Polyline } = await import('../src/network.ts');
const { byLevel, levelOnLane, roadHint } = await import('../src/roadLevels.ts');
const { TileWorld } = await import('../src/tiles.ts');
const { Traffic } = await import('../src/traffic.ts');
const model = readFileSync(new URL('../public/cars.glb', import.meta.url)).toString('base64');
await loadCars('data:model/gltf-binary;base64,' + model);

function street(more = {}) {
  return { id: 'a>b>0', u: 'a', v: 'b', pts: [[0, 0], [80, 0]], width: 7,
    lanes: 1, oneway: true, hw: 'primary', ...more };
}
const level = (level, at, sample) => ({ level, grid: { at }, sample: () => sample });
const onDeck = (x) => x >= 20 && x < 60;
function fixture(raws = [street({ levels: [[0, 0], [20, 1], [60, 0]] })], r = () => 0.5) {
  const graph = new DriveGraph(), edges = graph.add(raws);
  const tile = { levels: [level(1, onDeck, 10), level(2, onDeck, 12), level(-1, onDeck, -6)], grid: { at: () => 0 } };
  const world = Object.assign(Object.create(TileWorld.prototype), { tileAt: () => tile, terrainAt: () => 4, facades: { stepAt: () => false }, terrainRevision: 1 });
  return { world, tile, traffic: new Traffic(graph, new Scene(), r, 0), edges };
}

test('a curved lane uses its own distances and the painted split keeps raw stations', () => {
  const raw = street({ pts: [[0, 0], [20, 0], [20, 20]], oneway: false,
    levels: [[0, 0], [20, 1], [32, 0]] });
  const [edge] = new DriveGraph().add([raw]);
  assert.deepEqual(raw.levels, [[0, 0], [20, 1], [32, 0]]);
  assert.equal(edge.levels, raw.levels);
  const [first, middle, last] = byLevel(edge);
  assert.deepEqual([first.level, middle.level, last.level], [0, 1, 0]);
  assert.deepEqual([middle.pts[0], middle.pts.at(-1)], [[20, 0], [20, 12]]);
  const laneTurn = edge.path.cum[1];
  assert.notEqual(laneTurn, 20);
  assert.equal(levelOnLane(edge, laneTurn - 0.01), 0);
  assert.equal(levelOnLane(edge, laneTurn), 1);
  assert.equal(levelOnLane(edge, laneTurn + 0.6 * (edge.path.length - laneTurn) + 0.01), 0);
  const one = street({ levels: [[0, 2]] });
  assert.equal(byLevel(one)[0].level, 2);
  assert.equal(roadHint(new DriveGraph().add([one])[0], 10), 2);
});

test('spawns resolve the named bridge, ground, or tunnel against the real tracking and collision methods', () => {
  for (const [raw, expected, height] of [
    [street({ levels: [[0, 0], [20, 2], [60, 0]] }), 2, 12],
    [street({ pts: [[40, -40], [40, 40]] }), 0, 4],
    [street({ level: -1, tunnel: true }), -1, -6],
  ]) {
    const { world, traffic, edges } = fixture([raw]);
    const a = traffic.spawn(null, edges, 'sedan');
    assert.ok(a);
    assert.equal(world.track(a.car), expected);
    assert.equal(a.car.gz, height);
    assert.equal(world.view(a.car).at(a.car.x, a.car.y), 0);
    assert.equal(world.view(a.car).height(a.car.x, a.car.y), height);
  }
});

test('numeric placement falls back to ground for a missing mask or height and retries an active route intent', () => {
  const { world, tile } = fixture();
  const who = { x: 40, y: 0, roadLevel: 5, hint: 'ground' };
  assert.equal(world.track(who), 0);
  assert.equal(who.gz, 4);
  tile.levels.push(level(5, () => false, 15));
  assert.equal(world.track(who), 0);
  tile.levels[3] = level(5, () => true, NaN);
  assert.equal(world.track(who), 0);
  tile.levels[3] = level(5, () => true, 15);
  assert.equal(world.track(who), 5);
  assert.equal(who.gz, 15);
  tile.levels.pop();
  world.terrainRevision++;
  assert.equal(world.track(who), 0, 'unloading the named level must invalidate a stationary car');
  tile.levels.push(level(5, () => true, 15));
  assert.equal(world.track(who), 5);
  who.roadLevel = 0;
  assert.equal(world.track(who), 0, 'a new route level at the same position must invalidate tracking');
  assert.equal(who.gz, 4);
  who.roadLevel = undefined;
  who.hint = 2;
  assert.equal(world.track(who), 2);
  assert.equal(who.hint, undefined);
  assert.equal(who.gz, 12);
});

test('a traffic car enters and leaves a raised span along a single untagged road', () => {
  const { world, traffic, edges } = fixture(undefined, () => 0.1);
  const a = traffic.spawn(null, edges, 'sedan');
  assert.ok(a);
  const levels = [world.track(a.car)];
  for (let n = 0; n < 600 && a.car.x < 70; n++) {
    traffic.update(1 / 60, () => []);
    const found = world.track(a.car);
    assert.equal(found, a.car.x >= 20 && a.car.x < 60 ? 1 : 0);
    assert.equal(a.car.gz, found === 1 ? 10 : 4);
    if (levels.at(-1) !== found) levels.push(found);
  }
  assert.ok(a.car.x >= 70, 'the car finished beyond both transitions');
  assert.deepEqual(levels, [0, 1, 0]);
});

test('a bus placed on a routed line uses its mixed road span and keeps its height when taken over', () => {
  const raw = street({ pts: [[0, 0], [50, 5], [80, 5]], levels: [[0, 0], [20, 1], [60, 0]] });
  const { world, traffic, edges } = fixture([raw]);
  traffic.busLines = [{ ref: '133', to: 'Centre', path: new Polyline([[29, 2.9], [50, 4.98]]), stops: [] }];
  traffic.buses(() => true, edges, 1);
  const [a] = traffic.agents;
  assert.ok(a?.bus);
  assert.equal(world.track(a.car), 1);
  assert.equal(a.car.gz, 10);
  traffic.update(1 / 60, () => []);
  assert.equal(world.track(a.car), 1);
  assert.equal(a.car.roadLevel, 1);
  traffic.release(a);
  assert.equal(a.car.roadLevel, undefined);
  assert.equal(a.car.grounded, undefined);
  assert.equal(world.track(a.car), 1);
  assert.equal(a.car.gz, 10);
});

test('walkers follow the named landing through a stacked crossing in both directions', () => {
  const { world } = fixture();
  const walker = { x: 40, y: 0, e: { levels: [[0, 0], [20, 2], [60, 0]] } };
  for (const [s, h] of [[10, 4], [40, 12], [60, 4], [50, 12], [15, 4]]) {
    walker.x = walker.s = s;
    world.track(walker);
    assert.equal(walker.gz, h);
  }
});

test('a lamp waiting for an elevated support never takes a lower deck or a missing measurement', () => {
  const { world, tile } = fixture();
  assert.equal(world.levelAt(40, 0, 2, false), 12);
  tile.levels[1].sample = () => NaN;
  assert.ok(Number.isNaN(world.levelAt(40, 0, 2, false)));
  assert.equal(world.levelAt(40, 0, 2), 4);
  assert.ok(Number.isNaN(world.levelAt(5, 0, 2, false)));
});

test('tram posts clear the companion track across a tile seam without duplicating contact wire', async () => {
  const { overheadWires } = await import('../src/wires.ts');
  // Poděbradská: placing a pole 3.3 m from the first line puts it directly
  // on the nearer rail of the second, just beyond the tile edge.
  const tile = (j, y) => ({ i: 0, j, box: [0, j * 60, 60, (j + 1) * 60], roads: {},
    rails: [{ kind: 'tram', pts: [[0, y], [60, y]] }] });
  const a = tile(0, 56.5), b = tile(1, 60.5);
  const world = { has: (i,j) => i === 0 && (j === 0 || j === 1), fetchJSON: key => key === '0_0' ? a : b };
  const { nearbyTrams } = await TileWorld.prototype.nearSurvey.call(world, a);
  assert.deepEqual(nearbyTrams, [b.rails[0].pts]);
  const { posts, meshes } = overheadWires([a.rails[0].pts], [], () => 0, () => 0, () => false,
    (x, y) => y >= 0 && y < 60, nearbyTrams);
  assert.equal(posts.length, 2, 'one braced support per span');
  assert.ok(posts.every(p => p.y < 56.5 && 56.5 - p.y >= 2.2));
  assert.equal(meshes[0].geometry.attributes.position.count, 6 * 6, 'only the local 60 m contact wire');
  const pole = meshes[1].geometry.attributes.position;
  assert.ok(Array.from({length: pole.count}, (_, i) => -pole.getZ(i)).some(y => y > 60.5), 'arm reaches the far track');
});

test('a branch ending near a wire pole is clear even when the span misses it', async () => {
  const { overheadWires } = await import('../src/wires.ts');
  const { posts } = overheadWires([[[0, 0], [30, 0]], [[16, 3.3], [24, 3.3]]], [], () => 0, () => 0);
  assert.equal(posts.length, 2);
  assert.ok(posts.every(p => Math.hypot(p.x - 16, p.y - 3.3) >= 2.2));
});

test('the first axle across a portal follows a reachable floor while the rear axle stays on the span', () => {
  const { world, tile } = fixture();
  tile.levels = [level(1, x => x < 20, 10), level(-1, x => x >= 20, 10.1), level(-2, () => true, 6)];
  world.terrainAt = () => 23;
  const car = { x: 19.5, y: 1, level: 1, gz: 10 };
  assert.equal(world.groundFor(car, 20.5, 1), 10.1);
  assert.equal(world.groundFor(car, 18.5, 1), 10);
  assert.equal(car.level, 1);
  car.x = 20.5;
  assert.equal(world.groundFor(car, 19.5, 1), 10);
  assert.equal(car.level, -1);
  assert.equal(world.surfaceAt(20.5, 1, 15), 23, 'neither floor is reachable');
  assert.equal(world.surfaceAt(20.5, 1), 23, 'no moving height hint');
  assert.equal(world.groundFor({ ...car, grounded: true }, 19.5, 1), 23);
});

test('a tram under a bridge has no poles through the deck and the wire clears its underside', async () => {
  const { overheadWires } = await import('../src/wires.ts');
  const tracks = [[[0, 0], [60, 0]]], h = () => 10;
  const open = overheadWires(tracks, [], h, h);
  assert.ok(open.posts.length > 0);
  const below = overheadWires(tracks, [], h, h, undefined, undefined, [], () => 15);
  assert.equal(below.posts.length, 0);
  const position = below.meshes[0].geometry.attributes.position;
  for (let i = 0; i < position.count; i++) assert.ok(Math.abs(position.getY(i) - 14.9) < .001);
});

test('a ground approach hands the front axle to the bore before the headwall rises out of reach', () => {
  const { world, tile } = fixture();
  tile.levels = [level(-1, x => x >= 20, 10.02), level(1, x => x >= 20, 10.01)];
  world.terrainAt = x => x < 20 ? 10 : 10.45;
  const car = { x: 19.5, y: 1, level: 0, gz: 10 };
  assert.equal(world.groundFor(car, 20.5, 1), 10.02);
  assert.equal(world.groundFor(car, 18.5, 1), 10);
  assert.equal(world.surfaceAt(20.5, 1, 0), 10.45);
  assert.equal(world.surfaceAt(20.5, 1, 0, 10.44), 10.45);
  assert.equal(car.level, 0);
});

test('a rear axle stays on the preceding tunnel grid as the hillside crosses the floor', () => {
  const { world, tile } = fixture();
  tile.levels = [level(-1, x => x < 20, 9.94), level(-2, x => x >= 20, 10), level(1, () => true, 10.01)];
  const car = { x: 20.25, y: 1, level: -2, gz: 10 };
  for (const z of [11.4, 10.6, 9.7, 8.6]) {
    world.terrainAt = () => z;
    assert.equal(world.groundFor(car, 19, 1), 9.94);
    assert.equal(world.groundFor(car, 21, 1), 10);
    assert.equal(car.level, -2);
  }
  world.terrainAt = () => 10;
  assert.equal(world.groundFor(car, 19, 1), 10);
});

test('walkers use the free side of a dry coping without opening a ledge or changing car clearance', async () => {
  const { Grid } = await import('../src/map/geo.ts');
  const { stampEdges } = await import('../src/stepEdges.ts');
  const grid = new Grid({ W:10, H:10, ox:0, oy:0 }, 2, null, new Uint8Array(400));
  grid.wallCells = new Map();
  const edge = { a:[1,4.31], b:[8,4.31], nx:0, ny:1, parapet:true, wet:false };
  const px = (x,y) => [2*x,20-2*y];
  const car = grid.cells.slice();
  grid.cells[grid.indexAt(2,4.1)] = 255;
  stampEdges([edge], car, 20, 20, px);
  stampEdges([edge], grid.cells, 20, 20, px, grid.wallCells);
  const tile = { grid, levels:[], trunkCells:new Map() };
  const world = Object.assign(Object.create(TileWorld.prototype), {
    tileAt: () => tile, terrainAt: () => 4, facades: { stepAt: () => false },
  });
  const walk = (x,y,z=4) => world.cellAt(x,y,0,z,true);
  for (let i=0; i<400; i++) {
    const x=(i%20+.5)/2, y=10-(Math.floor(i/20)+.5)/2;
    if (i !== grid.indexAt(2,4.1)) assert.equal(world.cellAt(x,y,0,4), car[i]);
  }
  assert.equal(walk(3,4.1),0);
  assert.equal(walk(3,4.1,5),255);
  assert.equal(walk(2,4.1),255);
  for (const y of [4.31,4.5,4.71]) assert.equal(walk(3,y),255);
  world.facades.stepAt = () => true;
  assert.equal(walk(3,4.1),255);
  world.facades.stepAt = () => false;
  stampEdges([{ ...edge, wet:true }], grid.cells, 20, 20, px, grid.wallCells);
  assert.equal(walk(3,4.1),255);
});

test('only a sole tree owner can release the margin outside a trunk', () => {
  const trunkCells = new Map([[0,{ stem:{ x:0, y:0, radius:.5 } }]]);
  const tile = { grid:{ at:()=>255, indexAt:()=>0 }, levels:[], trunkCells };
  const world = Object.assign(Object.create(TileWorld.prototype), {
    tileAt:()=>tile, terrainAt:()=>0, facades:{ stepAt:()=>false },
  });
  assert.equal(world.cellAt(.7,0,0,0,true),0);
  assert.equal(world.cellAt(.7,0,0,0),255);
  assert.equal(world.cellAt(.2,.2,0,0,true),255);
  trunkCells.clear();
  assert.equal(world.cellAt(.7,0,0,0,true),255);
});

test('a walker beside a wall stays under a high bridge while a stranded vehicle recovers', () => {
  const tile = { grid:{ at:(x,y,walking)=>walking ? 0 : 255, indexAt:()=>0 },
    trunkCells:new Map(), levels:[{ level:1, grid:{ at:()=>1 } }] };
  const world = Object.assign(Object.create(TileWorld.prototype), {
    tileAt:()=>tile, terrainAt:()=>7, levelAt:(x,y,k)=>k ? 12 : 7,
    surfaceAt:(x,y,k)=>k ? 12 : 7, lowestBridge:()=>({ level:1, h:12 }),
  });
  const start = { x:3, y:5, gz:7, level:0 };
  assert.equal(world.track({ ...start, onFoot:true }),0);
  assert.equal(world.track({ ...start }),1);
});
