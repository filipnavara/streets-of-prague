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
