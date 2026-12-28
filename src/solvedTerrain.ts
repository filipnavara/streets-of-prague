import * as THREE from 'three';
import { fetchBinary } from './terrain.ts';
import type { GroundLayer } from './surface.ts';
import { cellsWithin, onPolygons, type Bounds, type Point2 } from './map/geo.ts';
import { segDist } from './network.ts';
import { COLORS } from './ground.ts';
import { VERTS } from './map/fences.ts';
import type { FenceSection } from './fences.ts';

// Trial: ground solved from the transport outwards (pipeline/terrain3, Terrain V3). In the
// rectangles a tile's solved file covers, its surfaces, walls and heights take the place
// of the tile's own, drawn and walked on from the same triangles. Only for the tiles the
// map's index lists as `solved`; no published map has any.

const FORMAT = 1;
const BIN = 2; // m
// What lies on a street without a height of its own: paint, tram rails, covers. The tile's
// own are laid on the solved surface.
const WARNING = '#f4c54b'; // along a platform's edge (platformLayers in ground.ts)
const LAID = new Set([COLORS.paint, COLORS.steel, COLORS.iron, COLORS.cycleBox, COLORS.tactile, WARNING]);
const LIFT = 0.012; // m
const WATERS = new Set(['water', 'quietWater']); // patterns of the river and ponds (ground.ts)
const BED = 0.25; // m: the solved floor this near the water's level is the bed under it
const WATER_ORDER = -585; // after the solved floor (-590), before what is laid on it (-580)

interface Header {
  format: number; rects: Bounds[];
  draw: { kind: string; color: string; pattern: string; triangles: number }[];
  floors: { level: number; triangles: number }[];
}

// The heights of one level's floor, from its triangles.
export class Floor {
  private bins = new Map<number, number[]>();
  // `t`: nine numbers a triangle, x, y and height (over the map's reference) of each corner.
  constructor(readonly t: Float32Array) {
    for (let k = 0; k < t.length; k += 9) {
      const x0 = Math.floor(Math.min(t[k], t[k + 3], t[k + 6]) / BIN), x1 = Math.floor(Math.max(t[k], t[k + 3], t[k + 6]) / BIN);
      const y0 = Math.floor(Math.min(t[k + 1], t[k + 4], t[k + 7]) / BIN), y1 = Math.floor(Math.max(t[k + 1], t[k + 4], t[k + 7]) / BIN);
      for (let i = x0; i <= x1; i++) for (let j = y0; j <= y1; j++) {
        const key = i * 65536 + j, bin = this.bins.get(key);
        if (bin) bin.push(k); else this.bins.set(key, [k]);
      }
    }
  }

  // NaN where the level has no floor.
  at(x: number, y: number) {
    const { t } = this;
    for (const k of this.bins.get(Math.floor(x / BIN) * 65536 + Math.floor(y / BIN)) ?? []) {
      const ax = t[k + 3] - t[k], ay = t[k + 4] - t[k + 1], bx = t[k + 6] - t[k], by = t[k + 7] - t[k + 1];
      const det = ax * by - ay * bx, px = x - t[k], py = y - t[k + 1];
      if (Math.abs(det) < 1e-9) continue;
      const u = (px * by - py * bx) / det, v = (ax * py - ay * px) / det;
      if (u >= -1e-4 && v >= -1e-4 && u + v <= 1.0001) return t[k + 2] + u * (t[k + 5] - t[k + 2]) + v * (t[k + 8] - t[k + 2]);
    }
    return NaN;
  }
}

// What stands in the way: `unsurveyed`, a building IPR's model doesn't have; `shelter`, a
// stop's (map/stopShelters.ts), which stands on the paving as furniture does and whose glass
// a car breaks: the worker has its cells among what stands there, and it's no building here.
export interface Outline { rings: Point2[][]; unsurveyed?: boolean; shelter?: boolean }

// A solved floor's triangles (as Floor takes them) for a worker, and the rectangles it fills.
export interface SolvedFloor { rects: Bounds[]; triangles: Float32Array }

