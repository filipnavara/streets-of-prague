// Where the cars drive across a street: how wide its carriageway is and where its middle
// lies, in metres from the edge's OSM centre line (positive to the right, the way the edge
// runs). One rule for the traffic lanes (network.ts, laneOffset) and the lane paint
// (ground.ts roadPaint, laneArrows.ts), so the cars keep to the lanes painted for them.
//
// OSM's line is often not in the middle of the street: at Na Petynce it runs 2.3 m from
// the middle, and the cars drove with their wheels on the pavement. Where the survey has
// the kerbs (pipeline/kerbs.py, `kerb`: [right, left]), the carriageway lies between them,
// less the room the cars OSM says park along them take (`park`). A one-way street of
// several lanes keeps its lanes against the right kerb instead, so one that OSM splits
// where it gains a lane on the left keeps its lines (Sokolská: three lanes, then four).
//
// The kerbs are one figure for the whole edge, and OSM's line drifts across many streets
// (at Na Petynce from 3.2 m off the middle at one end to 0.1 m at the other). So where the
// technical map's carriageway (the tiles' `road` and `sett` surfaces, which the ground is
// drawn from) lies under the line, the middle is measured across the street every few
// metres instead (surveyedCarriageway): the edge gets a `carriageway`, its middle line,
// which the lanes and the paint follow. Parking comes off each side there at the usual
// depth for its kind (PARKED): OSM's tags, or TSK's surveyed bays along the kerb, used
// only for where they lie and how they stand, since they are drawn less exactly.
//
// A middle further than LANE_SHIFT from OSM's line, or kerbs much further apart than the
// street is wide, are not this street's kerbs (a lay-by, a square or a car park beside it,
// a service road measured against a main road's kerbs): there OSM's line stays the
// middle, as it does where the survey is missing a kerb.
import { onPolygons, type Point2, type Polygons } from './map/geo.ts';

export const PARKED: Record<string, number> = { parallel: 2, diagonal: 5, perpendicular: 5 }; // m (pipeline/kerbs.py)
export const LANE_SHIFT = 2.5; // m
const WIDER = 2 * LANE_SHIFT; // m: kerbs at most this much further apart than the street is wide

// A street's carriageway as surveyed along it: its middle line (`pts`, from the edge's
// start to its end; absent on a piece clipped for paint whose own line is that already),
// its usual width and how far its middle usually lies right of OSM's line (medians).
// (`kerbs`: how far the surveyed asphalt reaches from the measured middle, right and
// left, parking bays included: room to swerve into where a bay stands empty.)
// (`stretches`: where the street narrows or widens along itself enough to matter to two
// vehicles meeting on it (stretchesOf): from which of the points of `pts` each begins, and
// its width. Absent where the width stays wide enough all along.)
export interface Carriageway { pts?: Point2[]; width: number; middle: number; kerbs?: [number, number]; stretches?: Stretch[] }
export interface Stretch { from: number; width: number }

// m: narrower than this between the parked cars, two vehicles meeting on a two-way street
// may not get past each other (a bus and a car, at 5 m), or only slowly (narrowRuns.ts).
export const MEET_WIDTH = 5.6;

export interface CarriagewayEdge {
  width: number;
  lanes?: number | null;
  // A two-way street's lanes this way and the other way, where OSM counts them each way
  // (`lanes:forward`/`lanes:backward`, from traffic-signs.json's paint rows).
  split?: [number, number] | null;
  oneway?: boolean;
  kerb?: [number | null, number | null];
  park?: [string | null, string | null];
  carriageway?: Carriageway;
}

// The driving width: OSM's, or less where the surveyed kerbs stand closer together than
// that (Pod křížkem is mapped 8 m wide between kerbs 5 m apart), or the surveyed width
// where the street has one. Kerbs further apart than OSM's width take in a parking lane
// or a bay, so they don't widen it.
export function carriagewayWidth(e: CarriagewayEdge) {
  return measure(e).width;
}

// The middle of the carriageway from OSM's line, positive to the right. Both directions
// of a two-way street take the same one, from their kerbs together (`twin`: the edge the
// other way): each has the kerbs measured along its own line, and they differ a little,
// now and then by a metre or more.
export function carriagewayMiddle(e: CarriagewayEdge, twin?: CarriagewayEdge | null) {
  const own = middleOf(e);
  return twin && !e.oneway && !twin.oneway ? (own - middleOf(twin)) / 2 : own;
}

// Each edge's twin among `edges`: the one from its end back to its start, on a two-way street.
export function twinsOf<T extends CarriagewayEdge & { u: string; v: string }>(edges: T[]) {
  const by = new Map<string, T>();
  for (const e of edges) if (!e.oneway) by.set(`${e.u}>${e.v}`, e);
  return (e: T) => (e.oneway ? null : by.get(`${e.v}>${e.u}`) ?? null);
}

const middleOf = (e: CarriagewayEdge) => measure(e).middle;

