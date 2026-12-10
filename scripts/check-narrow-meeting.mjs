#!/usr/bin/env node
// Two vehicles meeting on a narrow two-way street lined with parked cars (src/narrowRuns.ts,
// Traffic.update): where they fit past each other they both drive on, slowly; where they
// don't, the second to come waits at the end of the wide street before until the first is
// through. Either way they never drive through each other or the parked cars. A street
// narrow for a stretch only is taken in turns as a whole (docs/narrow-streets.md), and
// its lane keeps to the middle and slows only along that stretch.
// No car starts on a narrow street. Before this (AI council topic #9)
// two cars with 3.4 m between the parked cars passed through each other.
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
const { narrowAt, narrowOf, mayEnter, runAhead, placeRoom, placeWidth, MEET_GAP } = await import('../src/narrowRuns.ts');
const { Traffic } = await import('../src/traffic.ts');
const { Car, loadCars, useKit } = await import('../src/car.ts');
const { loadKit } = await import('../src/figures.ts');
const { rng } = await import('../src/map/geo.ts');
const { Scene } = await import('three');
const model = (file) => 'data:model/gltf-binary;base64,' + readFileSync(new URL('../public/' + file, import.meta.url)).toString('base64');
await loadCars(model('cars.glb'));
useKit(await loadKit(model('figures.glb')));