// `sample`, with that floor's heights on it. Past the rectangles' edge (a passage running on
// into the next tile) it's off by as much as at the edge.
export function onSolvedFloor(sample: (x: number, y: number) => number, solved?: SolvedFloor) {
  if (!solved) return sample;
  const floor = new Floor(solved.triangles);
  return (x: number, y: number) => {
    let at: Point2 = [x, y], near = Infinity;
    for (const [x0, y0, x1, y1] of solved.rects) {
      const u = Math.max(x0, Math.min(x1, x)), v = Math.max(y0, Math.min(y1, y)), d = Math.hypot(u - x, v - y);
      if (d < near) { near = d; at = [u, v]; }
    }
    const own = sample(x, y), h = floor.at(...at);
    return h !== h ? own : near ? own + h - sample(...at) : h;
  };
}

interface CellGrid { w: number; h: number; res: number; ox: number; oy: number; H: number; cells: Uint8Array; at: (x: number, y: number, ...rest: never[]) => number; indexAt: (x: number, y: number) => number }
interface LevelLike<G> { level: number; grid: G; sample: (x: number, y: number) => number }

export class SolvedTile {
  rects: Bounds[];
  floors = new Map<number, Floor>();
  layers: GroundLayer[] = [];
  private firm = new Set<number>(); // cells of buildings and hedges
  private steps = new Set<number>(); // cells solid only for the ground: no floor, or the foot of a step
  private unpaved?: Floor;

