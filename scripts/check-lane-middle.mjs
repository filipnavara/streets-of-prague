#!/usr/bin/env node
// Where the cars drive and where the lane paint goes, on streets whose OSM line is not in
// the middle (src/laneMiddle.ts): both keep to the middle between the surveyed kerbs, and
// the cars stay off the pavement. Na Petynce's line runs 2.3 m north of the middle; its
// westbound cars drove with their wheels on the north pavement.
// node scripts/check-lane-middle.mjs
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import ts from 'typescript';

registerHooks({ load(url, context, next) {
  if (!url.endsWith('.ts')) return next(url, context);
  const source = readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '({})');
  return { format: 'module', shortCircuit: true, source: ts.transpileModule(source, {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext },
  }).outputText };
}});
globalThis.location = { search: '' };
globalThis.self = globalThis;
Object.defineProperty(globalThis, 'localStorage', { value: { getItem: () => null, setItem: () => {} }, configurable: true });
globalThis.ProgressEvent = class extends Event { constructor(type, init) { super(type); Object.assign(this, init); } };
const { DriveGraph, Route } = await import('../src/network.ts');
const { roadPaint } = await import('../src/ground.ts');
const { carriagewayWidth } = await import('../src/laneMiddle.ts');
const { Traffic } = await import('../src/traffic.ts');
const { Car, loadCars, useKit } = await import('../src/car.ts');
const { loadKit } = await import('../src/figures.ts');
const { rng } = await import('../src/map/geo.ts');
const { Scene } = await import('three');
const near = (a, b, tol, what) => assert(Math.abs(a - b) <= tol, `${what}: ${a.toFixed(2)}, wanted ${b.toFixed(2)}`);

// A street running east along y = 0. An edge's right is south (-y) going east, north going
// west; `kerb` is [right, left] as the edge runs.
const LENGTH = 120, pts = [[0, 0], [LENGTH, 0]];
const street = (over = {}) => {
  const { kerb, park, ...rest } = over;
  const g = new DriveGraph();
  const raw = [
    { id: 'e', u: 'a', v: 'b', pts, hw: 'residential', width: 7, lanes: 2, oneway: false, kerb, park, ...rest },
    { id: 'w', u: 'b', v: 'a', pts: [...pts].reverse(), hw: 'residential', width: 7, lanes: 2, oneway: false,
      kerb: kerb?.back ?? (kerb && [kerb[1], kerb[0]]), park: park && [park[1], park[0]], ...rest },
  ];
  const [east, west] = g.add(raw);
  return { g, raw, east, west };
};
// Lane centres as y: south of the line is negative.
const lanes = ({ east, west }) => ({ east: -east.laneOffset, west: west.laneOffset });

// Na Petynce (tile 43_65): kerbs 6.86 m south and 2.24 m north of OSM's line, measured a
// little differently along each direction.
const petynce = street({ kerb: Object.assign([6.86, 2.24], { back: [2.26, 6.75] }) });
{
  const { east, west } = petynce, y = lanes(petynce);
  near(east.middle, -west.middle, 1e-9, 'both directions share one middle');
  near(east.middle, 2.28, 0.01, "the middle, south of OSM's line");
  const south = -6.86, north = 2.24, middle = (south + north) / 2;
  near((y.east + y.west) / 2, middle, 0.05, 'the lanes lie either side of the middle between the kerbs');
  assert(y.east - south >= 2.5 && north - y.west >= 2.5, `each lane's middle 2.5 m or more from its kerb: ${(y.east - south).toFixed(2)}, ${(north - y.west).toFixed(2)}`);
  // The paint: the dashed line between the lanes.
  const { dashed } = roadPaint(petynce.raw, []);
  assert.equal(dashed.length, 1, 'one centre line');
  for (const [, py] of dashed[0]) near(py, (y.east + y.west) / 2, 0.05, 'the centre line between the lanes');
  console.log(`Na Petynce: lanes at ${(y.east - south).toFixed(2)} m and ${(north - y.west).toFixed(2)} m from their kerbs, the centre line ${(-dashed[0][0][1]).toFixed(2)} m south of OSM's line`);
}

// Where the old rule stays: no kerbs, one kerb, a middle too far off, kerbs far apart.
for (const [what, over] of [
  ['no kerbs', {}],
  ['only one kerb', { kerb: Object.assign([6.86, null], { back: [null, 6.86] }) }],
  ['a lay-by: the middle 3.5 m off', { kerb: [9, 2] }],
  ['a square beside the street', { kerb: [15, 12] }],
]) {
  const s = street(over), y = lanes(s);
  assert.equal(s.east.middle, 0, `${what}: OSM's line stays the middle`);
  near(y.east, -Math.min(1.75, (over.kerb?.[0] ?? Infinity) - 1), 1e-9, `${what}: eastbound lane as before`);
  const [dash] = roadPaint(s.raw, []).dashed;
  assert(dash.every(([, py]) => py === 0), `${what}: the centre line on OSM's line`);
}

