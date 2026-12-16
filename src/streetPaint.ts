// Final pass over paint on the ground, in metres. Keep the traffic graph intact.
import type { GroundRoadEdge as Edge } from './ground.ts';
import { Survey, carriagewayMiddle, carriagewayWidth, twinsOf } from './laneMiddle.ts';
import { signedArea, type Bounds, onPolygons, type Point2, type Polygons } from './map/geo.ts';
import { Polyline, offsetLine, segDist } from './network.ts';

export function omitDivider(e: Edge) {
  if (e.tags?.divider != null) return !e.tags.divider;
  if (e.oneway || e.tags?.cycle || e.tags?.opposite || e.turnLane) return false;
  if (e.hw === 'living_street') return true;
  return e.hw === 'residential' && e.lanes === 2 &&
    ((e.maxspeed ?? Infinity) <= 30 || carriagewayWidth(e) < 6 || !!e.park?.some(p => !!p && p !== 'no'));
}

// Index short sections of rail beds and the actual zebra bars. The margin
// around a bar covers the gap to its neighbour even at a skew crossing.
function clearance(zebras: Point2[][], trams: Point2[][], lines: Point2[][] = [], margin = .24) {
  type Obstacle = { a: Point2; b: Point2; radius: number };
  const cells = new Map<number, Obstacle[]>();
  const grid = (x: number) => Math.floor(x / 8);
  function insert(lines: Point2[][], radius: number) {
    for (const line of lines) for (let i = 1; i < line.length; i++) {
      const a = line[i - 1], b = line[i], obstacle = { a, b, radius };
      for (let x = grid(Math.min(a[0], b[0]) - radius); x <= grid(Math.max(a[0], b[0]) + radius); x++)
        for (let y = grid(Math.min(a[1], b[1]) - radius); y <= grid(Math.max(a[1], b[1]) + radius); y++) {
          const key = x * 65536 + y, list = cells.get(key) ?? [];
          list.push(obstacle); cells.set(key, list);
        }
    }
  }
  insert(zebras, 1.05);
  insert(trams, 1.15);
  insert(lines, margin);
  return (x: number, y: number) => !cells.get(grid(x) * 65536 + grid(y))?.some(o => segDist(x, y, o.a, o.b) < o.radius);
}

function piece(path: Polyline, start: number, end: number): Point2[] {
  const a = path.at(start), b = path.at(end), pts: Point2[] = [[a.x, a.y]];
  for (let i = 1; i < path.pts.length - 1; i++) if (path.cum[i] > start && path.cum[i] < end) pts.push(path.pts[i]);
  pts.push([b.x, b.y]);
  return pts;
}

// Reserve the whole crossing or rail envelope first. Keep dash phase across
// gaps. A short solid lead-in gives a divider a clean end before the zebra.
export function finishLines(dashed: Point2[][], solid: Point2[][], zebras: Point2[][], trams: Point2[][]) {
  if (!zebras.length && !trams.length) return [...solid, ...dashes(dashed)];
  const clear = clearance(zebras, trams);
  const out: Point2[][] = [];
  function cut(pts: Point2[], broken: boolean) {
    if (pts.length < 2) return;
    const path = new Polyline(pts), length = path.length;
    const draw = (lo: number, hi: number) => {
      if (hi - lo < .55) return;
      if (!broken) { out.push(piece(path, lo, hi)); return; }
      // Only give long approaches a solid end, never connect two obstacles
      // with an invented solid stripe.
      const lead = hi - lo >= 15 ? 5 : 0;
      if (lead && lo > 0) { out.push(piece(path, lo, lo + lead)); lo += lead + 1; }
      if (lead && hi < length) { out.push(piece(path, hi - lead, hi)); hi -= lead + 1; }
      for (let s = Math.floor(lo / 9) * 9; s < hi; s += 9) {
        const a = Math.max(s, lo), b = Math.min(s + 3, hi);
        if (b - a >= 1) out.push(piece(path, a, b));
      }
    };
    const n = Math.ceil(length / .35);
    let start = 0;
    for (let i = 0; n > 0 && i <= n; i++) {
      const s = length * i / n, p = path.at(s);
      if (clear(p.x, p.y)) continue;
      draw(start, s - .18);
      start = s + .18;
    }
    draw(start, length);
  }
  for (const line of solid) cut(line, false);
  for (const line of dashed) cut(line, true);
  return out;
}