  constructor(buffer: ArrayBuffer, private ref: number) {
    const size = new DataView(buffer).getUint32(0, true);
    const head = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, size))) as Header;
    if (head.format !== FORMAT) throw new Error(`Solved terrain of format ${head.format}, ${FORMAT} expected`);
    this.rects = head.rects;
    let at = 4 + size;
    for (const d of head.draw) {
      const n = d.triangles * 3, from = new Float32Array(buffer, at, n * 3);
      const turned = new Int8Array(buffer, at + n * 12, n * 4);
      at += n * 16;
      const position = new Float32Array(n * 3), normal = new Float32Array(n * 3), index = new Uint32Array(n);
      for (let k = 0; k < n; k++) {
        position[k * 3] = from[k * 3]; position[k * 3 + 1] = from[k * 3 + 2] - ref; position[k * 3 + 2] = -from[k * 3 + 1];
        normal[k * 3] = turned[k * 4] / 127; normal[k * 3 + 1] = turned[k * 4 + 2] / 127; normal[k * 3 + 2] = -turned[k * 4 + 1] / 127;
        index[k] = k;
      }
      this.layers.push({ order: -590, geometry: { position, normal, index }, color: d.color, pattern: d.pattern, blend: null, slab: true });
    }
    for (const f of head.floors) {
      const t = new Float32Array(buffer.slice(at, at + f.triangles * 36));
      at += f.triangles * 36;
      for (let k = 2; k < t.length; k += 3) t[k] -= ref;
      this.floors.set(f.level, new Floor(t));
    }
  }

  covers(x: number, y: number) { return this.rects.some(([x0, y0, x1, y1]) => x >= x0 && x <= x1 && y >= y0 && y <= y1); }

  // The ground's height: solved where it is, `sample`'s elsewhere (and inside a pier).
  sample<A extends unknown[]>(sample: (x: number, y: number, ...rest: A) => number) {
    const floor = this.floors.get(0);
    return (x: number, y: number, ...rest: A) => {
      if (floor && this.covers(x, y)) {
        const h = floor.at(x, y);
        if (h === h) return h;
      }
      return sample(x, y, ...rest);
    };
  }

  private eachCell(g: CellGrid, f: (index: number, x: number, y: number) => void) { cellsWithin(g, this.rects, f); }

  // The bridges' and tunnels' levels, each where the solved floors have it.
  levels<G extends CellGrid>(levels: LevelLike<G>[], grid: (cells: Uint8Array) => G, size: number, climb: number) {
    const ground = this.floors.get(0);
    for (const level of this.floors.keys()) {
      if (level && !levels.some(l => l.level === level)) levels.push({ level, grid: grid(new Uint8Array(size)), sample: () => NaN });
    }
    for (const l of levels) {
      const floor = this.floors.get(l.level), before = l.sample;
      // (Its own copy: the mask is also what the tile's decks are drawn by.)
      const cells = l.grid.cells = l.grid.cells.slice(), run = new Set<number>();
      this.eachCell(l.grid, (k, x, y) => { cells[k] = floor && Number.isFinite(floor.at(x, y)) ? 255 : 0; });
      // A bore's level runs on for a step into the cutting outside, so that what comes in
      // is on it before the ground overhead begins.
      if (floor && ground && l.level < 0) {
        const more: number[] = [], w = l.grid.w;
        this.eachCell(l.grid, (k, x, y) => {
          if (cells[k]) return;
          const h = ground.at(x, y);
          for (let dy = -2; dy <= 2; dy++) for (let dx = -2; dx <= 2; dx++) {
            const at = k + dy * w + dx;
            if (cells[at] && Math.abs(floor.at(x + dx / l.grid.res, y - dy / l.grid.res) - h) < climb) { more.push(k); return; }
          }
        });
        for (const k of more) { cells[k] = 255; run.add(k); }
      }
      // Asked at a point it answers for that point, not for its cell: a deck's end or a
      // portal at an angle runs through cells, and half a cell on no level is a wall.
      const cellOf = l.grid.at.bind(l.grid);
      l.grid.at = ((x: number, y: number, ...rest: never[]) => {
        if (!this.covers(x, y)) return cellOf(x, y, ...rest);
        return floor && Number.isFinite(floor.at(x, y)) || run.has(l.grid.indexAt(x, y)) ? 255 : 0;
      }) as G['at'];
      l.sample = (x, y) => {
        if (!this.covers(x, y)) return before(x, y);
        const h = floor?.at(x, y) ?? NaN;
        return h === h || !(l.level < 0) ? h : ground?.at(x, y) ?? NaN;
      };
    }
  }

  // Whether someone at height z can be at a point: on any level's floor there within a
  // step of it, and on the ground not in a building nor in what stands there (`held`).
  // (Exact, where the grid's cells are half a metre.)
  open(x: number, y: number, z: number, cell: number, climb: number, held = false) {
    for (const [level, floor] of this.floors) {
      if (Math.abs(floor.at(x, y) - z) < climb && (level || !held && !this.firm.has(cell))) return true;
    }
    return false;
  }

  // Whether something stands in a cell of the tile's grid: a bench, a post, a tree, a market
  // stall. (As the grid is now: what is knocked over frees its cells. The ground's own steps
  // are told by the floors' heights, exactly.)
  held(grid: { cells: Uint8Array }, cell: number) { return grid.cells[cell] === 255 && !this.steps.has(cell); }

  // Whether the ground is a street or paving here: no grass or earth. (Asked that way
  // round, as a triangle across the tile's edge is drawn by one of the two tiles.)
  paved(x: number, y: number) {
    const ground = this.floors.get(0);
    if (!this.unpaved) {
      const t: number[] = [];
      for (const { geometry, pattern } of this.layers) {
        if (pattern === 'asphalt' || pattern === 'slabs') continue;
        const { position: p = [] } = geometry as unknown as Arrays;
        for (let k = 0; k < p.length; k += 9) {
          const cx = (p[k] + p[k + 3] + p[k + 6]) / 3, cy = -(p[k + 2] + p[k + 5] + p[k + 8]) / 3, h = (p[k + 1] + p[k + 4] + p[k + 7]) / 3;
          // (Not a deck's, over it.)
          if (ground && Math.abs(ground.at(cx, cy) - h) < 0.05) t.push(p[k], -p[k + 2], p[k + 1], p[k + 3], -p[k + 5], p[k + 4], p[k + 6], -p[k + 8], p[k + 7]);
        }
      }
      this.unpaved = new Floor(new Float32Array(t));
    }
    return !Number.isFinite(this.unpaved.at(x, y));
  }

  // The ground's floor where passages run through the buildings, for the workers that line
  // them and open the walls there. Undefined without any.
  passageFloor(passages: { pts: Point2[]; w: number }[]): SolvedFloor | undefined {
    const t = this.floors.get(0)?.t, kept: number[] = [];
    const boxes = passages.map(({ pts, w }): Bounds => {
      const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
      return [Math.min(...xs) - w, Math.min(...ys) - w, Math.max(...xs) + w, Math.max(...ys) + w];
    });
    for (let k = 0; t && k < t.length; k += 9) {
      if (boxes.some(([x0, y0, x1, y1]) => Math.max(t[k], t[k + 3], t[k + 6]) >= x0 && Math.min(t[k], t[k + 3], t[k + 6]) <= x1
        && Math.max(t[k + 1], t[k + 4], t[k + 7]) >= y0 && Math.min(t[k + 1], t[k + 4], t[k + 7]) <= y1)) kept.push(...t.subarray(k, k + 9));
    }
    return kept.length ? { rects: this.rects, triangles: Float32Array.from(kept) } : undefined;
  }

  // Whether a building or a hedge stands at a point of the ground, for `block`. (The survey
  // has streets across the roof of the station hall, which only OSM knows: what it paves is
  // open to the sky, whatever is mapped there.)
  // (Asked of every solid cell of the tile: each outline by its box and rows, or a tile
  // takes seconds.)
  building(outlines: Outline[], hedges: { pts: Point2[] }[]) {
    const surveyed = onPolygons(outlines.filter(b => !b.unsurveyed && !b.shelter).map(b => b.rings));
    const unsurveyed = onPolygons(outlines.filter(b => b.unsurveyed && !b.shelter).map(b => b.rings));
    return (x: number, y: number) => surveyed(x, y) || unsurveyed(x, y) && !this.paved(x, y)
      || hedges.some(({ pts }) => pts.some((p, i) => i > 0 && segDist(x, y, pts[i - 1], p) < 1));
  }

  // What stops a walker or a car on the ground: no floor, a step too high, a building, and
  // what stands on it (`standing`: the cells of the worker's furniture, posts and trunks).
  // The tile's own walls and steps are gone with its ground.
  block(grid: CellGrid, climb: number, building: (x: number, y: number) => boolean, standing?: Set<number>) {
    const ground = this.floors.get(0), heights = new Map<number, number>();
    if (!ground) return;
    this.eachCell(grid, (k, x, y) => {
      const h = ground.at(x, y);
      heights.set(k, h);
      if (h !== h) { grid.cells[k] = 255; if (!standing?.has(k)) this.steps.add(k); return; }
      if (grid.cells[k] && building(x, y)) this.firm.add(k); else grid.cells[k] = standing?.has(k) ? 255 : 0;
    });
    for (const [k, h] of heights) for (const to of [k + 1, k + grid.w]) {
      const other = heights.get(to);
      // (The foot of the step is the wall's: solid from above and from below.)
      if (other === undefined || !(Math.abs(other - h) > climb)) continue;
      const foot = other < h ? to : k;
      grid.cells[foot] = 255;
      if (!standing?.has(foot)) this.steps.add(foot);
    }
  }

  // The tile's own layers without what lies in the rectangles, and the solved ones.
  clip(layers: GroundLayer[]) {
    const laid: GroundLayer[] = [];
    const water = waterFloor(layers.filter(isWater));
    for (const l of layers) {
      const g = l.geometry as unknown as Arrays;
      // (The water stays the tile's own: the solved ground has none, only the bed at the
      // water's level under it. Its part in the rectangles is drawn after the solved floor,
      // which writes the depth: it shows over the bed and stays hidden where the floor
      // stands above it, and has the floor's hole round you under it. The part outside
      // stays where it was among the tile's own layers, under the shore's shading.)
      if (isWater(l)) {
        const cut = clipGeometry(g, this.rects);
        if (cut?.inside.length) laid.push({ ...l, geometry: { ...l.geometry, index: Uint32Array.from(cut.inside) }, order: WATER_ORDER + (l.order % 1000) / 1000, cut: true });
        continue;
      }
      const marks = [l.outsideTunnel, l.charlesSetts].filter((v): v is number => v !== undefined);
      const cut = clipGeometry(g, this.rects, marks);
      if (!cut) continue;
      if (l.outsideTunnel !== undefined) l.outsideTunnel = cut.marks[0];
      if (l.charlesSetts !== undefined) l.charlesSetts = cut.marks[l.outsideTunnel === undefined ? 0 : 1];
      l.parapetStart = undefined;
      const on = l.tunnel ? undefined : this.floors.get(l.deck ? l.level ?? 0 : 0);
      if (!on || !cut.inside.length || !LAID.has(l.color ?? '') || l.wall || l.slab || (l.solid && l.color !== WARNING)) continue;
      const h = this.lay(g, cut.inside, on);
      // (Drawn as what lies on a deck is: over its slab, behind what is in front of it.)
      const level = [...this.floors.keys()].find(v => v > 0);
      // (Without a deck in the tile: as the solved floor itself is.)
      const drawn = level === undefined ? { slab: true, blend: null } : { deck: true, exact: true, level };
      laid.push({ ...l, geometry: h as unknown as GroundLayer['geometry'], order: -580 + (l.order % 1000) / 1000, solid: undefined, stair: undefined, ...drawn });
    }
    const own = water ? this.layers.map(l => drained(l, water)) : this.layers;
    return [...layers.filter(l => l.geometry.index.length), ...own, ...laid.filter(l => l.geometry.index.length)];
  }

  // Triangles of a geometry on their own, set down on a floor (those that are on it).
  private lay(g: Arrays, index: number[], on: Floor) {
    const names = Object.keys(g).filter(k => k !== 'index' && g[k]), count = g.position!.length / 3, to = new Map<number, number>(), out: number[] = [];
    const p = g.position!, heights = new Map<number, number>();
    const height = (v: number) => {
      let h = heights.get(v);
      if (h === undefined) heights.set(v, h = on.at(p[v * 3], -p[v * 3 + 2]));
      return h;
    };
    for (let k = 0; k < index.length; k += 3) {
      if (!Number.isFinite(height(index[k]) + height(index[k + 1]) + height(index[k + 2]))) continue;
      for (let d = 0; d < 3; d++) {
        const v = index[k + d];
        if (!to.has(v)) to.set(v, to.size);
        out.push(to.get(v)!);
      }
    }
    const h: Arrays = { index: Uint32Array.from(out) };
    for (const name of names) {
      const width = g[name]!.length / count, a = new Float32Array(to.size * width);
      for (const [v, k] of to) for (let d = 0; d < width; d++) a[k * width + d] = g[name]![v * width + d];
      h[name] = a;
    }
    for (const [v, k] of to) h.position![k * 3 + 1] = height(v) + LIFT;
    return h;
  }

  // The tile's own fences, railings and barriers, section by section: those in the
  // rectangles are folded away and left out of the list returned, which is what one bumps
  // into. (Their vertices stay: the others are found by their place in the mesh. A hedge
  // stands on whatever ground there is.)
  foldSections(sections: FenceSection[]) {
    return sections.filter(s => {
      if (s.hedge || !this.covers((s.x1 + s.x2) / 2, (s.y1 + s.y2) / 2)) return true;
      const p = s.mesh.geometry.getAttribute('position');
      for (let k = 1; k < VERTS[s.kind]; k++) p.setXYZ(s.first + k, p.getX(s.first), p.getY(s.first), p.getZ(s.first));
      p.needsUpdate = true;
      return false;
    });
  }

  // Walls the tile stands on its own ground: gone with it, folded away.
  fold(mesh: THREE.Mesh) {
    const g = mesh.geometry, p = g.getAttribute('position'), index = g.index;
    if (!p || (mesh as THREE.InstancedMesh).isInstancedMesh) return;
    const n = index ? index.count : p.count;
    for (let k = 0; k + 2 < n; k += 3) {
      const [a, b, c] = [0, 1, 2].map(d => index ? index.getX(k + d) : k + d);
      if (!this.covers((p.getX(a) + p.getX(b) + p.getX(c)) / 3, -(p.getZ(a) + p.getZ(b) + p.getZ(c)) / 3)) continue;
      if (index) { index.setX(k + 1, a); index.setX(k + 2, a); } else { p.setXYZ(b, p.getX(a), p.getY(a), p.getZ(a)); p.setXYZ(c, p.getX(a), p.getY(a), p.getZ(a)); }
    }
    if (index) index.needsUpdate = true; else p.needsUpdate = true;
  }
}

