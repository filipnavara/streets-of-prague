// Area data is in local metres: +x east, +y north, origin at the bbox centre.
// three.js world: X = x, Y = up, Z = -y  (so north is "up" on screen).

export type Point2 = [number, number];
export type Bounds = [number, number, number, number];
export type Rings = Point2[][];
export type Polygons = Rings[];
export type PaintContext = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;

export interface GeoData {
  size: Point2;
  origin: Point2;
}

export class Geo<T extends GeoData = GeoData> {
  data: T;
  W: number;
  H: number;
  ox: number;
  oy: number;
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
  cx: number;
  cy: number;

  constructor(data: T) {
    this.data = data;
    this.W = data.size[0];
    this.H = data.size[1];
    this.ox = data.origin[0];
    this.oy = data.origin[1];
    this.minX = -this.ox;
    this.minY = -this.oy;
    this.maxX = this.W - this.ox;
    this.maxY = this.H - this.oy;
    this.cx = this.minX + this.W / 2;
    this.cy = this.minY + this.H / 2;
  }

  // Canvas pixel for local coords at `s` px per metre.
  px(x: number, y: number, s: number): Point2 {
    return [(x + this.ox) * s, (this.H - (y + this.oy)) * s];
  }

  inside(x: number, y: number, pad = 0) {
    return x > this.minX + pad && x < this.maxX - pad && y > this.minY + pad && y < this.maxY - pad;
  }
}

export function ringPath(ctx: PaintContext, geo: Geo, rings: Rings, s: number) {
  for (const ring of rings) {
    ring.forEach(([x, y], i) => {
      const [u, v] = geo.px(x, y, s);
      if (i === 0) ctx.moveTo(u, v);
      else ctx.lineTo(u, v);
    });
    ctx.closePath();
  }
}

// Each polygon is filled on its own (even-odd only within its rings), so
// overlapping polygons don't cancel out. Leaves all outlines as the current path.
export function fillPolys(ctx: PaintContext, geo: Geo, polys: Polygons, s: number) {
  for (const rings of polys) {
    ctx.beginPath();
    ringPath(ctx, geo, rings, s);
    ctx.fill('evenodd');
  }
  ctx.beginPath();
  for (const rings of polys) ringPath(ctx, geo, rings, s);
}

export function strokeLines(ctx: PaintContext, geo: Geo, lines: Point2[][], s: number) {
  ctx.beginPath();
  for (const pts of lines) {
    pts.forEach(([x, y], i) => {
      const [u, v] = geo.px(x, y, s);
      if (i === 0) ctx.moveTo(u, v);
      else ctx.lineTo(u, v);
    });
  }
  ctx.stroke();
}

export function signedArea(ring: Point2[]) {
  let a = 0;
  for (let i = 0; i < ring.length; i++) {
    const [x1, y1] = ring[i];
    const [x2, y2] = ring[(i + 1) % ring.length];
    a += x1 * y2 - x2 * y1;
  }
  return a / 2;
}

export function centroid(ring: Point2[]): Point2 {
  let x = 0, y = 0;
  for (const p of ring) { x += p[0]; y += p[1]; }
  return [x / ring.length, y / ring.length];
}

// Deterministic per-feature randomness.
export function hash(str: string) {
  let h = 2166136261;
  for (let i = 0; i < str.length; i++) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return ((h >>> 0) % 100000) / 100000;
}

