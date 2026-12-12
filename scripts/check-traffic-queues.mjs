#!/usr/bin/env node
// Real Traffic/Route decisions, without rendering, map files or a browser.
//   node scripts/check-traffic-queues.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import * as THREE from 'three';
import ts from 'typescript';
registerHooks({ load(url, context, next) {
  if (!url.endsWith('.ts')) return next(url, context);
  return { format: 'module', shortCircuit: true, source: ts.transpileModule(
    readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '({})'),
    { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } },
  ).outputText };
} });
globalThis.location = { search: '?lang=en' }; globalThis.self = globalThis;
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.document = { getElementById: () => null, querySelectorAll: () => [], documentElement: { lang: 'en' } };
const { TYPES } = await import('../src/car.ts');
const { Traffic } = await import('../src/traffic.ts');
const { DriveGraph, Route } = await import('../src/network.ts');

const raw = (id, u, v, pts, more = {}) => ({ id, u, v, pts, width: 6, oneway: true, hw: 'residential', ...more });
// Two actual generated countryside edges at the captured Zdibsko queue. Cars
// entering this outgoing lane make a 147.8-degree turn and face across its queue.
const ZDIBSKO = [
  raw('cn289970144_181652012>n289970352_181652348>0', 'n289970144_181652012', 'n289970352_181652348',
    [[-1818.9, 13700.17], [-1813.35, 13691.96], [-1808.95, 13684.12]], { width: 12, hw: 'secondary' }),
  raw('cn289970352_181652348>n289970372_181651940>0', 'n289970352_181652348', 'n289970372_181651940',
    [[-1808.95, 13684.12], [-1807.98, 13703.61]], { width: 12, hw: 'secondary' }),
];
function fixture(roads) {
  const graph = new DriveGraph(), edges = graph.add(roads);
  const traffic = new Traffic(graph, new THREE.Scene(), () => .5, 0), all = [];
  function add(edge, s, speed = 0, { type = 'sedan', L = 4.6, W = 1.82, heavy, wheelbase, vmax = 40 } = {}) {
    const p = edge.path.at(s + (heavy ? (wheelbase ?? 6) * .42 : 0)), r = W / 2 + .02;
    // Same complete circle chain as Car's constructor; mesh sync has no bearing on decisions.
    const n = Math.max(3, Math.ceil((L - 2 * r) / (2 * r)) + 1), end = L / 2 - r;
    const offsets = Array.from({ length: n }, (_, i) => -end + 2 * end * i / (n - 1));
    const car = { x: p.x, y: p.y, h: p.ang, vx: Math.cos(p.ang) * speed, vy: Math.sin(p.ang) * speed,
      w: 0, r, offsets, mode: 'traffic', gz: 0, type, spec: { L, W, heavy, wheelbase, vmax }, sync() {},
      circles() { return offsets.map(o => [this.x + Math.cos(this.h) * o, this.y + Math.sin(this.h) * o]); } };
    const a = { car, route: new Route(graph, edge, s, () => .5, type === 'bus'), speed, stuck: 0, jam: 0, off: 0, ignore: 0, cruise: 1 };
    traffic.agents.push(a); all.push(a); return a;
  }
  let minClearance = Infinity;
  const escapes = new Map();
  function step(seconds, { extra = [], clear = true, before = () => {} } = {}) {
    for (let frame = 0; frame < Math.round(seconds * 60); frame++) {
      before(frame / 60);
      const obstacles = traffic.agents.flatMap(a => a.car.circles().map(([x, y]) => ({ x, y, z: 0, r: a.car.r,
        vx: a.car.vx, vy: a.car.vy, kind: 'car', car: a.car }))).concat(extra);
      traffic.update(1 / 60, () => obstacles);
      for (const a of all) if (a.ignore > 0 && !escapes.has(a)) escapes.set(a, { frame, speed: a.speed });
      if (!clear) continue; // Crossing/opposing controls preserve their existing squeeze-past behaviour.
      for (let i = 0; i < all.length; i++) for (let j = i + 1; j < all.length; j++) {
        if (all[i].gone || all[j].gone) continue;
        for (const [x, y] of all[i].car.circles()) for (const [u, v] of all[j].car.circles()) {
          const gap = Math.hypot(x - u, y - v) - all[i].car.r - all[j].car.r;
          minClearance = Math.min(minClearance, gap);
          assert.ok(gap >= -1e-6, `traffic circles overlap at frame ${frame}: ${gap.toFixed(3)} m`);
        }
      }
    }
  }
  return { graph, edges, traffic, add, step, escapes, get minClearance() { return minClearance; } };
}

