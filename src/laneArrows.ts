// The arrows painted in the lanes coming up to a junction (V9a), from OSM's turn:lanes
// (pipeline/build_traffic_signs.py; `turns` by the junction's node: the heading of each
// street into it and its lanes' arrows, left to right).
//
// Each arrow is 5 m long, as Czech town streets have them (TP 133). A turn bends out of
// the shaft in a curve and ends in a head pointing the way of the turn, sideways for a
// left or right turn, at 40° for a slight one; with "through" as well, the bend leaves the
// shaft partway up and the shaft goes on to its own head. The whole symbol is kept inside
// its lane with a margin each side: in a narrow lane the bend and its head are drawn
// smaller, and in one too narrow for any arrow there's none.
//
// The arrows stand TURN_AT m short of where the junction's widest street begins (its
// middle less half that street's width), and on a longer street a second set TURN_AT2 m
// further back. A zebra in the way pushes them back behind it (in Prague the crossing
// lies between the arrows and the junction), and so does the end of the street: none
// where they would run off it. None on setts, bridges or tunnels.
//
// At traffic lights a stop line (V5, STOP_WIDE m) runs across the lanes into the junction
// where the cars stop for red (pipeline/build_signals.py, signals.json; src/signals.ts
// stops them there): from the line between the directions, or the far kerb on a one-way
// street, to the near kerb, kept off a zebra. The arrows then stand behind it, and the
// solid lines between the lanes end at it. Where the street has a cyclists' box (V19, OSM's
// cycleway=asl; `boxes` in signals.json, the cars stopping behind it) it lies ahead of the
// stop line: red in each lane with a bicycle, up to a thin front line where the cyclists
// stop, and the lines between the lanes run on through it to that line.
//
// Across the street the lanes are those the lane paint draws (laneMiddle.ts: on a two-way
// street with more lanes one way than the other, the line between them off the middle). Where OSM
// gives the junction more lanes than the street's own lane lines show and they would come
// out narrower than a car, the street widens for them there (an extra turning lane), so
// they're spread over the surveyed asphalt, up to the kerb or a parking bay; but never
// past a painted edge line.
import { onPolygons, type Bounds, type Point2, type Polygons } from './map/geo.ts';
import { offsetLine } from './network.ts';
import { BIKE } from './streetPaint.ts';
import { PARKED, Survey, besideBeds, carriagewayWidth, divide, lanesEachWay, middleLine, twinsOf, type CarriagewayEdge } from './laneMiddle.ts';

export const TURN_AT = 6, TURN_AT2 = 25, ARROW = 5; // m
const SHAFT = 0.15, HEAD = 0.6, HEAD_LONG = 1.3; // m: the shaft's width, the straight head's width and length
const BEND = 0.65, REACH = 0.25, TURN_HEAD = 0.85, TURN_WIDE = 0.6; // m: the turn's curve, the straight after it, its head
const FORK = 0.4; // of the arrow's length: where a turn leaves a straight shaft
// How big a turn's bend and head are beside a straight shaft, against a turn's own arrow:
// on Prague's streets the branch of a straight-and-turn arrow keeps close to its shaft
// (Ječná before Lípová), where a turn alone sweeps out wider.
const BRANCH = 0.65;
const SLIGHT = 40 * Math.PI / 180;
const MARGIN = 0.3; // m: clear of the lane's lines each side
const NARROWEST = 1.4; // m: a lane narrower than this gets no arrow
const NARROW_LANE = 2.5, WIDE_LANE = 3; // m: when to spread the lanes over the asphalt, and how wide at most
const ZEBRA_CLEAR = 1.5 + 1.2; // m: half a zebra bar's length, and a gap before it
const JUNCTION_LINK = 40; // m
const STOP_WIDE = 0.5, STOP_GAP = 1.5; // m: a stop line's width, and the gap from it back to the arrows' tips
const KERB_CLEAR = 0.35; // m: a stop line ends this far short of the kerb
// A cyclists' box: its front line's width, the red's margin inside each lane and from the lines, the bicycle's size and stroke.
const BOX_FRONT = 0.25, BOX_MARGIN = 0.3, BIKE_SCALE = 1.4, BIKE_STROKE = 0.1;
const LINE = 0.13, LEAD = 10; // m: a lane line's width (ground.ts), and how far before the arrows the solid lines begin
const COBBLED = new Set(['sett', 'cobblestone', 'unhewn_cobblestone', 'paving_stones']);
// Which streets roadPaint (ground.ts) gives solid edge lines: the lanes stay inside them.
const MAJOR = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link']);
const EDGE_LINES = new Set(['motorway', 'trunk', 'primary', 'motorway_link', 'trunk_link']);
const edgeLined = (e: TurnEdge) => {
  const hw = e.hw ?? '';
  return EDGE_LINES.has(hw) || (!!e.oneway && ((e.lanes ?? 0) > 1 || hw.endsWith('_link') || (MAJOR.has(hw) && ((e.maxspeed ?? 0) >= 70 || e.named === false))));
};

