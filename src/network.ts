// Street graphs from pipeline/build_tiles.py: a directed car network with lanes
// offset to the right, and an undirected pedestrian network.

import type { BesideTrams } from './tramLanes.ts';
import type { Point2, Polygons } from './map/geo.ts';
import { laneLevels } from './roadLevels.ts';
import { type BedSide, type Carriageway, MEET_WIDTH, carriagewayMiddle, carriagewayWidth, lanesEachWay, reversed } from './laneMiddle.ts';

export interface RawStreetEdge {
  fittedAxis?: Carriageway;
  id: string;
  u: string;
  v: string;
  hw: string;
  name?: string | null;
  pts: Point2[];
  width: number;
  lanes?: number | null;
  split?: [number, number] | null; // a two-way street's lanes [this way, the other] (laneMiddle.ts)
  oneway?: boolean;
  maxspeed?: number | null;
  bridge?: boolean;
  tunnel?: boolean;
  // On a bridge or in a tunnel: the level it's on (pipeline/structures.py, OnLevels; not in older maps).
  level?: number;
  // Where it changes level along itself (several ways joined into one edge): [metres
  // from its start, the level from there on], the first from 0. Mostly absent.
  levels?: [number, number][];
  surface?: string;
  park?: [ParkingOrientation | null, ParkingOrientation | null];
  kerb?: [number | null, number | null];
  // On a bridge as wide as the streets it carries on from: [x, y, right kerb, left kerb]
  // at its two ends (pipeline/kerbs.py, bridge_ends; ground.ts draws it). Mostly absent.
  deck?: [number, number, number, number][];
}

export type ParkingOrientation = 'parallel' | 'diagonal' | 'perpendicular' | 'no';

export interface DriveEdge extends RawStreetEdge {
  laneOffset: number;
  // The middle of the carriageway, right of the OSM line (laneMiddle.ts): the street
  // reaches width / 2 either side of it. Where the survey has the street, `carriageway`
  // follows its middle along it, the lane lies laneOffset - middle right of that line,
  // and `middle` is the usual offset.
  middle: number;
  carriageway?: Carriageway;
  // Its stretches along the lane (from a to b, metres along `path`), each with its width
  // between the parked cars, where its lane lies right of the middle (`rel`) and its
  // speed: one for the whole edge, unless the survey has it narrowing somewhere
  // (laneMiddle.ts, stretchesOf). `rels`: the lane's offset at each point of `path`,
  // easing from one stretch's into the next's.
  stretches?: EdgeStretch[];
  rels?: number[];
  laneLevels?: [number, number][]; // map level changes expressed along the offset lane
  path: Polyline;
  speed: number;
  twin?: DriveEdge | null;
  busy?: number;
  mid?: Polyline;
  // How many loaded tiles carry the edge (see remove), and its number in the order
  // the graph learnt its edges.
  refs: number;
  n: number;
}

export interface EdgeStretch { a: number; b: number; width: number; rel: number; speed: number }

export interface WalkEdge extends RawStreetEdge {
  path: Polyline;
  side: number;
  busy?: number;
  refs: number;
  n: number;
}

export interface PathPoint { x: number; y: number; ang: number }
type Random = () => number;
interface RouteLeg { path: Polyline; s0: number; s1: number; edge: DriveEdge | null; turn?: number; speed?: number }

export const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

export class Polyline {
  pts: Point2[];
  cum: number[];
  angs: number[]; // each segment's heading (made once: at() runs for every walker every step)
  length: number;
  // On a route worked out for a police car or a fire engine: the stretches (from, to, in
  // metres along it) that go where people walk, taken slowly.
  foot?: [number, number][];

  constructor(pts: Point2[]) {
    this.pts = pts;
    this.cum = [0];
    this.angs = [0];
    for (let i = 1; i < pts.length; i++) {
      this.cum.push(this.cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
      this.angs.push(Math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0]));
    }
    this.length = this.cum[this.cum.length - 1];
  }

  at(s: number): PathPoint {
    s = clamp(s, 0, this.length);
    let lo = 1, hi = this.cum.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (this.cum[mid] < s) lo = mid + 1;
      else hi = mid;
    }
    const a = this.pts[lo - 1], b = this.pts[lo];
    const t = (s - this.cum[lo - 1]) / (this.cum[lo] - this.cum[lo - 1] || 1);
    return { x: a[0] + (b[0] - a[0]) * t, y: a[1] + (b[1] - a[1]) * t, ang: this.angs[lo] };
  }
}

// Shift a polyline sideways; positive d = to the right of the direction of travel.
// (`d` may be one for each point.)
export function offsetLine(pts: Point2[], d: number | number[]): Point2[] {
  if (!d) return pts;
  return pts.map((p, i) => {
    const di = typeof d === 'number' ? d : d[i];
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [p[0] + ((b[1] - a[1]) / len) * di, p[1] - ((b[0] - a[0]) / len) * di];
  });
}

function bezier(a: Point2, c: Point2, b: Point2, n = 8): Point2[] {
  const out: Point2[] = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n, u = 1 - t;
    out.push([u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1]]);
  }
  return out;
}