// The actual map bend and a right-angle control start collision-free, with no
// manually seeded ignore state. A normal stopped queue triggers the escape timer.
const evidence = [];
for (const roads of [ZDIBSKO, [raw('in', 'a', 'b', [[0, 0], [30, 0]]), raw('out', 'b', 'c', [[30, 0], [30, 30]])]]) {
  for (const identity of roads === ZDIBSKO ? ['current', 'old leader', 'old follower'] : ['current']) {
    const f = fixture(roads); let [incoming, outgoing] = f.edges, leader, follower;
    if (identity === 'old follower') {
      follower = f.add(incoming, 0, 5, { type: 'taxi' }); follower.route.follow([outgoing]);
      f.graph.remove([incoming, outgoing]); [incoming, outgoing] = f.graph.add(roads);
      leader = f.add(outgoing, 7.45);
    } else {
      leader = f.add(outgoing, roads === ZDIBSKO ? 7.45 : 3.5);
      if (identity === 'old leader') { f.graph.remove([incoming, outgoing]); [incoming, outgoing] = f.graph.add(roads); }
      follower = f.add(incoming, 0, 5, { type: 'taxi' }); follower.route.follow([outgoing]);
    }
    leader.stop = { edge: leader.route.leg.edge, s: leader.route.s };
    if (identity !== 'current') {
      const follows = follower.route.legs.find(l => l.edge && l.edge !== follower.route.leg.edge).edge;
      assert.notEqual(leader.route.leg.edge, follows, 'tile reload produced a new edge object');
      assert.equal(leader.route.leg.edge.id, follows.id, 'the directed lane identity stayed the same');
    }
    f.step(20);
    assert.ok(f.escapes.has(follower), 'the ordinary stopped queue actually entered jam escape');
    assert.ok(f.escapes.get(follower).speed < .05, 'escape began from a stop');
    assert.equal(leader.jam, 0, 'the following taxi never blocks its leader');
    assert.equal(follower.speed < .05, true, 'the taxi still waits for the stopped leader');
    const clearance = f.minClearance;
    leader.stop = undefined;
    f.step(20);
    assert.ok(leader.gone && follower.gone, 'both cars finish their route when the leader sets off');
    evidence.push({ bend: roads === ZDIBSKO ? 'captured Zdibsko' : 'right angle', identity, minClearance: clearance });
  }
}

// Poděbradská at 50.10441, 14.52874. The lane shifts across a straight-through
// junction just before a parked car. Replay both cars until they pull back in.
for (const split of [false, true]) {
  const roads = [
    raw('158745650>292561781>0', '158745650', '292561781',
      [[4597.16,5010.25],[4578.71,5003.17],[4570.07,5000.13],[4565.62,4998.45],[4562.54,4997.35],[4561.49,4996.97],[4556.84,4995.3],[4548.4,4992.42],[4526.27,4986.41]], { kerb: [4.11,3.75], maxspeed: 50, width: 7.5, lanes: 2, hw: 'primary' }),
    raw('292561781>344315330>0', '292561781', '344315330',
      [[4526.27,4986.41],[4479.97,4969.29],[4477.27,4968.29],[4459.41,4961.59]], { kerb: [3.42,5.63], maxspeed: 50, width: 10.75, lanes: 3, hw: 'primary' }),
  ];
  const f = fixture(roads), [incoming, edge] = f.edges;
  const p = edge.path.at(split ? 26 : 10), parked = { mode: 'loose' };
  const extra = [-1.37, 0, 1.37].map(d => ({
    kind: 'car', car: parked, r: .93, vx: 0, vy: 0,
    x: p.x + d * Math.cos(p.ang) + .1 * Math.sin(p.ang),
    y: p.y + d * Math.sin(p.ang) - .1 * Math.cos(p.ang),
  }));
  const lead = f.add(incoming, 48, 12, { ...TYPES.police, type: 'police' });
  const back = f.add(incoming, 30, 12);
  for (const a of [lead, back]) a.route.follow([edge]);
  // In the second run the police car pauses alongside the obstacle. Force
  // opposite passing choices independently of the order of the spatial query.
  if (split) lead.stop = { edge, s: 28 };
  f.step(35, { extra, before(t) {
    if (split) {
      (back.passSide ??= new Map()).set(parked, false);
      if (t >= 10.8) lead.stop = undefined;
    }
    for (const a of [lead, back]) for (const [x, y] of a.car.circles()) for (const o of extra) {
      const gap = Math.hypot(x - o.x, y - o.y) - a.car.r - o.r;
      assert.ok(gap >= 0, `parked car overlap at ${t}s: ${gap} m`);
    }
  } });
  assert.ok(lead.gone && back.gone, 'both drivers get past the parked car');
}