// A two-way street's lanes [this way, the other way]: as OSM counts them each way, or
// half its lanes each (at least one). The lanes share the carriageway evenly, so the
// middle line between the two directions lies `divide` right of the carriageway's middle
// (Lípová before Ječná: one lane south, two north, the line a third of the way across).
export function lanesEachWay(e: CarriagewayEdge): [number, number] {
  const s = e.split;
  if (s && s[0] >= 1 && s[1] >= 1) return s;
  const per = Math.max(1, Math.floor(Math.max(2, e.lanes || 2) / 2));
  return [per, per];
}
export function divide(e: CarriagewayEdge, W = carriagewayWidth(e)) {
  const [mine, other] = lanesEachWay(e);
  return W / 2 - mine * W / (mine + other);
}

function measure(e: CarriagewayEdge) {
  if (e.carriageway) return e.carriageway;
  const [k0, k1] = e.kerb ?? [null, null];
  const W = k0 != null && k1 != null ? Math.min(e.width, k0 + k1) : e.width;
  const plain = { width: W, middle: 0 };
  if (k0 == null) return plain;
  const right = k0 - (PARKED[e.park?.[0] ?? ''] ?? 0);
  if (e.oneway && (e.lanes ?? 1) >= 2) {
    if (Math.abs(right - W / 2) > LANE_SHIFT) return plain;
    return { width: W, middle: right - W / 2 };
  }
  if (k1 == null) return plain;
  const left = k1 - (PARKED[e.park?.[1] ?? ''] ?? 0), middle = (right - left) / 2;
  if (Math.abs(middle) > LANE_SHIFT || right + left > W + WIDER) return plain;
  return { width: W, middle };
}

// The lines and paint that follow a street's middle: its middle line with no offset where
// the survey gives one, OSM's line and the middle's offset from it otherwise.
export function middleLine(e: CarriagewayEdge & { pts: Point2[] }, twin?: CarriagewayEdge | null): { pts: Point2[]; middle: number } {
  return e.carriageway ? { pts: e.carriageway.pts ?? e.pts, middle: 0 } : { pts: e.pts, middle: carriagewayMiddle(e, twin) };
}

// Measures the streets in `list` that `measured` doesn't have yet (by edge id: both
// directions of a two-way street take one measurement), from the survey of the tiles
// round them. A street not well inside `box`, the tiles the survey covers, isn't
// measured (null): its surface may go on beyond them.
const MARGIN = 20; // m
type Measurable = Parameters<typeof surveyedCarriageway>[0] & { id: string; u: string; v: string };
export function measureStreets(list: Measurable[], survey: { roads: Polygons; bays: Polygons; box: [number, number, number, number] },
  measured: Map<string, Carriageway | null>) {
  const by = new Map(list.map((e) => [`${e.u}>${e.v}`, e])), [x0, y0, x1, y1] = survey.box;
  let sides: Survey | undefined;
  for (const e of list) {
    if (measured.has(e.id)) continue;
    const twin = e.oneway ? null : by.get(`${e.v}>${e.u}`);
    const inside = e.pts.every(([x, y]) => x > x0 + MARGIN && x < x1 - MARGIN && y > y0 + MARGIN && y < y1 - MARGIN);
    const c = inside ? surveyedCarriageway(e, sides ??= new Survey(survey.roads, survey.bays)) : null;
    measured.set(e.id, c);
    if (twin && !twin.oneway && !measured.has(twin.id)) measured.set(twin.id, c && reversed(c));
  }
  // A street too short to measure (a stretch between two junctions close together, in a
  // junction's mouth where the asphalt widens round the corners) carries on the street it
  // is part of: the measurement of the street before it and after it, the same way within
  // ALONG, its middle going over from the one to the other. (Measured directly, half came
  // out more than 1.5 m wider than the street round them.) A few passes: a row of them
  // fills in from the ends.
  const into = new Map<string, Measurable[]>(), from = new Map<string, Measurable[]>();
  for (const e of list) {
    into.set(e.v, [...(into.get(e.v) ?? []), e]);
    from.set(e.u, [...(from.get(e.u) ?? []), e]);
  }
  for (let pass = 0; pass < 3; pass++) {
    let got = 0;
    for (const e of list) {
      if (measured.get(e.id) || !shortStreet(e) || !e.pts.every(([x, y]) => x > x0 + MARGIN && x < x1 - MARGIN && y > y0 + MARGIN && y < y1 - MARGIN)) continue;
      const c = carriedOn(e, into.get(e.u) ?? [], from.get(e.v) ?? [], measured);
      if (!c) continue;
      measured.set(e.id, c); got++;
      const twin = e.oneway ? null : by.get(`${e.v}>${e.u}`);
      if (twin && !twin.oneway && !measured.get(twin.id)) measured.set(twin.id, reversed(c));
    }
    if (!got) break;
  }
}