// The lines with the parts inside `areas` taken out (beyond a stop line: laneArrows.ts).
export function cutOut(lines: Point2[][], areas: Polygons) {
  if (!areas.length) return lines;
  const inside = onPolygons(areas);
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [ring] of areas) for (const [x, y] of ring) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  const out: Point2[][] = [];
  for (const line of lines) {
    if (line.length < 2 || line.every(([x, y]) => x < x0 || x > x1 || y < y0 || y > y1)) { out.push(line); continue; }
    const path = new Polyline(line), length = path.length, n = Math.max(1, Math.ceil(length / .2));
    let start: number | null = null;
    for (let i = 0; i <= n; i++) {
      const s = length * i / n, p = path.at(s), free = !inside(p.x, p.y);
      if (free && start == null) start = s;
      if ((!free || i === n) && start != null) {
        const end = free ? s : s - length / n / 2;
        if (end - start > .3) out.push(piece(path, start, end));
        start = null;
      }
    }
  }
  return out;
}

function dashes(lines: Point2[][]) {
  const out: Point2[][] = [];
  for (const line of lines) {
    const path = new Polyline(line);
    for (let s = 0; s <= path.length - 1; s += 9) out.push(piece(path, s, Math.min(path.length, s + 3)));
  }
  return out;
}

