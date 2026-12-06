#!/usr/bin/env node
// Two vehicles meeting on a narrow two-way street lined with parked cars (src/narrowRuns.ts,
// Traffic.update): where they fit past each other they both drive on, slowly; where they
// don't, the second to come waits at the end of the wide street before until the first is
// through. Either way they never drive through each other or the parked cars. Before this
// (AI council topic #9) two cars with 3.4 m between the parked cars passed through each other.
// node scripts/check-narrow-meeting.mjs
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
const { measureStreets } = await import('../src/laneMiddle.ts');
const { meetRoom, MEET_GAP } = await import('../src/narrowRuns.ts');
const { Traffic } = await import('../src/traffic.ts');
const { Car, loadCars, useKit } = await import('../src/car.ts');
const { loadKit } = await import('../src/figures.ts');
const { rng } = await import('../src/map/geo.ts');
const { Scene } = await import('three');
const model = (file) => 'data:model/gltf-binary;base64,' + readFileSync(new URL('../public/' + file, import.meta.url)).toString('base64');
await loadCars(model('cars.glb'));
useKit(await loadKit(model('figures.glb')));

// A wide street (8 m), a narrow one N metres long with bays 2.1 m deep along both kerbs
// (from 8 m in, as no one parks in the mouth of a junction) and `room` metres between
// them, and another wide street, all along y = 0.
const N = 120, WIDE = 80;
const quad = (x0, x1, y0, y1) => [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]];
function street(room) {
  const half = room / 2 + 2.1;
  const roads = [quad(-WIDE - 40, 0, -4, 4), quad(0, N, -half, half), quad(N, N + WIDE + 40, -4, 4)];
  const bays = [quad(8, N - 8, -half, -half + 2.1), quad(8, N - 8, half - 2.1, half)];
  const nodes = [['a', -WIDE], ['b', 0], ['c', N], ['d', N + WIDE]];
  const raw = [];
  for (let i = 0; i < 3; i++) {
    const [u, x0] = nodes[i], [v, x1] = nodes[i + 1], common = { hw: 'residential', width: 8, lanes: 2, oneway: false };
    raw.push({ id: `${u}${v}`, u, v, pts: [[x0, 0], [x1, 0]], ...common }, { id: `${v}${u}`, u: v, v: u, pts: [[x1, 0], [x0, 0]], ...common });
  }
  const measured = new Map(), g = new DriveGraph();
  measureStreets(raw, { roads, bays, box: [-500, -200, N + 500, 200] }, measured);
  g.add(raw, measured);
  return g;
}

function meet(room, kinds, stagger = 0) {
  const g = street(room), narrow = g.byId.get('bc');
  assert(narrow.carriageway && Math.abs(narrow.carriageway.width - room) < 0.15, `${room} m: the narrow street measured ${narrow.carriageway?.width.toFixed(2)} m`);
  const traffic = new Traffic(g, new Scene(), rng(4), 0);
  const parked = [];
  for (let x = 11; x < N - 10; x += 5.5) for (const s of [-1, 1]) {
    const c = new Car('hatch', rng(x), x, s * (room / 2 + 1.05), 0);
    c.mode = 'parked';
    parked.push(c);
  }
  // One from each end, 40 m (and `stagger` more) before the narrow street.
  const cars = [[g.byId.get('ab'), WIDE - 40 - stagger], [g.byId.get('dc'), WIDE - 40]].map(([edge, s], i) => {
    const route = new Route(g, edge, s, () => 0, false);
    const p = route.leg.path.at(route.s), car = new Car(kinds[i], rng(4), p.x, p.y, p.ang);
    car.mode = 'traffic';
    traffic.agents.push({ car, route, speed: edge.speed * 0.6, stuck: 0, jam: 0, ignore: 0, cruise: 1, off: 0 });
    return car;
  });
  const all = [...cars, ...parked];
  const near = (x, y, r) => all.flatMap((c) => c.circles().map(([cx, cy]) => ({ x: cx, y: cy, r: c.r, vx: c.vx ?? 0, vy: c.vy ?? 0, kind: 'car', car: c })))
    .filter((o) => Math.hypot(o.x - x, o.y - y) < r + o.r);
  // The narrow street's lane ends, for telling whether a car is on it.
  const inside = (c) => c.x > -1 && c.x < N + 1;
  let gap = Infinity, parkedGap = Infinity, both = 0, waited = 0, frames = 0;
  // (Each leaves once through, rather than turning round at the dead end and coming back.)
  const through = [false, false], done = () => through[0] && through[1];
  while (frames++ < 60 * 120 && !done()) {
    traffic.update(1 / 60, near);
    for (const [i, c] of cars.entries()) if (!through[i] && (i ? c.x < -15 : c.x > N + 15)) {
      through[i] = true;
      traffic.agents = traffic.agents.filter((t) => t.car !== c);
      c.x = c.y = 1e4;
    }
    const [a, b] = cars;
    if (!through[0] && !through[1]) for (const [ax, ay] of a.circles()) for (const [bx, by] of b.circles()) gap = Math.min(gap, Math.hypot(ax - bx, ay - by) - a.r - b.r);
    for (const c of cars) if (inside(c)) for (const [x, y] of c.circles()) for (const p of parked) if (Math.abs(p.x - x) < 7) for (const [px, py] of p.circles()) parkedGap = Math.min(parkedGap, Math.hypot(px - x, py - y) - c.r - p.r);
    if (inside(a) && inside(b)) both++;
    if (traffic.agents.some((t) => t.runWait)) waited++;
  }
  const fits = meetRoom(narrow, cars[0].spec.W, cars[1].spec.W) >= MEET_GAP;
  return { passed: done(), seconds: frames / 60, gap, parkedGap, together: both / 60, waited: waited / 60, fits, escapes: traffic.narrowEscapes };
}