const ALONG = Math.PI / 6;
const shortStreet = (e: { pts: Point2[]; bridge?: boolean; tunnel?: boolean; levels?: [number, number][] }) =>
  !e.bridge && !e.tunnel && (e.levels?.length ?? 0) <= 1 && e.pts.length >= 2 && lineLength(e.pts) < 2 * END + STEP;
function lineLength(pts: Point2[]) {
  let n = 0;
  for (let i = 1; i < pts.length; i++) n += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  return n;
}
// Edge e's carriageway from the measured streets that come into its start (`before`) and go
// on from its end (`after`) the way it runs; null with neither.
function carriedOn(e: { u: string; v: string; pts: Point2[]; oneway?: boolean }, before: { u: string; pts: Point2[]; oneway?: boolean; id: string }[],
  after: { v: string; pts: Point2[]; oneway?: boolean; id: string }[], measured: Map<string, Carriageway | null>): Carriageway | null {
  const P = e.pts, n = P.length;
  const dir = (a: Point2, b: Point2) => Math.atan2(b[1] - a[1], b[0] - a[0]);
  const near = (a: number, b: number) => Math.abs((((a - b) % (2 * Math.PI)) + 3 * Math.PI) % (2 * Math.PI) - Math.PI) < ALONG;
  // The middle's offset (right of the line, + ) where the line's end `p` is, heading `h`.
  const off = (q: Point2, p: Point2, h: number) => (q[0] - p[0]) * Math.sin(h) - (q[1] - p[1]) * Math.cos(h);
  const one = <T>(xs: T[]) => (xs.length === 1 ? xs[0] : null);
  const b = one(before.filter((o) => o.u !== e.v && !!o.oneway === !!e.oneway && o.pts.length > 1 && measured.get(o.id)?.pts && near(dir(o.pts[o.pts.length - 2], o.pts[o.pts.length - 1]), dir(P[0], P[1]))));
  const a = one(after.filter((o) => o.v !== e.u && !!o.oneway === !!e.oneway && o.pts.length > 1 && measured.get(o.id)?.pts && near(dir(o.pts[0], o.pts[1]), dir(P[n - 2], P[n - 1]))));
  const cb = b && measured.get(b.id)!, ca = a && measured.get(a.id)!;
  if (!cb && !ca) return null;
  const m0 = cb ? off(cb.pts![cb.pts!.length - 1], b!.pts[b!.pts.length - 1], dir(b!.pts[b!.pts.length - 2], b!.pts[b!.pts.length - 1])) : null;
  const m1 = ca ? off(ca.pts![0], a!.pts[0], dir(a!.pts[0], a!.pts[1])) : null;
  const w0 = cb?.width ?? ca!.width, w1 = ca?.width ?? w0, L = lineLength(P) || 1;
  const start = m0 ?? m1!, end = m1 ?? m0!;
  let s = 0;
  const pts = P.map((p, i) => {
    if (i) s += Math.hypot(p[0] - P[i - 1][0], p[1] - P[i - 1][1]);
    // (At a corner, square to the bend: halfway between the two directions.)
    const h0 = dir(P[Math.max(0, i - 1)], P[Math.max(1, i)]), h1 = dir(P[Math.min(n - 2, i)], P[Math.min(n - 1, i + 1)]);
    const rx = Math.sin(h0) + Math.sin(h1), ry = -Math.cos(h0) - Math.cos(h1), r = Math.hypot(rx, ry) || 1;
    const m = start + (end - start) * (s / L);
    return [p[0] + rx / r * m, p[1] + ry / r * m] as Point2;
  });
  return { pts, width: (w0 + w1) / 2, middle: (start + end) / 2, ...((cb ?? ca)!.kerbs ? { kerbs: (cb ?? ca)!.kerbs } : {}) };
}

// The same carriageway seen from the edge the other way.
export function reversed(c: Carriageway): Carriageway {
  const out: Carriageway = { pts: c.pts && [...c.pts].reverse(), width: c.width, middle: -c.middle, kerbs: c.kerbs && [c.kerbs[1], c.kerbs[0]] };
  if (c.stretches && c.pts) {
    const n = c.pts.length, st = c.stretches;
    // (Each begins where the one after it ended, counted from the other end.)
    out.stretches = st.map((_, k) => st[st.length - 1 - k]).map((x, k) => ({ from: k ? n - 1 - st[st.length - k].from : 0, width: x.width }));
  }
  return out;
}