export type TurnEdge = CarriagewayEdge & {
  u: string; v: string; pts: Point2[]; hw?: string; maxspeed?: number | null; named?: boolean;
  bridge?: unknown; tunnel?: unknown; surface?: string | null; levels?: [number, number][];
};

type FR = [number, number]; // metres forward along the arrow from its tail, and right of its shaft

// A band `w` wide along a line, its corners mitred.
function stroke(line: FR[], w: number): FR[] {
  const left: FR[] = [], right: FR[] = [], h = w / 2;
  for (let i = 0; i < line.length; i++) {
    const a = line[Math.max(0, i - 1)], b = line[Math.min(line.length - 1, i + 1)];
    let df = b[0] - a[0], dr = b[1] - a[1];
    const d = Math.hypot(df, dr) || 1;
    df /= d; dr /= d;
    // (Across the line: the normal of the bisecting direction, lengthened at a corner.)
    let scale = 1;
    if (i > 0 && i < line.length - 1) {
      const p = line[i - 1], q = line[i], u = [q[0] - p[0], q[1] - p[1]], lu = Math.hypot(u[0], u[1]) || 1;
      scale = 1 / Math.max(0.5, (u[0] * df + u[1] * dr) / lu);
    }
    const nf = -dr * h * scale, nr = df * h * scale;
    right.push([line[i][0] + nf, line[i][1] + nr]);
    left.push([line[i][0] - nf, line[i][1] - nr]);
  }
  return [...right, ...left.reverse()];
}

// A head: its base's middle, the way it points and its size.
function head([f, r]: FR, [df, dr]: FR, wide: number, long: number): FR[] {
  const nf = -dr * wide / 2, nr = df * wide / 2;
  return [[f + nf, r + nr], [f + df * long, r + dr * long], [f - nf, r - nr]];
}

// One lane's symbol for its turn:lanes tokens, `k` the scale of its bends and turn heads:
// polygons in arrow coordinates, or null for a lane with no arrow (none, reverse, merges).
export function arrowShape(tokens: string, k = 1): FR[][] | null {
  const want = new Set(tokens.split(';').map((t) => t.trim()));
  const through = want.has('through');
  const sides = [...want].flatMap((t) => t === 'left' ? [[-1, Math.PI / 2]] : t === 'right' ? [[1, Math.PI / 2]] :
    t === 'slight_left' ? [[-1, SLIGHT]] : t === 'slight_right' ? [[1, SLIGHT]] : []) as [number, number][];
  if (!through && !sides.length) return null;
  const kb = through ? k * BRANCH : k;
  const R = BEND * kb, S = REACH * kb, HL = TURN_HEAD * kb, HW = Math.max(SHAFT * 2.5, TURN_WIDE * kb);
  const out: FR[][] = [];
  // Without "through", the shaft rises to where the highest turn bends away; that turn's head
  // comes level with the top of the arrow.
  const rise = (a: number) => R * Math.sin(a) + (S + HL) * Math.cos(a) + HW / 2 * Math.sin(a);
  const top = through ? ARROW - HEAD_LONG : ARROW - Math.max(...sides.map(([, a]) => rise(a)));
  out.push(stroke([[0, 0], [top + (through ? 0.05 : 0), 0]], SHAFT));
  if (through) out.push(head([top, 0], [1, 0], HEAD, HEAD_LONG));
  const fork = through ? ARROW * FORK : top;
  for (const [s, a] of sides) {
    const line: FR[] = [[fork - (through ? 0.4 : 0), 0], [fork, 0]];
    const steps = Math.max(3, Math.round(a / (Math.PI / 18)));
    for (let i = 1; i <= steps; i++) {
      const t = a * i / steps;
      line.push([fork + R * Math.sin(t), s * R * (1 - Math.cos(t))]);
    }
    const dir: FR = [Math.cos(a), s * Math.sin(a)], end = line[line.length - 1];
    const base: FR = [end[0] + dir[0] * S, end[1] + dir[1] * S];
    line.push([base[0] + dir[0] * 0.05, base[1] + dir[1] * 0.05]);
    out.push(stroke(line, SHAFT));
    out.push(head(base, dir, HW, HL));
  }
  return out;
}