let rows = 0;
// (A bus doesn't get past parked cars 2.9 m apart at all, and no bus goes down such a street.)
for (const kinds of [['hatch', 'hatch'], ['suv', 'suv'], ['bus', 'hatch']]) {
  for (const room of kinds[0] === 'bus' ? [3.4, 3.8, 4.2, 4.5, 4.8, 5.4] : [2.9, 3.4, 3.8, 4.2, 4.5, 4.8, 5.4]) {
    const r = meet(room, kinds);
    const what = `${kinds.join(' and ')}, ${room} m between the parked cars`;
    console.log(`${what}: ${r.passed ? `through in ${r.seconds.toFixed(0)} s` : 'STUCK'}, ${r.fits ? 'fit past each other' : 'take turns'}, ${r.together.toFixed(1)} s both on it, ${r.waited.toFixed(1)} s waiting, nearest ${r.gap.toFixed(2)} m apart, ${r.parkedGap.toFixed(2)} m from the parked cars`);
    assert(r.passed, `${what}: both get through`);
    assert(r.gap >= 0, `${what}: they don't drive through each other (${r.gap.toFixed(2)} m)`);
    // (A bus on such a street brushes the parked cars, stopping and edging on, as it did
    // before taking turns; it doesn't drive through them.)
    assert(r.parkedGap >= (kinds[0] === 'bus' ? -0.05 : 0), `${what}: nor through the parked cars (${r.parkedGap.toFixed(2)} m)`);
    assert.equal(r.escapes, 0, `${what}: nobody gives up waiting`);
    if (!r.fits) assert(r.together < 0.5 && r.waited > 0, `${what}: one waits while the other is on the narrow street (${r.together.toFixed(1)} s together)`);
    rows++;
  }
}
// Arriving a little apart: the second to come waits, whichever end it comes from.
for (const stagger of [15, -15]) {
  const r = meet(3.4, ['hatch', 'hatch'], stagger);
  assert(r.passed && r.gap >= 0 && r.together < 0.5, `arriving ${stagger} m apart: one waits (${r.together.toFixed(1)} s together, ${r.gap.toFixed(2)} m)`);
}
// A narrow dead end: of two cars driving in one behind the other, the second waits at its
// mouth until the first has turned round and come back out (Nad obcí II, 405 m long).
{
  const room = 3.8, half = room / 2 + 2.1, D = 100;
  const roads = [quad(-WIDE - 40, 0, -4, 4), quad(0, D + 10, -half, half)];
  const bays = [quad(8, D - 8, -half, -half + 2.1), quad(8, D - 8, half - 2.1, half)];
  const common = { hw: 'residential', width: 8, lanes: 2, oneway: false };
  const raw = [
    { id: 'ab', u: 'a', v: 'b', pts: [[-WIDE, 0], [0, 0]], ...common }, { id: 'ba', u: 'b', v: 'a', pts: [[0, 0], [-WIDE, 0]], ...common },
    { id: 'bc', u: 'b', v: 'c', pts: [[0, 0], [D, 0]], ...common }, { id: 'cb', u: 'c', v: 'b', pts: [[D, 0], [0, 0]], ...common },
  ];
  const measured = new Map(), g = new DriveGraph();
  measureStreets(raw, { roads, bays, box: [-500, -200, D + 500, 200] }, measured);
  g.add(raw, measured);
  const traffic = new Traffic(g, new Scene(), rng(4), 0);
  const cars = [50, 30].map((s) => {
    const edge = g.byId.get('ab'), route = new Route(g, edge, s, () => 0, false);
    const p = route.leg.path.at(s), car = new Car('hatch', rng(4), p.x, p.y, p.ang);
    car.mode = 'traffic';
    traffic.agents.push({ car, route, speed: 3, stuck: 0, jam: 0, ignore: 0, cruise: 1, off: 0 });
    return car;
  });
  const near = (x, y, r) => cars.flatMap((c) => c.circles().map(([cx, cy]) => ({ x: cx, y: cy, r: c.r, vx: c.vx ?? 0, vy: c.vy ?? 0, kind: 'car', car: c })))
    .filter((o) => Math.hypot(o.x - x, o.y - y) < r + o.r);
  const back = [false, false], inside = [false, false];
  let gap = Infinity, both = 0, frames = 0;
  while (frames++ < 60 * 150 && !(back[0] && back[1])) {
    traffic.update(1 / 60, near);
    for (const [i, c] of cars.entries()) {
      if (c.x > 5) inside[i] = true;
      if (!back[i] && inside[i] && c.x < -25) { back[i] = true; traffic.agents = traffic.agents.filter((t) => t.car !== c); c.x = 1e4 * (i + 1); }
    }
    if (back[0] || back[1]) continue;
    const [a, b] = cars;
    if (a.x > 1 && b.x > 1) both++;
    for (const [ax, ay] of a.circles()) for (const [bx, by] of b.circles()) gap = Math.min(gap, Math.hypot(ax - bx, ay - by) - a.r - b.r);
  }
  console.log(`Dead end: both back out in ${(frames / 60).toFixed(0)} s, ${(both / 60).toFixed(1)} s both in it, nearest ${gap.toFixed(2)} m apart`);
  assert(back[0] && back[1], 'dead end: both cars come back out');
  assert(gap >= 0 && both === 0, `dead end: one at a time (${(both / 60).toFixed(1)} s together, ${gap.toFixed(2)} m)`);
}
console.log(`Narrow meeting checks passed (${rows} meetings)`);