// The stretches of a street (widths `w` at `s` m along it) that differ in width enough to
// matter to two vehicles meeting there: where it is narrower than MEET_WIDTH for at least
// NARROW_LEAST m (with the gaps between such places shorter than a car could wait in taken
// in too, and a sample either side to be sure), cut into pieces whose widths lie within
// NARROW_SPREAD of each other, each as wide as its narrowest point; and the wide stretches
// between them, each at its usual (median) width. Null where it isn't narrow anywhere: the
// street keeps one width. (The surveyed widths come every 4 m, smoothed: a bollard or a
// bay of two cars doesn't make a stretch.)
const NARROW_LEAST = 12, NARROW_GAP = 20, NARROW_SPREAD = 0.4; // m
export function stretchesOf(w: number[], s: number[]): Stretch[] | null {
  const n = w.length, runs: [number, number][] = [];
  for (let i = 0; i < n; i++) {
    if (w[i] >= MEET_WIDTH) continue;
    let j = i;
    while (j + 1 < n && w[j + 1] < MEET_WIDTH) j++;
    if (s[j] - s[i] + STEP >= NARROW_LEAST) {
      const last = runs[runs.length - 1];
      if (last && s[i] - s[last[1]] < NARROW_GAP) last[1] = j;
      else runs.push([i, j]);
    }
    i = j;
  }
  if (!runs.length) return null;
  const out: Stretch[] = [], median = (v: number[]) => [...v].sort((a, b) => a - b)[v.length >> 1];
  const wide = (a: number, b: number) => { if (b >= a) out.push({ from: a, width: median(w.slice(a, b + 1)) }); };
  let at = 0;
  for (const [i0, i1] of runs) {
    const a = Math.max(at, i0 - 1), b = Math.min(n - 1, i1 + 1);
    wide(at, a - 1);
    // The narrow place in pieces of much the same width, none shorter than NARROW_LEAST.
    const pieces: [number, number][] = [];
    for (let i = a; i <= b;) {
      let j = i, lo = w[i], hi = w[i];
      while (j + 1 <= b && Math.max(hi, w[j + 1]) - Math.min(lo, w[j + 1]) <= NARROW_SPREAD) { j++; lo = Math.min(lo, w[j]); hi = Math.max(hi, w[j]); }
      pieces.push([i, j]);
      i = j + 1;
    }
    const short = (p: [number, number]) => s[p[1]] - s[p[0]] + STEP < NARROW_LEAST;
    for (let k = 0; pieces.length > 1 && k < pieces.length;) {
      if (!short(pieces[k])) { k++; continue; }
      const lo = (p: [number, number]) => Math.min(...w.slice(p[0], p[1] + 1)), m = lo(pieces[k]);
      const into = k === 0 ? 1 : k === pieces.length - 1 ? k - 1 : Math.abs(lo(pieces[k - 1]) - m) <= Math.abs(lo(pieces[k + 1]) - m) ? k - 1 : k + 1;
      const [p, q] = [pieces[Math.min(k, into)], pieces[Math.max(k, into)]];
      pieces.splice(Math.min(k, into), 2, [p[0], q[1]]);
      k = Math.max(0, Math.min(k, into) - 1);
    }
    for (const [i, j] of pieces) out.push({ from: i, width: Math.min(...w.slice(i, j + 1)) });
    at = b + 1;
  }
  wide(at, n - 1);
  return out;
}

// The surveyed surfaces round some streets, for measuring across them: the carriageway
// (polygons, holes and all) and TSK's parking bays (their outer rings), with every side
// of each ring filed in a grid, so a line across a street meets only the sides near it.
const CELL = 8; // m
interface Side { ax: number; ay: number; ex: number; ey: number; sign: number; poly: number }
class Sides {
  cells = new Map<number, Side[]>();
  constructor(polys: Point2[][][]) {
    for (let poly = 0; poly < polys.length; poly++) for (let k = 0; k < polys[poly].length; k++) {
      const ring = polys[poly][k];
      if (ring.length < 3) continue;
      let area = 0;
      for (let j = 0, m = ring.length - 1; j < ring.length; m = j++) area += ring[m][0] * ring[j][1] - ring[j][0] * ring[m][1];
      // Inside the polygon lies left of a side on an anticlockwise outer ring, right of it on a hole.
      const turn = Math.sign(area) * (k ? -1 : 1);
      for (let j = 0, m = ring.length - 1; j < ring.length; m = j++) {
        const [ax, ay] = ring[m], ex = ring[j][0] - ax, ey = ring[j][1] - ay, side = { ax, ay, ex, ey, sign: turn, poly };
        const i0 = Math.floor(Math.min(ax, ax + ex) / CELL), i1 = Math.floor(Math.max(ax, ax + ex) / CELL);
        const j0 = Math.floor(Math.min(ay, ay + ey) / CELL), j1 = Math.floor(Math.max(ay, ay + ey) / CELL);
        for (let i = i0; i <= i1; i++) for (let jj = j0; jj <= j1; jj++) {
          const key = i * 100003 + jj, list = this.cells.get(key);
          if (list) list.push(side); else this.cells.set(key, [side]);
        }
      }
    }
  }