const span = (shape: FR[][]) => {
  let lo = Infinity, hi = -Infinity;
  for (const ring of shape) for (const [, r] of ring) { lo = Math.min(lo, r); hi = Math.max(hi, r); }
  return [lo, hi] as const;
};

// The symbol for a lane `room` m wide (between its lines), drawn smaller across if it has
// to be, and how far right of the lane's middle its shaft stands so it sits in the
// middle: null where it can't fit.
export function fittedArrow(tokens: string, room: number): { shape: FR[][]; shift: number } | null {
  if (room < NARROWEST) return null;
  const free = room - 2 * MARGIN;
  let k = 1, shape = arrowShape(tokens, k);
  if (!shape) return null;
  for (let i = 0; i < 6; i++) {
    const [lo, hi] = span(shape);
    if (hi - lo <= free + 1e-6) return { shape, shift: -(lo + hi) / 2 };
    // (The shaft's part of the width doesn't shrink with k.)
    const fixed = Math.max(SHAFT, tokens.includes('through') ? HEAD : SHAFT);
    k *= Math.max(0.3, (free - fixed) / Math.max(1e-3, hi - lo - fixed));
    if (k < 0.45) return null;
    shape = arrowShape(tokens, k)!;
  }
  return null;
}

// Where along a line (metres from its start) a crossing's line meets it.
function crossingsAlong(pts: Point2[], crossings: Point2[][]): number[] {
  const out: number[] = [];
  let s = 0;
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], ex = bx - ax, ey = by - ay, seg = Math.hypot(ex, ey);
    for (const c of crossings) for (let j = 1; j < c.length; j++) {
      const [cx, cy] = c[j - 1], fx = c[j][0] - cx, fy = c[j][1] - cy;
      const den = ex * fy - ey * fx;
      if (Math.abs(den) < 1e-9) continue;
      const t = ((cx - ax) * fy - (cy - ay) * fx) / den, u = ((cx - ax) * ey - (cy - ay) * ex) / den;
      if (t >= 0 && t <= 1 && u >= -0.1 && u <= 1.1) out.push(s + t * seg);
    }
    s += seg;
  }
  return out;
}

// From (x, y) along (rx, ry): how far the surveyed asphalt goes before the kerb or a
// parking bay, or null where the survey doesn't say (not on it, or off the tile).
function asphaltReach(survey: Survey | null, x: number, y: number, rx: number, ry: number, reach: number) {
  if (!survey) return null;
  const hits: [number, number, number][] = [];
  survey.roads.across(x, y, rx, ry, -reach, reach, hits);
  let depth = 0;
  for (const h of hits) if (h[0] < 0) depth += h[1];
  if (depth <= 0) return null;
  let edge: number | null = null;
  for (let i = 0; i < hits.length; i++) {
    const [d, sgn] = hits[i];
    if (d < 0) continue;
    depth += sgn;
    // (A seam between two pieces of the surface goes straight back in.)
    if (depth <= 0 && !(hits[i + 1] && hits[i + 1][1] > 0 && hits[i + 1][0] - d < 0.3)) { edge = d; break; }
  }
  if (edge == null) return null;
  survey.bays.across(x, y, rx, ry, 0, edge, hits);
  const bay = hits.find((h) => h[1] > 0);
  return bay ? Math.min(edge, bay[0]) : edge;
}

