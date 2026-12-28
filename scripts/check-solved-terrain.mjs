#!/usr/bin/env node
// What stops you on ground solved apart (src/solvedTerrain.ts): what stands there does, the
// tile's own walls and fences, gone with its ground, don't.
//   node scripts/check-solved-terrain.mjs
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
registerHooks({ load(url, context, next) {
  if (url.endsWith('.json') && url.startsWith(new URL('../src/', import.meta.url).href))
    return { format: 'json', shortCircuit: true, source: readFileSync(new URL(url), 'utf8') };
  if (!url.endsWith('.ts')) return next(url, context);
  return { format: 'module', shortCircuit: true, source: ts.transpileModule(
    readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '({})'),
    { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } },
  ).outputText };
} });
globalThis.location = { search: '?go' };
globalThis.self = globalThis;
Object.defineProperty(globalThis, 'localStorage', { value: { getItem: () => null, setItem() {} }, configurable: true });
const THREE = await import('three');
const { SolvedTile, onSolvedFloor } = await import('../src/solvedTerrain.ts');
const { TileWorld } = await import('../src/tiles.ts');
const { fences } = await import('../src/fences.ts');
const { fenceArrays } = await import('../src/map/fences.ts');
const { Grid } = await import('../src/map/geo.ts');
const { segDist } = await import('../src/network.ts');
const { shelterGlass } = await import('../src/shelterGlass.ts');

// A tile's file: flat ground 20 m square, 3 m higher from x = 14 on; a deck over y > 16.
const REF = 180, flat = (x0, y0, x1, y1, z) => [x0, y0, z, x1, y0, z, x1, y1, z, x0, y0, z, x1, y1, z, x0, y1, z];
const floors = [{ level: 0, t: [...flat(0, 0, 14, 20, 200), ...flat(14, 0, 20, 20, 203)] }, { level: 1, t: flat(0, 16, 14, 20, 206) }];
let head = JSON.stringify({ format: 1, rects: [[0, 0, 20, 20]], draw: [], floors: floors.map(f => ({ level: f.level, triangles: f.t.length / 9 })) });
head += ' '.repeat(3 - (head.length + 3) % 4);
const file = Buffer.concat([Buffer.from(Uint32Array.of(head.length).buffer), Buffer.from(head), ...floors.map(f => Buffer.from(Float32Array.from(f.t).buffer))]);
const solved = new SolvedTile(file.buffer.slice(file.byteOffset, file.byteOffset + file.length), REF);

// The tile's own grid, 40 m square: an old wall at x = 4, a house, a bench, a trunk.
const geo = { W: 40, H: 40, ox: 10, oy: 10 }, grid = new Grid(geo, 2, null, new Uint8Array(80 * 80));
const at = (x, y) => grid.indexAt(x, y), Z = 200 - REF, CLIMB = 0.6;
for (let y = 0.25; y < 20; y += 0.5) grid.cells[at(4.25, y)] = 255;
const house = (x, y) => x > 7 && x < 9 && y > 7 && y < 9;
for (let x = 7.25; x < 9; x += 0.5) for (let y = 7.25; y < 9; y += 0.5) grid.cells[at(x, y)] = 255;
const bench = at(10.25, 3.25), tree = at(12.25, 5.25), under = at(6.25, 18.25), out = at(-5.25, 5.25);
const standing = new Set([bench, tree, under]);
for (const k of [...standing, out]) grid.cells[k] = 255;
solved.block(grid, CLIMB, house, standing);

const tile = { solved, grid, levels: [], trunkCells: new Map([[tree, { stem: { x: 12.4, y: 5.4, radius: 0.2 } }]]) };
const world = Object.assign(Object.create(TileWorld.prototype), { tileAt: () => tile, facades: { stepAt: () => false } });
const cell = (x, y, level = 0, z = Z, walking = false) => world.cellAt(x, y, level, z, walking);
assert.equal(cell(4.25, 5), 0, 'the old wall is gone with its ground');
assert.equal(cell(8, 8), 255, 'a house is solid');
assert.equal(cell(10.25, 3.25), 255, 'a bench is solid');
assert.equal(cell(11.25, 3.25), 0, 'and the ground beside it free');
assert.equal(cell(12.45, 5.45), 255, 'a trunk is solid');
assert.equal(cell(12.05, 5.05, 0, Z, true), 0, 'one walks right up to a trunk');
assert.equal(cell(12.05, 5.05), 255, 'a car does not');
assert.equal(cell(6.25, 18.25), 255, 'a bench under a deck is solid');
assert.equal(cell(6.25, 18.25, 1, 206 - REF), 0, 'but not for who is on the deck');
assert.equal(cell(13.9, 10), 0, 'the step is told by the heights');
assert.equal(cell(14.1, 10), 255, 'and stops you');
grid.cells[bench] = 0; // (as looseFurniture.ts does when it is knocked over)
assert.equal(cell(10.25, 3.25), 0, 'a bench knocked over is out of the way');
grid.cells[at(2.25, 10.25)] = 255; // (as a market stall set up later does)
assert.equal(cell(2.25, 10.25), 255, 'what is put up later is solid');