  // Where the line from (px, py) along (rx, ry), from `from` to `to` m, crosses the rings:
  // [distance, +1 going in or -1 coming out, polygon], in order along it.
  across(px: number, py: number, rx: number, ry: number, from: number, to: number, out: [number, number, number][]) {
    out.length = 0;
    const seen = new Set<Side>();
    for (let d = from; d <= to + CELL / 2; d += CELL / 4) {
      const t = Math.min(d, to), list = this.cells.get(Math.floor((px + rx * t) / CELL) * 100003 + Math.floor((py + ry * t) / CELL));
      if (!list) continue;
      for (const s of list) {
        if (seen.has(s)) continue;
        seen.add(s);
        const den = rx * s.ey - ry * s.ex;
        if (Math.abs(den) < 1e-9) continue;
        const wx = s.ax - px, wy = s.ay - py, at = (wx * s.ey - wy * s.ex) / den, u = (wx * ry - wy * rx) / den;
        if (u >= 0 && u < 1 && at >= from && at <= to) out.push([at, Math.sign(s.ex * ry - s.ey * rx) * s.sign, s.poly]);
      }
    }
    // (At a seam between two pieces of one surface, cut at a tile's edge, going in first.)
    return out.sort((a, b) => a[0] - b[0] || b[1] - a[1]);
  }
}

export class Survey {
  roads: Sides;
  bays: Sides;
  constructor(roads: Polygons, bays: Polygons) {
    this.roads = new Sides(roads);
    this.bays = new Sides(bays.map((rings) => rings.slice(0, 1)));
  }
}

// How deep the cars stand from the kerb in a bay this wide across the street: a parallel
// one (TSK's are mostly 2.0-2.2 m, and the cars stand in them as drawn), an angled one or
// one straight in.
const BAY_SLACK = 0.5; // m
const bayDepth = (across: number) => (across < 3 ? 2.1 : across < 4.75 ? 4.5 : PARKED.perpendicular);

const STEP = 4, END = 6; // m: across the street this often, clear of its ends where other streets join
const SHIFT = 5; // m: the furthest the surveyed middle may lie from OSM's line
const SMOOTH = 2; // samples either side, for the running median and then the mean

