// The former railway bridge carrying cycle route A26 over Poděbradská.
// OSM 25925230 gives the axis but no width. The surveyed approach railings
// are 4.7 m apart. Both tiles use the same stations, in metres from the north.
import type { TreeSpot } from './vegetation.ts';
import type { TileStructure } from '../contracts.ts';
import type { GroundLayer } from '../surface.ts';
import type { BridgeWalk } from './bridgeWalk.ts';
import type { Bounds, Point2, Rings } from './geo.ts';

const X = 4516.4, Y = 5005.59, L = Math.hypot(4557.08 - X, 4891.04 - Y);
const ux = (4557.08 - X) / L, uy = (4891.04 - Y) / L;
const half = 2.25;
export const bridgePoint = (s: number, left = 0): Point2 => [X + ux * s - uy * left, Y + uy * s + ux * left];
const along = ([x, y]: Point2) => (x - X) * ux + (y - Y) * uy;

// Require a long, narrow bridge exactly on the mapped axis. The tram bridge
// over the river shares its level and must keep its own surface and height.
export function cycleSpan([ring]: Rings) {
  return ring.length >= 4 && ring.every(([x, y]) => Math.abs((y - Y) * ux - (x - X) * uy) < 2.4) &&
    Math.max(...ring.map(along)) - Math.min(...ring.map(along)) > 20 &&
    ring.some(p => Math.abs(along(p)) < .1 || Math.abs(along(p) - L) < .1);
}

export function fitCycleBridge(structures: TileStructure[] | undefined, box: Bounds) {
  if (!structures || box[2] < X - 3 || box[0] > 4561 || box[1] > Y || box[3] < 4891) return;
  const level = structures.find(l => l.kind === 'bridge' && l.polys.some(cycleSpan));
  if (!level) return;
  const north = box[3] >= Y;
  // Intersect each edge with the tile seam separately, including for the collision mask.
  const atY = (y: number, d: number) => bridgePoint((y - Y - ux * d) / uy, d);
  const a = (d: number) => north ? bridgePoint(0, d) : atY(box[3], d);
  const b = (d: number) => north ? atY(box[1], d) : bridgePoint(L, d);
  const ring = [a(-half), a(half), b(half), b(-half)];
  const fitted = structures.map(l => l !== level ? l : { ...l, polys: l.polys.map(p => cycleSpan(p) ? [ring] : p) });

  // Take the last few metres up to the surveyed deck. Stop at the abutment
  // so the footway and the street below remain at their own heights.
  const start = north ? -6 : L, end = north ? 0 : L + 5;
  const [x, y] = bridgePoint(start), [ex, ey] = bridgePoint(end);
  const walk: BridgeWalk = {
    box: [Math.min(x, ex) - 4, Math.min(y, ey) - 4, Math.max(x, ex) + 4, Math.max(y, ey) + 4],
    segments: [{ x, y, dx: ex - x, dy: ey - y, d2: (end - start) ** 2, z: north ? 208.94 : 208.9, dz: north ? .06 : -.16, half }]
  };
  // The pad wall only rises near its corners. Both sides of the path
  // cross it even where the centre is already flush with the ground.
  const crossers = [-1.85, 0, 1.85].map(d => ({
    pts: [bridgePoint(start - 3, d), bridgePoint(end + 4, d)], half: 1.25, hw: 'cycleway'
  }));
  const apron = [[bridgePoint(start, -half), bridgePoint(end, -half), bridgePoint(end, half), bridgePoint(start, half)]];
  // These short survey rails follow the ground down the bank. Replace
  // only the ones running along the new landing, leaving the stair rails.
  const keepFence = (f: { kind: string; pts: Point2[] }) => !north || f.kind !== 'railing' ||
    !f.pts.every(p => Math.abs(along(p)) < 6.1 && Math.abs(Math.abs((p[1] - Y) * ux - (p[0] - X) * uy) - 2.4) < .6);
  // Keep the crowns generated from the canopy raster clear of the railings.
  const clearance = [[a(-7.5), a(7.5), b(7.5), b(-7.5)]];
  const trimCrown = (tree: TreeSpot): TreeSpot => {
    const [x, y, kind, height, radius, ...outline] = tree;
    const s = along([x, y]), distance = Math.abs((y - Y) * ux - (x - X) * uy);
    if (!radius || s < -6 || s > L + 6 || distance > 12) return tree;
    const room = Math.max(1.5, (distance - half) * .75);
    return radius > room ? [x, y, kind, height, room, ...outline] : tree;
  };
  return { fitted, walk, crossers, apron, keepFence, clearance, trimCrown };
}

type XYZ = [number, number, number];
function batch() {
  const pos: number[] = [], nor: number[] = [], idx: number[] = [];
  function quad(a: XYZ, b: XYZ, c: XYZ, d: XYZ) {
    const i = pos.length / 3, u = b.map((v, k) => v - a[k]), v = c.map((w, k) => w - a[k]);
    const n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    const length = Math.hypot(...n) || 1;
    pos.push(...a, ...b, ...c, ...d);
    for (let k = 0; k < 4; k++) nor.push(n[0] / length, n[1] / length, n[2] / length);
    idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }
  return { quad, geometry: () => ({ position: new Float32Array(pos), normal: new Float32Array(nor), index: new Uint32Array(idx) }) };
}