const CLASS_SPEED: Record<string, number> = {
  motorway: 22, trunk: 17, primary: 14, secondary: 13, tertiary: 12,
  motorway_link: 12, trunk_link: 11, primary_link: 10, secondary_link: 9, tertiary_link: 9,
  residential: 9, unclassified: 9, living_street: 5, service: 5,
};

// How much traffic a street of each class gets, against a residential street (1):
// the main roads carry most of the cars in Prague, and living streets and service
// roads hardly any. (Only ever a lean: cars still reach the small streets.)
export const ROAD_WEIGHT: Record<string, number> = {
  motorway: 3, trunk: 3, primary: 3, secondary: 2.5, tertiary: 2,
  motorway_link: 2, trunk_link: 2, primary_link: 2, secondary_link: 2, tertiary_link: 1.5,
  residential: 1, unclassified: 1, living_street: 0.3, service: 0.3,
};
export const roadWeight = (hw: string) => ROAD_WEIGHT[hw] ?? 1;

// How much street for cars lies within r metres of a point, against what a district
// of the city has within 330 m (about 10 km of lanes, a main road counting for more:
// ROAD_WEIGHT): 1 in town, a third on a main road between fields, a tenth on a lane.
// Past the built map the traffic is thinned by this (main.ts), or a village lane would
// carry the cars of a city district.
const CITY_STREETS = 10000;
export function streetShare(edges: Iterable<{ hw: string; pts: Point2[] }>, x: number, y: number, r: number): number {
  let sum = 0;
  for (const e of edges) {
    for (let i = 0; i < e.pts.length - 1; i++) {
      const [ax, ay] = e.pts[i], [bx, by] = e.pts[i + 1];
      if (Math.hypot((ax + bx) / 2 - x, (ay + by) / 2 - y) <= r) sum += Math.hypot(bx - ax, by - ay) * roadWeight(e.hw);
    }
  }
  return Math.min(1, sum / CITY_STREETS);
}

// Where traffic drives, right of the street's OSM centre line: the outer lane on two-way
// streets, the middle (or right of middle) lane on one-way ones, round the middle of the
// carriageway as the paint has it (laneMiddle.ts).
// Under this a two-way street is one lane wide: cars keep to their right as far as a
// car's width allows, instead of the lane offset pushing them out over the verge, and
// drive slower the narrower it is (narrowSpeed). Whether two cars can pass each other
// on it is decided for each pair (narrowRuns.ts).
export const SINGLE_LANE = 4.6;
// m/s: 18 km/h with 3 m or less to drive in, up to 30 km/h at SINGLE_LANE. Parked cars
// narrow a street as much as kerbs do, so this goes by the room between them.
export const narrowSpeed = (width: number) => clamp(5 + (width - 3) * 2.1, 5, 8.33);
// Two-way streets on which two vehicles may be too wide to pass each other somewhere (a
// bus and a car up to MEET_WIDTH between the parked cars): traffic takes turns along
// those stretches of them (narrowRuns.ts).
export { MEET_WIDTH };
export const stretchesOf = (e: DriveEdge): EdgeStretch[] => e.stretches ??= [{ a: 0, b: e.path.length, width: carriagewayWidth(e), rel: e.laneOffset - e.middle, speed: e.speed }];
export const twoWay = (e: DriveEdge) => !e.oneway && !!e.twin && !e.twin.oneway;
export const meets = (e: DriveEdge) => twoWay(e) && stretchesOf(e).some((t) => t.width < MEET_WIDTH);
// The stretch `s` m along the edge is in.
export function stretchAt(e: DriveEdge, s: number): EdgeStretch {
  const st = stretchesOf(e);
  for (let k = st.length - 1; k > 0; k--) if (s >= st[k].a) return st[k];
  return st[0];
}
// Where its lane lies right of the street's middle `s` m along the edge.
export function relAt(e: DriveEdge, s: number) {
  const r = e.rels;
  if (!r) return e.laneOffset - e.middle;
  const cum = e.path.cum;
  let lo = 1, hi = cum.length - 1;
  while (lo < hi) { const mid = (lo + hi) >> 1; if (cum[mid] < s) lo = mid + 1; else hi = mid; }
  const t = clamp((s - cum[lo - 1]) / (cum[lo] - cum[lo - 1] || 1), 0, 1);
  return r[lo - 1] + (r[lo] - r[lo - 1]) * t;
}
// The lowest speed along the edge from a to b.
function speedAlong(e: DriveEdge, a: number, b: number) {
  const st = e.stretches;
  if (!st || st.length < 2) return e.speed;
  let v = Infinity;
  for (const t of st) if (t.b > a && t.a < b) v = Math.min(v, t.speed);
  return v === Infinity ? e.speed : v;
}
// How many streets a route looks ahead, and how many while it runs along such streets:
// far enough to see where they end, so a car waits for an oncoming one before them.
const AHEAD = 4, AHEAD_NARROW = 16;
const CAR_ROOM = 1.15; // m: half a car and a quarter of a metre
const narrow = (e: RawStreetEdge & { carriageway?: Carriageway }, W = carriagewayWidth(e)) => !e.oneway && W < SINGLE_LANE;

