import { BusRun, busAt, busStart, busType } from './buses.ts';
import type { BusLine } from './buses.ts';
import { COURIER_BOXES, Car, randomType } from './car.ts';
import { courierLook, randomLook } from './figures.ts';
import { MAIN_ROADS, Route, clamp, roadWeight } from './network.ts';
import { carriagewayWidth } from './laneMiddle.ts';
import type { DriveEdge, DriveGraph } from './network.ts';
import { levelOnLane, roadHint } from './roadLevels.ts';
import type { Signals } from './signals.ts';
import { prepareTraffic, pickTraffic } from './spawn.ts';
import * as THREE from 'three';

export interface TrafficAgent {
  car: Car;
  route: Route;
  speed: number;
  stuck: number;
  jam: number;
  ignore: number;
  cruise: number;
  // How far right (+) or left of its lane it is steering round a car standing in the
  // way (m), and where it wants to be.
  off: number;
  // How fast `off` is changing (m/s), eased so the car doesn't twitch sideways, and the
  // cars it has chosen a side to pass (true: to their left, towards the middle of the street).
  offV?: number;
  passSide?: Map<object, boolean>;
  gone?: boolean;
  // A bus on its line (buses.json): where it is along it and the stops it has served.
  bus?: BusRun;
  // Still up on the pavement (see adopt): this far right of the lane (m), with
  // `left` metres to go before it's back in it, the last `merge` of them pulling in.
  kerb?: { off: number; left: number; merge: number };
  // A taxi on a job (see taxi.ts): it stops at `stop`, keeps out of the clean-up round
  // the player, and with `reckless` drives like a ride-hailing driver late for the next fare.
  stop?: { edge: DriveEdge; s: number };
  hired?: boolean;
  reckless?: boolean;
  // No faster than this (m/s): a dustcart on its round (refuse.ts).
  crawl?: number;
  // Held up by you for this long (s), and when it'll sound its horn next.
  wait?: number;
  beep?: number;
  honks?: number;
  // Fed up with you standing in its way: for this long (s) it goes round you as it
  // would round a parked car, where there's room (and so does the car behind it).
  around?: number;
  // How long it has heard a siren near (s), and how long this driver takes to notice one.
  heard?: number;
  notice?: number;
}

// How busy the main roads are at each hour (0 = free-flowing, 1 = the slowest hour of
// the week), on weekdays, Saturdays and Sundays: how much slower TSK Praha's travel
// times on 73 main-road routes were than free flow, averaged over 2025 (published by
// Data Praha). Made by pipeline/build_traffic_profile.py.
const TRAFFIC_LOAD: Record<string, number[]> = {
  weekday: [0.04, 0.02, 0.02, 0.01, 0.02, 0.03, 0.21, 0.41, 0.60, 0.63, 0.64, 0.65, 0.65, 0.65, 0.73, 0.88, 1.00, 0.95, 0.72, 0.43, 0.30, 0.27, 0.11, 0.08],
  saturday: [0.06, 0.04, 0.03, 0.02, 0.02, 0.02, 0.12, 0.17, 0.21, 0.28, 0.36, 0.42, 0.43, 0.44, 0.47, 0.48, 0.50, 0.51, 0.49, 0.40, 0.33, 0.29, 0.13, 0.10],
  sunday: [0.06, 0.04, 0.03, 0.02, 0.02, 0.02, 0.12, 0.14, 0.18, 0.24, 0.31, 0.36, 0.39, 0.39, 0.41, 0.43, 0.45, 0.45, 0.41, 0.34, 0.29, 0.24, 0.09, 0.06],
};

// The cars kept about on the emptiest and the busiest roads.
const QUIET = 10, BUSY = 46;

// How many cars to keep about at clock time `t` (seconds into the week; see Clock).
// The hour's figure stands for the middle of the hour, with a straight line between.
// The square root is because travel times climb much faster than the number of cars
// once the roads are close to full.
export function trafficWanted(t: number): number {
  return Math.round(QUIET + (BUSY - QUIET) * Math.sqrt(roadLoad(t)));
}

// How busy the main roads are at clock time `t`, 0 to 1 (TRAFFIC_LOAD, between the hours).
export function roadLoad(t: number): number {
  const day = Math.floor(t / 86400) % 7, h = ((t % 86400) / 3600 + 23.5) % 24;
  const row = TRAFFIC_LOAD[day === 5 ? 'saturday' : day === 6 ? 'sunday' : 'weekday'];
  const i = Math.floor(h), f = h - i;
  return row[i] * (1 - f) + row[(i + 1) % 24] * f;
}

// The longest a car coming off the pavement takes to pull into its lane (m).
export const MERGE = 20;

// The furthest a car pulls out of its lane to get round a car standing in it (m), and
// how much room it leaves beside that car.
const SWERVE = 3.2, PASS = 0.35;
// A car standing beside the lane is in the way when it's nearer than this to the side
// of the passing one. Less than the room parked cars leave a lane (parkingClearance),
// or the widest cars would stop for every car parked at the least distance.
const TOUCH = 0.1;
// How near a siren has to be for drivers to react to it (m).
const HEAR = 90;
// The largest radius of a standing car's circles that the box round the lane rules out
// (Car.r is half a car's width and 2 cm; anything larger is measured as before).
const BOX_R = 1.5;
// Metres more left behind a dustcart on its round than behind another car: a dustman
// tipping a bin stands with it some 2 m behind the cart, and a car up against it would
// shut him in there (and itself behind him).
const BIN_ROOM = 2.5;
// The lane ahead of the car being moved (Route.ahead), reused from car to car, and
// each of its pieces as six numbers: start, direction and length, distance along.
const lane: number[] = [], pieceAt: number[] = [];
// The key for you on foot among the things a car has chosen a side to pass (passSide).
const YOU = {};