// Where a two-way street splits round a raised median, the routing node
// can sit several metres before the island. Carry short guides from the
// existing divider to either side of the surveyed nose. Only a gap flanked
// by road on both sides, continuing behind the nose, counts as a median.
export function medianGuides(edges: Edge[], dashed: Point2[][], road: Polygons, box: Bounds,
    zebras: Point2[][], trams: Point2[][], parking: Polygons, arrows: Polygons, solid: Point2[][] = []) {
  const guides: Point2[][] = [], replace = new Set<Point2[]>();
  if (!road.length || !dashed.length) return { guides, replace };
  const arms = new Map<string, Edge[]>();
  for (const e of edges) if (e.oneway && !e.bridge && !e.tunnel && e.pts.length >= 2) {
    for (const key of [e.u, e.v]) {
      const row = arms.get(key) ?? [];
      row.push(e); arms.set(key, row);
    }
  }
  let survey: Survey | undefined;
  const clear = clearance(zebras, trams), blocked = onPolygons([...parking, ...arrows]);
  const hits: [number, number, number][] = [];
  for (const edge of edges) {
    if (edge.oneway || edge.u > edge.v || edge.bridge || edge.tunnel || edge.lanes !== 2 ||
        !['primary','secondary','tertiary'].includes(edge.hw) || edge.pts.length < 2) continue;
    for (const node of [edge.u, edge.v]) {
      const list = arms.get(node);
      if (!list || list.length < 2) continue;
      const origin = node === edge.u ? edge.pts[0] : edge.pts.at(-1)!;
      const far = node === edge.u ? edge.pts.at(-1)! : edge.pts[0];
      const line = dashed.find(l => l.length >= 2 && [l[0],l.at(-1)!].some(p => Math.hypot(p[0]-origin[0],p[1]-origin[1]) < .4)
        && [l[0],l.at(-1)!].some(p => Math.hypot(p[0]-far[0],p[1]-far[1]) < .4));
      if (!line || replace.has(line)) continue;
      const path = new Polyline(node === edge.u ? line.slice().reverse() : line);
      if (path.length < 7) continue;
      const {x,y,ang} = path.at(path.length), dx = Math.cos(ang), dy = Math.sin(ang);
      if (Math.min(x-box[0],y-box[1],box[2]-x,box[3]-y) < 20) continue;
      const branches = list.filter(e => {
        if (e.hw !== edge.hw) return false;
        const out = e.u === node, [u,v] = out ? e.pts[1] : e.pts.at(-2)!;
        const d = Math.hypot(u-x,v-y);
        return (u-x)*dx+(v-y)*dy > .68*d && ((v-y)*dx-(u-x)*dy)*(out ? -1 : 1) > .09*d;
      });
      if (branches.length !== 2 || branches[0].u === branches[1].u) continue;
      const surface = (survey ??= new Survey(road, [])).roads;
      const nose = surface.across(x,y,dx,dy,0,18,hits)[0];
      if (!nose || nose[1] !== -1 || nose[0] < 4 || nose[0] > 14) continue;
      const gap = nose[0];
      const at = (s: number, t: number): Point2 => [x+dx*s-dy*t,y+dy*s+dx*t];
      const sides: number[] = [];
      for (const sign of [-1,1]) {
        const [u,v] = at(gap+2,0);
        const cross = surface.across(u,v,-dy*sign,dx*sign,0,7,hits);
        if (!cross.length || cross[0][1] !== 1 || cross[0][0] > 3.5 || cross[0][0] < .4 ||
            (cross[1] && cross[1][0]-cross[0][0] < 2.4)) break;
        sides.push(sign*(cross[0][0]+.25));
      }
      if (sides.length !== 2) continue;
      const start = -Math.min(8,path.length-1), end = gap-.45;
      const safe = (p: Point2) => clear(...p) && !blocked(...p);
      const inside = onPolygons(road);
      const guide = (s: number, side: number) => at(s, side*(s-start)/(end-start));
      const bars: Point2[][] = [];
      for (const side of sides) {
        for (let s = start+.45; s+1 <= end; s += 2) bars.push([guide(s,side),guide(s+1,side)]);
      }
      if (!bars.every(l => l.every(p => inside(...p) && safe(p)))) continue;
      const base = path.at(path.length+start);
      if (Math.hypot(base.x-at(start,0)[0],base.y-at(start,0)[1]) > .3) continue;
      // Routing links meeting at the split can change lane count for just
      // the last few metres. Their offset edge strokes and middle dash
      // would otherwise cut across the new guides. Keep longer approaches.
      for (const arm of list) {
        if (arm.v !== node || (!arm.hw.endsWith('_link') && (arm.lanes ?? 1) < 2)) continue;
        const path = new Polyline(arm.pts);
        if (path.length > 12 || !edges.some(o => o.v === arm.u && o.oneway && o.lanes && o.lanes !== arm.lanes)) continue;
        const first = path.pts[0], last = path.pts.at(-1)!;
        const ux = last[0] - first[0], uy = last[1] - first[1];
        for (const l of [...solid, ...dashed]) {
          if (l.length < 2) continue;
          const vx = l.at(-1)![0] - l[0][0], vy = l.at(-1)![1] - l[0][1];
          if (ux*vx + uy*vy < .96*Math.hypot(ux,uy)*Math.hypot(vx,vy)) continue;
          if (l.every(([a,b]) => segDist(a,b,first,last) <= arm.width/2)) replace.add(l);
        }
      }
      replace.add(line);
      const rest = piece(path,0,path.length+start);
      guides.push(...bars, ...finishLines([node === edge.u ? rest.reverse() : rest],[],zebras,trams));
    }
  }
  return { guides, replace };
}

// White bicycle stencil viewed from the side, elongated along the direction
// of travel. Wheels, frame, fork, saddle and handlebars share the same stroke.
function bicycle(shared: boolean) {
  const strokes: Point2[][] = [];
  for (const x of [-.36, .36]) strokes.push(Array.from({ length: 17 }, (_, i) =>
    [x + .235 * Math.cos(i * Math.PI / 8), -.4 + .42 * Math.sin(i * Math.PI / 8)] as Point2));
  strokes.push([[-.36,-.4],[-.08,-.4],[.23,.23],[-.2,.23],[-.36,-.4]],
    [[-.08,-.4],[-.23,.46]], [[-.34,.46],[-.13,.46]], [[.36,-.4],[.19,.51],[.38,.51]]);
  if (shared) for (const y of [.96, 1.46]) strokes.push([[-.51,y],[0,y+.34],[.51,y]]);
  return strokes;
}
const bike = bicycle(false), sharedBike = bicycle(true);
export const BIKE = bike; // (the strokes, about 1.2 by 1.15 m: across the bicycle, and up it)

