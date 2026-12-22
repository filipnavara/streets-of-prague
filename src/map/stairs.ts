import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { BridgeWalk } from './bridgeWalk.ts';
import type { Bounds, Point2 } from './geo.ts';
import type { GroundLayer } from '../surface.ts';
import type { RawStreetEdge } from '../network.ts';
import { squareFlight, type StairFit } from './stairFit.ts';

export interface MappedStair { pts: Point2[]; width: number }

export interface StairTurn {
  end: 0 | 1; // end of this flight at the shared landing
  side: 0 | 1; // outside of the bend, along the upper pavement
  skew: number; // tangent of half the turn angle
  depth: number; // thickness of both side walls in metres
}

// A flight of stairs as the technical map has it (pipeline/dtm_stairs.py): its treads,
// each [height of the top in m a.s.l., x0, y0, x1, y1, …] round its outline, and the
// front edges of the treads, each [height, x0, y0, …] along the edge.
export interface SurveyedStair {
  t: number[][]; n: number[][];
  masonry?: boolean;
  profile?: Point2[];
  sides?: (number[] | null)[];
  turn?: StairTurn & { gap: number; half: number; dx: number; dy: number };
}

const pairs = (flat: number[]): Point2[] => {
  const out: Point2[] = [];
  for (let i = 1; i + 1 < flat.length; i += 2) out.push([flat[i], flat[i + 1]]);
  return out;
};

function nearRing([x, y]: Point2, ring: Point2[], reach: number) {
  let inside = false, best = Infinity;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [ax, ay] = ring[j], [bx, by] = ring[i];
    if ((by > y) !== (ay > y) && x < ((ax - bx) * (y - by)) / (ay - by) + bx) inside = !inside;
    const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy;
    const t = l2 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / l2)) : 0;
    best = Math.min(best, Math.hypot(x - ax - dx * t, y - ay - dy * t));
  }
  return inside || best <= reach;
}

// OSM's stairs that a surveyed flight already draws, left out: the middle of the line
// on the flight or within a metre of it.
export function notSurveyed(stairs: MappedStair[], flights: SurveyedStair[] = [], fits?: StairFit[]): MappedStair[] {
  if (!stairs.length) return stairs;
  const rings = flights.flatMap((f) => f.t.map(pairs));
  // Suppress a second staircase where the stone belongs to the
  // neighbouring tile or was fitted directly to a measured walk.
  for (const f of fits ?? []) if (f.index < 0 || f.path) rings.push(...squareFlight(f).t.map(pairs));
  if (!rings.length) return stairs;
  return stairs.filter(({ pts }) => {
    if (pts.length < 2) return true;
    let total = 0;
    for (let i = 1; i < pts.length; i++) total += Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
    let left = total / 2, mid = pts[0];
    for (let i = 1; i < pts.length; i++) {
      const l = Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]);
      if (l >= left) { const f = l ? left / l : 0; mid = [pts[i - 1][0] + (pts[i][0] - pts[i - 1][0]) * f, pts[i - 1][1] + (pts[i][1] - pts[i - 1][1]) * f]; break; }
      left -= l;
    }
    return !rings.some((r) => nearRing(mid, r, 1));
  });
}