// Ordinary three-car following, including a taxi behind a van, still moves off
// when the stopped leader does. Every circle of all three bodies is checked.
{
  const f = fixture([raw('lane', 'a', 'b', [[0, 0], [300, 0]])]), [edge] = f.edges;
  const lead = f.add(edge, 60, 0, { type: 'van', L: 5.2, W: 2 }); lead.stop = { edge, s: 60 };
  const taxi = f.add(edge, 40, 4, { type: 'taxi' }), back = f.add(edge, 20, 4);
  f.step(20); assert.ok(f.escapes.has(taxi) && f.escapes.has(back));
  assert.equal(lead.jam, 0); lead.stop = undefined; f.step(20);
  assert.ok(taxi.car.x > 100 && back.car.x > 90, 'the three-car queue advances');
}

// A bus must keep waiting behind a working dustcart across a junction, even
// after the normal wait timer lets it try to escape a jam.
{
  const f = fixture([
    raw('approach', 'a', 'b', [[0, 0], [40, 0]], { width: 3.2 }),
    raw('exit', 'b', 'c', [[40, 0], [100, 0]], { width: 3.2 }),
  ]);
  const [approach, exit] = f.edges;
  const cart = f.add(exit, 10.5, 0, { ...TYPES.garbage, type: 'garbage' });
  cart.stop = { edge: exit, s: cart.route.s };
  cart.car.working = cart.car.binRound = true;
  const bus = f.add(approach, 20, 8, { ...TYPES.bus, type: 'bus' });
  bus.route.follow([exit]);
  f.step(25);
  assert.ok(f.escapes.has(bus), 'the bus waits long enough for jam escape');
  assert.ok(bus.speed < .05, 'the bus stays behind the working dustcart');
  cart.car.working = false;
  cart.stop = undefined;
  f.step(8);
  assert.ok(bus.car.x > 50, `the bus follows when the dustcart moves off: x=${bus.car.x}`);
}

// A car crossing an unrelated directed edge, and a car facing the other way,
// keep the existing escape after a normal stop. Their edges are not future lanes.
for (const kind of ['crossing', 'opposing']) {
  const other = kind === 'crossing' ? [[30, -20], [30, 20]] : [[50, 0], [10, 0]];
  const f = fixture([raw('lane', 'a', 'b', [[0, 0], [100, 0]]), raw('other', 'x', 'y', other)]);
  const obstacle = f.add(f.edges[1], 20); obstacle.stop = { edge: f.edges[1], s: 20 };
  const follower = f.add(f.edges[0], 0, 5);
  f.step(30, { clear: false });
  assert.ok(f.escapes.has(follower), `${kind}: normal stopping still triggers escape`);
  assert.ok(follower.car.x > 50, `${kind}: unrelated traffic can still be passed`);
}
// Both crossing drivers can plan to use each other's lane much later. This is
// still crossing traffic now, rather than a queue on the immediate outgoing lane.
{
  const f = fixture([
    raw('lane', 'a', 'b', [[0, 0], [100, 0]]),
    raw('connector', 'b', 'x', [[100, 0], [100, -20], [30, -20]]),
    raw('crossing', 'x', 'y', [[30, -20], [30, 20]]),
    raw('return', 'y', 'a', [[30, 20], [0, 20], [0, 0]]),
  ]);
  const [lane, connector, crossing, back] = f.edges;
  const obstacle = f.add(crossing, 20); obstacle.stop = { edge: crossing, s: 20 };
  obstacle.route.follow([back, lane, connector]);
  const follower = f.add(lane, 0, 5); follower.route.follow([connector, crossing, back]);
  assert.ok(follower.route.legs.some(l => l.edge === crossing));
  assert.ok(obstacle.route.legs.some(l => l.edge === lane));
  f.step(30, { clear: false });
  assert.ok(f.escapes.has(follower), 'the crossing queue enters ordinary escape');
  assert.ok(follower.car.x > 50, 'distant shared preview edges do not prevent crossing escape');
}
// With no room to go round the player, even an impatient driver waits.
for (const kind of ['person', 'player']) {
  const f = fixture([raw('lane', 'a', 'b', [[0, 0], [100, 0]], { width: 3 })]);
  const car = f.add(f.edges[0], 0, 5);
  f.step(30, { extra: [{ kind, x: 30, y: 0, r: .4, vx: 0, vy: 0 }] });
  assert.ok(f.escapes.has(car));
  assert.ok(car.car.x < 27, `${kind}: escape never ignores a person`);
}
console.log('Traffic queue checks passed:', JSON.stringify(evidence));