// A strip `half` m either side of a line, a quad a segment.
function corridor(pts: Point2[], half: number): Polygons {
  const out: Polygons = [];
  for (let i = 1; i < pts.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], len = Math.hypot(bx - ax, by - ay);
    if (len < 1e-6) continue;
    const ux = (bx - ax) / len, uy = (by - ay) / len, nx = uy * half, ny = -ux * half, ex = ux * 0.5, ey = uy * 0.5;
    out.push([[[ax - ex + nx, ay - ey + ny], [bx + ex + nx, by + ey + ny], [bx + ex - nx, by + ey - ny], [ax - ex - nx, ay - ey - ny]]]);
  }
  return out;
}

// The part of a line from s0 to s1 m along it.
function piece(pts: Point2[], s0: number, s1: number): Point2[] {
  const out: Point2[] = [];
  let s = 0;
  for (let i = 1; i < pts.length && s < s1; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], seg = Math.hypot(bx - ax, by - ay);
    const at = (d: number): Point2 => [ax + (bx - ax) * d / seg, ay + (by - ay) * d / seg];
    if (seg > 1e-6 && s + seg > s0) {
      if (!out.length) out.push(at(Math.max(0, s0 - s)));
      out.push(at(Math.min(seg, s1 - s)));
    }
    s += seg;
  }
  return out.length > 1 ? out : [];
}

// The point `back` m short of a line's end, and the way it runs there.
function fromEnd(pts: Point2[], back: number): { at: Point2; dir: Point2 } | null {
  let rest = back;
  for (let i = pts.length - 1; i > 0; i--) {
    const [px, py] = pts[i], [qx, qy] = pts[i - 1], seg = Math.hypot(px - qx, py - qy);
    if (seg >= rest && seg > 1e-6) {
      const dir: Point2 = [(px - qx) / seg, (py - qy) / seg];
      return { at: [px - dir[0] * rest, py - dir[1] * rest], dir };
    }
    rest -= seg;
  }
  return null;
}