// The box round the lane's `pieces` (in `lane` and `pieceAt`) measured along and across
// the lane where the car is, (x, y) heading (hx, hy): its least and greatest distance
// along, then across, into `laneBoxOut`. It takes in where the first piece would run
// back to `back` metres behind and the last one on to `fwd` ahead, as Traffic.update
// measures a car standing past either end as if the lane ran straight on.
// A standing car with radius r is passed or in the way only if it is less than
// `fwd` ahead (`back` behind; both given with the largest radius it skips for added)
// and nearer the lane than W / 2 + r + PASS + SWERVE (only on a street), or
// W / 2 + r + TOUCH + |off|: then it is within that of the box. Anything further out
// does nothing, which is what lets Traffic.update skip measuring it against every
// piece. (With a piece of no length, the box is everything.)
const laneBoxOut = new Float64Array(4);
function laneBox(pieces: number, back: number, fwd: number, x: number, y: number, hx: number, hy: number) {
  const box = laneBoxOut;
  box[0] = box[2] = Infinity; box[1] = box[3] = -Infinity;
  for (let i = 0, k = 0; i < pieces * 5; i += 5, k += 6) {
    if (!(pieceAt[k + 4] > 0 && pieceAt[k + 4] < Infinity)) { box[0] = box[2] = -Infinity; box[1] = box[3] = Infinity; return box; }
    boxTake(lane[i], lane[i + 1], x, y, hx, hy);
    boxTake(lane[i + 2], lane[i + 3], x, y, hx, hy);
  }
  const back0 = Math.min(0, -back - pieceAt[5]);
  if (back0 < 0) boxTake(pieceAt[0] + pieceAt[2] * back0 / pieceAt[4], pieceAt[1] + pieceAt[3] * back0 / pieceAt[4], x, y, hx, hy);
  const k = (pieces - 1) * 6, on = fwd - pieceAt[k + 5];
  if (on > pieceAt[k + 4]) boxTake(pieceAt[k] + pieceAt[k + 2] * on / pieceAt[k + 4], pieceAt[k + 1] + pieceAt[k + 3] * on / pieceAt[k + 4], x, y, hx, hy);
  return box;
}
function boxTake(px: number, py: number, x: number, y: number, hx: number, hy: number) {
  const box = laneBoxOut, al = (px - x) * hx + (py - y) * hy, la = (px - x) * hy - (py - y) * hx;
  box[0] = Math.min(box[0], al); box[1] = Math.max(box[1], al); box[2] = Math.min(box[2], la); box[3] = Math.max(box[3], la);
}

// Lorries keep to the motorways and, out in the suburbs (the warehouses and depots),
// the big roads. The centre of the map is the Old Town Square, in local metres.
const CENTRE = [-3205, 3097], SUBURB = 6500;
const BIG = new Set(['motorway', 'motorway_link', 'trunk', 'trunk_link', 'primary', 'primary_link']);
export function lorryRoad(e: DriveEdge): boolean {
  if (e.hw === 'motorway' || e.hw === 'motorway_link') return true;
  if (!BIG.has(e.hw)) return false;
  const p = e.path.at(e.path.length / 2);
  return Math.hypot(p.x - CENTRE[0], p.y - CENTRE[1]) > SUBURB;
}

interface Obstacle {
  x: number; y: number; z?: number; r: number; vx: number; vy: number;
  kind: string; car?: Car;
  key?: object; // (a piece of furniture lying loose, kind 'piece': passed like a parked car)
}

// How far a car's lane runs on ahead of it (m, plus 2) before it turns at a junction:
// through junctions it crosses about straight. -Infinity while it is turning through one.
function straightOn(route: Route) {
  let d = 0;
  for (let i = 0; i < route.legs.length && d < 60; i++) {
    const l = route.legs[i];
    if (!l.edge && (l.turn ?? 0) > 0.35) return i === 0 ? -Infinity : d + 2;
    d += l.s1 - (i === 0 ? route.s : l.s0);
  }
  return d + 2;
}

// AI traffic: cars glued to their lane along a Route. They brake for anything in
// front of them (cars, trams, people, the player), stop at red lights and give way
// to the right.
// A car that is hit hard enough leaves traffic and becomes a free body.

export class Traffic {
  g: DriveGraph;
  scene: THREE.Scene;
  r: () => number;
  count: number;
  agents: TrafficAgent[];
  // The bus lines through the area (buses.json); without them buses wander the main roads.
  busLines: BusLine[] = [];
  scheduled227 = false;
  swerving = new Set<Car>();
  private seenSides = new Set<object>();
  // The traffic lights at junctions.
  signals: Signals | null = null;
  // Emergency vehicles with their sirens on (main.ts sets them each frame): cars in front
  // of one move over to let it by.
  emergency: { x: number; y: number; h: number; vx: number; vy: number; gz?: number }[] = [];
  // A driver sounding the horn at you; `long` after a few short ones.
  onHonk?: (car: Car, long: boolean) => void;
  private kerbAgents: TrafficAgent[] = [];
  private mergeAgents = new Map<Car, TrafficAgent>();
  private mergeOrder = new Map<Car, number>();
  private mergeMemo = new Map<Car, number>();
  // a/b: current and immediately next road; d: signed distance to road start, e: to its trimmed entry.
  private mergeHere: { a?: string; b?: string; da: number; db: number; ea: number; eb: number } = { da: 0, db: 0, ea: 0, eb: 0 };
  private mergeThere: { a?: string; b?: string; da: number; db: number; ea: number; eb: number } = { da: 0, db: 0, ea: 0, eb: 0 };

  constructor(graph: DriveGraph, scene: THREE.Scene, rng: () => number, count: number) {
    this.g = graph;
    this.scene = scene;
    this.r = rng;
    this.count = count;
    this.agents = [];
  }

  // A new car on a random street among `edges` (default: anywhere), where `avoid`
  // allows the position and directed edge/progress, before the car is allocated.
  prepareSpawn(edges: DriveEdge[], type: string | null = null) {
    const ordinary = type === null;
    return prepareTraffic(edges, (e) => e.path.length * (ordinary ? roadWeight(e.hw) : 1), ordinary);
  }