// The surveyed flights' treads and nosings. Heights in the survey are
// absolute, while the terrain and output meshes are relative to ref.
export function surveyedStairGeometry(flights: SurveyedStair[], ref: number, height: (x: number, y: number) => number) {
  const mesh = () => ({ position: [] as number[], normal: [] as number[], index: [] as number[], across: [] as number[] });
  const body = mesh(), edges = mesh(), walls = mesh();
  const wallUV: number[] = [];
  // The stone's `trackCoord` (stoneCoord): the tread being laid now, its middle and the
  // way across it.
  let mx = 0, my = 0, ax = 1, ay = 0, step = 0;
  // A face from points [x, height, y] (plan y), turned to face `n` ([x, up, y]).
  const face = (m: ReturnType<typeof mesh>, pts: [number, number, number][], n: [number, number, number]) => {
    const i = m.position.length / 3;
    for (const [x, h, y] of pts) { m.position.push(x, h, -y); m.normal.push(n[0], n[1], -n[2]); m.across.push(stoneCoord(step, (x - mx) * ax + (y - my) * ay)); }
    const [a, b, c] = pts;
    const u = [b[0] - a[0], b[1] - a[1], -(b[2] - a[2])], v = [c[0] - a[0], c[1] - a[1], -(c[2] - a[2])];
    const cross = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    const flip = cross[0] * n[0] + cross[1] * n[1] - cross[2] * n[2] < 0;
    for (let k = 1; k + 1 < pts.length; k++) m.index.push(...(flip ? [i, i + k + 1, i + k] : [i, i + k, i + k + 1]));
  };
  for (const flight of flights) {
    // Keep fitted treads level. When only the footprint is reliable, the
    // outer corners can land on a bank above the route. Do not lift the
    // whole stone to that bank or carry the error into adjacent treads.
    const rings = flight.t.map(pairs);
    const support = rings.map(ring => ring.map(([x, y]) => height(x, y)));
    const need = flight.t.map((tread, i) => {
      const high = Math.max(...support[i].filter(Number.isFinite));
      return Number.isFinite(high) ? high + .02 - (tread[0] - ref) : 0;
    });
    const lift = need.map((_, k) => {
      let sum = 0, n = 0;
      for (let j = Math.max(0, k - 2); j <= Math.min(need.length - 1, k + 2); j++) { sum += need[j]; n++; }
      return Math.max(sum / n, need[k]);
    });
    const middle = rings.map((ring) => ring.reduce(([sx, sy], [x, y]) => [sx + x / ring.length, sy + y / ring.length], [0, 0]));
    // Do not drape across a wall or onto a different floor. A centre
    // sample far from the plane through the corners indicates a break.
    const riser = .22; // highest ordinary riser accepted by the survey fitter
    const unsupported = !flight.profile && support.some((z, i) =>
      flight.t[i][0] - ref + lift[i] - Math.min(...z) > riser);
    const centre = unsupported ? middle.map(([x, y]) => height(x, y)) : [];
    const drape = unsupported && support.every((z, i) =>
      Math.max(...z) - Math.min(...z) < 1.5 &&
      Math.abs(centre[i] - z.reduce((a, b) => a + b, 0) / z.length) < .25);
    const tops = flight.t.map((tread, i) => {
      const top = tread[0] - ref + lift[i];
      // Halfway between the 2 cm skin and the maximum rise.
      return drape ? Math.min(top, centre[i] + (.02 + riser) / 2) : top;
    });
    // Preserve the plane wherever possible, bounding only unsupported
    // portions to a single riser above the local walking surface.
    const surface = (top: number, ground: number) => drape && Number.isFinite(ground)
      ? Math.min(ground + riser, Math.max(ground + .02, top)) : top;
    for (let k = 0; k < flight.t.length; k++) {
      const ring = rings[k];
      if (ring.length < 3) continue;
      const top = tops[k];
      // Across runs along the tread's longest side (its front or back edge), so the
      // joints between its blocks run straight up the flight.
      let longest = 0;
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const dx = ring[i][0] - ring[j][0], dy = ring[i][1] - ring[j][1], l = Math.hypot(dx, dy);
        if (l > longest) { longest = l; ax = dx / l; ay = dy / l; }
      }
      [mx, my] = middle[k];
      step = k;
      let area = 0;
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) area += ring[j][0] * ring[i][1] - ring[i][0] * ring[j][1];
      const ccw = area > 0;
      const tris = THREE.ShapeUtils.triangulateShape(ring.map(([x, y]) => new THREE.Vector2(x, y)), []);
      const upper = support[k].map(g => surface(top, g));
      for (const [a, b, c] of tris) face(body, [a, b, c].map((i) => [ring[i][0], upper[i], ring[i][1]] as [number, number, number]), [0, 1, 0]);
      // Meet the slope at each corner. Extending a full riser below the back
      // edge exposes a second, inverted staircase when viewed from the lawn.
      const bottom = support[k].map((g, i) => Number.isFinite(g) ? Math.min(g, upper[i]) - .005 : top - .3);
      for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
        const [ax, ay] = ring[j], [bx, by] = ring[i], l = Math.hypot(bx - ax, by - ay);
        if (l < 1e-3) continue;
        const nx = (ccw ? by - ay : ay - by) / l, ny = (ccw ? ax - bx : bx - ax) / l;
        face(body, [[ax, upper[j], ay], [bx, upper[i], by], [bx, bottom[i], by], [ax, bottom[j], ay]], [nx, 0, ny]);
      }
    }
    // The stringer follows the same cuts as the treads. Retain the high
    // bank and close the exposed edge down to the lower shelf.
    const profile = flight.profile;
    if (profile) flight.sides?.forEach((shelf, side) => {
      if (!shelf) return;
      type Vertex = [number, number, number];
      // Wall texture is in metres along the flight and in absolute
      // height. The courses stay level as the ground rises underneath.
      const panel = (a: Vertex, b: Vertex, c: Vertex, d: Vertex, n: Vertex, s: number, t: number) => {
        face(walls,[a,b,c,d],n);
        wallUV.push(s/6,a[1]/4.5,t/6,b[1]/4.5,t/6,c[1]/4.5,s/6,d[1]/4.5);
      };
      const turn = flight.turn;
      // Extend the outer face and shorten the inner one to the
      // bisector. The coping projects beyond both faces.
      const depth = turn?.depth ?? .22;
      const skew = turn ? (turn.side === side ? turn.skew : -turn.skew) : 0;
      const section = ([s, z]: Point2, i: number, corner = false) => {
        const ring = rings[Math.min(i, rings.length-1)];
        const [x,y] = ring[i < rings.length ? side : 3-side];
        const [u,v] = ring[i < rings.length ? 1-side : 2+side];
        const width = Math.hypot(u-x,v-y);
        const nx = (u-x)/width, ny = (v-y)/width;
        const rise = !turn ? .23 : side === turn.side ? .06 : .19;
        const top = Math.max(z+rise, shelf[i]+.06) - ref;
        const bottom = Math.min(z, shelf[i]) - ref - .12;
        const at = corner && turn ? turn.end ? 1 : -1 : 0;
        const point = (w: number, h: number): Vertex => {
          const reach = turn ? at * (turn.gap + (turn.half-w)*skew) : 0;
          return [x+nx*w+reach*(turn?.dx ?? 0), h, y+ny*w+reach*(turn?.dy ?? 0)];
        };
        return { a: point(.035,top), b: point(-depth,top), c: point(-depth,bottom),
          d: point(.035,bottom), inner: point(.06,top+.085), outer: point(-depth-.025,top+.085),
          nx, ny, s: s + at*(turn ? turn.gap+turn.half*skew : 0) };
      };
      const sections = profile.map((p, i) => section(p, i));
      if (turn) {
        const i = turn.end ? profile.length-1 : 0;
        const join = section(profile[i], i, true);
        if (turn.end) sections.push(join);
        else sections.unshift(join);
      }
      for (let i=1; i<sections.length; i++) {
        const p = sections[i-1], q = sections[i];
        face(edges,[p.inner,p.outer,q.outer,q.inner],[0,1,0]);
        face(edges,[p.a,q.a,q.inner,p.inner],[p.nx,0,p.ny]);
        face(edges,[p.b,q.b,q.outer,p.outer],[-p.nx,0,-p.ny]);
        panel(p.d,q.d,q.a,p.a,[p.nx,0,p.ny],p.s,q.s);
        panel(p.c,q.c,q.b,p.b,[-p.nx,0,-p.ny],p.s,q.s);
        const sign = side ? -1 : 1;
        if (i===1 && turn?.end !== 0) {
          const n: Vertex = [-sign*p.ny,0,sign*p.nx];
          panel(p.d,p.c,p.b,p.a,n,0,-.035-depth);
          face(edges,[p.a,p.b,p.outer,p.inner],n);
        }
        if (i===sections.length-1 && turn?.end !== 1) {
          const n: Vertex = [sign*q.ny,0,-sign*q.nx];
          panel(q.d,q.c,q.b,q.a,n,q.s,q.s+.035+depth);
          face(edges,[q.a,q.b,q.outer,q.inner],n);
        }
      }
    });
    for (const nose of flight.n) {
      if (!flight.t.length) continue;
      let nearest = 0;
      flight.t.forEach(([h], k) => {
        if (Math.abs(h - nose[0]) < Math.abs(flight.t[nearest][0] - nose[0])) nearest = k;
      });
      const line = pairs(nose), top = drape ? tops[nearest] : nose[0] - ref + lift[nearest];
      const levels = line.map(([x, y]) => (drape ? surface(top, height(x, y)) : top) + .004);
      for (let i = 1; i < line.length; i++) {
        const [ax, ay] = line[i - 1], [bx, by] = line[i], l = Math.hypot(bx - ax, by - ay);
        if (l < 1e-3) continue;
        const ox = (-(by - ay) / l) * 0.03, oy = ((bx - ax) / l) * 0.03;
        const a = levels[i-1], b = levels[i];
        face(edges, [[ax + ox, a, ay + oy], [bx + ox, b, by + oy], [bx - ox, b, by - oy], [ax - ox, a, ay - oy]], [0, 1, 0]);
      }
    }
  }
  const finish = ({ position, normal, index }: ReturnType<typeof mesh>) =>
    ({ position: new Float32Array(position), normal: new Float32Array(normal), index: new Uint32Array(index) });
  return { body: { ...finish(body), trackCoord: new Float32Array(body.across) }, edges: finish(edges),
    walls: { ...finish(walls), uv: new Float32Array(wallUV) } };
}

