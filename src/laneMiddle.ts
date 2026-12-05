// Where the cars drive across a street: how wide its carriageway is and where its middle
// lies, in metres from the edge's OSM centre line (positive to the right, the way the edge
// runs). One rule for the traffic lanes (network.ts, laneOffset) and the lane paint
// (ground.ts, roadPaint and turnArrows), so the cars keep to the lanes painted for them.
//
// OSM's line is often not in the middle of the street: at Na Petynce it runs 2.3 m from
// the middle, and the cars drove with their wheels on the pavement. Where the survey has
// the kerbs (pipeline/kerbs.py, `kerb`: [right, left]), the carriageway lies between them,
// less the room the cars OSM says park along them take (`park`). A one-way street of
// several lanes keeps its lanes against the right kerb instead, so one that OSM splits
// where it gains a lane on the left keeps its lines (Sokolská: three lanes, then four).
//
// Where TSK's survey of the paid zones has parking bays along most of a side (`bays`, from
// bayReach as the edge joins the graph), the carriageway ends at the bays' inner edge:
// at Na Petynce bays run along both kerbs, and the street between them is 5 m wide.
//
// A middle further than LANE_SHIFT from OSM's line, or kerbs much further apart than the
// street is wide, are not this street's kerbs (a lay-by, a square or a car park beside it,
// a service road measured against a main road's kerbs): there OSM's line stays the
// middle, as it does where the survey is missing a kerb. Bays that would leave less than
// BAY_ROOM between them are not along this carriageway, and count for nothing.
import type { Point2, Polygons } from './map/geo.ts';

export const PARKED: Record<string, number> = { parallel: 2, diagonal: 5, perpendicular: 5 }; // m (pipeline/kerbs.py)
export const LANE_SHIFT = 2.5; // m
const WIDER = 2 * LANE_SHIFT; // m: kerbs at most this much further apart than the street is wide
const BAY_ROOM = 4; // m: the least room between the bays either side

export interface CarriagewayEdge {
  width: number;
  lanes?: number | null;
  oneway?: boolean;
  kerb?: [number | null, number | null];
  park?: [string | null, string | null];
  bays?: [number | null, number | null];
}

// The driving width: OSM's, or less where the surveyed kerbs stand closer together than
// that (Pod křížkem is mapped 8 m wide between kerbs 5 m apart), or the bays do. Kerbs
// further apart than OSM's width take in a parking lane or a bay, so they don't widen it.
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

function measure(e: CarriagewayEdge) {
  const [k0, k1] = e.kerb ?? [null, null], [b0, b1] = e.bays ?? [null, null];
  const W = k0 != null && k1 != null ? Math.min(e.width, k0 + k1) : e.width;
  const plain = { width: W, middle: 0 };
  if (k0 == null) return plain;
  const right = k0 - (PARKED[e.park?.[0] ?? ''] ?? 0);
  if (e.oneway && (e.lanes ?? 1) >= 2) {
    if (Math.abs(right - W / 2) > LANE_SHIFT) return plain;
    const edge = b0 != null && Math.abs(b0 - W / 2) <= LANE_SHIFT ? Math.min(right, b0) : right;
    return { width: W, middle: edge - W / 2 };
  }
  if (k1 == null) return plain;
  const left = k1 - (PARKED[e.park?.[1] ?? ''] ?? 0), middle = (right - left) / 2;
  if (Math.abs(middle) > LANE_SHIFT || right + left > W + WIDER) return plain;
  const r = Math.min(right, b0 ?? Infinity), l = Math.min(left, b1 ?? Infinity);
  if ((b0 != null || b1 != null) && r + l >= BAY_ROOM) return { width: Math.min(W, r + l), middle: (r - l) / 2 };
  return { width: W, middle };
}

// Where parking bays (TSK's surveyed strips, `bays`: bayIndex of their rings) line a street: for
// its right and left, how far from its line the bays' inner edge lies (the median across
// the street, negative past the line), or null where bays line less than half of that
// side. Measured straight across the street every STEP m, clear of its ends, where the
// bays of the streets joining it lie. Only bays that reach to within a metre of the
// surveyed kerb count, on the side of the kerbs' middle they mostly lie on.
const END = 6, STEP = 2, REACH = 3;