// The carriageway under a street's line, measured straight across it every STEP m: from
// the surveyed surface's edge on one side to its edge on the other, less the parking along
// each (`park`, or bays whose outer edge runs along the surface's edge, within a metre on
// the street side or on the pavement), smoothed along the street. Null where under half
// the street has the survey, or a bridge, a tunnel or a street too short to tell.
export function surveyedCarriageway(e: { pts: Point2[]; width: number; lanes?: number | null; oneway?: boolean; park?: [string | null, string | null];
  bridge?: boolean; tunnel?: boolean; levels?: [number, number][]; kerb?: [number | null, number | null] }, survey: Survey): Carriageway | null {
  const pts = e.pts;
  if (e.bridge || e.tunnel || (e.levels?.length ?? 0) > 1 || pts.length < 2) return null;
  // The points to measure at: the line's corners, and every STEP m between them.
  const at: { x: number; y: number; s: number; rx: number; ry: number }[] = [];
  let length = 0;
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], seg = Math.hypot(bx - ax, by - ay);
    if (seg < 1e-6) continue;
    const dx = (bx - ax) / seg, dy = (by - ay) / seg, n = Math.max(1, Math.round(seg / STEP));
    const corner = at[at.length - 1];
    // (At a corner, straight across the bend: halfway between the two directions.)
    if (corner) { const qx = corner.rx + dy, qy = corner.ry - dx, q = Math.hypot(qx, qy) || 1; corner.rx = qx / q; corner.ry = qy / q; }
    for (let k = corner ? 1 : 0; k <= n; k++) {
      const u = k / n;
      at.push({ x: ax + (bx - ax) * u, y: ay + (by - ay) * u, s: length + seg * u, rx: dy, ry: -dx });
    }
    length += seg;
  }
  if (length < 2 * END + STEP) return null;
  const oneway = !!e.oneway && (e.lanes ?? 1) >= 2, reach = e.width / 2 + WIDER + PARKED.perpendicular;
  // The widest the surface across may be and still be this street's, not a square's: WIDER
  // past its width, or past its kerbs where those are further apart (OSM's width comes from
  // its lanes, without the parking along them: Vinohradská above the Museum and Prokopova
  // are 14-15 m kerb to kerb, their lanes 7 m).
  // (Not on a one-way street of one lane: on 15 m of asphalt with the parking not tagged,
  // where its lane lies is anyone's guess, Anglická's.)
  const kerbs = !e.oneway && e.kerb?.[0] != null && e.kerb?.[1] != null ? e.kerb[0] + e.kerb[1] : 0;
  const widest = Math.max(e.width, kerbs) + WIDER;
  const parked = [PARKED[e.park?.[0] ?? ''] ?? 0, PARKED[e.park?.[1] ?? ''] ?? 0];
  // Each side's edge at each point (less its parking), and the surface's width there.
  const rights: (number | null)[] = [], lefts: (number | null)[] = [], whole: (number | null)[] = [], his: (number | null)[] = [], los: (number | null)[] = [], hits: [number, number, number][] = [];
  let inner = 0;
  for (const p of at) {
    rights.push(null); lefts.push(null); whole.push(null); his.push(null); los.push(null);
    if (p.s < END || p.s > length - END) continue;
    inner++;
    // The surface under the line: where it begins and ends across the street.
    survey.roads.across(p.x, p.y, p.rx, p.ry, -reach, reach, hits);
    let depth = 0, low = 0, k = 0;
    for (const h of hits) low = Math.min(low, depth += h[1]);
    depth = -low; // inside this many pieces at the line's start (none, or one)
    let lo = -Infinity, hi = Infinity;
    for (k = 0; k < hits.length && hits[k][0] <= 0; k++) { depth += hits[k][1]; if (depth <= 0) lo = -Infinity; else if (lo === -Infinity) lo = hits[k][0]; }
    if (depth <= 0) continue; // not on the surface
    for (; k < hits.length; k++) { depth += hits[k][1]; if (depth <= 0) { hi = hits[k][0]; break; } }
    // (Where the surface runs on past one side, the other carriageway of a divided road or a
    // car park beside it with no kerb between, that side lies the street's width from the
    // kerb on the other: its edge isn't a kerb, so it isn't counted as one below.)
    const openLeft = lo === -Infinity, openRight = hi === Infinity;
    if (openLeft && openRight) continue;
    if (openLeft) lo = hi - e.width;
    else if (openRight) hi = lo + e.width;
    // The bays along either edge.
    let right = hi - parked[0], left = -lo - parked[1];
    survey.bays.across(p.x, p.y, p.rx, p.ry, lo - 3, hi + 3, hits);
    // (A bay takes its kind's usual depth off the surface, but no more than it reaches
    // onto it, give or take how loosely the bays are drawn: Lípová's angled bays lie
    // half on the pavement, 2.2 m onto the asphalt, where the full 5 m left lanes of 2 m.)
    for (const [a, b] of spans(hits, lo - 3, hi + 3)) {
      if (b >= hi - 1 && a < hi) right = Math.min(right, hi - Math.min(bayDepth(b - a), hi - a + BAY_SLACK));
      else if (a <= lo + 1 && b > lo) left = Math.min(left, -lo - Math.min(bayDepth(b - a), b - lo + BAY_SLACK));
    }
    rights[rights.length - 1] = right; lefts[lefts.length - 1] = left; whole[whole.length - 1] = hi - lo;
    his[his.length - 1] = openRight ? null : hi; los[los.length - 1] = openLeft ? null : -lo;
  }
  // Where a side road, a driveway or a car park opens off one side, that side's edge
  // jumps out for a few metres: it keeps to what the edge does round it instead.
  const R = steady(rights), Lf = steady(lefts), H = steady(his), Lo = steady(los);
  const mids: (number | null)[] = [], widths: (number | null)[] = [], kerbR: number[] = [], kerbL: number[] = [];
  let found = 0;
  for (let i = 0; i < at.length; i++) {
    mids.push(null); widths.push(null);
    const right = R[i], left = Lf[i];
    if (right == null || left == null) continue;
    const width = right + left, W = Math.min(e.width, whole[i]!);
    const middle = oneway ? right - W / 2 : (right - left) / 2;
    if (width < 2.5 || (!oneway && width > widest) || Math.abs(middle) > SHIFT) continue;
    mids[i] = middle;
    widths[i] = oneway ? W : width;
    if (H[i] != null && Lo[i] != null) { kerbR.push(H[i]! - middle); kerbL.push(Lo[i]! + middle); }
    found++;
  }
  if (!inner || found * 2 < inner) return null;
  const ss = at.map((p) => p.s);
  // (A short one-way stretch, a link off a junction, may run askew to its kerbs, as OSM
  // draws Vinohradská's from where it parts in the middle of the street over to the kerb:
  // its middle follows the measurements' straight trend right to its ends, which aren't
  // measured, instead of levelling off there.)
  const mid = oneway && length <= SHORT_LINK ? trend(mids, ss) ?? gentle(smooth(filled(mids)), ss) : gentle(smooth(filled(mids)), ss), wide = smooth(filled(widths));
  const median = (v: number[]) => [...v].sort((a, b) => a - b)[v.length >> 1];
  return {
    pts: at.map((p, i) => [p.x + p.rx * mid[i], p.y + p.ry * mid[i]] as Point2),
    width: median(wide),
    middle: median(mid),
    ...(!e.oneway ? { stretches: stretchesOf(wide, at.map((p) => p.s)) ?? undefined } : {}),
    ...(kerbR.length ? { kerbs: [median(kerbR), median(kerbL)] as [number, number] } : {}),
  };
}