// Cars parked along a kerb, as OSM says, take their room off that side.
{
  const s = street({ kerb: [6.86, 2.24], park: ['parallel', null] });
  near(s.east.middle, (6.86 - 2 - 2.24) / 2, 1e-9, 'a parking lane on the south side');
}

// TSK's parking bays along both kerbs (as at Na Petynce: the north bay reaches past OSM's
// line). The carriageway is the street between them, wherever the tiles cut the bays.
{
  const strip = (x0, x1, y0, y1) => [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]];
  const bays = [strip(0, 60, -0.4, 2.3), strip(60, LENGTH, -0.4, 2.3), strip(0, LENGTH, -7, -5)]; // cut at x = 60
  const kerb = Object.assign([6.86, 2.24], { back: [2.26, 6.75] });
  const g = new DriveGraph(), reach = new Map();
  const raw = street({ kerb }).raw;
  const [east, west] = g.add(raw, bays, reach);
  near(east.bays[0], 5, 0.01, 'the south bays 5 m south of the line');
  near(east.bays[1], -0.4, 0.01, 'the north bays 0.4 m south of it');
  near(east.middle, 2.7, 0.06, 'the middle between the bays');
  near(-west.middle, east.middle, 1e-9, 'both directions share it');
  const { dashed } = roadPaint(raw.map((e, n) => ({ ...e, bays: [east, west][n].bays })), []);
  for (const [, py] of dashed[0]) near(py, -east.middle, 1e-9, 'the centre line between the bays');
  assert.equal(reach.size, 2, 'each edge measured once');
  // Bays only along the start of a side don't line it.
  const short = new DriveGraph().add(raw, [strip(0, 40, -7, -5)]);
  assert.equal(short[0].bays, undefined, 'bays along a third of the street count for nothing');
  console.log(`Bays at Na Petynce: middle ${east.middle.toFixed(2)} m south of OSM's line, ${carriagewayWidth({ ...raw[0], bays: east.bays }).toFixed(2)} m between them`);
}

// A one-way street of several lanes keeps them against the right kerb (Sokolská).
{
  const g = new DriveGraph();
  const [e] = g.add([{ id: 'o', u: 'a', v: 'b', pts, hw: 'primary', width: 10.5, lanes: 3, oneway: true, kerb: [6.25, 5] }]);
  near(e.middle, 1, 1e-9, 'one-way: the middle a lane-and-a-half from the right kerb');
  near(e.laneOffset, 1, 1e-9, 'one-way: the middle lane');
  const { dashed } = roadPaint([{ u: 'a', v: 'b', pts, hw: 'primary', width: 10.5, lanes: 3, oneway: true, kerb: [6.25, 5] }], []);
  assert.deepEqual(dashed.map((l) => +(-l[0][1]).toFixed(2)), [2.75, -0.75], 'one-way: the dividers either side of the middle lane');
}

// Two cars meeting on Na Petynce pass each other off the pavement, through the real Traffic.update.
{
  const model = (file) => 'data:model/gltf-binary;base64,' + readFileSync(new URL('../public/' + file, import.meta.url)).toString('base64');
  await loadCars(model('cars.glb'));
  useKit(await loadKit(model('figures.glb')));
  const { g, east, west } = street({ kerb: Object.assign([6.86, 2.24], { back: [2.26, 6.75] }) });
  const traffic = new Traffic(g, new Scene(), rng(4), 0);
  const cars = [east, west].map((edge) => {
    const route = new Route(g, edge, 4, () => 0, false);
    const p = route.leg.path.at(route.s), car = new Car('suv', rng(4), p.x, p.y, p.ang);
    car.mode = 'traffic';
    traffic.agents.push({ car, route, speed: edge.speed * 0.6, stuck: 0, jam: 0, ignore: 0, cruise: 0.9, off: 0 });
    return car;
  });
  const obstacles = () => cars.flatMap((c) => c.circles().map(([x, y]) => ({ x, y, z: c.gz, r: c.r, vx: c.vx, vy: c.vy, kind: 'car', car: c })));
  let north = Infinity, south = Infinity, frames = 0;
  while (frames++ < 60 * 30 && !(cars[0].x > cars[1].x + 6)) {
    traffic.update(1 / 60, (x, y, r) => obstacles().filter((o) => Math.hypot(o.x - x, o.y - y) < r + o.r));
    for (const c of cars) for (const [, y] of c.circles()) { north = Math.min(north, 2.24 - (y + c.r)); south = Math.min(south, y - c.r + 6.86); }
  }
  assert(cars[0].x > cars[1].x + 6, 'they passed each other');
  assert(north > 0.3 && south > 0.3, `bodies off the kerbs: ${north.toFixed(2)} m from the north one, ${south.toFixed(2)} m from the south one`);
  console.log(`Passing on Na Petynce: bodies ${north.toFixed(2)} m from the north kerb, ${south.toFixed(2)} m from the south one`);
}
console.log('Lane middle checks passed');