// (`W`: the width of one stretch of it, where it isn't one width all along.)
function laneOffset(e: RawStreetEdge & { carriageway?: Carriageway }, middle: number, W = carriagewayWidth(e)) {
  const n = e.lanes || 0;
  // (Measured along the street, the width is what's left between the parked cars: a car
  // in a lane keeps a quarter of a metre off them.)
  const side = e.carriageway ? W / 2 - CAR_ROOM : W / 2 - 1;
  let off;
  // (Measured, a car alone on a street narrower than two keeps to its middle rather
  // than brushing past the parked cars on its right.)
  if (narrow(e, W)) off = e.carriageway ? Math.max(0, side) : Math.max(0.5, W / 2 - 0.95);
  else if (e.oneway) {
    const lanes = Math.max(1, n || 1), lw = W / lanes;
    off = W / 2 - lw * (Math.floor((lanes - 1) / 2) + 0.5);
  } else {
    // (The outermost lane on the right: where a street has more lanes one way than the
    // other, they share the width evenly, as the paint lays them.)
    const [mine, other] = lanesEachWay(e), lw = W / (mine + other), out = W / 2 - lw / 2;
    off = e.carriageway ? clamp(out, 0.5, side) : clamp(out, 1.6, side);
  }
  off += middle;
  // A car's side stays off the kerb on the right, wherever the middle is (measured along
  // the street where the survey has it).
  return e.kerb?.[0] != null && !e.carriageway ? Math.min(off, Math.max(0.5, e.kerb[0] - 1)) : off;
}