// Which step a stair's corner is on and how far across the flight from its middle, in one
// number for the stone's shader (stairStone in webgpu.ts): 16 per step, the middle at 8.
const stoneCoord = (step: number, across: number) => step * 16 + 8 + Math.max(-7.9, Math.min(7.9, across));

type Arrays = { position: Float32Array; normal: Float32Array; index: Uint32Array; trackCoord?: Float32Array };
export function joinArrays(a: Arrays, b: Arrays): Arrays {
  const offset = a.position.length / 3, index = new Uint32Array(a.index.length + b.index.length);
  index.set(a.index);
  for (let i = 0; i < b.index.length; i++) index[a.index.length + i] = b.index[i] + offset;
  const cat = (x: Float32Array, y: Float32Array) => { const o = new Float32Array(x.length + y.length); o.set(x); o.set(y, x.length); return o; };
  const across = (m: Arrays) => m.trackCoord ?? new Float32Array(m.position.length / 3);
  return { position: cat(a.position, b.position), normal: cat(a.normal, b.normal), index, trackCoord: cat(across(a), across(b)) };
}

export function groundStairs(ways: RawStreetEdge[] = []): MappedStair[] {
  return ways.filter((e) => e.hw === 'steps' && !e.bridge && !e.tunnel && !e.level && !e.levels);
}