  spawn(avoid: ((x: number, y: number, edge: DriveEdge, s: number) => boolean) | null, edges: DriveEdge[] = this.g.edges, type: string | null = null, prepared?: ReturnType<Traffic['prepareSpawn']>): TrafficAgent | null {
    const r = this.r;
    if (!edges.length) return null;
    // Ordinary cars start more often on the bigger roads (and lean towards them at
    // junctions); buses, taxis and police are placed as before.
    const ordinary = type === null;
    const sampler = prepared ?? this.prepareSpawn(edges, type);
    if (sampler.edges !== edges || sampler.ordinary !== ordinary) throw new Error('Spawn sampler does not match candidates or mode');
    for (let tries = 0; tries < 40; tries++) {
      const edge = pickTraffic(sampler, r)!;
      if (edge.path.length < 12) continue;
      const bus = type === 'bus' || type === 'minibus';
      // Now and then a lorry, where lorries may go.
      let kind = type || randomType(r, 'traffic');
      if (ordinary && lorryRoad(edge) && r() < (edge.hw.startsWith('motorway') ? 0.15 : 0.05)) kind = r() < 0.6 ? 'artic' : 'truck';
      const lorry = kind === 'truck' || kind === 'artic';
      const s = 4 + r() * (edge.path.length - 8);
      const p = edge.path.at(s);
      if (avoid && !avoid(p.x, p.y, edge, s)) continue;
      if (this.agents.some((a) => Math.hypot(a.car.x - p.x, a.car.y - p.y) < (bus ? 20 : lorry ? 24 : 12))) continue;
      // Some of the ordinary bikes and mopeds are delivery couriers, with a box on their back.
      const box = ordinary && !lorry && (kind === 'bike' ? r() < 0.5 : kind === 'moto' && r() < 0.35) ? COURIER_BOXES[Math.floor(r() * COURIER_BOXES.length)] : undefined;
      const car = new Car(kind, r, p.x, p.y, p.ang, undefined, box);
      car.mode = 'traffic';
      // On a bridge, in a tunnel or on the ground under or over one (TileWorld.track).
      car.hint = roadHint(edge, s);
      if (car.two) car.rider = box ? courierLook(r, box) : randomLook(r);
      const agent = { car, route: new Route(this.g, edge, s, r, bus, lorry ? (_e, opts) => { const ok = opts.filter(lorryRoad); return ok.length ? ok[Math.floor(r() * ok.length)] : null; } : undefined, ordinary && !lorry), speed: edge.speed * 0.6, stuck: 0, jam: 0, ignore: 0, cruise: 0.95 + r() * 0.25, off: 0 };
      this.agents.push(agent);
      return agent;
    }
    return null;
  }

  // A bus onto `line` at `along` (or a little further on), where `avoid` allows: one
  // sent for someone waiting at a stop. Whether one could be put there.
  sendBus(line: BusLine, along: number, avoid: (x: number, y: number) => boolean, edges: DriveEdge[]) {
    const start = busAt(line, along, edges, (x, y) => avoid(x, y) && !this.agents.some((a) => Math.hypot(a.car.x - x, a.car.y - y) < 20), (node) => this.g.out.get(node) || []);
    if (start) this.addBus(start);
    return !!start;
  }

  sendScheduledBus(line: BusLine, along: number, max: number, schedule: NonNullable<BusRun['schedule']>,
    avoid: (x: number, y: number) => boolean, edges: DriveEdge[]) {
    const start = busAt(line, along, edges, (x, y) => avoid(x, y) && !this.agents.some((a) => Math.hypot(a.car.x - x, a.car.y - y) < 20),
      (node) => this.g.out.get(node) || [], max);
    if (!start) return undefined;
    start.run.schedule = schedule;
    this.addBus(start);
    return start.run;
  }

  private addBus({ edge, s, run }: { edge: DriveEdge; s: number; run: BusRun }) {
    const p = edge.path.at(s);
    const car = new Car(busType(run.line.ref), this.r, p.x, p.y, p.ang);
    car.mode = 'traffic';
    car.hint = roadHint(edge, s);
    car.line = { ref: run.line.ref, to: run.line.to };
    this.agents.push({ car, route: new Route(this.g, edge, s, this.r, true, (e, opts) => run.pick(e, opts)), speed: edge.speed * 0.6, stuck: 0, jam: 0, ignore: 0, cruise: 0.9, off: 0, bus: run });
  }

  // Keep `want` buses about, on their lines (or, without them, on the main roads)
  // among `edges`, where `avoid` allows.
  buses(avoid: (x: number, y: number) => boolean, edges: DriveEdge[], want: number) {
    let n = 0;
    for (const a of this.agents) if (a.car.type === 'bus' || a.car.type === 'minibus') n++;
    if (n >= want) return;
    if (this.busLines.length) {
      const start = busStart(this.scheduled227 ? this.busLines.filter((line) => line.ref !== '227') : this.busLines, edges, this.r, (x, y) => avoid(x, y) && !this.agents.some((a) => Math.hypot(a.car.x - x, a.car.y - y) < 20), this.agents.flatMap((a) => a.bus ?? []), (node) => this.g.out.get(node) || []);
      if (start) this.addBus(start);
      return;
    }
    const main = edges.filter((e) => MAIN_ROADS.has(e.hw) && !e.bridge && !e.tunnel);
    if (main.length) this.spawn(avoid, main, 'bus');
  }

  // A parked car that joins the traffic from where it stands, `s` along `edge`: first
  // `run` metres along the pavement at walking pace, then over the kerb into the lane.
  adopt(car: Car, edge: DriveEdge, s: number, run: number) {
    const p = edge.path.at(s);
    const off = (car.x - p.x) * Math.sin(p.ang) - (car.y - p.y) * Math.cos(p.ang);
    car.mode = 'traffic';
    car.hint = 'ground';
    const agent: TrafficAgent = {
      car, route: new Route(this.g, edge, s, this.r), speed: 0, stuck: 0, jam: 0, ignore: 0, cruise: 0.95 + this.r() * 0.25, off: 0,
      // Pulling in over three times the distance it has to move across, so it doesn't swerve.
      kerb: { off, left: run + clamp(Math.abs(off) * 3, 8, MERGE), merge: clamp(Math.abs(off) * 3, 8, MERGE) },
    };
    this.agents.push(agent);
    return agent;
  }

  // Whether a car driving along the pavement is near (x, y).
  gatherPavementCars() {
    this.kerbAgents.length = 0;
    for (const a of this.agents) if (a.kerb) this.kerbAgents.push(a);
  }

  pavementNear(x: number, y: number, d: number) {
    return this.kerbAgents.some((a) => Math.abs(a.car.x - x) < d && Math.abs(a.car.y - y) < d);
  }

