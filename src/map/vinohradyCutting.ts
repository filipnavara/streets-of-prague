// North end of the Vinohrady tunnels. The three deck outlines end at
// different stations. The street above them has a single retaining wall.
// Work in metres along that wall and north into the station yard.
import { intersection } from 'polyclip-ts';
import { onPolygons, type Bounds, type Point2 } from './geo.ts';
import type { Terrace } from '../terrain.ts';

const X = -2304, Y = 2176, c = Math.cos(Math.PI / 9), s = Math.sin(Math.PI / 9);
const point = (u: number, v: number): Point2 => [X + c * u + s * v, Y - s * u + c * v];
const outline = [
  point(-29, 30), point(-30, 3), point(-29.8, 1.85), point(-29.1, .85), point(-28.1, .2), point(-27, 0),
  point(20, 0), point(21.15, .2), point(22.15, .85), point(22.8, 1.85), point(23, 3), point(23, 30),
];
export function onVinohradyFace(x: number, y: number) {
  return Math.abs(s * (x - X) + c * (y - Y)) < .01 && x > X - 26 && x < X + 19;
}

const inside = onPolygons([[outline]]);

// Bed strips overhang their tile by up to half their width. Classify
// those triangles against the whole yard, keeping both explicit wall
// heights intact when a wall vertex falls on the tile boundary.
export function yardSide(cut: Terrace, at: (x: number, y: number) => number) {
  return (x: number, y: number) => inside(x, y) ? cut.label : at(x, y);
}

export function vinohradyCutting([x0, y0, x1, y1]: Bounds, label: number): Terrace | undefined {
  if (x1 < X - 35 || x0 > X + 40 || y1 < Y - 20 || y0 > Y + 40) return;
  const polys = intersection([outline], [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]]);
  if (polys.length) return { label, polys };
}

type Read = (x: number, y: number, side?: boolean | number) => number;
export function withVinohradyCutting(base: Read, cut: Terrace, ref: number): Read {
  return (x, y, side = false) => {
    const u = c * (x - X) - s * (y - Y), v = s * (x - X) + c * (y - Y);
    if (u < -36 || u > 29 || v < -6 || v >= 30 || side === true) return base(x, y, side);
    const low = side === false ? inside(x, y) : side === cut.label;
    // Interpolate the three rail floor elevations and the crossfall of
    // Vinohradská independently. Blend back into the survey on each side.
    const z = low ? 209.04 + Math.min(1, Math.max(-u / 21, 0)) * .58 + Math.min(1, Math.max(u / 16, 0)) * .33
      : 221.35 + .04 * u;
    const w = Math.min(1, (30 - v) / 17, (v + 6) / 3, (u + 36) / 5, (29 - u) / 5);
    if (w >= 1) return z - ref;
    const h = base(x, y, side === cut.label ? false : side);
    return h + (z - ref - h) * w;
  };
}

// The centre bore has a scissors crossover. All four surface routes
// continue past the wall, and the tunnel routes extend out into the yard.
// Use the actual face as their common joint, in either way direction.
const along = ([x, y]: Point2) => s * (x - X) + c * (y - Y);
const across = ([x, y]: Point2) => c * (x - X) - s * (y - Y);
export const middleFace = (p: Point2) => Math.abs(across(p)) < 5 && Math.abs(along(p)) < .01;

export function crossoverJoint(pts: Point2[]) {
  for (const reverse of [false, true]) {
    const tip = pts[reverse ? pts.length - 1 : 0];
    if (Math.abs(across(tip)) >= 5 || along(tip) <= 0 || along(tip) > 3) continue;
    const line = reverse ? [...pts].reverse() : pts;
    const k = line.findIndex(p => along(p) < 0);
    if (k < 1) continue;
    const a = line[k - 1], b = line[k];
    const t = along(a) / (along(a) - along(b));
    // Keep the joint on the open side after floating-point rounding.
    const joint = point(across(a) + t * (across(b) - across(a)), .001);
    const cut = [joint, ...line.slice(k)];
    return reverse ? cut.reverse() : cut;
  }
  return pts;
}

// The switch fans span a tile edge and a four-way node. Use common
// transverse rows through the scissors, merging touching sleeper spans.
export function crossoverTimbers([, south,, north]: Bounds, spacing: number) {
  const rows = new Map<number, { u: number; z: number }[]>();
  // The eastern switch ends 26.7 m from the wall. The western one
  // feeds another fork at 17.7 m, with shared ties up to the 43 m mark.
  const within = (u: number, v: number) => u > -7 && u < 5 && v >= 0 && v < (u < 0 ? 43 : 26.7);
  function segment(a: Point2, b: Point2, ha: number, hb: number) {
    const start = along(a), end = along(b);
    if (Math.abs(end - start) < .001 || Math.min(start, end) > 43 || Math.max(start, end) <= 0) return;
    // A timber can reach across the seam even if its centre line
    // doesn't. Continue the last segment by one row before clipping.
    const edge = ([, y]: Point2) => Math.min(Math.abs(y - south), Math.abs(y - north)) < .001;
    const from = Math.min(start, end) - (edge(start < end ? a : b) ? spacing : 0);
    const to = Math.max(start, end) + (edge(start < end ? b : a) ? spacing : 0);
    for (let i = Math.max(0, Math.ceil(from / spacing - .5)); (i + .5) * spacing < to; i++) {
      const v = (i + .5) * spacing, t = (v - start) / (end - start);
      const u = across(a) + t * (across(b) - across(a));
      if (!within(u, v)) continue;
      const row = rows.get(i) ?? [];
      row.push({ u, z: ha + t * (hb - ha) });
      rows.set(i, row);
    }
  }
  function spans() {
    const result = [];
    for (const [i, row] of rows) {
      const v = (i + .5) * spacing;
      // Split a shared timber where the tile boundary cuts the row.
      const west = (Y + c * v - north) / s, east = (Y + c * v - south) / s;
      row.sort((a, b) => a.u - b.u);
      for (let j = 0; j < row.length;) {
        const first = row[j++];
        let last = first, z = first.z;
        while (j < row.length && row[j].u - last.u < 2.55) {
          last = row[j++];
          z = Math.max(z, last.z);
        }
        const lo = Math.max(west, first.u - 1.26), hi = Math.min(east, last.u + 1.26);
        if (hi > lo) result.push({ centre: point((lo + hi) / 2, v), half: (hi - lo) / 2, z });
      }
    }
    return result;
  }
  return { segment, spans, dx: s, dy: c, covers: (p: Point2) => within(across(p), along(p)) };
}