// Continue a parallel bay into a short painted wedge only where the same
// kerb leads to a zebra. Reject the entire wedge at a footway, track or bay.
export function bayTapers(road: Polygons, parking: Polygons, zebras: Point2[][], trams: Point2[][],
    arrows: Polygons, lines: Point2[][], box: Bounds) {
  const borders: Point2[][] = [], bars: Point2[][] = [], areas: Polygons = [];
  if (!zebras.length || !parking.length) return { borders, bars, areas };
  const clear = clearance(zebras, trams, lines, .3), asphalt = onPolygons(road), occupied = onPolygons([...parking, ...arrows]);
  for (const [ring] of parking) {
    const turn = Math.sign(signedArea(ring));
    for (let i = 0; i < ring.length; i++) {
      const [x,y] = ring[i], [u,v] = ring[(i + 1) % ring.length], w = Math.hypot(u-x,v-y);
      if (w < 1.7 || w > 2.8) continue;
      const dx = (v-y) * turn / w, dy = (x-u) * turn / w;
      const a = ring[(i + ring.length - 1) % ring.length], b = ring[(i + 2) % ring.length];
      if ((x-a[0])*dx + (y-a[1])*dy < 4 || (u-b[0])*dx + (v-b[1])*dy < 4) continue;
      const at = (s: number, t: number): Point2 => [x + s*dx + t*(u-x)/w, y + s*dy + t*(v-y)/w];
      let reach = Infinity, side = 0;
      for (const [[ax,ay],[bx,by]] of zebras) {
        const length = Math.hypot(ax-bx,ay-by);
        if (Math.abs((ax-bx)*dx + (ay-by)*dy) < .96*length) continue;
        const along = ((ax+bx)/2-x)*dx + ((ay+by)/2-y)*dy - length/2;
        const across = (((ax+bx)/2-x)*(u-x) + ((ay+by)/2-y)*(v-y))/w;
        if (along < 0 || along > 20 || across < -2 || across > w+2 || along >= reach) continue;
        // A bar across the centre of a bay gives no reliable traffic side.
        if (across > .4 && across < w - .4) continue;
        reach = along; side = across > w/2 ? 1 : -1;
      }
      if (!Number.isFinite(reach) || reach < 5) continue;
      const L = Math.min(9, reach - 1.5), depth = w - .35;
      // Measure from the pavement side towards traffic.
      const point = (s: number, t: number) => at(s, side > 0 ? t + .25 : w - .25 - t);
      const free = ([px,py]: Point2) => px > box[0]+.15 && px < box[2]-.15 && py > box[1]+.15 && py < box[3]-.15 &&
        clear(px,py) && asphalt(px,py) && !occupied(px,py);
      let ok = true;
      for (let s = .25; s < L && ok; s += .4) for (const f of [0,.5,1])
        if (!free(point(s, depth * f * (1-s/L)))) ok = false;
      if (!ok || !free(point(L,0))) continue;
      const wedge = [point(.1,0),point(L,0),point(.1,depth)];
      areas.push([wedge]); borders.push(wedge);
      for (let s = .5; s < L - .8; s += 1.15) {
        const t = (L-s)*depth/(L+depth);
        if (t > .35) bars.push([point(s,.07),point(s+t-.07,t-.07)]);
      }
    }
  }
  return { borders, bars, areas };
}

// Follow the traffic-facing edge of a surveyed bay. Blend short deviations
// over several metres so a kink in the routing graph cannot tilt a single dash.
function cycleAxis(pts: Point2[], right: number, survey: Survey) {
  const line = new Polyline(pts), steps = Math.max(1, Math.ceil(line.length / 2));
  const hits: [number, number, number][] = [];
  let samples: Point2[] = [];
  for (let i = 0; i <= steps; i++) {
    const { x, y, ang } = line.at(line.length*i/steps), rx = Math.sin(ang), ry = -Math.cos(ang);
    const bay = survey.bays.across(x,y,rx,ry,.5,right+2,hits).find(h => h[1] > 0);
    const dist = bay && Math.abs(bay[0]-right) <= 1.8 ? bay[0] : right;
    samples.push([x+dist*rx,y+dist*ry]);
  }
  for (let j = 0; j < 12; j++) samples = samples.map(([x,y],i) =>
    i && i < steps ? [(samples[i-1][0]+2*x+samples[i+1][0])/4,(samples[i-1][1]+2*y+samples[i+1][1])/4] : [x,y]);
  // Straighten a run that stays within half a metre of its chord. Reject
  // the chord on real bends instead of cutting through the kerb.
  if (samples.every(([x,y]) => segDist(x,y,samples[0],samples[steps]) < .5)) return [samples[0], samples[steps]];
  return samples;
}