// A wide street (8 m), a narrow one N metres long with bays 2.1 m deep along both kerbs
// (from 8 m in, as no one parks in the mouth of a junction, or only along `pinch`, where
// the street is narrow for a stretch only) and `room` metres between them, and another
// wide street, all along y = 0.
const WIDE = 80;
const quad = (x0, x1, y0, y1) => [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]];
function street(room, N, pinch) {
  const half = room / 2 + 2.1, [p0, p1] = pinch ?? [8, N - 8];
  const roads = [quad(-WIDE - 40, 0, -4, 4), quad(0, N, -half, half), quad(N, N + WIDE + 40, -4, 4)];
  const bays = [quad(p0, p1, -half, -half + 2.1), quad(p0, p1, half - 2.1, half)];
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

function meet(room, kinds, stagger = 0, N = 120, pinch = null) {
  const g = street(room, N, pinch), narrow = g.byId.get('bc'), [p0, p1] = pinch ?? [8, N - 8];
  const tight = narrowAt(narrow, (p0 + p1) / 2);
  assert(tight && Math.abs(placeWidth(tight) - room) < 0.15, `${room} m: the narrow stretch measured ${tight && placeWidth(tight).toFixed(2)} m`);
  if (!pinch) assert(Math.abs(narrow.carriageway.width - room) < 0.15, `${room} m: the narrow street measured ${narrow.carriageway?.width.toFixed(2)} m`);
  const traffic = new Traffic(g, new Scene(), rng(4), 0);
  const parked = [];
  for (let x = p0 + 3; x < p1 - 2; x += 5.5) for (const s of [-1, 1]) {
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
  // The narrow street's ends, for telling whether a car is on it.
  const inside = (c) => c.x > tight.a - 1 && c.x < tight.b + 1;
  let gap = Infinity, parkedGap = Infinity, both = 0, waited = 0, frames = 0, waitAt = [], fast = 0;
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
    for (const t of traffic.agents) if (t.runWait && t.speed < 0.3) waitAt.push(t.car.x);
    // (How fast either drives along the wide part of the street.)
    for (const c of cars) if (c.x > 10 && c.x < N - 10 && (c.x < p0 - 10 || c.x > p1 + 10)) fast = Math.max(fast, Math.hypot(c.vx ?? 0, c.vy ?? 0));
  }
  const fits = placeRoom(tight, cars[0].spec.W, cars[1].spec.W) >= MEET_GAP;
  return { passed: done(), seconds: frames / 60, gap, parkedGap, together: both / 60, waited: waited / 60, fits, escapes: traffic.narrowEscapes, waitAt, fast };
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
// A street narrow for 40 m only, in the middle of 200: they take turns on the street, the
// second waiting before it, and drive its wide parts at the street's usual speed.
for (const stagger of [0, 15, -15]) {
  const N = 200, pinch = [80, 120], r = meet(3.4, ['hatch', 'hatch'], stagger, N, pinch);
  const what = `pinch, arriving ${stagger} m apart`, waits = r.waitAt.length ? [Math.min(...r.waitAt), Math.max(...r.waitAt)] : null;
  console.log(`${what}: through in ${r.seconds.toFixed(0)} s, ${r.together.toFixed(1)} s both on the street, waited ${r.waited.toFixed(1)} s at x ${waits?.map((x) => x.toFixed(0)).join('–')}, nearest ${r.gap.toFixed(2)} m apart, ${r.parkedGap.toFixed(2)} m from the parked cars, ${(r.fast * 3.6).toFixed(0)} km/h on the wide part`);
  assert(r.passed && r.gap >= 0 && r.parkedGap >= 0 && r.escapes === 0, `${what}: both through, clear of each other and the parked cars`);
  assert(r.together < 0.5 && waits, `${what}: one waits while the other is on the street (${r.together.toFixed(1)} s together)`);
  assert(r.waitAt.every((x) => x < 0 || x > N), `${what}: it waits before the street (x ${waits.join(', ')})`);
  assert(r.fast > 7, `${what}: the wide part at its usual speed (${(r.fast * 3.6).toFixed(0)} km/h)`);
  rows++;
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
// No car starts on a narrow street: one put there held it without the streets ahead, and
// in a grid of narrow streets two cars then stood face to face where two narrow streets
// join, each holding the other's street. They start on the wide streets either side.
for (const room of [3.4, 4.8]) {
  const g = street(room, 120), traffic = new Traffic(g, new Scene(), rng(7), 0);
  let on = 0, all = 0;
  for (let i = 0; i < 300; i++) {
    const a = traffic.spawn(null);
    if (!a) continue;
    all++;
    if (['bc', 'cb'].includes(a.route.leg.edge.id)) on++;
    traffic.agents.length = 0;
  }
  console.log(`Starting cars, ${room} m between the parked cars: ${on} of ${all} on the narrow street`);
  assert(all > 200 && on === 0, `${room} m: ${on} of ${all} cars started on the narrow street`);
}
// Nor right at the end of a wide street, already moving, where it rolls into the narrow
// street beyond before it could stop to wait for it: it comes to the narrow street with
// room to brake.
{
  const g = street(3.4, 120), traffic = new Traffic(g, new Scene(), rng(9), 0);
  let late = 0, all = 0;
  for (let i = 0; i < 600; i++) {
    const a = traffic.spawn(null);
    if (!a) continue;
    all++;
    const run = runAhead(a.route, a.car.spec.L);
    if (run && run.wait - a.car.spec.L / 2 - 1 < a.speed * a.speed / 6 + 2) late++;
    traffic.agents.length = 0;
  }
  console.log(`Starting cars: ${late} of ${all} too near the narrow street to stop before it`);
  assert(all > 400 && late === 0, `${late} of ${all} cars started too near the narrow street to stop`);
}

// Turning down another street to get out of the way (Traffic.turnAside, AI council topic
// #14). A car waiting at junction j to go east into a narrow street takes the fewest
// streets from j to a wide street it could wait on, none of them a dead end, and claims
// every narrow street on the way at once; or, with no such way, stays put. (Claiming only
// the first street, it stood at that street's far end waiting for the next one, held by
// an oncoming car that waited for the street it held.) Streets: [from, to, from point,
// to point, room between the parked cars or null for a wide street], straight, along x or y.
function grid(list) {
  const roads = [], bays = [], raw = [];
  for (const [u, v, a, b, room] of list) {
    const half = room ? room / 2 + 2.1 : 4, horiz = a[1] === b[1], ext = room ? 0 : 4;
    const [lo, hi] = horiz ? [Math.min(a[0], b[0]), Math.max(a[0], b[0])] : [Math.min(a[1], b[1]), Math.max(a[1], b[1])];
    const box = (l0, l1, c0, c1) => horiz ? quad(l0, l1, a[1] + c0, a[1] + c1) : quad(a[0] + c0, a[0] + c1, l0, l1);
    roads.push(box(lo - ext, hi + ext, -half, half));
    if (room) bays.push(box(lo + 8, hi - 8, -half, -half + 2.1), box(lo + 8, hi - 8, half - 2.1, half));
    const common = { hw: 'residential', width: 8, lanes: 2, oneway: false };
    raw.push({ id: `${u}${v}`, u, v, pts: [a, b], ...common }, { id: `${v}${u}`, u: v, v: u, pts: [b, a], ...common });
  }
  const measured = new Map(), g = new DriveGraph();
  measureStreets(raw, { roads, bays, box: [-600, -600, 600, 600] }, measured);
  g.add(raw, measured);
  return g;
}
const BASE = [['w', 'j', [-100, 0], [0, 0], null], ['j', 'e', [0, 0], [100, 0], 3.4], ['e', 'f', [100, 0], [220, 0], null]];
const NORTH = (beyond) => [['j', 'n', [0, 0], [0, 60], 3.4], ['n', 'm', [0, 60], [0, 120], beyond], ['m', 'o', [0, 120], [0, 240], null], ['o', 'p', [0, 240], [120, 240], null]];
const SOUTH = (on) => [['j', 's', [0, 0], [0, -80], null], ...(on ? [['s', 't', [0, -80], [0, -200], null]] : [])];
function aside(list, held = []) {
  const g = grid([...BASE, ...list]), traffic = new Traffic(g, new Scene(), rng(3), 0);
  const on = g.byId.get('wj'), next = g.byId.get('je');
  assert(narrowOf(next) && !narrowOf(on), 'the street east is narrow, the one it is on wide');
  const route = new Route(g, on, 85, rng(5), false);
  route.follow([next]); route.plan = null; route.extend();
  const car = new Car('hatch', rng(1), -15, 0, 0);
  car.mode = 'traffic';
  const a = { car, route, speed: 0, stuck: 0, jam: 0, ignore: 0, cruise: 1, off: 0 };
  traffic.agents.push(a);
  const holders = new Map(), waiters = new Map(), other = {};
  for (const id of held) for (const r of narrowOf(g.byId.get(id)).edges) holders.set(r.key, [{ id: r.id, w: 1.8, by: other }]);
  const before = route.legs.flatMap((l) => l.edge ? [l.edge.id] : []);
  const ok = traffic.turnAside(a, next, car.spec.W, holders, waiters, () => []);
  const edges = route.legs.flatMap((l) => l.edge ? [l.edge.id] : []);
  // (And whether a car coming down from the north could now go into the second street.)
  const second = g.byId.get('mn') && narrowOf(g.byId.get('mn'));
  const blocks = second ? !!mayEnter(second, 1.8, other, Infinity, holders, waiters) : null;
  return { ok, edges, before, claims: (a.claim ?? []).map((h) => `${h.how}:${h.edge}`), blocks };
}
{
  // The way north runs into a second narrow street an oncoming car holds: it stays.
  let r = aside(NORTH(3.4), ['mn']);
  assert(!r.ok && r.edges.join() === r.before.join() && !r.claims.length, `blocked beyond: stays put (${JSON.stringify(r)})`);
  // Clear: it takes both narrow streets and the wide one after, and holds both narrow ones.
  r = aside(NORTH(3.4));
  assert(r.ok && r.edges.slice(1, 4).join() === 'jn,nm,mo', `clear way north: ${r.edges.join()}`);
  assert(r.claims.join() === 'aside:jn,aside:nm' && r.blocks, `clear way north: holds both narrow streets (${r.claims.join()})`);
  // The narrow street north leads straight to a wide one: only it is held.
  r = aside(NORTH(null));
  assert(r.ok && r.edges.slice(1, 3).join() === 'jn,nm' && r.claims.join() === 'aside:jn', `narrow then wide: ${r.edges.join()}, ${r.claims.join()}`);
  // A wide dead end isn't a way out (it would come back to the same junction).
  r = aside(SOUTH(false));
  assert(!r.ok && r.edges.join() === r.before.join(), `wide dead end: stays put (${r.edges.join()})`);
  // A wide street on: it goes that way, holding nothing.
  r = aside(SOUTH(true));
  assert(r.ok && r.edges[1] === 'js' && !r.claims.length, `wide way south: ${r.edges.join()}, ${r.claims.join()}`);
  // Both: the wide street first.
  r = aside([...NORTH(3.4), ...SOUTH(true)]);
  assert(r.ok && r.edges[1] === 'js' && !r.claims.length, `wide way first: ${r.edges.join()}`);
  console.log('Turning aside: stays put when the way on is held or a dead end, else holds the whole way to a wide street');
}
console.log(`Narrow meeting checks passed (${rows} meetings)`);