// A side's edge along the street with its jumps taken out: a point further than JUMP from
// the line through the points round it (STEADY either side; the median slope between
// pairs of them and the median offset, so a jump doesn't tilt it) takes that line's value.
// (Against a line, not their median: where the kerb steadily closes in on OSM's line, as
// along Vinohradská's link to Legerova, its last points aren't jumps.)
const STEADY = 6, JUMP = 0.8; // samples, m
function steady(v: (number | null)[]): (number | null)[] {
  const median = (w: number[]) => { const o = [...w].sort((a, b) => a - b); return o[o.length >> 1]; };
  return v.map((x, i) => {
    if (x == null) return null;
    const round: [number, number][] = [];
    for (let j = Math.max(0, i - STEADY); j <= Math.min(v.length - 1, i + STEADY); j++) if (v[j] != null) round.push([j, v[j]!]);
    const slopes: number[] = [];
    for (let a = 0; a < round.length; a++) for (let b = a + 1; b < round.length; b++) slopes.push((round[b][1] - round[a][1]) / (round[b][0] - round[a][0]));
    const k = slopes.length ? median(slopes) : 0, at = median(round.map(([j, y]) => y - k * (j - i)));
    return Math.abs(x - at) > JUMP ? at : x;
  });
}

// The least-squares straight line through the measured middles, at every point; null with
// fewer than three, or where it would slant more than TREND m a metre.
const SHORT_LINK = 40, TREND = 0.25; // m, m/m
function trend(v: (number | null)[], s: number[]): number[] | null {
  const k = v.flatMap((x, i) => (x == null ? [] : [i]));
  if (k.length < 3) return null;
  const ms = k.reduce((a, i) => a + s[i], 0) / k.length, mv = k.reduce((a, i) => a + v[i]!, 0) / k.length;
  const b = k.reduce((a, i) => a + (s[i] - ms) * (v[i]! - mv), 0) / k.reduce((a, i) => a + (s[i] - ms) ** 2, 0);
  return Math.abs(b) > TREND ? null : s.map((x) => mv + b * (x - ms));
}

// The middle eased so that it moves across the street at most SLANT m for each metre along it.
const SLANT = 0.1;
function gentle(mid: number[], s: number[]): number[] {
  const out = [...mid];
  for (let pass = 0; pass < 2; pass++) {
    for (let i = 1; i < out.length; i++) out[i] = Math.max(out[i - 1] - SLANT * (s[i] - s[i - 1]), Math.min(out[i - 1] + SLANT * (s[i] - s[i - 1]), out[i]));
    for (let i = out.length - 2; i >= 0; i--) out[i] = Math.max(out[i + 1] - SLANT * (s[i + 1] - s[i]), Math.min(out[i + 1] + SLANT * (s[i + 1] - s[i]), out[i]));
  }
  return out;
}

// Each polygon's stretches of the line, [from, to], out of its crossings (one that begins
// or ends inside a polygon, from `from` or to `to`).
function spans(hits: [number, number, number][], from: number, to: number): [number, number][] {
  const open = new Map<number, number>(), out: [number, number][] = [];
  for (const [t, sign, poly] of hits) {
    if (sign > 0) open.set(poly, t);
    else { out.push([open.get(poly) ?? from, t]); open.delete(poly); }
  }
  for (const t of open.values()) out.push([t, to]);
  return out;
}

// The gaps filled in from the nearest measurements, straight between them.
function filled(v: (number | null)[]): number[] {
  const known = v.flatMap((x, i) => (x == null ? [] : [i]));
  return v.map((x, i) => {
    if (x != null) return x;
    const after = known.findIndex((k) => k > i);
    if (after < 0) return v[known[known.length - 1]]!;
    if (after === 0) return v[known[0]]!;
    const a = known[after - 1], b = known[after], f = (i - a) / (b - a);
    return v[a]! + (v[b]! - v[a]!) * f;
  });
}

// A running median (a car park's mouth or a stray bay doesn't pull the line aside), then a mean.
function smooth(v: number[]): number[] {
  const win = (i: number) => v.slice(Math.max(0, i - SMOOTH), i + SMOOTH + 1);
  const med = v.map((_, i) => { const w = win(i).sort((a, b) => a - b); return w[w.length >> 1]; });
  return med.map((_, i) => { const w = med.slice(Math.max(0, i - SMOOTH), i + SMOOTH + 1); return w.reduce((a, b) => a + b, 0) / w.length; });
}