// The bays' outer rings, with each one's box, to pick out quickly those near a street.
export interface BayIndex { rings: Point2[][]; box: Float64Array }
export function bayIndex(bays: Polygons): BayIndex {
  const rings = bays.map((rs) => rs[0]).filter((ring) => ring?.length > 2), box = new Float64Array(rings.length * 4);
  rings.forEach((ring, n) => {
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const [x, y] of ring) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    box.set([x0, y0, x1, y1], n * 4);
  });
  return { rings, box };
}

export function bayReach(e: { pts: Point2[]; kerb?: [number | null, number | null] }, bays: BayIndex): [number | null, number | null] {
  const [k0, k1] = e.kerb ?? [null, null], pts = e.pts;
  if (k0 == null || !bays.rings.length || pts.length < 2) return [null, null];
  const R = k0 + REACH, L = (k1 ?? 0) + REACH, far = Math.max(R, L);
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of pts) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  const near: number[] = [], { box } = bays;
  for (let n = 0; n < bays.rings.length; n++) {
    if (box[n * 4] < x1 + far && box[n * 4 + 2] > x0 - far && box[n * 4 + 1] < y1 + far && box[n * 4 + 3] > y0 - far) near.push(n);
  }
  if (!near.length) return [null, null];
  const divide = k1 != null ? (k0 - k1) / 2 : 0;
  // Points along the line, with the way it runs.
  const along: [number, number, number, number][] = [];
  let length = 0;
  for (let i = 1; i < pts.length; i++) length += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
  const at = length > 2 * END ? Array.from({ length: Math.floor((length - 2 * END) / STEP) + 1 }, (_, n) => END + n * STEP) : [length / 2];
  for (let i = 1, s0 = 0, k = 0; i < pts.length && k < at.length; i++) {
    const [ax, ay] = pts[i - 1], [bx, by] = pts[i], seg = Math.hypot(bx - ax, by - ay);
    while (k < at.length && at[k] <= s0 + seg) {
      const u = seg ? (at[k] - s0) / seg : 0;
      along.push([ax + (bx - ax) * u, ay + (by - ay) * u, seg ? (bx - ax) / seg : 1, seg ? (by - ay) / seg : 0]);
      k++;
    }
    s0 += seg;
  }
  const right: number[] = [], left: number[] = [], ts: number[] = [];
  for (const [px, py, dx, dy] of along) {
    const rx = dy, ry = -dx; // to the right
    // The line across the street, from L to the left to R to the right, and its box.
    const ax = px - rx * L, ay = py - ry * L, bx = px + rx * R, by = py + ry * R;
    const cx0 = Math.min(ax, bx), cx1 = Math.max(ax, bx), cy0 = Math.min(ay, by), cy1 = Math.max(ay, by);
    let inR = Infinity, inL = Infinity;
    for (const n of near) {
      if (box[n * 4] > cx1 || box[n * 4 + 2] < cx0 || box[n * 4 + 1] > cy1 || box[n * 4 + 3] < cy0) continue;
      const ring = bays.rings[n];
      // Where the line across the street crosses the ring, as offsets to the right.
      ts.length = 0;
      for (let j = 0, m = ring.length - 1; j < ring.length; m = j++) {
        const [qx, qy] = ring[m], ex = ring[j][0] - qx, ey = ring[j][1] - qy;
        const den = rx * ey - ry * ex;
        if (Math.abs(den) < 1e-9) continue;
        const wx = qx - px, wy = qy - py, t = (wx * ey - wy * ex) / den, u = (wx * ry - wy * rx) / den;
        if (u >= 0 && u < 1) ts.push(t);
      }
      ts.sort((a, b) => a - b);
      for (let j = 0; j + 1 < ts.length; j += 2) {
        const a = Math.max(ts[j], -L), b = Math.min(ts[j + 1], R);
        if (b <= a) continue;
        if ((a + b) / 2 > divide) { if (b >= k0 - 1) inR = Math.min(inR, a); }
        else if (k1 != null && -a >= k1 - 1) inL = Math.min(inL, -b);
      }
    }
    if (inR < Infinity) right.push(inR);
    if (inL < Infinity) left.push(inL);
  }
  const median = (v: number[]) => v.length * 2 >= along.length ? v.sort((a, b) => a - b)[Math.floor(v.length / 2)] : null;
  return [median(right), median(left)];
}