// Polygons for the paint, the arrows whose tip is in `box` and the stop lines whose middle
// is. `road`: the tile's surveyed carriageway surfaces, `bays`: its parking, `crossings`:
// its crossings' lines, `stops`: by the id of each street into a junction with lights, how
// far short of its end the cars stop, `boxes`: how deep the cyclists' box before them is.
// `red` gets the boxes' red. `cuts` gets, for each stop line, the stretch beyond it
// to the junction where the lines between its lanes end (ground.ts: streetPaint.cutOut).
export function turnArrows(edges: (TurnEdge & { id?: string })[], turns: Map<string, [number, string][]>, box: Bounds,
  { road = [], bays = [], crossings = [], stops, boxes, tramBed = [], cuts, red }: { road?: Polygons; bays?: Polygons; crossings?: Point2[][]; stops?: Map<string, number>; boxes?: Map<string, number>; tramBed?: Polygons; cuts?: Polygons; red?: Polygons } = {}): Polygons {
  let onTrack: ((x: number, y: number) => boolean) | undefined, onAsphalt: ((x: number, y: number) => boolean) | null | undefined;
  // (The carriageway without the tram bed: what the lanes beside a bed reach across.)
  const asphalt = tramBed.length ? road.filter((p) => !tramBed.includes(p)) : [];
  const out: Polygons = [];
  const mouth = new Map<string, number>(), twin = twinsOf(edges);
  const survey = road.length ? new Survey(road, bays) : null;
  for (const e of edges) for (const node of [e.u, e.v]) mouth.set(node, Math.max(mouth.get(node) ?? 0, e.width / 2));
  for (const e of edges) {
    const list = turns.get(e.v), stop = e.id != null ? stops?.get(e.id) : undefined;
    if ((!list && stop == null) || e.pts.length < 2 || COBBLED.has(e.surface ?? '') || e.bridge || e.tunnel) continue;
    const { pts, middle: mid } = middleLine(e, twin(e)), n = pts.length;
    if (n < 2) continue;
    const [ax, ay] = pts[n - 2], [bx, by] = pts[n - 1], heading = Math.atan2(by - ay, bx - ax);
    const hit = list?.find(([h]) => Math.abs(((h - heading) % (2 * Math.PI) + 3 * Math.PI) % (2 * Math.PI) - Math.PI) < 0.6);
    if (!hit && stop == null) continue;
    const W = carriagewayWidth(e), nl = e.lanes || 0;
    // The lanes as the lane paint lays them: one-way from the right kerb leftwards, two-way
    // each direction's half; and how many of them it marks out with lines.
    let right: number, left: number, painted: number;
    if (e.oneway) {
      right = mid + W / 2; left = e.carriageway ? right - W : Math.max(right - W, -(e.kerb?.[1] ?? Infinity));
      painted = Math.max(1, nl || 1);
    } else {
      right = mid + W / 2; left = mid + divide(e, W);
      painted = lanesEachWay(e)[0];
    }
    let length = 0;
    for (let i = 1; i < n; i++) length += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    // With the tram on its own bed down the middle of a two-way street, its lanes this way
    // lie between the bed and the kerb, a little wider or narrower along it (laneMiddle.ts):
    // [right, left] `s` m along.
    const bed = !e.oneway && !e.carriageway && tramBed.length ? besideBeds(e, pts, onTrack ??= onPolygons(tramBed), onAsphalt ??= asphalt.length ? onPolygons(asphalt) : null)?.[0] ?? null : null;
    const bedAlong = bed ? bed.pts.map((_, i) => i ? Math.hypot(bed.pts[i][0] - bed.pts[i - 1][0], bed.pts[i][1] - bed.pts[i - 1][1]) : 0) : [];
    for (let i = 1; i < bedAlong.length; i++) bedAlong[i] += bedAlong[i - 1];
    const bedAt = (s: number): [number, number] => {
      let i = 0;
      while (i < bedAlong.length - 1 && bedAlong[i + 1] <= s) i++;
      return [bed!.right[i], bed!.left[i]];
    };
    if (bed) { [right, left] = bedAt(length / 2); painted = bed.lanes; }
    const zebras = crossingsAlong(pts, crossings);
    // The stop line, `stopBack` m short of the end: off a zebra, before it.
    let stopBack: number | null = null;
    const deep = (e.id != null ? boxes?.get(e.id) : undefined) ?? 0;
    if (stop != null && stop < length - 2) {
      // (The front of the box, or the stop line, is what keeps off the zebra.)
      let s = length - stop + deep;
      for (let pass = 0; pass < 3; pass++) {
        const z = zebras.filter((q) => Math.abs(q - s) < ZEBRA_CLEAR - 1.2 + STOP_WIDE / 2 + 0.5);
        if (!z.length) break;
        s = Math.min(...z) - (ZEBRA_CLEAR - 1.2) - 1 - STOP_WIDE / 2;
      }
      s -= deep;
      if (s > 2) stopBack = length - s;
    }
    // Past the stop line, a short link on from the street's end (OSM's piece of it through
    // the junction, up to the street it crosses: Vinohradská at Legerova) is the inside of
    // the junction: no lines on it, neither between its lanes nor along its kerbs.
    if (stopBack != null && cuts) for (const o of edges) {
      if (o.u !== e.v || !o.oneway || !o.hw?.endsWith('_link') || o.pts.length < 2) continue;
      let run = 0;
      for (let i = 1; i < o.pts.length; i++) run += Math.hypot(o.pts[i][0] - o.pts[i - 1][0], o.pts[i][1] - o.pts[i - 1][1]);
      // (Short of its end, where it may meet the crossing street's own lines.)
      if (run <= JUNCTION_LINK && run > 6) cuts.push(...corridor(piece(o.pts, 0, run - 4), Math.max(o.width / 2, o.kerb?.[0] ?? 0, o.kerb?.[1] ?? 0) + 1));
    }
    const stopLine = (r0: number, l0: number, lanes: number) => {
      if (stopBack == null) return;
      if (bed) [r0, l0] = bedAt(length - stopBack);
      const p = fromEnd(pts, stopBack);
      if (!p || p.at[0] < box[0] || p.at[0] >= box[2] || p.at[1] < box[1] || p.at[1] >= box[3]) return;
      const s = length - stopBack;
      if (e.levels?.some(([q, l], k) => l !== 0 && q < s && (e.levels![k + 1]?.[0] ?? Infinity) > s)) return;
      const [dx, dy] = p.dir, rx = dy, ry = -dx;
      let far = e.oneway ? l0 + KERB_CLEAR : l0 + LINE / 2, near = r0 - KERB_CLEAR;
      const across = (r: number): Point2 => [p.at[0] + rx * r, p.at[1] + ry * r];
      // (Not over a tram bed beside the lanes: it ends at its edge.)
      if (tramBed.length) {
        onTrack ??= onPolygons(tramBed);
        const on = (r: number) => [-STOP_WIDE / 2, STOP_WIDE / 2].some((f) => onTrack!(across(r)[0] + dx * f, across(r)[1] + dy * f));
        while (far < near && on(far)) far += 0.1;
        while (near > far && on(near)) near -= 0.1;
        if (on(far)) return;
        if (far > (e.oneway ? l0 + KERB_CLEAR : l0 + LINE / 2)) far += 0.2;
      }
      if (near - far < 1.5) return;
      const world = ([f, r]: FR): Point2 => [across(r)[0] + dx * f, across(r)[1] + dy * f];
      out.push([stroke([[0, far], [0, near]], STOP_WIDE).map(world)]);
      if (deep) {
        out.push([stroke([[deep, far], [deep, near]], BOX_FRONT).map(world)]);
        const lw = (r0 - l0) / Math.max(1, lanes), f0 = STOP_WIDE / 2 + BOX_MARGIN, f1 = deep - BOX_FRONT / 2 - BOX_MARGIN;
        for (let i = 0; i < Math.max(1, lanes); i++) {
          const a = Math.max(far + BOX_MARGIN, l0 + i * lw + BOX_MARGIN), b = Math.min(near, l0 + (i + 1) * lw - BOX_MARGIN);
          if (b - a < 1.4) continue;
          red?.push([([[f0, a], [f1, a], [f1, b], [f0, b]] as FR[]).map(world)]);
          const mid = (a + b) / 2, k = Math.min(BIKE_SCALE, (b - a - 0.3) / 1.2);
          for (const line of BIKE) out.push([stroke(line.map(([u, v]): FR => [deep / 2 + v * k, mid + u * k]), BIKE_STROKE).map(world)]);
        }
      }
      // Beyond it (or its box) up to the junction, the lines between its lanes end; not the
      // line between the directions, nor an edge line along the kerb.
      const f0 = deep ? deep + BOX_FRONT / 2 + 0.05 : STOP_WIDE / 2 + 0.05, f1 = stopBack + (mouth.get(e.v) ?? 0) + 2, r0c = far + 0.2, r1c = near - 0.2;
      cuts?.push([[[f0, r0c], [f1, r0c], [f1, r1c], [f0, r1c]].map(([f, r]): Point2 => [across(r)[0] + dx * f, across(r)[1] + dy * f])]);
    };
    if (!hit) { stopLine(right, left, painted); continue; }
    const lanes = hit[1].split('|'), m = lanes.length;
    const lined = painted === m && m > 1;
    // How far back from the street's end an arrow `back` m back must go to clear the zebras.
    const clear = (back: number) => {
      for (let pass = 0; pass < 4; pass++) {
        const s1 = length - back, s0 = s1 - ARROW;
        const z = zebras.filter((s) => s > s0 - ZEBRA_CLEAR && s < s1 + ZEBRA_CLEAR);
        if (!z.length) return back;
        back = length - Math.min(...z) + ZEBRA_CLEAR;
      }
      return back;
    };
    const first = clear(Math.max(TURN_AT + (mouth.get(e.v) ?? 0), stopBack != null ? stopBack + STOP_WIDE / 2 + STOP_GAP : 0));
    let stopped = false;
    const backs = [first];
    const second = clear(first + TURN_AT2);
    if (length >= second + ARROW + 10) backs.push(second);
    for (const back of backs) {
      if (length < back + ARROW + 4) continue;
      // The point `back` m short of the edge's end, and the way the street runs there.
      let rest = back, at: Point2 | null = null, dir: Point2 = [1, 0];
      for (let i = n - 1; i > 0 && !at; i--) {
        const [px, py] = pts[i], [qx, qy] = pts[i - 1], seg = Math.hypot(px - qx, py - qy);
        if (seg >= rest && seg > 1e-6) { dir = [(px - qx) / seg, (py - qy) / seg]; at = [px - dir[0] * rest, py - dir[1] * rest]; }
        else rest -= seg;
      }
      if (!at || at[0] < box[0] || at[0] >= box[2] || at[1] < box[1] || at[1] >= box[3]) continue;
      // Not on a stretch of the street that is up on a deck: the arrows are painted on the
      // ground, and lay in the hollow under Poděbradská's deck.
      const s1 = length - back, s0 = s1 - ARROW;
      if (e.levels?.some(([s, l], k) => l !== 0 && s < s1 && (e.levels![k + 1]?.[0] ?? Infinity) > s0)) continue;
      const [dx, dy] = dir, rx = dy, ry = -dx;
      // Where the junction has more lanes than the street's lines, spread them over the asphalt.
      // (Only where the lanes would otherwise be too narrow for a car, and no wider than
      // WIDE_LANE each: beyond that the asphalt is more likely a parking lane than a lane.)
      let [r0, l0] = bed ? bedAt(s1 - ARROW / 2) : [right, left];
      if (!bed && !lined && !edgeLined(e) && (right - left) / m < NARROW_LANE) {
        const cx = at[0] - dx * ARROW / 2, cy = at[1] - dy * ARROW / 2, reach = W / 2 + Math.abs(mid) + 6;
        const kr = asphaltReach(survey, cx, cy, rx, ry, reach);
        if (kr != null) r0 = Math.max(right, Math.min(left + m * WIDE_LANE, kr - (PARKED[e.park?.[0] ?? ''] ?? 0)));
        if (e.oneway && r0 - l0 < m * WIDE_LANE) {
          const kl = asphaltReach(survey, cx, cy, -rx, -ry, reach);
          if (kl != null) l0 = Math.min(left, Math.max(r0 - m * WIDE_LANE, -kl + (PARKED[e.park?.[1] ?? ''] ?? 0)));
        }
      }
      const lw = (r0 - l0) / m;
      const drawn = lanes.map((tokens, i) => {
        const fit = fittedArrow(tokens, lw);
        if (!fit) return false;
        const across = l0 + (i + 0.5) * lw + fit.shift;
        for (const ring of fit.shape) out.push([ring.map(([f, r]): Point2 =>
          [at![0] + dx * (f - ARROW) + rx * (across + r), at![1] + dy * (f - ARROW) + ry * (across + r)])]);
        return true;
      });
      if (back === first) { stopLine(r0, l0, m); stopped = true; }
      // Solid lines between the lanes, from a little before the arrows nearest the
      // junction up to the stop line, the zebra or the junction (V1a: no changing lanes there).
      if (back === first && m > 1 && drawn.some(Boolean)) {
        const end = length - (mouth.get(e.v) ?? 0);
        const ahead = zebras.filter((z) => z > s1 && z < end + ZEBRA_CLEAR);
        const s2 = stopBack != null ? length - stopBack + deep - (deep ? BOX_FRONT : STOP_WIDE) / 2 : ahead.length ? Math.min(...ahead) - 2 : end;
        const line = piece(pts, Math.max(0, s0 - LEAD), s2);
        if (bed) for (let i = 1; i < m; i++) {
          const along = piece(offsetLine(bed.pts, bed.left.map((l, j) => l + i * (bed.right[j] - l) / m)), Math.max(0, s0 - LEAD), s2);
          if (along.length > 1) out.push([stroke(along, LINE) as Point2[]]);
        } else if (line.length > 1) for (let i = 1; i < m; i++) out.push([stroke(offsetLine(line, l0 + i * lw), LINE) as Point2[]]);
      }
    }
    if (!stopped) stopLine(right, left, painted);
  }
  return out;
}
