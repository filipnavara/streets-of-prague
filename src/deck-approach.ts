// Some bridge profiles were tied to the floor of a valley rather than
// the road on its rim. Requiring two independent carriageways to show
// the same sharp reversal distinguishes this from a climbing slip road.
import { heightSampler } from './terrain.ts';
import { onPolygons, type Bounds, type Point2, type Polygons } from './map/geo.ts';

type Way = { pts: Point2[]; width?: number; bridge?: boolean; tunnel?: boolean; level?: number };
type Deck = { level?: number; kind: string; polys?: Polygons };
type Read = (x: number, y: number) => number;
export interface ApproachPair { x: number; y: number; dx: number; dy: number; half: number; z: number }
const fade = (d: number) => d <= 0 ? 1 : d >= 1 ? 0 : 1 - d * d * (3 - 2 * d);

// The decoded level grids belong to this tile. Adjust them before they
// are shared with the level samplers, deck builders and traffic.
export function recoverDeck(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number) {
  const [x0, y0, x1, y1] = box;
  const n = Math.sqrt(levels[0].length), step = (x1 - x0) / (n - 1);
  const inside = (x: number, y: number, margin: number) => Math.min(x - x0, y - y0, x1 - x, y1 - y) > margin;
  const ends: (ApproachPair & { k: number; ux: number; uy: number })[] = [];
  for (const e of ways) {
    if (!e.bridge || !e.level || !e.width || e.width < 5 || e.pts.length < 2) continue;
    const k = decks.findIndex(d => d.kind === 'bridge' && d.level === e.level);
    if (k < 0 || !levels[k]) continue;
    for (const reverse of [false, true]) {
      const pts = reverse ? [...e.pts].reverse() : e.pts, [x, y] = pts[0];
      if (!inside(x, y, 22)) continue;
      const far = pts.find(([a, b]) => Math.hypot(a - x, b - y) >= 55);
      if (!far) continue;
      const len = Math.hypot(far[0] - x, far[1] - y), ux = (far[0] - x) / len, uy = (far[1] - y) / len;
      if (!inside(x + 62 * ux, y + 62 * uy, 10)) continue;
      const road = ways.find(w => !w.bridge && !w.tunnel && !w.level && w.pts.length > 1 &&
        [w.pts[0], w.pts.at(-1)!].some(([a, b]) => Math.hypot(a - x, b - y) < .3));
      if (!road) continue;
      const path = road.pts, back = Math.hypot(path[0][0] - x, path[0][1] - y) < .3 ? path : [...path].reverse();
      const p = back.find(([a, b]) => Math.hypot(a - x, b - y) >= 32);
      if (!p) continue;
      const l = Math.hypot(p[0] - x, p[1] - y), dx = (p[0] - x) / l, dy = (p[1] - y) / l;
      if (dx * ux + dy * uy > -.97 || !inside(x + 36 * dx, y + 36 * dy, 18)) continue;
      const ground = (d: number) => read(x + d * dx, y + d * dy);
      const near = ground(26), farRoad = ground(36), mid = ground(32), bottom = ground(0);
      // One triangle can spoil the middle anchor even where the samples
      // bracketing it agree. Keep the two independent checks on the grade.
      const z = Math.abs(near - farRoad) < .2 && Math.abs(mid - farRoad) > .5 &&
        Math.abs(mid - near) < 1 ? (near + farRoad) / 2 : mid;
      if (!(z - bottom > 4 && z - bottom < 12 && ground(18) - bottom > 4 &&
        Math.abs(farRoad - z) < .5 && Math.abs(near - z) < 1)) continue;
      const deck = heightSampler(levels[k], box, n, step);
      const on = onPolygons(decks[k].polys ?? []);
      const at = (s: number) => on(x + ux * s, y + uy * s) ? deck(x + ux * s, y + uy * s) : NaN;
      if (!(Math.abs(at(4) - bottom) < 1.5 && at(30) > bottom + 2 && Math.abs(at(58) - z) < 2)) continue;
      ends.push({ k, x, y, dx, dy, ux, uy, z: z + ref, half: e.width / 2 });
    }
  }
  for (const a of ends) for (const b of ends) {
    const gap = Math.hypot(b.x - a.x, b.y - a.y);
    if (a.k !== b.k || gap < a.half + b.half - .5 || gap > a.half + b.half + 4 ||
      a.dx * b.dx + a.dy * b.dy < .98 || Math.abs(a.z - b.z) > 1 ||
      Math.abs((b.x - a.x) * a.dx + (b.y - a.y) * a.dy) > 3) continue;
    const x = (a.x + b.x) / 2, y = (a.y + b.y) / 2, z = (a.z + b.z) / 2;
    const half = (gap + a.half + b.half) / 2, hm = levels[a.k];
    // Lift only the sagging deck. Preserve the void below it, unused
    // cells, and the original grade before reaching the next tile.
    for (let j = 1; j < n - 1; j++) for (let i = 1; i < n - 1; i++) {
      const u = x0 + i * step - x, v = y0 + j * step - y, s = u * a.ux + v * a.uy;
      if (s < -8 || s > 62 || Math.abs(v * a.ux - u * a.uy) > half + 6) continue;
      const id = j * n + i;
      hm[id] += Math.max(0, z - ref - hm[id]) * fade((s - 5) / 57);
    }
    return { x, y, z, half, dx: a.dx, dy: a.dy };
  }
}

export function approachHeight(p: ApproachPair, x: number, y: number, h: number, ref: number) {
  const s = (x - p.x) * p.dx + (y - p.y) * p.dy;
  const offset = Math.abs((y - p.y) * p.dx - (x - p.x) * p.dy) - p.half;
  const weight = fade((offset - .5) / 4) * fade(s < 0 ? (-s - 2) / 3 : (s - 15) / 17);
  return h + Math.max(0, p.z - ref - h) * weight;
}