// A two-way street with the tram along its middle on a bed of its own (OSM draws one line
// for both directions over it, as on Vinohradská below the Museum): each direction's lanes
// lie between the bed and that side's kerb, not round the line between the directions,
// which would put a lane on the tracks. Along `pts`, resampled every BED_STEP m: the
// lanes' near edge, BED_ROOM past where the bed ends to the right, and their far edge,
// where the carriageway (`onRoad`) ends past it, KERB_ROOM short of the kerb (no further
// than the surveyed kerb, `kerbRight`), in metres right of the line. Null where the line
// isn't on a bed for most of its length or the room left is too narrow for `lanes` lanes.
const BED_STEP = 2, BED_ROOM = 0.3, BED_REACH = 8, BED_LANE = 2.6, KERB_ROOM = 0.3; // m
export function besideBed(pts: Point2[], kerbRight: number | null | undefined, lanes: number,
  onBed: ((x: number, y: number) => boolean) | null, onRoad?: ((x: number, y: number) => boolean) | null): { pts: Point2[]; left: number[]; right: number[] } | null {
  if (!onBed || kerbRight == null || pts.length < 2) return null;
  const line: Point2[] = [pts[0]];
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], n = Math.max(1, Math.round(Math.hypot(bx - ax, by - ay) / BED_STEP));
    for (let k = 1; k <= n; k++) line.push([ax + (bx - ax) * k / n, ay + (by - ay) * k / n]);
  }
  const normal = (i: number) => {
    const a = line[Math.max(0, i - 1)], b = line[Math.min(line.length - 1, i + 1)], len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [(b[1] - a[1]) / len, -(b[0] - a[0]) / len];
  };
  const edge: (number | null)[] = line.map(([x, y], i) => {
    const [rx, ry] = normal(i);
    if (!onBed(x, y)) return null;
    for (let d = 0.1; d < BED_REACH; d += 0.1) if (!onBed(x + rx * d, y + ry * d)) return d + BED_ROOM;
    return null;
  });
  const known = edge.filter((d): d is number => d != null);
  if (known.length < line.length * 0.6) return null;
  // (Where the line leaves the bed, at the ends say, the nearest measured edge.)
  const filled = edge.map((d, i) => {
    if (d != null) return d;
    for (let k = 1; k < line.length; k++) { const v = edge[i - k] ?? edge[i + k]; if (v != null) return v; }
    return known[0];
  });
  const median = (v: number[]) => v.map((_, i) => [v[i - 1], v[i], v[i + 1]].filter((x) => x != null).sort((a, b) => a! - b!)[1] ?? v[i]);
  const left = median(filled);
  // (Out from the bed across the asphalt to where it ends; where it doesn't, the kerb.)
  const right = median(line.map(([x, y], i) => {
    if (!onRoad) return kerbRight;
    const [rx, ry] = normal(i);
    let d = left[i];
    while (d < kerbRight + 1 && onRoad(x + rx * (d + 0.1), y + ry * (d + 0.1))) d += 0.1;
    return Math.min(kerbRight, d - KERB_ROOM);
  }));
  if (left.some((l, i) => (right[i] - l) / Math.max(1, lanes) < BED_LANE)) return null;
  return { pts: line, left, right };
}

// besideBed for both directions of a two-way street: [this way, the other way] (the other
// way's along the reversed line), each with its lane count; null where neither has the bed.
export type BedSide = { pts: Point2[]; left: number[]; right: number[]; lanes: number };
export function besideBeds(e: CarriagewayEdge, pts: Point2[], onBed: ((x: number, y: number) => boolean) | false,
  onRoad?: ((x: number, y: number) => boolean) | null) {
  if (!onBed || e.oneway) return null;
  const [mine, other] = lanesEachWay(e), [kr, kl] = e.kerb ?? [null, null];
  const off = (k: number | null | undefined, side: number) => k == null ? null : k - (PARKED[e.park?.[side] ?? ''] ?? 0);
  const a = besideBed(pts, off(kr, 0), mine, onBed, onRoad), b = besideBed([...pts].reverse(), off(kl, 1), other, onBed, onRoad);
  if (!a && !b) return null;
  return [a && { ...a, lanes: mine }, b && { ...b, lanes: other }] as [BedSide | null, BedSide | null];
}

// The lanes beside a tram bed (besideBeds) for the traffic, by edge id, from the survey
// round the tile each street first comes in (as measureStreets does): this way's side, or
// null. Only for the streets the survey hasn't measured a carriageway for, as the paint.
export function bedStreets(list: (CarriagewayEdge & { id: string; pts: Point2[] })[],
  survey: { roads: Polygons; beds?: Polygons; box: [number, number, number, number] },
  measured: Map<string, Carriageway | null>, beds: Map<string, BedSide | null>) {
  const [x0, y0, x1, y1] = survey.box;
  let onBed: ((x: number, y: number) => boolean) | undefined, onRoad: ((x: number, y: number) => boolean) | undefined;
  for (const e of list) {
    if (beds.has(e.id)) continue;
    const inside = e.pts.every(([x, y]) => x > x0 + MARGIN && x < x1 - MARGIN && y > y0 + MARGIN && y < y1 - MARGIN);
    if (!inside || e.oneway || measured.get(e.id) || !survey.beds?.length) { if (inside) beds.set(e.id, null); continue; }
    beds.set(e.id, besideBeds(e, e.pts, onBed ??= onPolygons(survey.beds), onRoad ??= onPolygons(survey.roads))?.[0] ?? null);
  }
}