export function rng(seed = 1) {
  let s = seed >>> 0;
  return () => {
    s = (s + 0x6d2b79f5) >>> 0;
    let t = s;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

// Only cells overlapped by a retaining wall need a precise test. Solid
// buildings and removable objects in the same cell still take precedence.
export const PARTIAL_WALL = 253;
export interface WallBand { walkOnly?: boolean; x: number; y: number; dx: number; dy: number; length: number; half: number }
export type WallCells = Map<number, WallBand[]>;

// Rasterised lookup grid (walkability, land-use) at `res` cells per metre. Painted
// on an OffscreenCanvas where there is one, so it can be made in a worker; with
// `paint` null, `cells` are ones already made.
// Every cell of a grid whose middle is in one of the rectangles.
export function cellsWithin(g: { w: number; h: number; res: number; ox: number; oy: number; H: number }, rects: Bounds[], f: (index: number, x: number, y: number) => void) {
  for (const [x0, y0, x1, y1] of rects) {
    const i0 = Math.max(0, Math.floor((x0 + g.ox) * g.res)), i1 = Math.min(g.w - 1, Math.ceil((x1 + g.ox) * g.res) - 1);
    const j0 = Math.max(0, Math.floor((g.H - (y1 + g.oy)) * g.res)), j1 = Math.min(g.h - 1, Math.ceil((g.H - (y0 + g.oy)) * g.res) - 1);
    for (let j = j0; j <= j1; j++) for (let i = i0; i <= i1; i++) {
      const x = (i + 0.5) / g.res - g.ox, y = g.H - (j + 0.5) / g.res - g.oy;
      if (x >= x0 && x <= x1 && y >= y0 && y <= y1) f(j * g.w + i, x, y); // (its middle inside: a cell across the edge is the tile's own)
    }
  }
}

export class Grid {
  geo: Geo;
  res: number;
  w: number;
  h: number;
  ox: number;
  oy: number;
  H: number;
  cells: Uint8Array;
  wallCells?: WallCells;

  constructor(geo: Geo, res: number, paint: ((ctx: PaintContext, res: number) => void) | null, cells: Uint8Array | null = null) {
    this.geo = geo;
    this.res = res;
    this.w = Math.ceil(geo.W * res);
    this.h = Math.ceil(geo.H * res);
    // For at(): the same sums as geo.px, without an array for every lookup.
    this.ox = geo.ox;
    this.oy = geo.oy;
    this.H = geo.H;
    if (!paint) {
      if (!cells) throw new Error('Grid cells are required when there is no paint callback');
      this.cells = cells;
      return;
    }
    const c = typeof OffscreenCanvas !== 'undefined' ? new OffscreenCanvas(this.w, this.h) : document.createElement('canvas');
    c.width = this.w;
    c.height = this.h;
    const ctx = c.getContext('2d', { willReadFrequently: true });
    if (!ctx || !('getImageData' in ctx)) throw new Error('Cannot create a 2D canvas context');
    ctx.imageSmoothingEnabled = false;
    paint(ctx, res);
    const img = ctx.getImageData(0, 0, this.w, this.h).data;
    this.cells = new Uint8Array(this.w * this.h);
    for (let i = 0; i < this.cells.length; i++) this.cells[i] = img[i * 4];
    c.width = c.height = 0; // let the canvas go now
  }

  indexAt(x: number, y: number) {
    const i = Math.floor((x + this.ox) * this.res), j = Math.floor((this.H - (y + this.oy)) * this.res);
    return i < 0 || j < 0 || i >= this.w || j >= this.h ? -1 : j * this.w + i;
  }

  at(x: number, y: number, walking = false) {
    const index = this.indexAt(x, y);
    if (index < 0) return 255;
    const cell = this.cells[index];
    if (cell !== PARTIAL_WALL || !this.wallCells) return cell;
    const bands = this.wallCells.get(index);
    if (!bands) return 255;
    for (const b of bands) {
      if (b.walkOnly && !walking) return 255;
      const u = x - b.x, v = y - b.y;
      const t = u * b.dx + v * b.dy;
      if (t >= -.03 && t <= b.length + .03 && Math.abs(u * b.dy - v * b.dx) <= b.half) return 255;
    }
    return 0;
  }
}

// A fitted height query tests the same footprints at every vertex of a
// dense ground mesh. For long outlines only visit edges that can cross this
// row. Both endpoints go into the index to keep exact vertex tests intact.
function polygonTest(rings: Rings) {
  const ring = rings[0];
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of ring) {
    x0 = Math.min(x0, x); x1 = Math.max(x1, x);
    y0 = Math.min(y0, y); y1 = Math.max(y1, y);
  }
  const count = ring.length >= 64 && y0 < y1 ? Math.min(64, Math.ceil(ring.length / 8)) : 0;
  const scale = count / (y1 - y0);
  const band = (y: number) => Math.min(count - 1, Math.floor((y - y0) * scale));
  let rows: number[][] | undefined;
  function indexEdges() {
    const bins = Array.from({ length: count }, (): number[] => []);
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const a = ring[i][1], b = ring[j][1];
      if (a === b) continue;
      const end = band(Math.max(a, b));
      for (let k = band(Math.min(a, b)); k <= end; k++) bins[k].push(i);
    }
    return bins;
  }
  return (x: number, y: number) => {
    if (!(x >= x0 && x <= x1 && y >= y0 && y <= y1)) return false;
    const edges = count ? (rows ??= indexEdges())[band(y)] : undefined;
    if (!inRing(ring, x, y, edges)) return false;
    for (let h = 1; h < rings.length; h++) if (inRing(rings[h], x, y)) return false;
    return true;
  };
}