  release(agent: TrafficAgent, crashed = false) {
    // Leaving the lane simulation does not remove a seated driver. Riders are thrown off separately.
    if (crashed && !agent.car.two) agent.car.entryDriver = true;
    agent.car.grounded = agent.car.roadLevel = undefined;
    this.agents.splice(this.agents.indexOf(agent), 1);
  }

  // Signed road distance stays continuous as a connector hands over to its road.
  private mergeProgress(route: Route, state: { a?: string; b?: string; da: number; db: number; ea: number; eb: number }) {
    state.a = state.b = undefined;
    let d = -route.s, roads = 0;
    for (let i = 0; i < route.legs.length; i++) {
      const leg = route.legs[i];
      if (i) d -= leg.s0;
      if (leg.edge) {
        if (roads++ >= (route.leg.edge ? 2 : 1)) break;
        if (roads === 1) { state.a = leg.edge.id; state.da = d; state.ea = d + leg.s0; }
        else { state.b = leg.edge.id; state.db = d; state.eb = d + leg.s0; }
      }
      d += leg.s1;
    }
  }

  // Positive means this car follows the other into a nearby shared lane.
  private mergeDistance(a: TrafficAgent, car?: Car) {
    if (car?.mode !== 'traffic') return 0;
    const cached = this.mergeMemo.get(car);
    if (cached !== undefined) return cached;
    const other = this.mergeAgents.get(car);
    if (!other) { this.mergeMemo.set(car, 0); return 0; }
    if (a.route.leg.edge && a.route.leg.edge.id === other.route.leg.edge?.id) {
      this.mergeMemo.set(car, 0);
      return 0;
    }
    const here = this.mergeHere, there = this.mergeThere;
    this.mergeProgress(a.route, here); this.mergeProgress(other.route, there);
    let common = 0, delta = 0, entry = 0, sharedId = '';
    if (here.a && here.a === there.a) { common++; sharedId = here.a; delta = here.da - there.da; entry = here.ea; }
    if (here.a && here.a === there.b) { common++; sharedId = here.a; delta = here.da - there.db; entry = here.ea; }
    if (here.b && here.b === there.a) { common++; sharedId = here.b; delta = here.db - there.da; entry = here.eb; }
    if (here.b && here.b === there.b) { common++; sharedId = here.b; delta = here.db - there.db; entry = here.eb; }
    // The same forward route horizon used below by Route.ahead, not straight-line nearness.
    const horizon = a.car.spec.L / 2 + 9 + a.speed * 1.6;
    // A stopped car still on a different approach does not reserve the future junction.
    const waitingBeforeMerge = other.speed < 0.3 && other.route.leg.edge && other.route.leg.edge.id !== sharedId;
    const value = common !== 1 || entry > horizon || waitingBeforeMerge ? 0
      : Math.abs(delta) > 1e-6 ? delta
      : this.mergeOrder.get(car)! < this.mergeOrder.get(a.car)! ? 1e-6 : -1e-6;
    this.mergeMemo.set(car, value);
    return value;
  }