// Its fences: one across the solved ground, one outside it, and a hedge on it.
const built = fenceArrays({ fences: [{ kind: 'fence', pts: [[2, 12], [8, 12]] }, { kind: 'fence', pts: [[-8, 12], [-2, 12]] }, { kind: 'hedge', pts: [[2, 14], [8, 14]] }] }, () => Z);
const meshes = Object.fromEntries(['fence', 'hedge', 'rail', 'railing', 'chain'].map(k => {
  const g = new THREE.BufferGeometry();
  for (const n of ['position', 'normal']) g.setAttribute(n, new THREE.BufferAttribute(built[k][n], 3));
  return [k, new THREE.Mesh(g)];
}));
const all = fences.sections('0_0', built.sections, meshes), kept = solved.foldSections(all);
fences.add(kept);
assert.ok(kept.length && kept.length < all.length);
assert.equal(fences.blocks(5, 12, 0.2, 0), false, 'a fence that is not drawn stops nobody');
assert.equal(fences.blocks(-5, 12, 0.2, 0), true, 'one outside the solved ground does');
assert.equal(fences.blocks(5, 14, 0.2, 0), true, 'and a hedge');
const p = meshes.fence.geometry.getAttribute('position'), wide = { in: 0, out: 0 };
for (let k = 0; k < p.count; k += 3) wide[p.getX(k) > 0 ? 'in' : 'out'] += Math.abs(p.getX(k + 1) - p.getX(k)) + Math.abs(p.getY(k + 1) - p.getY(k)) + Math.abs(p.getX(k + 2) - p.getX(k)) + Math.abs(p.getY(k + 2) - p.getY(k));
assert.equal(wide.in, 0, 'what stops nobody is not drawn');
assert.ok(wide.out > 1, 'what does, is');

// A stop shelter on paving and one on grass, a house and the roof of a hall under the street,
// only the house in IPR's model: the tile's worker makes their cells, a wall beside them goes.
const ring = (x0, y0, x1, y1) => [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]];
const outlines = [{ rings: ring(1, 1, 5, 3), unsurveyed: true, shelter: true }, { rings: ring(1, 5, 5, 7) }, { rings: ring(1, 9, 5, 12), unsurveyed: true },
  { rings: ring(1, 13, 5, 15), unsurveyed: true, shelter: true }];
solved.layers.push({ pattern: 'grass', geometry: { position: Float32Array.of(0, Z, -12.5, 6, Z, -12.5, 6, Z, -15.75, 0, Z, -12.5, 6, Z, -15.75, 0, Z, -15.75) } });
// (Enough of a canvas for its grid: outlines filled, lines as wide as they are.)
globalThis.OffscreenCanvas = class {
  constructor(w, h) {
    const px = new Uint8Array(w * h), segments = [];
    let from, start;
    const paint = (style, inside) => { for (let k = 0; k < px.length; k++) if (inside(k % w + 0.5, Math.floor(k / w) + 0.5)) px[k] = style === '#fff' ? 255 : 0; };
    const ctx = { canvas: { width: w, height: h },
      fillRect() { px.fill(ctx.fillStyle === '#fff' ? 255 : 0); }, beginPath() { segments.length = 0; }, closePath() { ctx.lineTo(...start); },
      moveTo(x, y) { start = from = [x, y]; }, lineTo(x, y) { segments.push([from, from = [x, y]]); },
      fill() { paint(ctx.fillStyle, (x, y) => segments.reduce((odd, [a, b]) => odd !== ((a[1] > y) !== (b[1] > y) && x < a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1])), false)); },
      stroke() { paint(ctx.strokeStyle, (x, y) => segments.some(([a, b]) => segDist(x, y, a, b) < ctx.lineWidth / 2)); },
      getImageData: () => ({ data: Uint8Array.from({ length: px.length * 4 }, (_, k) => px[k >> 2]) }) };
    this.getContext = () => ctx;
  }
};
let answer;
globalThis.postMessage = m => { answer = m; };
await import('../src/tileWorker.ts');
await globalThis.onmessage({ data: { id: 1, type: 'land', data: { box: [0, 0, 20, 20], solved: solved.rects, seeds: new Float64Array(), ground: null, bridges: [], structures: [],
  data: { size: [20, 20], origin: [0, 0], bbox: [14.4, 50, 14.5, 50.1], areas: {}, roads: {}, buildings: outlines, walls: [{ kind: 'wall', pts: [[8, 1], [8, 12]] }], sheds: [], passages: [], crossers: [],
    trees: [], tracks: [], walk: [], fences: [], crossings: [], roadEdges: [], furnitureBuildings: [], reserved: new Float32Array() } } } });