export function cyclePaint(edges: Edge[], road: Polygons, parking: Polygons, zebras: Point2[][],
    trams: Point2[][], arrows: Polygons, lines: Point2[][], tapers: Polygons = [], box?: Bounds) {
  const dividers: Point2[][] = [], symbols: Point2[][] = [];
  if (!edges.some(e => e.tags?.cycle)) return { dividers, symbols };
  const asphalt = onPolygons(road), occupied = onPolygons([...parking, ...arrows, ...tapers]);
  const clear = clearance(zebras, trams, lines), twin = twinsOf(edges), survey = new Survey([], parking);
  const free = (x: number, y: number) => asphalt(x, y) && clear(x, y) && !occupied(x, y);
  for (const e of edges) {
    const kind = e.tags?.cycle;
    if (!kind || e.bridge || e.tunnel) continue;
    const width = carriagewayWidth(e), middle = e.centre ? 0 : carriagewayMiddle(e, twin(e));
    const lanes = Math.max(e.oneway ? 1 : 2, e.lanes ?? 0);
    const shared = kind === 'shared';
    // The survey already subtracts bays. Allow less room for an advisory
    // stripe which traffic can straddle than for a dedicated cycle lane.
    const room = width / lanes;
    if (room < 2.65) continue;
    const separate = !shared && room >= (kind === 'lane' ? 3.9 : 3.45);
    const right = middle + width / 2;
    for (const pts of e.centre ?? [e.pts]) {
      if (pts.length < 2) continue;
      const axis = cycleAxis(pts, right, survey);
      const path = new Polyline(offsetLine(axis, separate ? -.835 : -Math.min(room / 2, 1.25)));
      if (path.length < 15) continue;
      if (separate) {
        const edge = new Polyline(offsetLine(axis, -1.75));
        const step = kind === 'lane' ? 2 : 3;
        // The clipped ends on adjacent tiles are not junctions.
        const margin = ([x,y]: Point2) => box && Math.min(x-box[0], y-box[1], box[2]-x, box[3]-y) < .05 ? .35 : 5;
        const limit = edge.length - margin(pts.at(-1)!);
        for (let s = margin(pts[0]); s + (kind === 'lane' ? 2 : 1.5) <= limit; s += step) {
          const end = s + (kind === 'lane' ? 2 : 1.5);
          const bar = piece(edge, s, end);
          const mid = edge.at((s + end) / 2);
          if (free(mid.x, mid.y) && bar.every(p => free(...p))) dividers.push(bar);
        }
      }
      const repeat = Math.max(1, Math.round(path.length / 36));
      for (let i = 0; i < repeat; i++) {
        const at = (i + .5) * path.length / repeat;
        for (const delta of [0, -3, 3, -6, 6]) {
          const s = at + delta;
          if (s < 7 || s > path.length - 7) continue;
          const { x, y, ang } = path.at(s), dx = Math.cos(ang), dy = Math.sin(ang);
          const draw = ([across, along]: Point2): Point2 => [x + dx * along + dy * across, y + dy * along - dx * across];
          const stencil = (shared ? sharedBike : bike).map(l => l.map(draw));
          if (!free(x, y) || !stencil.every(l => l.every(p => free(...p)))) continue;
          if (dividers.some(l => l.some((p, j) => j && segDist(x, y, l[j-1], p) < .8))) continue;
          symbols.push(...stencil);
          break;
        }
      }
    }
  }
  return { dividers, symbols };
}