// The lane of a street whose width changes along it (laneMiddle.ts, stretchesOf): in each
// stretch where that stretch's width puts it, easing across by at most SLANT m a metre and
// always into a narrower stretch before it begins, never after; and each stretch's speed.
// The edge's own speed is the average along it, for the satnav.
const SLANT = 0.1;
function stretchLanes(e: DriveEdge, pts: Point2[], list: { from: number; width: number }[], base: number) {
  const n = pts.length, rel = list.map((t) => laneOffset(e, 0, t.width));
  const own = new Array<number>(n).fill(Infinity), s = [0];
  for (let i = 1; i < n; i++) s.push(s[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
  list.forEach((t, k) => { const end = list[k + 1]?.from ?? n - 1; for (let i = t.from; i <= end; i++) own[i] = Math.min(own[i], rel[k]); });
  const rels = own.map((_, i) => { let v = Infinity; for (let j = 0; j < n; j++) v = Math.min(v, own[j] + SLANT * Math.abs(s[i] - s[j])); return v; });
  e.rels = rels;
  e.path = new Polyline(offsetLine(pts, rels));
  // (A narrow stretch takes in where the lane eases towards the middle for it, either
  // side: the cars slow down for it there already.)
  const from = list.map((t) => t.from);
  for (let k = 1; k < list.length; k++) {
    if (list[k].width < MEET_WIDTH && list[k - 1].width >= MEET_WIDTH) {
      let j = from[k];
      while (j > from[k - 1] && rels[j] < rel[k - 1] - 0.05) j--;
      from[k] = j;
    } else if (list[k].width >= MEET_WIDTH && list[k - 1].width < MEET_WIDTH) {
      const end = from[k + 1] ?? n - 1;
      let j = from[k];
      while (j < end && rels[j] < rel[k] - 0.05) j++;
      from[k] = j;
    }
  }
  const cum = e.path.cum, two = !e.oneway;
  e.stretches = list.map((t, k) => ({ a: cum[from[k]], b: cum[from[k + 1] ?? n - 1], width: t.width, rel: rel[k],
    speed: two && t.width < SINGLE_LANE ? Math.min(base, narrowSpeed(t.width)) : base }));
  e.speed = e.path.length / e.stretches.reduce((sum, t) => sum + (t.b - t.a) / t.speed, 0) || base;
}

// Takes the edges in `gone` out of `edges` where it stands (others hold the array), in order.
function without<T>(edges: T[], gone: T[]) {
  if (!gone.length) return;
  const dead = new Set(gone);
  let n = 0;
  for (const e of edges) if (!dead.has(e)) edges[n++] = e;
  edges.length = n;
}

// The car network, filled in as tiles arrive and thinned again as they fall far behind.
// Edges are keyed by id and joined at shared (OSM) node ids; `out` lists the edges
// leaving each node. `edges` stays in the order they were learnt (rising `n`).
export class DriveGraph {
  closed?: (edge: DriveEdge) => boolean;
  byId: Map<string, DriveEdge>;
  out: Map<string, DriveEdge[]>;
  edges: DriveEdge[];
  count = 0; // edges learnt so far: the `n` of the newest

  constructor() {
    this.byId = new Map();
    this.out = new Map();
    this.edges = [];
  }

  // Adds raw edges; returns the graph's own edge objects (new or already known).
  // `measured`: each street's carriageway as the survey has it along it, by edge id
  // (laneMiddle.ts, measureStreets).
  // `beside`: the lanes this way beside a tram bed down a two-way street's middle
  // (laneMiddle.ts, bedStreets): the cars keep to the right one, as it is painted.
  // `trams`: where a two-way street's lane keeps beside the trams on the tracks in it
  // (tramLanes.ts, tramStreets).
  add(list: RawStreetEdge[], measured?: Map<string, Carriageway | null>, beside?: Map<string, BedSide | null>,
    trams?: Map<string, BesideTrams | null>): DriveEdge[] {
    const fresh: DriveEdge[] = [];
    const out = list.map((raw) => {
      const known = this.byId.get(raw.id);
      if (known) { known.refs++; return known; }
      const e = { ...raw, refs: 1, n: ++this.count } as DriveEdge;
      fresh.push(e);
      e.speed = e.maxspeed ? Math.min(e.maxspeed / 3.6, CLASS_SPEED[e.hw] || 9) : CLASS_SPEED[e.hw] || 9;
      this.byId.set(e.id, e);
      this.edges.push(e);
      if (!this.out.has(e.u)) this.out.set(e.u, []);
      this.out.get(e.u)!.push(e);
      e.twin = (this.out.get(e.v) || []).find((f) => f.v === e.u) || null;
      if (e.twin && !e.twin.twin) e.twin.twin = e;
      return e;
    });
    // The lanes, once each new edge has met its twin (they come in the same tile).
    const added = new Set(fresh);
    // (Both directions of a two-way street take one measurement, the one the street
    // already had if one of them was in the graph before.)
    for (const e of fresh) {
      const twin = !e.oneway && e.twin && !e.twin.oneway ? e.twin : null;
      if (twin && !added.has(twin)) {
        if (twin.carriageway) e.carriageway = reversed(twin.carriageway);
        continue;
      }
      const c = e.fittedAxis ?? measured?.get(e.id);
      if (c) e.carriageway = c;
    }
    for (const e of fresh) {
      const twin = e.twin, c = e.carriageway, base = e.speed;
      e.middle = twin && !added.has(twin) && !twin.oneway && !e.oneway ? -twin.middle : carriagewayMiddle(e, twin);
      e.laneOffset = laneOffset(e, e.middle);
      const bed = !c ? beside?.get(e.id) : null;
      if (bed) {
        const rels = bed.left.map((l, i) => bed.right[i] - (bed.right[i] - l) / bed.lanes / 2);
        e.path = new Polyline(offsetLine(bed.pts, rels));
        e.rels = rels.map((r) => r - e.middle);
        e.laneOffset = rels[rels.length >> 1];
      } else if (c?.pts && c.stretches) stretchLanes(e, c.pts, c.stretches, base);
      else {
        if (narrow(e)) e.speed = Math.min(e.speed, narrowSpeed(carriagewayWidth(e)));
        e.path = new Polyline(c?.pts ? offsetLine(c.pts, e.laneOffset - e.middle) : offsetLine(e.pts, e.laneOffset));
      }
      const tram = c?.pts && !e.oneway && !bed ? trams?.get(e.id) : null;
      if (tram) {
        const rel = e.laneOffset - e.middle, rels = c!.pts!.map((_, i) => Math.max(e.rels?.[i] ?? rel, tram[i] ?? -Infinity));
        e.rels = rels;
        e.path = new Polyline(offsetLine(c!.pts!, rels));
      }
      if (e.levels?.length) e.laneLevels = laneLevels(e, e.path);
    }
    return out;
  }

  // A tile's edges (as add() returned them) when the tile is far behind: those no
  // other tile carries leave the graph. Returns the ones that left. They keep their
  // own fields, so a car still on one drives to its end, where the street stops as it
  // does at the edge of what has loaded.
  remove(list: DriveEdge[]): DriveEdge[] {
    const gone: DriveEdge[] = [];
    for (const e of list) {
      if (this.byId.get(e.id) !== e || --e.refs > 0) continue;
      this.byId.delete(e.id);
      const out = this.out.get(e.u);
      if (out) {
        const i = out.indexOf(e);
        if (i >= 0) out.splice(i, 1);
        if (!out.length) this.out.delete(e.u);
      }
      const t = e.twin;
      if (t && t.twin === e) t.twin = (this.out.get(t.v) || []).find((f) => f.v === t.u) || null;
      gone.push(e);
    }
    without(this.edges, gone);
    return gone;
  }
}

const HAIRPIN = 2.6; // radians (150°): a turn this sharp is a U-turn by another street

// Next edge after `e`: anything but a U-turn, unless the street is a dead end.
// Null where the network isn't loaded (the far side of the map).
// With `main`, it keeps to the main roads where it can (a bus).
// With `lean`, it merely favours the bigger road (an ordinary car): the square root
// of the road's weight, so a main road wins more often but every turn stays possible.
export function nextEdge(g: DriveGraph, e: DriveEdge, r: Random, main = false, lean = false): DriveEdge | null {
  const turns = g.out.get(e.v) || [];
  const all = g.closed ? turns.filter(f => !g.closed!(f)) : turns;
  let opts = all.filter((f) => f !== e.twin);
  // (Nor a hairpin back along a one-way street's other branch where there is another way:
  // nobody drives round Sekaninova's sharp end for the fun of it.)
  if (opts.length > 1) {
    const end = e.path.at(e.path.length).ang, wide = opts.filter((f) => turnAngle(end, f.path.at(0).ang) <= HAIRPIN);
    if (wide.length) opts = wide;
  }
  if (main && opts.some((f) => MAIN_ROADS.has(f.hw))) opts = opts.filter((f) => MAIN_ROADS.has(f.hw));
  const list = opts.length ? opts : all;
  if (!list.length) return null;
  if (!lean) return list[Math.floor(r() * list.length)];
  const w = list.map((f) => Math.sqrt(roadWeight(f.hw)));
  let x = r() * w.reduce((a, b) => a + b, 0);
  for (let i = 0; i < list.length; i++) if ((x -= w[i]) < 0) return list[i];
  return list[list.length - 1];
}

// The streets buses keep to.
export const MAIN_ROADS = new Set(['trunk', 'primary', 'secondary', 'tertiary', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link', 'busway']);

// A route is a chain of legs: the lane of each edge, trimmed at both ends, and a
// short curve through each junction so turns are smooth.
export class Route {
  g: DriveGraph;
  r: Random;
  legs: RouteLeg[];
  s: number;
  dead = false;
  ended = false;
  main: boolean;
  // Leans towards the bigger road at junctions (see nextEdge).
  lean: boolean;
  // Which street to take after `e` (a bus on its line, see buses.ts); null: any.
  pick?: (e: DriveEdge, opts: DriveEdge[]) => DriveEdge | null;
  // The edges to take next, in order, instead of random turns (a taxi on a job). The
  // route simply stops growing when they run out.
  plan: DriveEdge[] | null = null;

  constructor(g: DriveGraph, edge: DriveEdge, s: number, r: Random, main = false, pick?: (e: DriveEdge, opts: DriveEdge[]) => DriveEdge | null, lean = false) {
    this.g = g;
    this.r = r;
    this.main = main;
    this.lean = lean;
    this.pick = pick;
    this.legs = [{ path: edge.path, s0: 0, s1: edge.path.length, edge }];
    this.s = s;
    this.extend();
  }

  get leg() { return this.legs[0]; }

  extend() {
    while (!this.dead) {
      const n = this.legs.filter((l) => l.edge).length;
      if (n >= AHEAD_NARROW || (n >= AHEAD && !this.narrowAtEnd())) break;
      const last = this.legs[this.legs.length - 1];
      const e = last.edge;
      if (!e) return;
      let f = this.plan ? this.plan.shift() ?? null : this.pick?.(e, (this.g.out.get(e.v) || []).filter((o) => o !== e.twin)) || nextEdge(this.g, e, this.r, this.main, this.lean);
      if (f && this.g.closed?.(f)) {
        this.plan = null;
        f = nextEdge(this.g, e, this.r, this.main, this.lean);
      }
      if (!f) { if (!this.plan) this.dead = true; return; }
      this.add(f);
    }
  }

  // Street `f` (leading on from the last one) next, with the turn into it.
  private add(f: DriveEdge) {
    const last = this.legs[this.legs.length - 1], e = last.edge!;
    // (A bus starts its turns further back, so they're wider and its back doesn't
    // swing over the kerb.)
    const trim = junctionTrim(e, f, this.main);
    last.s1 = Math.max(last.s0, e.path.length - trim);
    const a = e.path.at(last.s1), b = f.path.at(trim);
    const turn = Math.abs(Math.atan2(Math.sin(b.ang - a.ang), Math.cos(b.ang - a.ang)));
    const conn = junctionCurve(a, b);
    this.legs.push({ path: conn, s0: 0, s1: conn.length, edge: null, turn, speed: Math.min(e.speed, f.speed) });
    this.legs.push({ path: f.path, s0: trim, s1: f.path.length, edge: f });
  }

  // Whether the route ends on a street two vehicles may not pass each other on, or on
  // a piece too short to wait on just after one.
  private narrowAtEnd() {
    let short = false;
    for (let i = this.legs.length - 1; i >= 0; i--) {
      const e = this.legs[i].edge;
      if (!e) continue;
      if (meets(e)) return true;
      if (short || e.path.length >= 12) return false;
      short = true;
    }
    return false;
  }

  // The edge being driven along, or the next one while crossing a junction.
  get head(): DriveEdge {
    const leg = this.legs.find((l) => l.edge);
    if (!leg?.edge) throw new Error('A route always has an edge ahead');
    return leg.edge;
  }

  // Follow `plan` (edges leading on from `head`) from the end of the head edge, or
  // random turns again with null.
  follow(plan: DriveEdge[] | null) {
    const i = this.legs.findIndex((l) => l.edge);
    this.legs.length = i + 1;
    this.legs[i].s1 = this.head.path.length;
    this.plan = plan;
    this.dead = false;
    this.extend();
  }

  // Take `path` (streets leading on from `head`, in order) next, all of it, then random
  // turns again.
  take(path: DriveEdge[]) {
    const i = this.legs.findIndex((l) => l.edge);
    this.legs.length = i + 1;
    this.legs[i].s1 = this.head.path.length;
    this.plan = null;
    this.dead = false;
    for (const f of path) this.add(f);
    this.extend();
  }

  // Metres along the route to `s` on `edge`; Infinity if it isn't on the route yet.
  to(edge: DriveEdge, s: number) {
    let d = 0, from = this.s;
    for (let i = 0; i < this.legs.length; i++) {
      const leg = this.legs[i];
      if (leg.edge === edge && s >= from - 0.5) return d + s - from;
      d += leg.s1 - from;
      from = this.legs[i + 1]?.s0 ?? 0;
    }
    return Infinity;
  }

  // Advance by ds metres; returns the current point.
  advance(ds: number) {
    this.s += ds;
    while (this.s > this.leg.s1) {
      if (this.legs.length === 1) { this.s = this.leg.s1; this.ended = true; break; }
      const over = this.s - this.leg.s1;
      this.legs.shift();
      this.s = this.leg.s0 + over;
      this.extend();
    }
    return this.leg.path.at(this.s);
  }

  // The lane from `back` metres behind to `fwd` metres ahead as straight pieces, five
  // numbers each in `out`: both ends (x, y) and how far ahead the first one is. Returns
  // how many pieces. (For telling what stands in the lane round a bend from what stands
  // beside it.)
  ahead(back: number, fwd: number, out: number[]): number {
    let n = 0, d = -Math.min(back, this.s);
    for (let li = 0; li < this.legs.length && d < fwd; li++) {
      const leg = this.legs[li], { pts, cum } = leg.path;
      const from = li === 0 ? this.s + d : leg.s0, to = Math.min(leg.s1, from + fwd - d);
      let lo = 1, hi = cum.length - 1;
      while (lo < hi) {
        const mid = (lo + hi) >> 1;
        if (cum[mid] <= from) lo = mid + 1;
        else hi = mid;
      }
      for (let i = lo; i < cum.length && cum[i - 1] < to; i++) {
        const a = pts[i - 1], b = pts[i], len = cum[i] - cum[i - 1];
        if (len < 1e-6) continue;
        const t0 = Math.max(0, (from - cum[i - 1]) / len), t1 = Math.min(1, (to - cum[i - 1]) / len);
        if (t1 <= t0) continue;
        const k = n++ * 5;
        out[k] = a[0] + (b[0] - a[0]) * t0;
        out[k + 1] = a[1] + (b[1] - a[1]) * t0;
        out[k + 2] = a[0] + (b[0] - a[0]) * t1;
        out[k + 3] = a[1] + (b[1] - a[1]) * t1;
        out[k + 4] = d + cum[i - 1] + t0 * len - from;
      }
      d += Math.max(0, to - from);
    }
    return n;
  }

  // Point `d` metres ahead along the route, and the lowest speed limit on the way there.
  lookahead(d: number) {
    let s = this.s, limit = Infinity;
    for (const leg of this.legs) {
      limit = Math.min(limit, leg.edge ? speedAlong(leg.edge, s, s + d) : leg.speed ?? Infinity, !leg.edge && (leg.turn ?? 0) > 1.1 ? 4.5 : !leg.edge && (leg.turn ?? 0) > 0.5 ? 7 : Infinity);
      if (s + d <= leg.s1) return { p: leg.path.at(s + d), limit };
      d -= leg.s1 - s;
      s = leg === this.legs[this.legs.length - 1] ? leg.s1 : this.legs[this.legs.indexOf(leg) + 1].s0;
    }
    const last = this.legs[this.legs.length - 1];
    return { p: last.path.at(last.s1), limit };
  }
}

// Shared by routes and parking clearance: reserve the curve traffic actually takes.
export const junctionTrim = (e: DriveEdge, f: DriveEdge, main = false) => Math.min(main ? 11 : 7, e.path.length / 3, f.path.length / 3);
// (A turn sharper than SHARP, nearly back on itself, has no corner to round: the lanes
// meet far off or not at all, and a curve through their midpoint was a straight line
// across, which cars turned onto on the spot, 150° in a fifth of a second, where
// Sekaninova's two one-way branches meet at a hairpin. Any curve between two lanes a few
// metres apart is as tight at its tip, so the turn swings out to a car's turning circle
// instead: out to the side, round, and back into the other lane.)
export const junctionCurve = (a: PathPoint, b: PathPoint) => new Polyline(turnAngle(a.ang, b.ang) > SHARP ? hairpin(a, b) : bezier([a.x, a.y], corner(a, b), [b.x, b.y]));

// Radians between two headings (0 to π).
export const turnAngle = (from: number, to: number) => Math.abs(Math.atan2(Math.sin(to - from), Math.cos(to - from)));

export const SHARP = 2.4; // radians, about 137°
const TURNING = 4.5; // m: a car's turning circle's radius

// From `a` out to a circle of TURNING ahead of both lanes, round it, and back to `b`.
function hairpin(a: PathPoint, b: PathPoint): Point2[] {
  const da: Point2 = [Math.cos(a.ang), Math.sin(a.ang)], db: Point2 = [Math.cos(b.ang), Math.sin(b.ang)];
  // (Left of `a`'s heading, positive, when `b` is on its left: the turn is to the left.)
  const side = da[0] * (b.y - a.y) - da[1] * (b.x - a.x) >= 0 ? 1 : -1;
  const gap = Math.hypot(b.x - a.x, b.y - a.y);
  let fx = da[0] - db[0], fy = da[1] - db[1];
  const fl = Math.hypot(fx, fy) || 1;
  fx /= fl; fy /= fl;
  const reach = Math.max(5, 2.5 * Math.max(0, TURNING - gap / 2));
  const o: Point2 = [(a.x + b.x) / 2 + fx * reach, (a.y + b.y) / 2 + fy * reach];
  const left = (d: Point2): Point2 => [-d[1], d[0]];
  const la = left(da), lb = left(db);
  const p: Point2 = [o[0] - side * TURNING * la[0], o[1] - side * TURNING * la[1]];
  const q: Point2 = [o[0] - side * TURNING * lb[0], o[1] - side * TURNING * lb[1]];
  const out = sBend([a.x, a.y], da, p);
  const sweep = Math.atan2(Math.sin(b.ang - a.ang), Math.cos(b.ang - a.ang));
  const turn = side > 0 ? (sweep < 0 ? sweep + 2 * Math.PI : sweep) : (sweep > 0 ? sweep - 2 * Math.PI : sweep);
  const steps = Math.max(4, Math.ceil(Math.abs(turn) * TURNING / 1.5));
  for (let i = 1; i < steps; i++) {
    const h = a.ang + turn * i / steps;
    out.push([o[0] + side * TURNING * Math.sin(h), o[1] - side * TURNING * Math.cos(h)]);
  }
  out.push(...sBend(q, db, [b.x, b.y]));
  return out;
}

// A cubic from `p` to `q`, leaving and arriving along heading `d`.
function sBend(p: Point2, d: Point2, q: Point2, n = 8): Point2[] {
  const k = Math.hypot(q[0] - p[0], q[1] - p[1]) / 2;
  const c1: Point2 = [p[0] + d[0] * k, p[1] + d[1] * k], c2: Point2 = [q[0] - d[0] * k, q[1] - d[1] * k];
  const out: Point2[] = [];
  for (let i = 0; i <= n; i++) {
    const t = i / n, u = 1 - t, w0 = u * u * u, w1 = 3 * u * u * t, w2 = 3 * u * t * t, w3 = t * t * t;
    out.push([w0 * p[0] + w1 * c1[0] + w2 * c2[0] + w3 * q[0], w0 * p[1] + w1 * c1[1] + w2 * c2[1] + w3 * q[1]]);
  }
  return out;
}

// Where the incoming and outgoing lanes would cross; the midpoint when they're parallel.
function corner(a: PathPoint, b: PathPoint): Point2 {
  const dax = Math.cos(a.ang), day = Math.sin(a.ang), dbx = Math.cos(b.ang), dby = Math.sin(b.ang);
  const den = dax * dby - day * dbx;
  const mid: Point2 = [(a.x + b.x) / 2, (a.y + b.y) / 2];
  if (Math.abs(den) < 0.2) return mid;
  const t = ((b.x - a.x) * dby - (b.y - a.y) * dbx) / den;
  const gap = Math.hypot(b.x - a.x, b.y - a.y);
  if (t < 0 || t > gap * 1.5) return mid;
  return [a.x + dax * t, a.y + day * t];
}

// The footpath network, filled in as tiles arrive (edges are undirected).
const ROADLIKE = new Set(['residential', 'tertiary', 'secondary', 'primary', 'service', 'unclassified', 'living_street', 'busway']);
// Main roads nobody strolls along (the Magistrála is only a `primary` road in the map,
// with no ban on foot): people use the pavements and crossings mapped beside them.
const NO_STROLLING = new Set(['trunk', 'trunk_link', 'primary', 'primary_link', 'motorway', 'motorway_link']);
export class WalkGraph {
  byId: Map<string, WalkEdge>;
  adj: Map<string, { e: WalkEdge; fwd: boolean }[]>;
  edges: WalkEdge[];
  fresh: WalkEdge[] = [];
  count = 0;

  constructor() {
    this.byId = new Map();
    this.adj = new Map();
    this.edges = [];
  }

  add(list: RawStreetEdge[]): WalkEdge[] {
    const fresh: WalkEdge[] = [];
    const res = list.filter((raw) => !NO_STROLLING.has(raw.hw)).map((raw) => {
      const known = this.byId.get(raw.id);
      if (known) { known.refs++; return known; }
      const e: WalkEdge = { ...raw, path: new Polyline(raw.pts), side: 0, refs: 1, n: ++this.count };
      // Streets without a separately mapped pavement: people keep to the edge.
      e.side = ROADLIKE.has(e.hw) ? Math.max(0, e.width / 2 - 0.9) : 0;
      this.byId.set(e.id, e);
      this.edges.push(e);
      for (const [n, fwd] of [[e.u, true], [e.v, false]] as [string, boolean][]) {
        if (!this.adj.has(n)) this.adj.set(n, []);
        this.adj.get(n)!.push({ e, fwd });
      }
      fresh.push(e);
      return e;
    });
    this.fresh = fresh;
    return res;
  }

  // As DriveGraph.remove.
  remove(list: WalkEdge[]): WalkEdge[] {
    const gone: WalkEdge[] = [];
    for (const e of list) {
      if (this.byId.get(e.id) !== e || --e.refs > 0) continue;
      this.byId.delete(e.id);
      for (const n of e.u === e.v ? [e.u] : [e.u, e.v]) {
        const left = (this.adj.get(n) || []).filter((o) => o.e !== e);
        if (left.length) this.adj.set(n, left);
        else this.adj.delete(n);
      }
      gone.push(e);
    }
    without(this.edges, gone);
    return gone;
  }
}

// Spatial hash of named street segments, for the "you are on …" label.
export class StreetNames {
  cell: number;
  map: Map<string, { a: Point2; b: Point2; name: string; rank: number; e: RawStreetEdge }[]>;
  seen: Set<RawStreetEdge>;

  constructor(...edgeLists: RawStreetEdge[][]) {
    this.cell = 20;
    this.map = new Map();
    this.seen = new Set();
    for (const list of edgeLists) this.add(list);
  }

  add(list: RawStreetEdge[]) {
    for (const e of list) {
      if (this.seen.has(e)) continue;
      this.seen.add(e);
      if (!e.name) continue;
      for (let i = 0; i < e.pts.length - 1; i++) {
        const a = e.pts[i], b = e.pts[i + 1];
        const seg = { a, b, name: e.name, rank: e.hw === 'footway' || e.hw === 'steps' ? 1 : 0, e };
        for (const key of this.cells(a, b)) {
          if (!this.map.has(key)) this.map.set(key, []);
          this.map.get(key)!.push(seg);
        }
      }
    }
  }

  // Edges that have left the graphs (their tiles are far behind).
  remove(list: RawStreetEdge[]) {
    for (const e of list) {
      if (!this.seen.delete(e) || !e.name) continue;
      const keys = new Set<string>();
      for (let i = 0; i < e.pts.length - 1; i++) for (const key of this.cells(e.pts[i], e.pts[i + 1])) keys.add(key);
      for (const key of keys) {
        const left = (this.map.get(key) || []).filter((s) => s.e !== e);
        if (left.length) this.map.set(key, left);
        else this.map.delete(key);
      }
    }
  }

  // The cells a segment passes through.
  private cells(a: Point2, b: Point2) {
    const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / this.cell) + 1;
    const keys = new Set<string>();
    for (let k = 0; k <= n; k++) keys.add(this.key(a[0] + ((b[0] - a[0]) * k) / n, a[1] + ((b[1] - a[1]) * k) / n));
    return keys;
  }

  key(x: number, y: number) { return `${Math.floor(x / this.cell)},${Math.floor(y / this.cell)}`; }

  at(x: number, y: number, maxD = 14) {
    let best: string | null = null, bestD = maxD;
    const cx = Math.floor(x / this.cell), cy = Math.floor(y / this.cell);
    for (let i = -1; i <= 1; i++) {
      for (let j = -1; j <= 1; j++) {
        for (const s of this.map.get(`${cx + i},${cy + j}`) || []) {
          const d = segDist(x, y, s.a, s.b) + s.rank * 4;
          if (d < bestD) { bestD = d; best = s.name; }
        }
      }
    }
    return best;
  }
}

export function segDist(x: number, y: number, a: Point2, b: Point2) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const t = clamp(((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1), 0, 1);
  return Math.hypot(x - a[0] - dx * t, y - a[1] - dy * t);
}

// Everything that moves or blocks, bucketed in 10 m cells (keyed by number: cell
// i * 2^17 + j, unique while |j| < 2^16 cells, far beyond any area).
export class SpatialHash<T extends { x: number; y: number }> {
  cell: number;
  map: Map<number, T[]>;

  constructor(cell = 10) { this.cell = cell; this.map = new Map(); }
  clear() { this.map.clear(); }
  add(o: T) {
    const k = Math.floor(o.x / this.cell) * 131072 + Math.floor(o.y / this.cell);
    let b = this.map.get(k);
    if (!b) this.map.set(k, (b = []));
    b.push(o);
  }
  // Everything in the cells within r of (x, y), added to `out`. (An array rather than
  // a generator: this runs thousands of times a frame.)
  near(x: number, y: number, r: number, out: T[] = []): T[] {
    const c = this.cell, i0 = Math.floor((x - r) / c), i1 = Math.floor((x + r) / c), j0 = Math.floor((y - r) / c), j1 = Math.floor((y + r) / c);
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
      const b = this.map.get(i * 131072 + j);
      if (b) for (let k = 0; k < b.length; k++) out.push(b[k]);
    }
    return out;
  }
}