assert.equal(answer.error, undefined);
const { cells, standing: stood } = answer.result, stop = new Grid({ W: 20, H: 20, ox: 0, oy: 0 }, 2, null, cells);
assert.equal(stop.at(8, 5), 0, "the tile's own wall is gone");
solved.block(stop, CLIMB, solved.building(outlines, []), stood);
const street = Object.assign(Object.create(TileWorld.prototype), { tileAt: () => ({ ...tile, grid: stop, trunkCells: new Map() }), facades: { stepAt: () => false } });
const free = (x, y) => street.cellAt(x, y, 0, Z) === 0;
assert.ok(!free(1.25, 2) && !free(3, 2) && !free(4.75, 2) && !free(3, 14), 'a stop shelter is solid');
assert.ok(free(3, 0.25) && free(3, 3.75) && free(0.25, 2) && free(5.75, 2), 'and the paving round it free');
assert.ok(!free(3, 6), 'so is a house');
assert.ok(free(3, 11), 'one walks and drives over the roof of the hall');
shelterGlass.addTile('0_0', { buildings: outlines.filter(b => b.shelter).map(b => ({ kind: 'yes', h: 3, rings: b.rings, shelter: 1 })) }, stop, () => Z);
for (const y of [2, 14]) shelterGlass.collide({ x: 3, y: y - 3, h: Math.PI / 2, vx: 0, vy: 14, level: 0, gz: Z, spec: { L: 4, W: 1.8 }, knock() {} });
assert.equal(shelterGlass.shattered, 2);
assert.ok(free(3, 2) && free(3, 14), 'its glass broken, a car goes on through');

// A passage through a house, its lining and the openings in its walls: on the solved floor,
// 1.5 m over the tile's own ground there, and as far over it where it runs on past the edge.
const floor = solved.passageFloor([{ pts: [[3, 18], [3, 22]], w: 2 }]), own = (x, y) => Z - 1.5 + y / 10, on = onSolvedFloor(own, floor);
assert.ok(floor.triangles.length < solved.floors.get(0).t.length, 'only the floor by the passages is sent');
assert.equal(on(3, 19), Z);
assert.ok(Math.abs(on(3, 22) - own(3, 22) - (Z - own(3, 20))) < 1e-6);
assert.equal(on(17, 5), own(17, 5), 'elsewhere the ground is as it was');
assert.equal(solved.passageFloor([]), undefined);
assert.equal(onSolvedFloor(own), own);

// Someone put where nothing is loaded yet (a saved game, a jump across the city): once it is,
// they stand at its height without having moved, or no cell round them would be free.
let here;
const later = Object.assign(Object.create(TileWorld.prototype), { tileAt: () => here, facades: { stepAt: () => false }, terrainRevision: 0 });
const stands = (who, level, z, free, why) => {
  later.track(who);
  assert.deepEqual([who.level, who.gz], [level, z], why);
  assert.equal(later.cellAt(who.x + 0.5, who.y, who.level, who.gz, true), free, why);
};
const load = (tile) => { here = tile; later.terrainRevision++; };
const ground = { ...tile, sample: (x, y) => solved.floors.get(0).at(x, y) };
const who = { x: 3, y: 3 };
stands(who, 0, 0, 255, 'nothing is known of a place not loaded');
load(ground);
stands(who, 0, Z, 0, 'its height is, once it is loaded');
// The same where a tile that was there gives way to the solved one, 2 m higher or lower.
for (const off of [-2, 2]) {
  const old = { grid: new Grid(geo, 2, null, new Uint8Array(80 * 80)), levels: [], trunkCells: new Map(), sample: () => Z + off };
  load(old);
  const standing = { x: 3, y: 3 };
  stands(standing, 0, Z + off, 0, 'on the ground there was');
  load(ground);
  stands(standing, 0, Z, 0, 'and on the solved ground once it takes its place');
}
// Not in a tunnel far below that happens to be at the height nothing loaded has.
const over = { x: 3, y: 3 };
load(undefined);
later.track(over);
load({ ...ground, levels: [{ level: -1, grid: { at: () => 255 }, sample: () => 0 }] });
later.track(over);
assert.deepEqual([over.level, over.gz], [0, Z], 'someone put over a tunnel not loaded yet is on the ground');
// And who stands on ground that is a deck once solved stays up there.
load({ ...ground, sample: () => 206 - REF });
const high = { x: 3, y: 17 };
later.track(high);
load({ ...ground, levels: [{ level: 1, grid: { at: () => 255 }, sample: () => 206 - REF }] });
later.track(high);
assert.deepEqual([high.level, high.gz], [1, 206 - REF], 'who stood on what is a deck now stays on it');
console.log('solved terrain collisions: ok');