// A resolved positive level takes precedence over the original tunnel tag
// on flights that the pipeline joined to a bridge landing.
export function deckStairs(ways: RawStreetEdge[] = []) {
  const flights = ways.filter(e => e.hw === 'steps' && (e.level ?? 0) > 0 && !e.levels?.length);
  if (!flights.length) return;
  const nodes = new Set(flights.flatMap(e => [e.u, e.v]));
  // A short footway can join the stairs to a different deck level.
  // Leave the railing open across the landing on both levels.
  const openings = [];
  for (const e of ways) {
    if (e.hw !== 'footway' || !e.level || e.level < 0 || e.pts.length !== 2) continue;
    const node = nodes.has(e.u) ? e.v : nodes.has(e.v) ? e.u : undefined;
    if (!node) continue;
    const [a, b] = e.pts;
    if (Math.hypot(a[0] - b[0], a[1] - b[1]) > 8) continue;
    const host = ways.find(w => (w.u === node || w.v === node) && (w.level ?? 0) > 0 && w.level !== e.level);
    if (host?.level) openings.push({ pts: e.pts, width: e.width, levels: [e.level, host.level] });
  }
  return { flights: flights.map(({ pts, width, level }) => ({ pts, width, level })), openings };
}

// The clear approach extends past the mapped end of each flight onto the landing.
export function stairLandings(stairs: MappedStair[], fits?: StairFit[]) {
  const landings = stairs.flatMap(({ pts, width }) => {
    if (pts.length < 2 || !(width > 0)) return [];
    const radius = Math.min(1.3, width / 2);
    return [[pts[0], pts[1]], [pts[pts.length - 1], pts[pts.length - 2]]].flatMap(([end, next]) => {
      const dx = end[0] - next[0], dy = end[1] - next[1], length = Math.hypot(dx, dy);
      return length > 0.01 ? [{ x: end[0] + dx / length, y: end[1] + dy / length, radius }] : [];
    });
  });
  for (const f of fits ?? []) {
    if (!f.profile || !f.edges) continue;
    for (const i of [0,f.count]) {
      const [a,b] = f.edges[i], w = (a+b)/2;
      const s = i ? f.length+1 : -1;
      landings.push({ x:f.x+f.dx*s-f.dy*w, y:f.y+f.dy*s+f.dx*w, radius:Math.min(1.3,(b-a)/2) });
    }
  }
  return landings;
}