  // near(x, y, r): the obstacles ({ x, y, z, r, vx, vy, kind }) around a point.
  update(dt: number, near: (x: number, y: number, radius: number) => ArrayLike<Obstacle>, clock = 0) {
    // The cars out of their lanes, going round something: oncoming traffic stops for them.
    const out = this.swerving;
    out.clear();
    this.mergeAgents.clear(); this.mergeOrder.clear();
    for (let i = 0; i < this.agents.length; i++) {
      const a = this.agents[i];
      if (Math.abs(a.off) > 0.3) out.add(a.car);
      this.mergeAgents.set(a.car, a); this.mergeOrder.set(a.car, i);
    }
    for (const a of this.agents) {
      this.mergeMemo.clear();
      const c = a.car, L = c.spec.L, W = c.spec.W;
      const look = a.route.lookahead(6 + a.speed * 1.2);
      // Cyclists keep to their own pace, whatever the limit.
      let target = a.reckless ? Math.min(look.limit * 1.4, c.spec.vmax * 0.9) : Math.min(look.limit * a.cruise, c.spec.vmax * 0.75);

      const fx = Math.cos(c.h), fy = Math.sin(c.h);
      const reach = L / 2 + 5 + a.speed * 1.6;
      // Where its lane is here, and which way it runs: what stands in the way is measured
      // across the lane, not across the car (turned while it pulls out).
      const here = a.route.leg.path.at(a.route.s), hx = Math.cos(here.ang), hy = Math.sin(here.ang);
      // Something standing a little left of the lane's middle on a two-way street is
      // still passed on its left, towards the middle of the street.
      const edge = a.route.leg.edge, keepLeft = edge?.oneway ? 0 : -0.5;
      // (Only along a street: through a junction, where the lane turns, across it says
      // little, and a car in the way is waited for as before.)
      const along0 = edge ? a.route.leg.s1 - a.route.s + 2 : -Infinity;
      // You it goes round where the street runs on straight, junction or not.
      const alongYou = (a.around ?? 0) > 0 ? straightOn(a.route) : -Infinity;
      // The lane ahead, piece by piece where it bends: a car standing beside a bend or
      // on the far side of a junction is straight ahead of this one, and not in its way.
      // Built at the first standing car that needs it (-1 until then), with the box
      // round it that a standing car must be in to matter (laneBox), and its margin
      // less the car's radius.
      let pieces = -1, boxA0 = 0, boxA1 = 0, boxL0 = 0, boxL1 = 0, boxM = 0;
      let gap = Infinity, blocker = null;
      // Cars standing still (parked, left, crashed) near the lane: where this one may be
      // across from its lane (lo to hi) to get past them all, the nearest of them in
      // its way, and whether a car is coming the other way.
      let lo = -Infinity, hi = Infinity, stillGap = Infinity, still = null, oncoming = false, passingYou = false;
      // How far ahead the nearest piece of furniture lying in its way is (m): squeezing past
      // one after a wait (`ignore`), it edges by at a crawl and nudges it aside.
      let nudge = Infinity;
      // How far it may pull out of its lane, left and right: never far, and within the
      // street (on a street it knows), between the parked cars where they line it.
      const cw = edge ? carriagewayWidth(edge) : 0, rel = edge ? edge.laneOffset - edge.middle : 0;
      const roomL = edge ? rel + cw / 2 - W / 2 : SWERVE, roomR = edge ? cw / 2 - rel - W / 2 : 0.5;
      const left = Math.min(SWERVE, roomL), right = Math.min(SWERVE, Math.max(0, roomR));
      // Where it keeps across its lane: in the middle of it, unless it is too wide for it
      // (a bus on a narrow street), when it keeps over towards the middle of the street,
      // or in the middle where it fills the street.
      const nominal = roomR >= 0 ? 0 : roomL + roomR >= 0 ? roomR : (roomR - roomL) / 2;
      const sides = a.passSide ??= new Map(), seen = this.seenSides;
      seen.clear();
      const found = near(c.x, c.y, reach + 8);
      for (let oi = 0; oi < found.length; oi++) {
        const o = found[oi];
        // (The square asked for is rounded out to whole cells: the most left out first.)
        const dx = o.x - c.x, dy = o.y - c.y;
        if (Math.abs(dx) > reach + 8 || Math.abs(dy) > reach + 8) continue;
        if (o.car === c) continue;
        // On a bridge overhead, or under the one this car is on.
        if (o.z !== undefined && c.gz !== undefined && Math.abs(o.z - c.gz) > 3) continue;
        // (Its speed only matters against 0.3 and 1 m/s, or divided by when over 1, so
        // anything surely under 0.3, the cars standing still, is 0 without a square root.)
        const vv = o.vx * o.vx + o.vy * o.vy, ov = vv < 0.08 ? 0 : Math.hypot(o.vx, o.vy);
        let lat = (o.x - here.x) * hy - (o.y - here.y) * hx, along = (o.x - here.x) * hx + (o.y - here.y) * hy;
        // (A dustcart standing at a house is passed like a parked car, where there's room.)
        // (So are you, standing in its way once it's had enough of waiting: see `around`.)
        const you = o.kind === 'player' && ov < 0.3 && (a.around ?? 0) > 0;
        const along1 = you ? alongYou : along0;
        // (And a piece of furniture lying in the street, knocked loose.)
        if ((o.kind === 'car' && (o.car?.mode !== 'traffic' || o.car.working) && ov < 0.3) || you || (o.kind === 'piece' && ov < 0.3)) {
          // Standing: how far along the lane it is and how far to its side, round the bends.
          if (pieces < 0) {
            pieces = a.route.ahead(L / 2 + 3, reach + 4, lane);
            if (pieces > 1) {
              for (let i = 0, k = 0; i < pieces * 5; i += 5, k += 6) {
                const ax = lane[i], ay = lane[i + 1], ux = lane[i + 2] - ax, uy = lane[i + 3] - ay;
                pieceAt[k] = ax; pieceAt[k + 1] = ay; pieceAt[k + 2] = ux; pieceAt[k + 3] = uy;
                pieceAt[k + 4] = Math.hypot(ux, uy); pieceAt[k + 5] = lane[i + 4];
              }
              const box = laneBox(pieces, L / 2 + 0.5 + BOX_R, reach + BOX_R, here.x, here.y, hx, hy);
              boxA0 = box[0]; boxA1 = box[1]; boxL0 = box[2]; boxL1 = box[3];
              // (Pulled out round it only along a street, where along0 is set.)
              boxM = W / 2 + Math.max(along0 > -Infinity || alongYou > -Infinity ? PASS + SWERVE : 0, TOUCH + Math.abs(a.off)) + 0.05;
            }
          }
          if (pieces > 1) {
            // Nowhere near the lane's pieces: neither passed nor in the way (see laneBox).
            const m = boxM + o.r;
            if (o.r <= BOX_R && (along < boxA0 - m || along > boxA1 + m || lat < boxL0 - m || lat > boxL1 + m)) continue;
            let best = Infinity;
            for (let k = 0, last = (pieces - 1) * 6; k <= last; k += 6) {
              const ax = pieceAt[k], ay = pieceAt[k + 1], ux = pieceAt[k + 2], uy = pieceAt[k + 3], len = pieceAt[k + 4];
              const u = ((o.x - ax) * ux + (o.y - ay) * uy) / len, across = ((o.x - ax) * uy - (o.y - ay) * ux) / len;
              // (Past either end of the lane looked at, as if it ran straight on.)
              const over = k > 0 && u < 0 ? -u : k < last && u > len ? u - len : 0, ac = Math.abs(across);
              // (Never nearer than the larger of the two, so a piece no nearer than that
              // is passed over without the square root; Math.hypot(0, x) is |x|.)
              if (Math.max(Math.abs(over), ac) >= best) continue;
              const d = over === 0 ? ac : Math.hypot(over, across);
              if (d >= best) continue;
              best = d;
              along = pieceAt[k + 5] + clamp(u, k > 0 ? 0 : -Infinity, k < last ? len : Infinity);
              lat = over ? Math.sign(across || 1) * d : across;
            }
          }
          // (A little more room left round you on foot.)
          const need = W / 2 + o.r + PASS + (you && !o.car ? 0.4 : 0);
          if (along < along1) {
            // Pass it on the side away from where it stands across the lane, with room.
            if (along > -(L / 2 + o.r + 0.5) && along < reach + o.r && Math.abs(lat) < need + SWERVE) {
              // One side for the whole car, kept while it's being passed: its circles
              // lie either side of the middle of the lane, and the choice mustn't flip.
              const key = o.car ?? o.key ?? (you ? YOU : undefined);
              let leftOf = key ? sides.get(key) : undefined;
              if (leftOf === undefined) {
                leftOf = lat >= keepLeft;
                // (You it goes round on whichever side there's room.)
                if (you && (leftOf ? lat - need < -left : lat + need > right)) leftOf = !leftOf;
                if (key) sides.set(key, leftOf);
              }
              if (key) seen.add(key);
              if (you) passingYou = true;
              if (leftOf) hi = Math.min(hi, lat - need);
              else lo = Math.max(lo, lat + need);
            }
          }
          // In the way only if this car, where it is across its lane, would touch it.
          const d = along - L / 2 - o.r - (o.car?.binRound && Math.cos(o.car.h - c.h) > 0.5 ? BIN_ROOM : 0);
          if (along < 0 || along > reach + o.r || Math.abs(lat - a.off) >= W / 2 + o.r + TOUCH) continue;
          if (o.kind === 'piece' && d < nudge) nudge = d;
          if (along < along1) { if (d < stillGap) { stillGap = d; still = o; } }
          // Jam escape can squeeze past an unrelated obstacle, but a working dustcart
          // on the shared exit lane is still the head of this queue.
          else if (d < gap && (a.ignore <= 0 || you || (o.car?.working && this.mergeDistance(a, o.car) > 0))) {
            gap = d; blocker = o;
          }
          continue;
        }
        // (Not for a standing car: it is never followed into a shared lane, as that
        // needs it moving.)
        const merge = o.car ? this.mergeDistance(a, o.car) : 0;
        if (merge > 0 && o.car && ov >= 0.3) {
          const d = merge - L / 2 - o.car.spec.L / 2;
          if (d < gap) { gap = d; blocker = o; }
        }
        const ahead = dx * fx + dy * fy;
        if (ahead < 0 || ahead > reach + o.r) continue;
        // Someone beside the car, not in front of it (a walker pushed out to its side as
        // they pass close): driving on pushes them aside, and waiting for them could take
        // for ever, as they never squeeze past.
        if (o.kind === 'person' && ahead < L / 2 - o.r) continue;
        const side = dx * fy - dy * fx; // + = to the right
        const inPath = Math.abs(side) < W / 2 + o.r + 0.25;
        // (On a one-way street, what comes the other way is on another carriageway.)
        if (o.kind === 'car' && ov > 1 && (o.vx * fx + o.vy * fy) / ov < -0.5 && lat < 0.5 && lat > -6 && !a.route.head.oneway) oncoming = true;
        // Out of its lane, it goes on past a car coming the other way that has stopped
        // for it, so long as they don't touch.
        if (out.has(c) && o.car?.mode === 'traffic' && Math.cos(o.car.h - c.h) < -0.5 && Math.abs(side) > W / 2 + o.r) continue;
        // Stuck a while (cars waiting for each other at a junction, a car left standing
        // on a corner): go anyway, but never into the back of the car ahead in the
        // same lane, or into a tram.
        if (a.ignore > 0 && o.kind !== 'person' && o.kind !== 'player') {
          // (One beside it, not ahead of its front, is no queue it is in: two cars that met
          // side by side in a junction would each wait for the other for ever.)
          const queue = o.kind === 'tram' || (o.car?.mode === 'traffic' && Math.cos(o.car.h - c.h) > 0.5 && ahead > L / 2 - o.r);
          if (!queue || !inPath || ahead - L / 2 - o.r > 2) {
            // A leader round a sharp bend can face across this car while already on
            // the lane it is turning into. Keep ordinary braking for it; escaping
            // past it would put both cars in the same place when their lanes meet.
            const driver = o.car?.mode === 'traffic' ? this.agents.find((b) => b.car === o.car) : undefined;
            const on = driver?.route.leg.edge, current = a.route.leg.edge;
            const next = a.route.legs.find((l) => l.edge && l.edge.id !== current?.id)?.edge;
            // A streamed-out lane can still be in a route when a new copy loads.
            if ((!on || (on.id !== current?.id && on.id !== next?.id)) && !(merge > 0)) continue;
          }
        }
        // Near the lookahead point too, so cars see what's round the corner.
        if (!inPath && !(Math.hypot(o.x - look.p.x, o.y - look.p.y) < W / 2 + o.r + 0.4)) continue;
        if (o.kind === 'car' && ov > 1) {
          const cos = (o.vx * fx + o.vy * fy) / ov;
          // Oncoming traffic in its own lane is not in the way, unless it has pulled out
          // to get round something.
          if (cos < -0.5 && Math.abs(side) > 0.8 && !(o.car && out.has(o.car) && inPath) && !(merge > 0)) continue;
          // Crossing traffic: give way to cars coming from the right only.
          if (Math.abs(cos) < 0.6 && side < -0.5 && ahead > L && !(merge > 0)) continue;
        }
        const d = ahead - L / 2 - o.r - (o.car?.binRound && Math.cos(o.car.h - c.h) > 0.5 ? BIN_ROOM : 0);
        if (d < gap) { gap = d; blocker = o; }
      }
      // Where to be across the lane: as near its middle as gets past the cars standing
      // in it, within `left` and `right`. Pulling out towards the other side of the
      // street waits for oncoming traffic.
      if (sides.size) for (const k of sides.keys()) if (!seen.has(k)) sides.delete(k);
      let want = clamp(nominal, lo, hi);
      const room = lo <= hi && want >= Math.min(-left, nominal) && want <= Math.max(right, nominal);
      if (!room || a.kerb || (want < a.off - 0.05 && a.off > -0.3 && oncoming)) want = a.kerb ? 0 : a.off;
      // Emergency vehicles with the siren going, yours included. A driver takes a moment
      // to notice one, then: with it coming up behind, moves over (right, or left on a
      // one-way street when it is coming up on the right) and slows, and stops by the
      // side once it's close; with it coming the other way, keeps right and slows, and
      // stops if it's in this car's lane; with it about to cross in front, waits. Where
      // there's no room to move over, it drives on to where there is.
      let behind = Infinity, facing = Infinity, inLane = false, crossing = Infinity, toLeft = false, nearSiren = false;
      for (const q of this.emergency) {
        if (q === c || (q.gz !== undefined && c.gz !== undefined && Math.abs(q.gz - c.gz) > 3)) continue;
        const dx = c.x - q.x, dy = c.y - q.y;
        if (dx * dx + dy * dy > HEAR * HEAR) continue;
        nearSiren = true;
        // (One standing still, at an accident say, is just driven round, slowly.)
        const qx = Math.cos(q.h), qy = Math.sin(q.h), cos = qx * fx + qy * fy, qv = Math.hypot(q.vx, q.vy);
        if (cos > 0.6) {
          if (qv < 1.5) continue;
          // How far ahead of it this car is, and how far to its right.
          const along = dx * qx + dy * qy, lat = dx * qy - dy * qx;
          if (along > 1 && along < 70 && Math.abs(lat) < 6) {
            if (along < behind) { behind = along; toLeft = !!edge?.oneway && lat < -0.4; }
          }
        } else if (cos < -0.6) {
          // How far in front of this car it is, and how far to this car's right.
          const ahead = -(dx * fx + dy * fy), lat = -(dx * fy - dy * fx);
          if (ahead > 0 && ahead < 60 && Math.abs(lat) < 7) {
            facing = Math.min(facing, ahead);
            if (Math.abs(lat) < W / 2 + 1.4 && qv > 1.5) inLane = true;
          }
        } else {
          // Across this car's way: where it will be over the next few seconds.
          for (let t = 0; t <= 4; t += 0.5) {
            if (t > 0 && qv < 2) break;
            const ex = q.x + q.vx * t - c.x, ey = q.y + q.vy * t - c.y;
            const ahead = ex * fx + ey * fy, lat = ex * fy - ey * fx;
            if (ahead > 0 && ahead < 28 && Math.abs(lat) < 4.5) { crossing = Math.min(crossing, ahead); break; }
          }
        }
      }
      if (nearSiren) a.heard = (a.heard ?? 0) + dt;
      else if (a.heard) a.heard = Math.max(0, a.heard - dt * 0.5);
      a.notice ??= 0.4 + this.r() * this.r() * 1.8;
      const hearing = (a.heard ?? 0) >= a.notice;
      if (hearing && behind < Infinity) {
        if (room && !a.kerb) want = clamp(toLeft ? -left : right, lo, hi);
        // Whether it would get by: the street to the other side of this car (on a
        // street this car knows), against the width of a fire engine and a little room.
        const by = !edge ? Infinity : toLeft ? cw / 2 - rel - want - W / 2 : cw / 2 + rel + want - W / 2;
        if (room && !a.kerb && by > 2.8) {
          const over = Math.abs(want - a.off) < 0.35;
          target = Math.min(target, behind < 30 ? (over ? 0 : 1.5) : 5);
        } else target = Math.min(target, 8);
      }
      if (hearing && facing < Infinity) {
        if (room && !a.kerb && !edge?.oneway) want = clamp(right, lo, hi);
        target = Math.min(target, inLane && facing < 35 ? Math.sqrt(2 * 4 * Math.max(0, facing - L / 2 - 8)) : facing < 40 ? 3 : 7);
      }
      if (hearing && crossing < Infinity) target = Math.min(target, Math.sqrt(2 * 4 * Math.max(0, crossing - L / 2 - 4)));
      if (!room && still && stillGap < gap) { gap = stillGap; blocker = still; }
      if (blocker) target = Math.min(target, Math.max(0, a.reckless ? (gap - 0.8) * 1.3 : (gap - 1.5) * 0.9));
      if (a.ignore > 0 && nudge < 4) target = Math.min(target, 1.2);
      // Round a car in the way it slows down, and edges up to it while it pulls out.
      if (room && still) target = Math.min(target, 2.5, Math.max(0, (stillGap - 0.4) * 1.5));
      if (Math.abs(want) > 0.3 || Math.abs(a.off) > 0.3) target = Math.min(target, 6);
      // A bus on its line brakes for its next stop, stands there a while, and goes on.
      const run = a.bus;
      if (run && !run.lost) {
        run.track(c.x, c.y);
        const stop = run.line.stops[run.stop];
        const schedule = run.schedule?.followClock ? run.schedule : undefined;
        const relative = schedule ? clock - schedule.start : 0;
        if (run.dwell > 0) {
          target = 0;
          // (The doors stay open while it stands there, and shut in its last second and a half.)
          const early = !!schedule && relative < schedule.departures[run.stop];
          run.dwell = early ? Math.max(1, run.dwell - dt) : run.dwell - dt;
          c.passengerDoors(run.dwell > 1.6 || early);
          if (run.dwell <= 0) run.stop++;
        } else if (stop && !run.away) {
          // (The front of the bus pulls up by the stop's sign.)
          const left = stop[0] - run.along - L / 2 + 1;
          if (left < -4) run.stop++;
          else if (left < 1 && a.speed < 0.6) run.dwell = 10 + this.r() * 5;
          else {
            target = Math.min(target, Math.sqrt(2 * 1.1 * Math.max(0, left)) + 0.3);
            const remaining = schedule ? schedule.arrivals[run.stop] - relative : 0;
            if (remaining > 0 && left > 1) target = Math.min(target, Math.max(0.6, left / remaining));
          }
        }
      }
      // Stopping at a red light (and at amber, if it can do so easily).
      let held = false;
      if (this.signals) {
        const light = this.signals.ahead(a.route, L / 2, a.speed, a.reckless);
        held = this.signals.held;
        if (light < Infinity) target = Math.min(target, Math.sqrt(2 * 3 * Math.max(0, light - 0.3)));
      }
      if (a.crawl !== undefined) target = Math.min(target, a.crawl);
      // Braking in time for where it has to stop.
      if (a.stop) target = Math.min(target, Math.sqrt(2 * 3 * Math.max(0, a.route.to(a.stop.edge, a.stop.s) - 0.3)));
      // On the pavement it creeps along, and a little faster pulling in.
      if (a.kerb) target = Math.min(target, a.kerb.left > a.kerb.merge ? 2.2 : 4);

      c.forTram = target < 0.3 && blocker?.kind === 'tram' ? [blocker.x, blocker.y] : undefined;
      if (target < 0.3 && blocker) a.stuck += dt;
      else a.stuck = Math.max(0, a.stuck - dt * 2);
      if (a.stuck > (a.reckless ? 1.5 : 3.5)) { a.ignore = 1.5; a.stuck = 0; }
      // How long it's been standing in a queue that doesn't move (see main.ts); not
      // one waiting for the lights to change.
      a.jam = target < 0.3 && blocker && !held ? a.jam + dt : 0;
      a.ignore = Math.max(0, a.ignore - dt);
      // Held up by you standing in the road (or by your car), or in the queue behind
      // someone who is: a toot after a few seconds, then again and again, longer and
      // longer, until you move. Further back, later and less often, and not everyone.
      const front = blocker?.car?.mode === 'traffic' ? this.mergeAgents.get(blocker.car) : undefined;
      const first = blocker?.kind === 'player';
      if (target < 0.3 && a.speed < 0.3 && (first || !!front?.wait) && !held && !hearing) {
        a.wait = (a.wait ?? 0) + dt;
        a.beep ??= first ? 3.5 : this.r() < 0.35 ? Infinity : 4.5 + this.r() * 5;
        if (a.wait >= a.beep) {
          const n = a.honks = (a.honks ?? 0) + 1;
          this.onHonk?.(c, n % 3 === 0);
          a.beep = a.wait + (n % 3 === 0 ? 2.5 : 0.8) + this.r() * (first ? 1.2 : 3.5);
        }
        // Then, after a while (less of one for the reckless), it goes round you.
        if (first && a.wait > (a.reckless ? 2.5 : 5 + (a.cruise - 0.9) * 16)) a.around = 8;
      } else if (a.wait) a.wait = a.beep = a.honks = undefined;
      // Going round you, it keeps at it till it's past; the car behind follows it round.
      if (a.around) a.around = passingYou ? Math.max(a.around - dt, 1) : Math.max(0, a.around - dt);
      if (front?.around) a.around = Math.max(a.around ?? 0, Math.min(8, front.around + 3));

      // Close behind the player, make room to turn before pulling out. Stay on this
      // leg and check the rear of the car against the same obstacles as the front.
      let retreat = 0;
      if (still?.kind === 'player' && stillGap < 3.2 && Math.abs(want - a.off) > 0.3
        && Math.abs(a.off) < 0.05 && a.speed < 0.3 && !c.two && !held) {
        const back = Math.min(1.2 * dt, 3.2 - stillGap, a.route.s - a.route.leg.s0);
        if (back > 0.001) {
          const tail = c.offsets[0]; // rear-most collision circle
          retreat = back;
          for (let i = 0; i < found.length; i++) {
            const o = found[i];
            if (o.car === c || (o.z !== undefined && c.gz !== undefined && Math.abs(o.z - c.gz) > 3)) continue;
            const dx = o.x - c.x, dy = o.y - c.y;
            const along = dx * fx + dy * fy, side = dx * fy - dy * fx;
            const r = c.r + o.r + 0.55;
            if (along < tail && Math.abs(side) < r && tail - along < back + Math.sqrt(r * r - side * side)) {
              retreat = 0;
              break;
            }
          }
        }
        if (retreat || stillGap < 1.9) {
          want = a.off;
          target = 0;
        }
      }

      // (A bus picks up speed slowly.)
      const acc = target > a.speed ? (c.spec.heavy ? 1.2 : 3) : 9;
      // The brake lights: slowing down for something, or standing with a foot on the pedal.
      c.braking = target < a.speed - 0.4 || (a.speed < 0.3 && target < 0.3);
      a.speed += clamp(target - a.speed, -acc * dt, acc * dt);
      const p = a.route.advance(retreat ? -retreat : a.speed * dt);
      if (a.route.ended || (c.spec.heavy && c.type !== 'bus' && c.type !== 'minibus' && c.type !== 'garbage' && !lorryRoad(a.route.head))) { a.gone = true; continue; }
      const prevX = c.x, prevY = c.y;
      c.x = p.x;
      c.y = p.y;
      let ang = p.ang, centreS = a.route.s;
      if (c.spec.heavy) {
        // A bus's or lorry's back wheels follow the lane, and its front ones are a wheelbase further on:
        // on a bend it lies across the inside of the curve rather than sticking out.
        const wb = c.spec.wheelbase ?? 6;
        const f = a.route.lookahead(wb).p;
        if (Math.hypot(f.x - p.x, f.y - p.y) > wb / 2) ang = Math.atan2(f.y - p.y, f.x - p.x);
        c.x = p.x + Math.cos(ang) * wb * 0.42;
        c.y = p.y + Math.sin(ang) * wb * 0.42;
        centreS = Math.min(a.route.leg.s1, centreS + wb * 0.42);
      }
      if (a.kerb) {
        // Right of the lane by `off`, less and less over the last `merge` metres (a
        // smoothstep), turned towards the lane as it goes.
        const k = a.kerb;
        k.left -= a.speed * dt;
        const t = clamp(k.left / k.merge, 0, 1), f = t * t * (3 - 2 * t);
        c.x += Math.sin(p.ang) * k.off * f;
        c.y -= Math.cos(p.ang) * k.off * f;
        ang += Math.atan((k.off * 6 * t * (1 - t)) / k.merge);
        if (k.left <= 0) a.kerb = undefined;
      }
      // Across towards where it wants to be, faster the faster it goes (just edging out
      // when it has stopped), turned that way.
      // The sideways speed eases up and down, so the car curves out and back instead of
      // twitching, and it is turned along the path it takes.
      const top = clamp(a.speed * 0.5, 0.3, 1.6), gap2 = want - a.off;
      const wish = clamp(gap2 * 1.5, -top, top);
      const accSide = 2.5;
      const v = a.offV = (a.offV ?? 0) + clamp(wish - (a.offV ?? 0), -accSide * dt, accSide * dt);
      a.off += v * dt;
      if (a.off) {
        c.x += Math.sin(p.ang) * a.off;
        c.y -= Math.cos(p.ang) * a.off;
        ang -= Math.atan2(v, Math.max(a.speed, 1.5));
      }
      let dh = Math.atan2(Math.sin(ang - c.h), Math.cos(ang - c.h));
      c.h += dh * Math.min(1, dt * 10);
      c.vx = (c.x - prevX) / Math.max(dt, 1e-4);
      c.vy = (c.y - prevY) / Math.max(dt, 1e-4);
      c.w = 0;
      // On a street at ground level it is on the ground, whatever it passes over: a
      // tunnel just under the surface near its portal would otherwise take it in, and
      // it would sink into the road as the tunnel goes deeper (see TileWorld.track).
      // Across a junction, keep a level only if the two connected spans agree.
      const on = a.route.leg.edge, nextLeg = a.route.legs[1], next = on ?? nextLeg?.edge;
      const named = next ? levelOnLane(next, on ? centreS : nextLeg.s0) : undefined;
      c.roadLevel = !a.kerb && (on || named === c.roadLevel) ? named : undefined;
      c.grounded = !!a.kerb || (!!next && (named !== undefined ? named === 0 : !next.bridge && !next.tunnel)
        && (!!on || !!c.grounded));
      c.sync();
    }
    // Cars whose street runs off the loaded map just disappear.
    this.agents = this.agents.filter((a) => !a.gone);
  }
}