type Arrays = Record<string, Float32Array | Uint32Array | undefined>;

const isWater = (l: GroundLayer) => WATERS.has(l.pattern ?? '') && !l.deck && !l.tunnel;

// The water's level where it is, from the triangles of the tile's water; null without any.
function waterFloor(layers: GroundLayer[]) {
  const n = layers.reduce((s, l) => s + l.geometry.index.length, 0);
  if (!n) return null;
  const t = new Float32Array(n * 3);
  let k = 0;
  for (const { geometry: { position: p, index } } of layers) for (const v of index) {
    t[k++] = p[v * 3]; t[k++] = -p[v * 3 + 2]; t[k++] = p[v * 3 + 1];
  }
  return new Floor(t);
}

// A solved layer without the triangles under the water: the bed, at the water's level or
// below, which would show through it in patches. (What stands out of the water stays.)
function drained(l: GroundLayer, water: Floor): GroundLayer {
  const { position: p, index } = l.geometry, kept: number[] = [];
  for (let k = 0; k < index.length; k += 3) {
    const [a, b, c] = [index[k], index[k + 1], index[k + 2]];
    const level = water.at((p[a * 3] + p[b * 3] + p[c * 3]) / 3, -(p[a * 3 + 2] + p[b * 3 + 2] + p[c * 3 + 2]) / 3);
    // (Only near the water's level: a tunnel under the river stays.)
    if (level === level && Math.max(p[a * 3 + 1], p[b * 3 + 1], p[c * 3 + 1]) <= level + BED
      && Math.min(p[a * 3 + 1], p[b * 3 + 1], p[c * 3 + 1]) >= level - BED) continue;
    kept.push(a, b, c);
  }
  return kept.length === index.length ? l : { ...l, geometry: { ...l.geometry, index: Uint32Array.from(kept) } };
}