// The walk graph has the line of a flight; its landings supply the rise. Keep the
// treads slightly above the continuous ground used for walking. Defer stairs with
// turns, tile seams, or uneven banks until there is a surveyed profile for them.
// m: a point across a flight this far off its middle is a wall beside it; the most the
// ground may lean across the treads; how much of each end may be left to the landing.
const WALL = 1, LEAN = 0.22, LANDING = 3.5;

export function stairGeometry(stairs: MappedStair[], box: Bounds, height: (x: number, y: number) => number,
  blocked: (x: number, y: number) => boolean, interpolate = false): { body: GroundLayer['geometry']; edges: GroundLayer['geometry'] } {
  const mesh = () => ({ position: [] as number[], normal: [] as number[], index: [] as number[], across: [] as number[] });
  const body = mesh(), edges = mesh();
  let steps = 0;
  // `across`: each corner's metres from the middle of the flight (the stone's trackCoord).
  const quad = ({ position, normal, index, across: off }: ReturnType<typeof mesh>, vertices: [Point2, number][], nx: number, h: number, ny: number,
    across = [0, 0, 0, 0]) => {
    const i = position.length / 3;
    for (const [[x, y], z] of vertices) { position.push(x, z, -y); normal.push(nx, h, -ny); }
    off.push(...across.map((a) => stoneCoord(steps, a)));
    index.push(i, i + 1, i + 2, i, i + 2, i + 3);
  };
  for (const { pts, width } of stairs) {
    if (pts.length < 2 || !(width > 0)) continue;
    let a = pts[0], b = pts[pts.length - 1];
    if (height(...a) > height(...b)) [a, b] = [b, a];
    const length = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (length < 1.5 || length > 30) continue;
    const ux = (b[0] - a[0]) / length, uy = (b[1] - a[1]) / length;
    if (pts.some(([x, y]) => Math.abs((y - a[1]) * ux - (x - a[0]) * uy) > 0.2)) continue;
    const line = (s: number, w: number): Point2 => [a[0] + ux * s - uy * w, a[1] + uy * s + ux * w];
    const samples = Math.ceil(length * 5);
    // A flight drawn along a retaining wall's top (beside Divadelní's ramp down under
    // Národní) reaches over it by a metre in the map: the flight keeps to its own side,
    // where no point across it is a wall's height off its middle.
    let left = Math.min(width / 2, 2.5), right = left;
    for (let i = 0; i <= samples; i++) {
      const s = i * length / samples, mid = height(...line(s, 0));
      for (const side of [1, -1]) {
        for (let w = 0.25; w <= (side > 0 ? left : right) + 1e-6; w += 0.25) {
          if (Math.abs(height(...line(s, side * w)) - mid) > WALL) {
            if (side > 0) left = w - 0.25; else right = w - 0.25;
            break;
          }
        }
      }
    }
    if (left + right < 1) continue;
    const shift = (left - right) / 2, half = (left + right) / 2;
    const ax = a[0] - uy * shift, ay = a[1] + ux * shift;
    const point = (s: number, w: number): Point2 => [ax + ux * s - uy * w, ay + uy * s + ux * w];
    type Section = { s: number; left: Point2; right: Point2; lo: number; hi: number; ok: boolean };
    const raw: Section[] = [];
    for (let i = 0; i <= samples; i++) {
      const s = i * length / samples;
      const left = point(s, half), right = point(s, -half), middle = point(s, 0);
      if ([left, right, middle].some(([x, y]) => x <= box[0] || x >= box[2] || y <= box[1] || y >= box[3])) break;
      const heights = [height(...left), height(...middle), height(...right)];
      const lo = Math.min(...heights), hi = Math.max(...heights);
      raw.push({ s, left, right, lo, hi, ok: Number.isFinite(hi) && hi - lo <= LEAN && ![left, right, middle].some(([x, y]) => blocked(x, y)) });
    }
    if (raw.length !== samples + 1) continue;
    // The last metres at either end may run onto a street or lean with the ground round
    // the landing: the treads stop short of them, and the ground there is the landing.
    const mid = raw.length >> 1;
    let i0 = mid, i1 = mid;
    while (i0 > 0 && raw[i0 - 1].ok) i0--;
    while (i1 < raw.length - 1 && raw[i1 + 1].ok) i1++;
    if (!raw[mid].ok || raw[i0].s > Math.min(LANDING, length / 3) || raw[i1].s < length - Math.min(LANDING, length / 3)) continue;
    const sections: Section[] = [];
    for (const section of raw.slice(i0, i1 + 1)) {
      const last = sections[sections.length - 1];
      if (last && section.hi < last.hi - 0.08) break;
      sections.push({ ...section, hi: Math.max(section.hi, last?.hi ?? section.hi) });
    }
    if (sections.length !== i1 - i0 + 1) continue;
    const start = sections[0], end = sections[sections.length - 1], rise = end.hi - start.hi, run = end.s - start.s;
    if (rise < 0.3 || rise / run > 0.8) continue;
    const count = Math.max(2, Math.round(rise / 0.17));
    if (count > 60 || run / count < 0.2 || run / count > 0.85) continue;
    let previous = start, top = start.hi;
    for (let k = 1; k <= count; k++) {
      steps = k;
      const target = start.hi + rise * k / count;
      const i = k === count ? sections.length - 1 : sections.findIndex(p => p.s > previous.s && p.hi >= target);
      if (i <= 0) continue;
      let next = sections[i];
      if (next === previous) continue;
      // Deck ramps are continuous. Interpolate each riser's position so
      // the sample spacing doesn't quantise the height of the steps.
      const before = sections[i - 1];
      if (interpolate && k < count && next.hi > before.hi) {
        const f = (target - before.hi) / (next.hi - before.hi);
        const s = before.s + f * (next.s - before.s);
        next = { s, left: point(s, half), right: point(s, -half), hi: target,
          lo: before.lo + f * (next.lo - before.lo), ok: true };
      }
      const h = next.hi + 0.025;
      quad(body, [[previous.left, h], [previous.right, h], [next.right, h], [next.left, h]], 0, 1, 0, [half, -half, -half, half]);
      quad(body, [[previous.right, top], [previous.right, h], [previous.left, h], [previous.left, top]], -ux, 0, -uy, [-half, -half, half, half]);
      quad(body, [[previous.left, height(...previous.left)], [previous.left, h], [next.left, h], [next.left, height(...next.left)]], -uy, 0, ux, [half, half, half, half]);
      quad(body, [[next.right, height(...next.right)], [next.right, h], [previous.right, h], [previous.right, height(...previous.right)]], uy, 0, -ux, [-half, -half, -half, -half]);
      const edge = Math.min(previous.s + 0.055, next.s), line = h + 0.003;
      quad(edges, [[previous.left, line], [previous.right, line], [point(edge, -half), line], [point(edge, half), line]], 0, 1, 0);
      previous = next;
      top = h;
    }
  }
  const finish = ({ position, normal, index }: ReturnType<typeof mesh>) =>
    ({ position: new Float32Array(position), normal: new Float32Array(normal), index: new Uint32Array(index) });
  return { body: { ...finish(body), trackCoord: new Float32Array(body.across) }, edges: finish(edges) };
}


