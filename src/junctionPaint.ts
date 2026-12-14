// Infer paint only where the routing graph and the drawn road agree.
import type { GroundRoadEdge as Edge } from './ground.ts';
import { onPolygons, type Point2, type Polygons, type Bounds } from './map/geo.ts';
import { Polyline, segDist } from './network.ts';

type Arm = { edge: Edge; line: Point2[] };
const distance = (a: Point2, b: Point2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
const direction = (a: Point2, b: Point2) => Math.atan2(b[1] - a[1], b[0] - a[0]);

export function junctionPaint(edges: Edge[], road: Polygons, box: Bounds, obstacles: Point2[][]) {
  const arms = new Map<string, Arm[]>();
  for (const edge of edges) {
    if (edge.bridge || edge.tunnel || edge.pts.length < 2 || (!edge.oneway && edge.u > edge.v)) continue;
    for (const node of [edge.u, edge.v]) {
      const list = arms.get(node) ?? [];
      list.push({ edge, line: node === edge.u ? edge.pts : edge.pts.slice().reverse() });
      arms.set(node, list);
    }
  }
  let inside: ReturnType<typeof onPolygons> | undefined;
  const clear = ([x, y]: Point2) => (inside ??= onPolygons(road))(x, y) &&
    !obstacles.some(line => line.some((p, i) => i && segDist(x, y, line[i - 1], p) < 1));
  const interior = ([x, y]: Point2, r: number) => Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) > r;

  // A through street of two lanes with a side street roughly normal to it.
  // Work from the actual painted centre so a surveyed offset cannot cause a jump.
  const centres = new Map<Edge, number>();
  function approaches(dashed: Point2[][], solid: Point2[][]) {
    for (const node of [...arms.keys()].sort()) {
      const list = arms.get(node)!;
      if (list.length < 3 || list.length > 4 || list.some(a => a.edge.oneway)) continue;
      const origin = list[0].line[0];
      if (!interior(origin, 6) || list.some(a => distance(origin, a.line[0]) > .1)) continue;
      const main = list.filter(a => centres.has(a.edge));
      if (main.length !== 2 || main[0].edge.hw !== main[1].edge.hw) continue;
      const paths = main.map(({ edge }) => {
        const index = centres.get(edge)!, reverse = edge.v === node;
        const line = dashed[index];
        return { index, reverse, path: new Polyline(reverse ? line.slice().reverse() : line) };
      });
      const [a, b] = paths.map(p => p.path);
      if (Math.min(a.length, b.length) < 21 || distance(a.pts[0], b.pts[0]) > .35 ||
          Math.max(distance(origin, a.pts[0]), distance(origin, b.pts[0])) > .5 || Math.cos(a.at(0).ang - b.at(0).ang) > -.985) continue;
      const side = list.filter(o => !centres.has(o.edge));
      if (side.some(o => o.edge.width > 10 || ['service', 'track', 'living_street'].includes(o.edge.hw) ||
        Math.abs(Math.cos(direction(origin, o.line[1]) - a.at(0).ang)) > .55)) continue;
      const half = Math.max(...side.map(o => o.edge.width / 2)), end = half + 11;
      // Reject the whole pair if either approach crosses tracks, a zebra or a kerb.
      const point = (path: Polyline, s: number): Point2 => { const p = path.at(s); return [p.x, p.y]; };
      if (side.some(o => {
        const path = new Polyline(o.line);
        if (path.length < 7) return true;
        for (let s = 2; s <= 7; s += .5) if (!clear(point(path, s))) return true;
        return false;
      })) continue;
      const clearApproach = (path: Polyline) => {
        for (let s = 0; s <= end; s += .5) if (!clear(point(path, s))) return false;
        return true;
      };
      if (!clearApproach(a) || !clearApproach(b)) continue;
      for (const { path, reverse, index } of paths) {
        const part = (s: number, t: number) => [point(path, s),
          ...path.pts.filter((_, i) => path.cum[i] > s && path.cum[i] < t), point(path, t)];
        for (let s = .5; s + 1 <= half; s += 2) solid.push(part(s, s + 1));
        solid.push(part(half + 1, end));
        const rest = part(end + 1, path.length);
        dashed[index] = reverse ? rest.reverse() : rest;
      }
    }
  }

  // At a one-way fork hatch only the gap between the two inner edge stripes.
  // Intersect diagonal strokes with those stripes, stopping at the first kerb.
  const sides = new Map<Edge, Point2[][]>();
  function hatching() {
    const bars: Point2[][] = [];
    for (const [node, list] of arms) {
      if (list.length !== 3 || !list.every(a => a.edge.oneway)) continue;
      const forks = list.filter(a => a.edge.u === node);
      if (forks.length !== 2) continue;
      let [a, b] = forks;
      const p = a.line[0];
      if (!interior(p, 4) || list.some(o => distance(p, o.line[0]) > .1)) continue;
      let angle = direction(p, a.line[1]), diff = direction(p, b.line[1]) - angle;
      diff = Math.atan2(Math.sin(diff), Math.cos(diff));
      if (Math.abs(diff) < .18 || Math.abs(diff) > .85) continue;
      angle += diff / 2;
      if (diff < 0) [a, b] = [b, a];
      const right = sides.get(a.edge)?.[1], left = sides.get(b.edge)?.[0];
      if (!right || !left) continue;
      const x = Math.cos(angle), y = Math.sin(angle);
      // Local axes along the fork and to its left. A stripe follows u + v = s.
      const hit = (line: Point2[], s: number) => {
        const project = ([i, j]: Point2) => (i - p[0]) * (x - y) + (j - p[1]) * (x + y);
        for (let i = 1; i < line.length; i++) {
          const m = line[i - 1], n = line[i], lo = project(m), hi = project(n);
          if (lo > s || hi <= lo) break;
          if (hi < s) continue;
          const t = (s - lo) / (hi - lo);
          return [m[0] + (n[0] - m[0]) * t, m[1] + (n[1] - m[1]) * t] as Point2;
        }
      };
      const patch: Point2[][] = [];
      for (let s = 3; s <= 32; s += 1.8) {
        const r = hit(right, s), l = hit(left, s);
        if (!r || !l) { if (patch.length) break; continue; }
        const span = (l[1] - r[1]) * x - (l[0] - r[0]) * y;
        if (span < .65) { if (patch.length) break; continue; }
        if (span > 5 || !interior(l, .3) || !interior(r, .3)) break;
        let free = true;
        for (let i = 0; i <= 20; i++) {
          const u = r[0] + (l[0] - r[0]) * i / 20, v = r[1] + (l[1] - r[1]) * i / 20;
          if (!clear([u, v]) || edges.some(e => e !== a.edge && e !== b.edge && !e.bridge && !e.tunnel &&
            e.pts.some((q, k) => k && segDist(u, v, e.pts[k - 1], q) < e.width / 2))) { free = false; break; }
        }
        if (!free) break;
        patch.push([r, l]);
      }
      if (patch.length >= 3) bars.push(...patch);
    }
    return bars;
  }
  return { centres, approaches, sides, hatching };
}