// Take an indexed geometry's part inside the rectangles out of its index. Returns that part
// (`inside`), and where places in the index (`marks`) are now; null if nothing was inside.
export function clipGeometry(g: Arrays, rects: Bounds[], marks: number[] = []) {
  const position = g.position as Float32Array, index = g.index as Uint32Array, count = position.length / 3;
  const names = Object.keys(g).filter(k => k !== 'index' && g[k]), width = names.map(k => g[k]!.length / count);
  const offset = names.slice(0, names.indexOf('position')).reduce((sum, _, k) => sum + width[k], 0);
  const added: number[][] = [], out: number[] = [], inside: number[] = [], moved = marks.map(() => -1);
  const x = (v: number) => (v < count ? position[v * 3] : added[v - count][offset]);
  const y = (v: number) => -(v < count ? position[v * 3 + 2] : added[v - count][offset + 2]);
  const row = (v: number) => (v < count ? names.flatMap((k, n) => Array.from({ length: width[n] }, (_, d) => g[k]![v * width[n] + d])) : added[v - count]);
  const between = (a: number, b: number, t: number) => {
    const p = row(a), q = row(b);
    added.push(p.map((v, k) => v + (q[k] - v) * t));
    return count + added.length - 1;
  };
  // The parts of a convex polygon on either side of a line across one axis.
  const split = (poly: number[], of: (v: number) => number, at: number) => {
    const low: number[] = [], high: number[] = [];
    poly.forEach((a, i) => {
      const b = poly[(i + 1) % poly.length], da = of(a) - at, db = of(b) - at;
      if (da <= 0) low.push(a);
      if (da >= 0) high.push(a);
      if (da * db < 0) { const c = between(a, b, da / (da - db)); low.push(c); high.push(c); }
    });
    return [low, high];
  };
  const fan = (p: number[], to: number[]) => { for (let i = 1; i + 1 < p.length; i++) to.push(p[0], p[i], p[i + 1]); };
  let touched = false;
  for (let k = 0; k < index.length; k += 3) {
    marks.forEach((m, n) => { if (moved[n] < 0 && k >= m) moved[n] = out.length; });
    let parts = [[index[k], index[k + 1], index[k + 2]]];
    for (const [x0, y0, x1, y1] of rects) {
      const next: number[][] = [];
      for (const p of parts) {
        const xs = p.map(x), ys = p.map(y);
        if (Math.max(...xs) <= x0 || Math.min(...xs) >= x1 || Math.max(...ys) <= y0 || Math.min(...ys) >= y1) { next.push(p); continue; }
        touched = true;
        let rest = p;
        for (const [of, at, low] of [[x, x0, true], [x, x1, false], [y, y0, true], [y, y1, false]] as const) {
          if (rest.length < 3) break;
          const [a, b] = split(rest, of, at);
          if ((low ? a : b).length > 2) next.push(low ? a : b);
          rest = low ? b : a;
        }
        if (rest.length > 2) fan(rest, inside);
      }
      parts = next;
    }
    for (const p of parts) fan(p, out);
  }
  marks.forEach((_, n) => { if (moved[n] < 0) moved[n] = out.length; });
  if (!touched) return null;
  let from = 0;
  names.forEach((name, n) => {
    const a = new Float32Array(g[name]!.length + added.length * width[n]);
    a.set(g[name]!);
    added.forEach((r, k) => { for (let d = 0; d < width[n]; d++) a[g[name]!.length + k * width[n] + d] = r[from + d]; });
    from += width[n];
    g[name] = a;
  });
  g.index = Uint32Array.from(out);
  return { marks: moved, inside };
}

export async function loadSolved(url: string, ref: number) {
  const buffer = await fetchBinary(url, true);
  if (!buffer) throw new Error(`Solved terrain missing: ${url}`);
  return new SolvedTile(buffer, ref);
}