export function bridgeStairRails(fit: BridgeWalk, ref: number) {
  const parts: THREE.BufferGeometry[] = [], up = new THREE.Vector3(0,1,0);
  function tube(a: THREE.Vector3,b: THREE.Vector3,radius:number) {
    const direction=b.clone().sub(a),length=direction.length();
    if(length<.01)return;
    const tube=new THREE.CylinderGeometry(radius,radius,length,8);
    tube.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(up,direction.normalize()));
    const mid=a.clone().lerp(b,.5);
    parts.push(tube.translate(mid.x,mid.y,mid.z));
  }
  for(const s of fit.segments) {
    if(!s.rail)continue;
    const length=Math.sqrt(s.d2),across=s.rail*(s.half-.14);
    const point=(t:number,rise:number)=>new THREE.Vector3(
      s.x+s.dx*t-s.dy/length*across,s.z+s.dz*t-ref+rise,-s.y-s.dy*t-s.dx/length*across);
    tube(point(0,.94),point(1,.94),.029);
    const posts=Math.max(2,Math.ceil(length/1.55));
    for(let i=0;i<=posts;i++){
      const t=(.12+(length-.24)*i/posts)/length;
      tube(point(t,-.03),point(t,.94),.022);
    }
  }
  if(!parts.length)return null;
  const geometry=mergeGeometries(parts)!;
  for(const g of parts)g.dispose();
  const mesh=new THREE.Mesh(geometry,new THREE.MeshLambertMaterial({color:'#586267'}));
  mesh.name='Stair handrails';mesh.castShadow=mesh.receiveShadow=true;
  return mesh;
}
