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
const { roadPaint, zebras } = await import('../src/ground.ts');
const { measureStreets } = await import('../src/laneMiddle.ts');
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

// Where the technical map has the carriageway, the middle is measured across the street
// all along it: here the surveyed street drifts 3 m south of OSM's line from one end to
// the other (as Na Petynce does), cut at x = 60 as a tile's edge cuts it, with TSK's bays
// along both kerbs, the north ones drawn half a metre off. The lanes and the centre line
// follow the street's middle less a parallel bay's depth (2.1 m) either side.
{
  const quad = (x0, x1, y0a, y1a, y0b, y1b) => [[[x0, y0a], [x1, y0b], [x1, y1b], [x0, y1a]]];
  const at = (x, y0, y1) => y0 + (y1 - y0) * x / LENGTH;
  const road = (x0, x1) => quad(x0, x1, at(x0, -9, -6), at(x0, 1.5, 4.5), at(x1, -9, -6), at(x1, 1.5, 4.5));
  const roads = [road(0, 60), road(60, LENGTH)];
  // South bays 2 m deep along the kerb; north ones drawn 0.5 m into the pavement, 2.2 m across.
  const bays = [quad(0, LENGTH, at(0, -9, -6), at(0, -7, -4), at(LENGTH, -9, -6), at(LENGTH, -7, -4)),
    quad(0, LENGTH, at(0, -0.2, 2.8), at(0, 2, 5), at(LENGTH, -0.2, 2.8), at(LENGTH, 2, 5))];
  const measured = new Map(), g = new DriveGraph(), box = [-100, -100, LENGTH + 100, 100];
  const raw = street({ kerb: [7, 3] }).raw;
  measureStreets(raw, { roads, bays, box }, measured);
  const [east, west] = g.add(raw, measured);
  assert(east.carriageway && west.carriageway, 'the street is measured');
  near(east.carriageway.width, 6.3, 0.05, 'the width between the bays (10.5 m less 2.1 m each side)');
  // Halfway between the bays' standard depths at each point: from 3.25 m south to 0.25 m south.
  for (const x of [20, 60, 100]) {
    const want = (at(x, -9, -6) + 2 + at(x, 1.5, 4.5) - 2) / 2;
    const c = east.carriageway.pts.reduce((b, p) => (Math.abs(p[0] - x) < Math.abs(b[0] - x) ? p : b));
    near(c[1], want, 0.15, `the middle at x = ${x}`);
    const lane = east.path.at(x).y, back = west.path.at(LENGTH - x).y;
    near((lane + back) / 2, want, 0.15, `the lanes either side of it at x = ${x}`);
  }
  near(west.middle, -east.middle, 1e-9, 'both directions share it');
  assert.equal(measured.size, 2, 'each street measured once');
  // The paint draws its centre line along the measured middle.
  const piece = (e, r) => ({ ...r, carriageway: { width: e.carriageway.width, middle: 0 }, centre: [e.carriageway.pts] });
  const { dashed } = roadPaint([piece(east, raw[0]), piece(west, raw[1])], []);
  assert.equal(dashed.length, 1, 'one centre line');
  assert.deepEqual(dashed[0], east.u < east.v ? east.carriageway.pts : west.carriageway.pts, 'the centre line on the middle');
  // Without the survey under most of the line, or with the street reaching to the edge of
  // the tiles surveyed, the kerbs' rule.
  for (const [what, survey] of [['a survey under a third of the street', { roads: [road(0, 40)], bays, box }],
    ['a street reaching the edge of the survey', { roads, bays, box: [-10, -100, LENGTH + 100, 100] }]]) {
    const m = new Map(), off = new DriveGraph().add((measureStreets(raw, survey, m), raw), m);
    assert.equal(off[0].carriageway, undefined, `${what}: OSM's line and the kerbs`);
  }
  // Angled bays (5 m across) lying half on the pavement, as on Lípová: only the 2.5 m on
  // the asphalt (and half a metre for how loosely bays are drawn) come off it, not an
  // angled bay's full 4.5 m.
  {
    const deep = [quad(0, LENGTH, at(0, -9, -6), at(0, -4, -1), at(LENGTH, -9, -6), at(LENGTH, -4, -1)).map((r) => r.map(([x, y]) => [x, y - 2.5]))];
    const m = new Map(), [e] = new DriveGraph().add((measureStreets(raw, { roads, bays: [...deep, bays[1]], box }, m), raw), m);
    near(e.carriageway.width, 10.5 - 3 - 2.1, 0.1, 'angled bays half on the pavement: only their part on the asphalt off');
  }
  console.log(`Surveyed street: middle ${east.carriageway.pts[3][1].toFixed(2)} m at x = ${east.carriageway.pts[3][0].toFixed(0)}, ${east.carriageway.pts.at(-4)[1].toFixed(2)} m at x = ${east.carriageway.pts.at(-4)[0].toFixed(0)}, ${east.carriageway.width.toFixed(2)} m wide`);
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

// U Branek × U Továren. The crossing sits exactly where two lanes become
// one. The diagonal from the east gains a lane only inside the junction.
{
  const box = [-50, -50, 50, 50];
  const edge = (u, v, a, b, lanes) => ({ u, v, pts: [a, b], lanes, width: lanes * 3.5, hw: 'tertiary', oneway: true });
  const north = edge('n', 'x', [0, 30], [0, 0], 2);
  const link = { ...edge('x', 'j', [0, 0], [0, -11], 1), hw: 'tertiary_link' };
  const east = edge('e', 'y', [30, -7], [6, -7], 1);
  const diagonal = edge('y', 'j', [6, -7], [0, -11], 2);
  const edges = [link, diagonal, north, east];
  const paint = roadPaint(edges, [], [], box);
  assert.deepEqual(paint.dashed, [north.pts]);
  assert.equal(paint.solid.length, 2, 'only the northern approach has edge lines');
  assert.equal(roadPaint([east, diagonal], [], [], box).dashed.length, 1, 'keep an ordinary lane gain');
  assert.equal(roadPaint(edges, [], [], [-50, -50, 6, 50]).dashed.length, 2, 'keep a clipped approach');

  const crossing = [[[-9, 0], [0, 0], [9, 0]]];
  const road = [[[[-10, -2], [10, -2], [8, 2], [-8, 2]]]];
  const bars = zebras(crossing, edges, road, box);
  assert.equal(bars.length, 17, 'the zebra spans the flared mouth');
  assert.deepEqual(zebras(crossing, [...edges].reverse(), road, box), bars);
  const open = [[[[-35, -2], [35, -2], [35, 2], [-35, 2]]]];
  assert.equal(zebras(crossing, edges, open, box).length, 10, 'do not extend down a side street');
}

// A staggered crossing turns on the refuge. The four measured kerbs
// belong to the same crossing even when the tile cut misses the footway.
{
  const path = [[[-8, 0], [0, 0], [0, 2], [8, 2]]];
  const edges = [{ pts: [[0, -15], [0, 15]], width: 15, hw: 'primary' }];
  const survey = { skip: [0], legs: [
    [[-8, 0], [-2, 0], [0, 1], 'primary'], [[2, 2], [8, 2], [0, 1], 'primary'],
  ] };
  const rect = (a, b, low, high) => [[[a, low], [b, low], [b, high], [a, high]]];
  const road = (low, high) => [rect(-8, -2, low, high), rect(2, 8, low, high)];
  const ends = [];
  const bars = zebras(path, edges, road(-9, 9), [-10, -9, 10, 9], ends, undefined, survey);
  assert.equal(bars.length, 10);
  assert.ok(bars.every((bar) => bar.every(([x]) => Math.abs(x) > 2)));
  assert.deepEqual(ends.map((e) => e.at).sort((a, b) => a[0] - b[0]), [[-8, 0], [-2, 0], [2, 2], [8, 2]]);
  const split = [];
  const pieces = [
    ...zebras([], [], road(-9, -.75), [-10, -9, 10, -.75], split, undefined, { ...survey, skip: [] }),
    ...zebras(path, edges, road(-.75, 9), [-10, -.75, 10, 9], split, undefined, survey),
  ];
  assert.deepEqual(split, ends);
  for (const [[x, y], [, z]] of bars) {
    const parts = pieces.filter(([[px]]) => px === x);
    const length = parts.reduce((sum, [[, a], [, b]]) => sum + b - a, 0);
    assert.ok(Math.abs(length - (z - y)) < 1e-6, 'same stripe spacing and length across tile cuts');
  }
  const corner = [[[-8, -2], [-2, -2], [-2, 0], [-5, 2], [-8, 2]]];
  const cut = zebras([], [], [corner], [-10, -9, 10, 9], [], undefined, { skip: [], legs: [survey.legs[0]] });
  assert.equal(cut.length, 5);
  for (const bar of cut) for (const [x, y] of bar) assert.ok(x <= -2 - 1.5 * Math.max(0, y) + 1e-6);
}

// Inferred paint needs both the graph and asphalt under the strokes.
{
  const box = [-60, -60, 60, 60];
  const road = [[[[-55, -55], [55, -55], [55, 55], [-55, 55]]]];
  const edge = (u, v, a, b) => ({ u, v, pts: [a, b], lanes: 2, width: 7, hw: 'tertiary' });
  const west = edge('a', 'b', [-40, 0], [0, 0]), east = edge('b', 'c', [0, 0], [40, 0]);
  const side = { ...edge('b', 'd', [0, 0], [0, 30]), hw: 'residential', lanes: null };
  const tee = [west, east, side];
  const paint = roadPaint(tee, [], road, box);
  assert.equal(paint.solid.length, 6, 'two approach lines and four continuation dashes');
  assert.deepEqual(paint.dashed, [[[-40, 0], [-15.5, 0]], [[15.5, 0], [40, 0]]]);
  assert.equal(roadPaint(tee, [], road, box, [[[6, 0], [9, 0]]]).solid.length, 0, 'skip the pair at a zebra');
  assert.equal(roadPaint([west, east, { ...side, hw: 'tertiary', lanes: 2 }], [], road, box).solid.length, 0,
    'skip ambiguous through roads');
  const fork = [west, edge('b', 'c', [0, 0], [40, 9]), edge('b', 'd', [0, 0], [40, -9])]
    .map(e => ({ ...e, hw: 'primary', oneway: true, lanes: 1, width: 3.5 }));
  const bars = roadPaint(fork, [], road, box).hatching;
  assert(bars.length >= 3 && bars.every(([a, b]) => a[1] < 0 && b[1] > 0), 'hatch the gap between the branches');
  assert.deepEqual(roadPaint([...fork].reverse(), [], road, box).hatching, bars);
  const island = [[7, -.3], [7, .3], [30, .3], [30, -.3]];
  assert.equal(roadPaint(fork, [], [[road[0][0], island]], box).hatching.length, 0, 'respect a raised island');
  assert.equal(roadPaint(fork, [[[-40, 0], [40, 0]]], road, box).hatching.length, 0, 'leave tram tracks clear');
}

// Poděbradská: two surveys of the same two lanes miss by 1.8 m at their join.
{
  const piece = (u, v, start, y) => {
    const centre = Array.from({ length: 11 }, (_, i) => [start + i * 4, y]);
    return { u, v, hw: 'primary', width: 7.5, lanes: 2, oneway: true, pts: [[start, 0], [start + 40, 0]],
      centre: [centre], carriageway: { width: 7.5, middle: 0 } };
  };
  const a = piece('a', 'b', 0, 1), b = piece('b', 'c', 40, 2.8);
  const { dashed, solid } = roadPaint([b, a], []);
  assert.equal(dashed.length, 1, 'one continuous divider');
  assert.equal(solid.length, 2, 'neither edge line stops at the split');
  for (const line of [...dashed, ...solid]) {
    for (let i = 1; i < line.length; i++) assert(Math.abs(line[i][1] - line[i - 1][1]) < 0.4, 'no abrupt sideways step');
  }
  near(dashed[0][10][1], 1.9, 1e-9, 'the two surveys meet halfway');
  assert.equal(a.centre[0].at(-1)[1], 1, 'paint leaves the driving graph untouched');
  const side = { u: 'b', v: 'd', hw: 'residential', width: 8, pts: [[40, 0], [40, -30]] };
  assert.equal(roadPaint([a, b, side], []).solid.length, 3, 'a side street still interrupts the edge line');
  assert.equal(roadPaint([a, { ...b, lanes: 3 }], []).dashed.length, 3, 'a lane gain stays separate');
}

// Starý Hloubětín: the four-lane section starts while the kerb is still
// two metres inside its eventual position. The opposite side stays straight.
{
  const centre = Array.from({ length: 11 }, (_, i) => [i * 4, 0]);
  const edge = { u: 'a', v: 'b', hw: 'primary', width: 12, lanes: 4, oneway: true,
    pts: [[0, 0], [40, 0]], centre: [centre], carriageway: { width: 12, middle: 0 } };
  const road = [[[[-1, -4], [8, -4], [24, -6], [41, -6], [41, 6], [-1, 6]]]];
  const original = roadPaint([edge], []);
  const painted = roadPaint([edge], [], road, [-10, -10, 50, 10]);
  assert.deepEqual(painted.dashed, original.dashed, 'keep the lane dividers and dash phase');
  assert.deepEqual(painted.solid[1], original.solid[1], 'opposite kerb stays straight');
  for (const [x, y] of painted.solid[0]) {
    const kerb = -4 - Math.min(2, Math.max(0, (x - 8) / 8));
    near(y, kerb + .4, 1e-6, 'edge stripe stays on asphalt through the taper');
  }
  assert.deepEqual(roadPaint([edge], [], road, [-10, -4, 50, 10]).solid[0][0],
    original.solid[0][0], 'a tile cut is not a kerb');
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
