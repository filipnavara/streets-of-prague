// Where the cars drive on a street with tram tracks in its carriageway.
//
// The lanes share the carriageway evenly (network.ts, laneOffset), which on a street with
// the tracks in it can put a car's wheels on the rail: on Vítězná the westbound lane's
// middle lay 1.8 m from the track, and the cars queued behind every tram, where in Prague
// they drive past it, between the tram and the kerb. So where the survey has measured a
// two-way street's carriageway (laneMiddle.ts) and a tram track runs along its half this
// way, the lane keeps a car clear of a tram on that track wherever there's room for one
// between the tram's side and the carriageway's edge (less its parking): in the middle of
// that room. Where there's less, the cars keep to the lane as before, on the rails, and
// wait behind a tram.
import type { Point2 } from './map/geo.ts';
import type { Carriageway } from './laneMiddle.ts';

const TRAM_HALF = 1.25; // m: half a tram's width
const ROOM = 2.4; // m beside a tram a car needs: its width and a little either side
const ALONG = Math.cos(Math.PI / 9); // a track within 20° of the street runs along it
const SLANT = 0.15; // m across a metre along: how fast a lane moves out to where it goes beside the trams
const CELL = 25;

// For each of a street's carriageway points (Carriageway.pts), the least distance right
// of its middle line its lane keeps to beside the trams, or null where it needn't.
export type BesideTrams = (number | null)[];

// The streets of `list` measured in `measured` that have a tram track in their half, by
// edge id (null: none, or not measured). `trams`: the tracks round the tile.
export function tramStreets(list: { id: string; oneway?: boolean }[], trams: Point2[][],
  measured: Map<string, Carriageway | null>, out: Map<string, BesideTrams | null>) {
  let grid: Map<number, [Point2, Point2][]> | undefined;
  for (const e of list) {
    if (out.has(e.id)) continue;
    const c = measured.get(e.id);
    if (!c?.pts || e.oneway || !trams.length) { out.set(e.id, null); continue; }
    grid ??= segmentsGrid(trams);
    out.set(e.id, besideTrams(c, grid));
  }
}

function segmentsGrid(lines: Point2[][]) {
  const grid = new Map<number, [Point2, Point2][]>();
  for (const l of lines) for (let i = 1; i < l.length; i++) {
    const a = l[i - 1], b = l[i];
    for (let gx = Math.floor(Math.min(a[0], b[0]) / CELL); gx <= Math.floor(Math.max(a[0], b[0]) / CELL); gx++)
      for (let gy = Math.floor(Math.min(a[1], b[1]) / CELL); gy <= Math.floor(Math.max(a[1], b[1]) / CELL); gy++) {
        const k = gx * 65536 + gy;
        let cell = grid.get(k);
        if (!cell) grid.set(k, cell = []);
        cell.push([a, b]);
      }
  }
  return grid;
}

// The lane's least offset at each point of the carriageway's middle line: in the middle of
// the room between a tram on the track furthest out in this half and the edge, where
// that room is ROOM or more; eased in and out along the street at SLANT.
export function besideTrams(c: Carriageway, grid: Map<number, [Point2, Point2][]>): BesideTrams | null {
  const pts = c.pts!, n = pts.length;
  if (n < 2) return null;
  const width = (i: number) => {
    let w = c.width;
    for (const t of c.stretches ?? []) if (t.from <= i) w = t.width;
    return w;
  };
  const want: (number | null)[] = [], most: number[] = [], s = [0];
  for (let i = 0; i < n; i++) {
    if (i) s.push(s[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]));
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(n - 1, i + 1)];
    const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, fx = (b[0] - a[0]) / l, fy = (b[1] - a[1]) / l, rx = fy, ry = -fx;
    const half = width(i) / 2, [px, py] = pts[i];
    most.push(half - 1.15);
    // The tracks crossing the line out to the right, from just left of the middle to the edge.
    let track = -Infinity;
    const seen = new Set<[Point2, Point2]>();
    for (let gx = Math.floor((px - half - 2) / CELL); gx <= Math.floor((px + half + 2) / CELL); gx++)
      for (let gy = Math.floor((py - half - 2) / CELL); gy <= Math.floor((py + half + 2) / CELL); gy++)
        for (const seg of grid.get(gx * 65536 + gy) ?? []) {
          if (seen.has(seg)) continue;
          seen.add(seg);
          const [p, q] = seg, sx = q[0] - p[0], sy = q[1] - p[1], sl = Math.hypot(sx, sy) || 1;
          if (Math.abs((sx * fx + sy * fy) / sl) < ALONG) continue;
          // Where the segment crosses the line through the point across the street.
          const da = (p[0] - px) * fx + (p[1] - py) * fy, db = (q[0] - px) * fx + (q[1] - py) * fy;
          if (da * db > 0 || da === db) continue;
          const f = da / (da - db), d = (p[0] + sx * f - px) * rx + (p[1] + sy * f - py) * ry;
          if (d > -1 && d < half) track = Math.max(track, d);
        }
    const side = track + TRAM_HALF;
    want.push(track > -Infinity && half - side >= ROOM ? (side + half) / 2 : null);
  }
  if (want.every((v) => v == null)) return null;
  // Eased: out ahead of where it goes beside the trams, never past the edge's limit.
  const out: (number | null)[] = [];
  for (let i = 0; i < n; i++) {
    let v = -Infinity;
    for (let j = 0; j < n; j++) if (want[j] != null) v = Math.max(v, want[j]! - SLANT * Math.abs(s[i] - s[j]));
    out.push(v > -Infinity ? Math.min(v, most[i]) : null);
  }
  return out;
}