export function cycleBridgeLayers(box: Bounds, level: number, height: (x: number, y: number) => number): GroundLayer[] {
  const north = box[3] >= Y, seam = ((north ? box[1] : box[3]) - Y) / uy;
  const lo = north ? 0 : seam, hi = north ? seam : L;
  const surface = batch(), concrete = batch(), green = batch(), steel = batch(), paint = batch(), joints = batch();
  const base = (s: number) => height(...bridgePoint(Math.max(lo, Math.min(hi, s)))) +
    (s < 0 ? s * .01 : s > L ? (L - s) * .032 : 0);
  const pt = (s: number, d: number, z: number): XYZ => {
    const [x, y] = bridgePoint(s, d);
    return [x, base(s) + z, -y];
  };
  function beam(g: ReturnType<typeof batch>, a: number, b: number, l: number, r: number, z: number, h: number) {
    const A = pt(a, l, z), B = pt(b, l, z), C = pt(b, r, z), D = pt(a, r, z);
    const E = pt(a, l, h), F = pt(b, l, h), G = pt(b, r, h), H = pt(a, r, h);
    g.quad(E, F, G, H); g.quad(D, C, B, A);
    g.quad(A, B, F, E); g.quad(C, D, H, G); g.quad(D, A, E, H); g.quad(B, C, G, F);
  }
  function line(g: ReturnType<typeof batch>, a: number, b: number, l: number, r: number, z: number) {
    g.quad(pt(a, l, z), pt(b, l, z), pt(b, r, z), pt(a, r, z));
  }
  // The riding surface continues across the abutment to the asphalt path.
  // Lower its far edge to meet the approach without a visible vertical face.
  const tip = north ? 0 : L, end = north ? -5.8 : L + 4.8;
  const near = north ? end : tip, far = north ? tip : end;
  const z0 = north ? -.015 : .018, z1 = north ? .018 : -.015;
  surface.quad(pt(near, -half, z0), pt(far, -half, z1), pt(far, half, z1), pt(near, half, z0));
  // Open handrails over low curbs continue down the approaches.
  for (const d of [-2.08, 2.08]) {
    const a = north ? -5 : L, b = north ? 0 : L + 4;
    beam(concrete, a, b, d - .14, d + .14, -.25, .09);
    for (const z of [.57, 1.10]) beam(green, a, b, d - .034, d + .034, z, z + .065);
    for (let i = 0; i <= 3; i++) {
      const s = a + (b - a) * i / 3;
      beam(green, s, s + .065, d - .04, d + .04, .08, 1.13);
    }
  }
  // Concrete edge beams, dark steel fascia, painted panel railings with
  // continuous upper handrails. Posts follow a single rhythm across the seam.
  for (let a = lo; a < hi; a += 2) {
    const b = Math.min(hi, a + 2);
    // A solid vertical cap would show through the path at the landing.
    for (const d of [-half, half]) steel.quad(pt(a, d, -.65), pt(b, d, -.65), pt(b, d, .018), pt(a, d, .018));
    line(steel, a, b, -half, half, -.65);
    line(surface, a, b, -half, half, .018);
    line(joints, a, b, -.045, .045, .026);
    line(paint, a, Math.min(a + .24, b), -.035, .035, .038);
    for (const sign of [-1, 1]) {
      const d = sign * 2.08;
      beam(concrete, a, b, d - .17, d + .17, -.05, .155);
      beam(green, a, b, d - .025, d + .025, .28, .96);
      beam(green, a, b, d - .045, d + .045, .94, 1);
      beam(steel, a, b, d - .04, d + .04, 1.10, 1.17);
    }
  }
  for (let s = Math.ceil(lo / 1.8) * 1.8; s < hi; s += 1.8) for (const d of [-2.08, 2.08])
    beam(green, s, s + .065, d - .066, d + .066, .15, 1.13);

  // Stencilled arrows and cycle symbols on the two approaches.
  function stroke(s: number, d: number, ds: number, dd: number, w: number) {
    const scale = w / 2 / Math.hypot(ds, dd), x = -dd * scale, y = ds * scale;
    paint.quad(pt(s - x, d - y, .04), pt(s + ds - x, d + dd - y, .04), pt(s + ds + x, d + dd + y, .04), pt(s + x, d + y, .04));
  }
  for (const dir of [-1, 1]) {
    const d = -dir * .94, s = north ? 3 : L - 3;
    stroke(s - dir * .55, d, dir * 1.1, 0, .115);
    for (const side of [-1, 1]) stroke(s + dir * .54, d, -dir * .44, side * .26, .12);
    const m = s - dir * 1.6;
    for (const offset of [-.35, .35]) for (let j = 0; j < 16; j++) {
      const a = j * Math.PI / 8, b = (j + 1) * Math.PI / 8;
      stroke(m + offset + .22 * Math.cos(a), d + .22 * Math.sin(a), .22 * (Math.cos(b) - Math.cos(a)), .22 * (Math.sin(b) - Math.sin(a)), .045);
    }
    const bar = (a: number, b: number, c: number, e: number) => stroke(m + a * dir, d + b * dir, (c - a) * dir, (e - b) * dir, .05);
    bar(-.35, 0, 0, 0); bar(-.35, 0, -.15, .28); bar(-.15, .28, 0, 0); bar(0, 0, .23, .27);
    bar(-.15, .28, .23, .27); bar(.35, 0, .19, .36); bar(.19, .36, .33, .36); bar(-.26, .32, -.08, .32);
  }
  const layer = (g: ReturnType<typeof batch>, color: string, pattern: string, order: number): GroundLayer =>
    ({ geometry: g.geometry(), color, pattern, order, level, blend: null, ...(order === -600 ? { slab: true } : { deck: true, exact: true, topOnly: true }) });
  return [layer(steel, '#41494a', 'flat', -600), layer(concrete, '#a3988f', 'concrete', -600), layer(green, '#477b6b', 'flat', -600),
  layer(surface, '#aa8276', 'asphalt', -600), layer(joints, '#514e4a', 'flat', -569), layer(paint, '#eee9d9', 'paint', -568)];
}