function inRing(ring: Point2[], x: number, y: number, edges?: number[]) {
  let inside = false;
  const n = edges ? edges.length : ring.length;
  for (let k = 0; k < n; k++) {
    const i = edges ? edges[k] : k;
    const a = ring[i], b = ring[(i || ring.length) - 1], yi = a[1], yj = b[1];
    if ((yi > y) !== (yj > y) && x < ((b[0] - a[0]) * (y - yi)) / (yj - yi) + a[0]) inside = !inside;
  }
  return inside;
}

// Whether a point is on any of the polygons (with holes).
export function onPolygons(polys: Polygons) {
  if (polys.length === 1) return polygonTest(polys[0]);
  const tests = polys.map(polygonTest);
  return (x: number, y: number) => {
    for (let k = 0; k < tests.length; k++) if (tests[k](x, y)) return true;
    return false;
  };
}

// Clip a polyline to a box; returns the pieces inside.
export function clipLine(pts: Point2[], [x0, y0, x1, y1]: Bounds): Point2[][] {
  const out: Point2[][] = [];
  let cur: Point2[] | null = null;
  for (let i = 0; i < pts.length - 1; i++) {
    let [ax, ay] = pts[i], [bx, by] = pts[i + 1];
    let t0 = 0, t1 = 1;
    const dx = bx - ax, dy = by - ay;
    let ok = true;
    for (const [p, q] of [[-dx, ax - x0], [dx, x1 - ax], [-dy, ay - y0], [dy, y1 - ay]]) {
      if (p === 0) { if (q < 0) ok = false; continue; }
      const t = q / p;
      if (p < 0) t0 = Math.max(t0, t); else t1 = Math.min(t1, t);
    }
    if (!ok || t0 > t1) { if (cur) { out.push(cur); cur = null; } continue; }
    const a: Point2 = [ax + dx * t0, ay + dy * t0], b: Point2 = [ax + dx * t1, ay + dy * t1];
    if (!cur) cur = [a];
    cur.push(b);
    if (t1 < 1) { out.push(cur); cur = null; }
  }
  if (cur) out.push(cur);
  return out.filter((l) => l.length > 1);
}

export function segCross(a: Point2, b: Point2, c: Point2, d: Point2): Point2 | null {
  const rx = b[0] - a[0], ry = b[1] - a[1], sx = d[0] - c[0], sy = d[1] - c[1];
  const den = rx * sy - ry * sx;
  if (Math.abs(den) < 1e-9) return null;
  const t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den, u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den;
  return t >= 0 && t <= 1 && u >= 0 && u <= 1 ? [a[0] + rx * t, a[1] + ry * t] : null;
}
