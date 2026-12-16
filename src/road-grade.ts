// Some surveys continue the hillside straight through the asphalt. Recover
// the road from its inner lanes, independently of the fall towards either
// kerb. Work in metres above sea level so tile workers can reuse the fit.
import { lawnSections, type PavementTile } from './map/lawnPavement.ts';
import { onPolygons, type Polygons, type Bounds, type Point2 } from './map/geo.ts';
import { segDist, type RawStreetEdge } from './network.ts';
import { heightSampler, WATER } from './terrain.ts';
import type { TinMesh } from './tin.ts';

type Read = (x: number, y: number, side?: number | boolean) => number;
type Way = Pick<RawStreetEdge, 'pts'> & Partial<RawStreetEdge>;
interface Grid { h: Float32Array; near: Uint8Array; stride: number; tri: Int32Array }
interface Station { x: number; y: number; h: number; slope: number; weight: number; shoulder: number; verge?: number; downhill?: number; bend?: number; kerb?: number; spur?: number }
interface Strip { left: number; right: number; seam: boolean; line: Station[] }
type BankCrossing = { x: number; y: number; dx: number; dy: number; h: number } & (
  { sign: number } | { half: number; weight: number; slope: number; horizontal: boolean }
);
export interface RoadGrade { crossings?: BankCrossing[]; box: Bounds; strips: Strip[]; protected?: Polygons }
const clamp = (v: number, limit: number) => Math.max(-limit, Math.min(limit, v));
const ease = (u: number) => u <= 0 ? 0 : u >= 1 ? 1 : u * u * (3 - 2 * u);

// Sample the part of the street in this tile, with a little room beyond
// its bounds. A single rural way can extend for kilometres in either direction.
function stations(pts: Point2[], [x0, y0, x1, y1]: Bounds) {
  const out: { x: number; y: number; dx: number; dy: number; s: number }[] = [];
  let length = 0;
  for (let i = 1; i < pts.length; i++) {
    const [x, y] = pts[i - 1], [u, v] = pts[i], len = Math.hypot(u - x, v - y);
    if (!len) continue;
    const dx = (u - x) / len, dy = (v - y) / len;
    const from = Math.max(0, x0 - x, y0 - y, x - x1, y - y1) - 12;
    const to = len - Math.max(0, x0 - u, y0 - v, u - x1, v - y1) + 12;
    for (let s = Math.ceil(length + Math.max(0, from)); s < length + Math.min(len, to); s++) {
      const px = x + (s - length) * dx, py = y + (s - length) * dy;
      if (px >= x0 - 10 && px <= x1 + 10 && py >= y0 - 10 && py <= y1 + 10) out.push({ x: px, y: py, dx, dy, s });
    }
    length += len;
  }
  return { out, length };
}

interface Roads extends PavementTile {
  drive?: Way[]; walk?: Way[]; rails?: (Way & {kind?: string})[];
  terraces?: { polys: Polygons }[];
  structures?: { kind: string; level?: number; polys?: Polygons }[];
}

interface Section {
  x: number; y: number; dx: number; dy: number; s: number;
  mid: number; spread: number; slope: number; bad: boolean; level?: boolean; cross: number;
}
type Inside = (x: number, y: number) => boolean;
const SHOULDER = 3;

export function roadGrade(mesh: TinMesh, tile: Roads, grid: Grid, read: Read, ref: number, heights?: Float32Array[], lattice?: Read) {
  const { drive: ways, rails: tracks, structures: decks, terraces } = tile;
  if (!ways?.length) return;
  const { box, labels } = mesh, [x0, y0, x1, y1] = box;
  const { h, stride, near, tri } = grid;
  const sample = (x: number, y: number) => {
    const i = Math.max(0, Math.min(stride - 1, Math.round(x - x0)));
    const j = Math.max(0, Math.min(stride - 1, Math.round(y - y0)));
    return h[i + stride * j];
  };
  const under = onPolygons(decks?.flatMap(d => d.kind === 'bridge' ? d.polys ?? [] : []) ?? []);
  const crossings: BankCrossing[] = [], strips: Strip[] = [], seen = new Set<string>();
  for (const e of ways) {
    if (!e.id || !e.width || e.level || e.bridge || e.tunnel || e.width < 3 || e.width > 16) continue;
    const key = [e.u, e.v].sort().join('>') + '>' + e.id.split('>')[2];
    if (seen.has(key)) continue;
    seen.add(key);
    const half = e.width / 2, left = Math.min(e.kerb?.[1] ?? half, half), right = Math.min(e.kerb?.[0] ?? half, half);
    const { out, length } = stations(e.pts, box);
    if (length < 16 || out.length < 6) continue;
    // The metre raster used for relief is a cheap rejection test. Confirm
    // rough sections against the actual mesh before changing anything.
    const inset = Math.min(left, right) - .55;
    // A one-way lane can be much narrower than its nominal road width.
    // The survey may start climbing between its measured and nominal edges.
    const narrow = e.oneway && !e.levels && half >= 3 && half <= 4.5 && Math.min(left, right) < .75 * half;
    if (inset < .8) continue;
    if (narrow || (lattice && !e.levels && half >= 2.5 && half <= 4 && Math.min(left, right) >= 2.4))
      bankCrossings(crossings, e, half, box, read, ref, ways, tracks, narrow ? undefined : lattice);
    const bank = narrow &&
      out.some(({ x, y, dx, dy }) => Math.abs(sample(x - dy * half, y + dx * half) - sample(x + dy * half, y - dx * half)) > 1);
    if (!bank && !out.some(({ x, y, dx, dy }, i) => {
      const a = sample(x - dy * inset, y + dx * inset), b = sample(x + dy * inset, y - dx * inset);
      // At a bend the outer edge can skip over a whole raster cell.
      const prev = out[i - 1];
      if (prev && prev.dx * dx + prev.dy * dy < .95) return true;
      const past = out[i - 4], next = out[i + 4];
      if (past && next && Math.abs(sample(x, y) - (sample(past.x, past.y) + sample(next.x, next.y)) / 2) > .45) return true;
      return Math.abs(a - b) > .21 * inset || Math.abs(sample(x, y) - (a + b) / 2) > .22;
    })) continue;
    const profile = out.map(({ x, y, dx, dy, s }, i) => {
      const at = (o: number) => read(Math.max(x0, Math.min(x1, x - dy * o)), Math.max(y0, Math.min(y1, y + dx * o))) + ref;
      const l = at(left - .65), r = at(.65 - right), a = at(.45 * left), b = at(-.45 * right), m = at(0);
      const mid = Math.max(Math.min(a, b), Math.min(Math.max(a, b), m));
      const slope = clamp((a - b) / (.45 * (left + right)), .04);
      const level = e.levels?.some(([from, level], i, all) => level && s > from - 6 && s < (all[i + 1]?.[0] ?? length) + 6);
      const inside = x >= x0 && x <= x1 && y >= y0 && y <= y1;
      // Probe halfway between stations too. A single narrow triangle
      // at a corner can fit entirely between two one-metre sections.
      const ahead = (o: number) => read(x + dx * .5 - dy * o, y + dy * .5 + dx * o) + ref;
      let spread = Math.max(Math.abs(l - mid), Math.abs(r - mid),
        Math.abs(ahead(left - .65) - mid) || 0, Math.abs(ahead(.65 - right) - mid) || 0);
      const prev = out[i - 1];
      if (inside && prev && prev.dx * dx + prev.dy * dy < .95) {
        // Follow the outside of the bend too. The tangent at the
        // previous station misses this piece of the carriageway.
        for (const d of [-.75, -.5, -.25, 0, .25, .5]) for (const o of [left - .75, .75 - right]) {
          const z = read(x + d * dx - dy * o, y + d * dy + dx * o) + ref;
          if (Number.isFinite(z)) spread = Math.max(spread, Math.abs(z - mid));
        }
      }
      const bad = inside && !level && (Math.abs(l - r) > .13 * (left + right - 1.3) || Math.abs(mid - (l + r) / 2) > .28);
      return { x, y, dx, dy, s, mid, spread, slope, bad, level, cross: Math.abs(l - r) / (left + right - 1.3) };
    });
    // A trench crossing the whole street can have perfectly flat
    // cross-sections. Screen for sharp reversals along it as well.
    const dips: number[] = [];
    let kink = false;
    for (let i = 5; i + 5 < profile.length; i++) {
      const z = profile[i].mid;
      const a = profile[i - 5].mid - z, b = profile[i + 5].mid - z;
      if (Math.abs((a + b) / 2) > .45) kink = true;
      if (Math.min(a, b) > .42 && a + b > 1.25) dips.push(i);
    }
    if (!bank && !kink && !profile.some(p => p.bad || p.spread > .45)) continue;
    // No blending across a separate carriageway, railway or a marked
    // break in the ground. Keep the original approaches to junctions.
    const obstacles = [...ways.filter(w => w !== e && !(w.u === e.v && w.v === e.u) && !w.level && !w.tunnel && !w.bridge),
      ...(tracks ?? []).filter(w => !w.level && !w.tunnel && !w.bridge)];
    // Leave room for the original hillside to meet the lane. Spreading
    // the change over an open verge avoids trading a tilted street for
    // two steep gutters. Stop short of the next road, track or terrace.
    const shoulders = new Float32Array(profile.length).fill(SHOULDER);
    // A wall just outside a wide road need not interrupt the whole
    // carriageway. Keep both tyre lines clear of the actual step.
    const insetWall = inset >= 4 && profile.some(p => p.cross > .25);
    const first = insetWall ? -Math.floor(right - .6) : -Math.ceil(right + 1), last = insetWall ? left - .6 : left + 1;
    const unobstructed = new Uint8Array(profile.length);
    const clear = profile.map(({ x, y, dx, dy, s, level }, index) => {
      if (level || Math.min(s, length - s) < 2) return false;
      const prev = profile[index - 1];
      for (let k = first; k <= last; k++) {
        const i = Math.round(x - x0 - dy * k), j = Math.round(y - y0 + dx * k);
        if (i < 0 || j < 0 || i >= stride || j >= stride) continue;
        const id = j * stride + i;
        if (near[id] || labels[tri[id]]) return false;
      }
      unobstructed[index] = 1;
      if (prev && prev.dx * dx + prev.dy * dy < .95) return false;
      let room = 10;
      for (const way of obstacles) for (let i = 1; i < way.pts.length; i++) {
        const d = segDist(x, y, way.pts[i - 1], way.pts[i]) - half - (way.width ?? 3) / 2;
        if (d < 1) return false;
        room = Math.min(room, d);
      }
      for (const sign of [-1, 1]) for (let d = 2; d <= room; d++) {
        const k = sign * (half + d), i = Math.round(x - x0 - dy * k), j = Math.round(y - y0 + dx * k);
        const id = j * stride + i;
        if (i < 0 || j < 0 || i >= stride || j >= stride || near[id] || labels[tri[id]]) { room = d - 1; break; }
      }
      shoulders[index] = Math.max(SHOULDER, room);
      return true;
    });
    const { line, seam } = smooth(profile, box, read, half, length, clear, shoulders);
    repairKerbs(line, profile, half, length, box, read, ref, under, obstacles, tile.walk);
    localGrade(line, profile, left, right, length, box, read, ref, obstacles, under);
    if (lattice) levelCrossfall(line, profile, left, right, length, box, obstacles, read, ref, lattice);
    if (e.oneway && !e.levels && half >= 1.8 && half <= 2.5 && e.u) {
      const fork = obstacles.find(w => w.oneway && w.u === e.u && !w.levels && w.pts.length > 1);
      if (fork) forkGrade(line, profile, half, fork, box, under, tracks);
    }
    bendGrade(line, profile, clear, half, box);
    smoothEdges(line, profile, clear, left, right, box, read);
    if (bank) bankShoulders(line, profile, half, box, read, ref, (x, y) => {
      const id = Math.round(y - y0) * stride + Math.round(x - x0);
      return x < x0 || y < y0 || x > x1 || y > y1 || !!(near[id] || labels[tri[id]] || under(x, y));
    }, obstacles);
    roundKinks(line, profile, clear, half, box);
    repairDips(line, profile, dips, clear, half, box);
    if (lattice && !e.levels && !seam && length > 64 && profile.some(p => p.cross >= .28))
      hillsideApproach(e, line, profile, length, half, box, clear, unobstructed, obstacles, under);
    if (e.levels) joinDeck(line, profile, e.levels, half, box, under, decks, heights, ref);
    if (line.some(p => p.weight > 0 || p.kerb || p.verge)) strips.push({ line, left, right, seam });
  }
  if (strips.length || crossings.length) return { box, strips, crossings, protected: terraces?.flatMap(t => t.polys) };
}

// The broad fit fades well before an obstacle. A sound middle can
// still be flanked by a surveyed hillside right up to a junction.
// Use the actual inner lanes as support for a shorter transition.
function localGrade(line: Station[], profile: Section[], left: number, right: number, length: number,
  box: Bounds, read: Read, ref: number, obstacles: Way[], under: Inside) {
  const half = Math.max(left, right);
  if (Math.min(left, right) < 2.4 || half > 4.5) return;
  const reach = profile.map(({ x, y, s, level, mid, spread }, i) => {
    const p = profile[i], prev = profile[i - 1];
    if (level || under(x, y) || Math.abs(line[i].h - mid) > .19 || spread > 4 ||
      (prev && p.dx * prev.dx + p.dy * prev.dy < .92 && spread < 1) ||
      (p.cross > .27 && p.cross < .38 && Math.abs(mid - (prev?.mid ?? mid)) > .2)) return 0;
    let d = Math.min(s, length - s, x - box[0] - half, y - box[1] - half, box[2] - x - half, box[3] - y - half);
    for (const w of obstacles) for (let j = 1; j < w.pts.length; j++) {
      const a = w.pts[j - 1], b = w.pts[j], distance = segDist(x, y, a, b);
      d = Math.min(d, distance - (w.width ?? 3) / 2);
      if (d <= 0) return 0;
      // At a hillside fork the two branches can already be on separate
      // terraces. Leave the original centre grades for the dividing wall.
      if (distance < 10) {
        const u = b[0] - a[0], v = b[1] - a[1];
        const f = Math.max(0, Math.min(1, ((x - a[0]) * u + (y - a[1]) * v) / (u * u + v * v || 1)));
        if (Math.abs(read(a[0] + f * u, a[1] + f * v) + ref - mid) > 2) return 0;
      }
    }
    return Math.max(0, d);
  });
  // Do not start a new taper on the flank of a steep, changing
  // crossfall. The taper and the original roll would add together.
  for (let i = 0; i < line.length; i++) {
    if (profile[i].cross < .28 || Math.abs(line[i].h - profile[i].mid) < .15) continue;
    reach.fill(0, Math.max(0, i - 6), i + 7);
  }
  const targets = new Float32Array(line.length);
  for (let i = 2; i + 2 < line.length; i++) {
    const p = profile[i], { x, y, dx, dy, mid } = p;
    if (!reach[i] || p.spread < .24 || line[i].kerb || line[i].weight > .95) continue;
    const at = (u: number) => read(x - dy * u, y + dx * u) + ref - mid;
    const l = at(left - .65), r = at(.65 - right);
    const a = at(.5 * left), b = at(-.5 * right);
    const plane = Math.abs(l + r) < .24 && Math.abs(a + b) < .15 && p.cross > .14 && p.cross < .38;
    const shelf = Math.max(Math.abs(a), Math.abs(b)) < .22 &&
      (Math.min(l, r) < -.65 && Math.max(l, r) < -.35 || Math.min(Math.abs(l), Math.abs(r)) < .2 && p.spread > .42);
    if ((!plane && !shelf) || Math.abs(profile[i - 2].mid + profile[i + 2].mid - 2 * mid) > .25) continue;
    for (let j = Math.max(0, i - 16); j <= Math.min(line.length - 1, i + 16); j++) {
      const w = Math.min(1, (17 - Math.abs(i - j)) / 12);
      targets[j] = Math.max(targets[j], w);
    }
  }
  // Limit how much of the correction can disappear in a metre.
  // Abrupt release at a crossing would twist the outer wheel paths.
  for (let i = 1; i < line.length; i++) reach[i] = Math.min(reach[i], reach[i - 1] + 1);
  for (let i = line.length - 2; i > 0; i--) {
    reach[i] = Math.min(reach[i], reach[i + 1] + 1);
    const p = line[i], weight = Math.min(targets[i], reach[i] / 13);
    if (weight > (p.kerb ?? 0) && !p.spur) p.kerb = weight;
  }
}

// A narrow exit can inherit the slope between diverging carriageways.
// Keep the shared node fixed and remove only the sustained lateral tilt.
function forkGrade(line: Station[], profile: Section[], half: number, fork: Way, box: Bounds, under: Inside, tracks?: Way[]) {
  if (line.length < 25 || profile[0].s !== 0) return;
  const start = profile.slice(0, 24);
  if (start.some(({ x, y, s, mid, level }, i) => s !== i || level || under(x, y) ||
      Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 7 ||
      Math.abs(mid - line[i].h) > .2 || i && Math.abs(mid - start[i - 1].mid) > .18 ||
      tracks?.some(w => w.pts.some((pt, j) => j && segDist(x, y, w.pts[j - 1], pt) < 6)))) return;
  const arm = start.slice(3, 10), { dx, dy, slope } = start[5];
  if (!arm.every(p => p.cross > .16 && p.cross < .38 && p.slope * slope > 0)) return;
  // Pivot around the downhill kerb. Raising it would steepen the
  // other arm where the two road surfaces still overlap.
  const [[x, y], [u, v]] = fork.pts;
  if ((dx * (v - y) - dy * (u - x)) * slope >= 0 || dx * (u - x) + dy * (v - y) <= 0) return;
  const drop = Math.min(.55, half * (arm.reduce((sum, p) => sum + p.cross, 0) / arm.length - Math.abs(slope)));
  for (let i = 1; i < 24; i++) {
    line[i].h -= drop * ease((13 - i) / 8);
    const weight = .85 * ease(i / 6) * ease((24 - i) / 12);
    line[i].kerb = Math.max(line[i].kerb ?? 0, weight);
    // Carry the cut across the uphill pavement. Fading at the kerb
    // folds the asphalt up into the footway beside the lane marking.
    line[i].verge = Math.sign(slope) * weight;
  }
}

// A long clear hillside can continue across a junction. The normal
// clearance taper then leaves the road tilted for tens of metres. Begin
// rotating it back after the first three metres, keeping the node fixed.
function hillsideApproach(road: Way, line: Station[], profile: Section[], length: number, half: number,
  [x0, y0, x1, y1]: Bounds, clear: boolean[], unobstructed: Uint8Array, obstacles: Way[], under: Inside) {
  const reach = 43; // longest taper in smooth(), in one-metre stations
  if (line.length <= reach) return;
  for (const end of [0, line.length - 1]) {
    const node = end ? road.v : road.u;
    const start = profile[end];
    if (!node || Math.min(start.s, length - start.s) > 1) continue;
    const index = (j: number) => end ? end - j : j;
    const span = Array.from({ length: reach + 1 }, (_, j) => profile[index(j)]);
    if (span.some(({ x, y }, j) => Math.min(x - x0, y - y0, x1 - x, y1 - y) < half + 8 ||
        under(x, y) || (j >= 15 ? !clear[index(j)] : j > 3 && !unobstructed[index(j)]))) continue;
    // Require twenty metres of severe crossfall in one direction.
    if (span.slice(5, 25).some(p => p.cross < .28 || p.slope * start.slope < .001)) continue;
    // Only roads meeting at the same node may overlap the early taper.
    const independent = obstacles.filter(w => w.u !== node && w.v !== node);
    if (span.slice(3, 15).some(p => independent.some(w => w.pts.some((b, k) =>
        k && segDist(p.x, p.y, w.pts[k - 1], b) < half + (w.width ?? 3) / 2 + 1)))) continue;
    for (let j = 0; j <= reach; j++) {
      const p = line[index(j)];
      // Keep the new bank close to the kerb until it can meet the open verge.
      p.shoulder = Math.min(p.shoulder, 4 + Math.max(0, j - 31) * .5);
      p.weight = Math.max(p.weight, ease((j - 3) / 16) * ease((reach - j) / 12));
    }
  }
}

// A broad hillside can run across both lanes, including underneath
// a bridge. Require sustained roll in the inner lanes and a steady
// centreline before extending the existing fit towards the junction.
function levelCrossfall(line: Station[], profile: Section[], left: number, right: number, length: number,
  box: Bounds, obstacles: Way[], read: Read, ref: number, lattice: Read) {
  const half = Math.min(left, right);
  if (half < 3.25 || Math.max(left, right) > 4 || !profile.some(p => p.cross >= .16)) return;
  const room = profile.map(({ x, y, s, level, mid, spread }, i) => {
    if (level || Math.abs(line[i].h - mid) > .25 || spread > 2.4 || line[i].spur) return 0;
    let r = Math.min(s, length - s, x - box[0] - half, y - box[1] - half, box[2] - x - half, box[3] - y - half);
    if (r <= 0) return 0;
    for (const w of obstacles) for (let j = 1; j < w.pts.length; j++)
      r = Math.min(r, segDist(x, y, w.pts[j - 1], w.pts[j]) - (w.width ?? 3) / 2);
    return Math.max(0, r);
  });
  const targets = new Float32Array(line.length);
  let run = 0;
  // Seven consecutive metres of matching tilt. Allow a longer
  // transition on both sides, limited by the nearest obstacle.
  for (let i = 0; i < line.length; i++) {
    const { x, y, dx, dy, mid, cross, slope } = profile[i];
    if (room[i] < 4 || cross < .16 || cross > .48) { run = 0; continue; }
    const l = read(x - dy * 1.5, y + dx * 1.5) + ref - mid;
    const r = read(x + dy * 1.5, y - dx * 1.5) + ref - mid;
    const flat = lattice(x - dy * 2, y + dx * 2) - lattice(x + dy * 2, y - dx * 2);
    if (!(Math.abs(flat) < .55) || Math.abs(l + r) > .16 ||
        Math.abs(l - r) < .48 || (i && slope * profile[i - 1].slope < 0)) { run = 0; continue; }
    if (++run < 7) continue;
    for (let j = Math.max(0, i - 21); j <= Math.min(i + 15, line.length - 1); j++)
      targets[j] = Math.max(targets[j], Math.min(1, (16 - Math.max(j - i, i - 6 - j)) / 13));
  }
  for (let i = 1; i < line.length; i++) room[i] = Math.min(room[i], room[i - 1] + 1);
  for (let i = line.length - 2; i > 0; i--) {
    room[i] = Math.min(room[i], room[i + 1] + 1);
    line[i].weight = Math.max(line[i].weight, Math.min(targets[i], room[i] / 11));
  }
}

// A taper to the original boundary would leave a ridge across the kerb.
// For near-perpendicular crossings both tiles can recover the same section
// using only the shared segment and samples on the boundary itself.
function bankCrossings(out: BankCrossing[], road: Way, half: number, box: Bounds, read: Read, ref: number,
  ways: Way[], tracks: Way[] = [], lattice?: Read) {
  const { pts } = road;
  let length = 0;
  for (let i = 1; i < pts.length; i++) {
    const [a, b] = pts[i - 1], [u, v] = pts[i], len = Math.hypot(u - a, v - b);
    const dx = (u - a) / len, dy = (v - b) / len;
    length += len;
    for (let k = 0; k < 4; k++) {
      const horizontal = k % 2, normal = horizontal ? dy : dx;
      if (Math.abs(normal) < .48) continue;
      const s = (box[k] - (horizontal ? b : a)) / normal;
      if (!(s >= 0 && s < len)) continue;
      const x = horizontal ? a + dx * s : box[k], y = horizontal ? box[k] : b + dy * s;
      if ((horizontal ? Math.min(x - box[0], box[2] - x) : Math.min(y - box[1], box[3] - y)) < 12) continue;
      // A neighbouring route is shared evidence only if it crosses this edge too.
      const adjacent = (w: Way) => w !== road && !(w.u === road.v && w.v === road.u) && w.pts.some((pt, j) => j &&
        (pt[horizontal] - box[k]) * (w.pts[j - 1][horizontal] - box[k]) <= 0 &&
        segDist(x, y, w.pts[j - 1], pt) < 8 + (w.width ?? 3) / 2);
      if (ways.some(adjacent) || tracks.some(adjacent)) continue;
      const at = (d: number) => horizontal ? read(x - d / dy, y) : read(x, y + d / dx);
      const h = at(0);
      if (lattice) {
        // Only correct a tilted mesh if the coarser elevation grid
        // independently supports a flatter road. Fade the correction
        // near the thresholds because adjacent tiles round differently.
        const d = half - .65, left = at(d) - h, right = at(-d) - h;
        const coarse = (v: number) => horizontal ? lattice(x - v / dy, y) : lattice(x, y + v / dx);
        const flat = (coarse(d) - coarse(-d)) / (2 * d);
        const inner = (at(1) - at(-1)) / 2, slope = (left - right) / (2 * d);
        // Both tiles have the same road axis and samples along the shared
        // edge. For a nearly perpendicular crossing, a persistent sideways
        // tilt in the mesh and grid is too large to be the longitudinal grade.
        const tilt = Math.abs(slope);
        if (Math.abs(normal) > .85 && Math.min(s, len - s) > 14 && tilt > .24 &&
            Math.abs(flat - slope) < .05 && Math.abs(inner - slope) < .05 &&
            Math.abs(left + right) < .25 && tilt < .45) {
          const weight = .78 * ease((tilt - .24) / .06) * ease((Math.abs(normal) - .85) / .1)
            * ease((.05 - Math.abs(flat - slope)) / .025) * ease((.05 - Math.abs(inner - slope)) / .025)
            * ease((.25 - Math.abs(left + right)) / .15) * ease((.45 - tilt) / .06);
          out.push({ x, y, dx, dy, half, weight, slope: clamp(slope, .04), horizontal: !!horizontal, h: h + ref });
          continue;
        }
        if (length - len + s < 10 || i === pts.length - 1 && len - s < 10 ||
            Math.abs(normal) < .8 && Math.min(s, len - s) < 20) continue;
        const weight = ease((.1 - Math.abs(flat)) / .05) * ease((Math.abs(slope) - .1) / .06) *
          ease((.35 - Math.abs(slope)) / .08) * ease((Math.abs(inner) - .06) / .06);
        if (weight > 0 && left * right < 0 && inner * slope > 0)
          out.push({ x, y, dx, dy, half, weight, slope: clamp(slope, .04), horizontal: !!horizontal, h: h + ref });
        continue;
      }
      if (Math.abs(normal) < .95 || s < 12 || len - s < 12) continue;
      for (const sign of [-1, 1]) {
        const rise = at(sign * half) - h, top = at(sign * (half + 2)) - h;
        if (rise > 1 && top >= rise && top < 4 && Math.abs(at(-sign * half) - h) < .5 &&
            Math.abs(at(-1) - h) < .15 && Math.abs(at(1) - h) < .15)
          out.push({ x, y, dx, dy, sign, h: h + ref });
      }
    }
  }
}

// A side street can join below a continuous bank. Check the uphill side
// separately there, leaving the intersecting lane at its original height.
function bankShoulders(line: Station[], profile: Section[], half: number,
  box: Bounds, read: Read, ref: number, blocked: Inside, obstacles: Way[]) {
  const open = (p: Section, sign: number) => {
    const x = p.x - sign * p.dy * (half + 1), y = p.y + sign * p.dx * (half + 1);
    for (let k = 0; k <= 8; k++)
      if (blocked(p.x - sign * p.dy * k, p.y + sign * p.dx * k)) return false;
    return !obstacles.some(w => w.pts.some((pt, j) => j &&
      segDist(x, y, w.pts[j - 1], pt) < (w.width ?? 3) / 2 + .4));
  };
  for (const sign of [-1, 1]) {
    let start = 0;
    for (let i = 0; i <= profile.length; i++) {
      const p = profile[i], prev = profile[i - 1];
      if (p && Math.abs(line[i].h - p.mid) < .15 &&
          Math.min(p.x - box[0], p.y - box[1], box[2] - p.x, box[3] - p.y) > 3 &&
          (!prev || p.dx * prev.dx + p.dy * prev.dy > .995)) {
        const rise = (d: number) => read(p.x - d * p.dy, p.y + d * p.dx) + ref - p.mid;
        const top = rise(sign * (half + 2));
        if (top > 1 && top < 4 && rise(sign * half) > .35 && Math.abs(rise(sign)) < .2 &&
            Math.abs(rise(-sign)) < .2 && Math.abs(rise(-sign * half)) < .8 && open(p, sign)) continue;
      }
      if (i - start >= 14) {
        const clear = profile.slice(start, i).map(p => open(p, -sign));
        for (let j = start; j < i; j++) {
          const q = line[j];
          const fade = Math.min(start ? j - start + 1 : Infinity, i < line.length ? i - j : Infinity);
          q.verge = sign * ease(fade / 6);
          let room = 5;
          for (let k = -4; k <= 4; k++) if (!clear[j - start + k]) room = Math.min(room, Math.abs(k));
          q.downhill = Math.abs(q.verge) * ease(room / 5);
        }
      }
      start = i + 1;
    }
  }
}

// At a sharp turn the nearest point jumps from one leg to the
// other. Average nearby centre heights by distance in the plane,
// only where both legs return to an ordinary cross-section.
function bendGrade(line: Station[], profile: Section[], clear: boolean[], half: number, box: Bounds) {
  for (let i = 7; i + 7 < profile.length; i++) {
    const p = profile[i], prev = profile[i - 1];
    if (p.dx * prev.dx + p.dy * prev.dy > .8) continue;
    const run = profile.slice(i - 7, i + 8);
    if (!run.slice(0, 5).some(q => q.spread < .24) || !run.slice(-5).some(q => q.spread < .24)) continue;
    if (run.some(({ x, y, level, spread }, j) => level || j > 0 && j < 14 && j !== 7 && !clear[i + j - 7] ||
      spread > 1 || Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < half + 2)) continue;
    for (let j = i - 6; j <= i + 6; j++) {
      const r = line[j], w = ease((7 - Math.abs(j - i)) / 6);
      r.bend = Math.max(r.bend ?? 0, w);
      r.kerb = Math.max(r.kerb ?? 0, w);
    }
  }
}

// A short ridge in a single wheel path can sit on an otherwise
// steady climb. Compare each edge with its own chord, including
// the half metre between sections where a triangle can slip through.
function smoothEdges(line: Station[], profile: Section[], clear: boolean[], left: number, right: number, box: Bounds, read: Read) {
  const half = Math.max(left, right);
  for (let i = 4; i + 4 < profile.length; i++) {
    const p = profile[i];
    if (!clear[i] || p.spread < .24 || line[i].kerb || line[i].weight > .9) continue;
    const run = profile.slice(i - 4, i + 5);
    if (run.some(({ x, y, mid, spread }, j) => !clear[i + j - 4] || spread > 1.65 ||
      Math.abs(mid - line[i + j - 4].h) > .18 ||
      Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < half + 1)) continue;
    const uneven = [left - .65, .65 - right].some(v => {
      const edge = (s: number) => read(p.x + p.dx * s - p.dy * v, p.y + p.dy * s + p.dx * v);
      return [0, .5].some(s => Math.abs(edge(s) - (edge(s - 2) + edge(s + 2)) / 2) > .25);
    });
    if (!uneven) continue;
    // In a narrow cutting a kerb-only repair leaves a row of sharp
    // triangles immediately outside the tyre lines. Carry the smooth
    // section through both shoulders where the banks rise together.
    if (half <= 2.5 && i >= 12 && i + 12 < line.length) {
      const rise = (v: number) => read(p.x - p.dy * v, p.y + p.dx * v) - read(p.x, p.y);
      if (rise(-3.5) > .85 && rise(3.5) > .85 && profile.slice(i - 12, i + 13).every(({ mid, x, y }, j) =>
          clear[i + j - 12] && Math.abs(mid - line[i + j - 12].h) < .18 &&
          Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) > 10)) {
        for (let j = i - 12; j <= i + 12; j++) {
          const q = line[j];
          q.weight = Math.max(q.weight, ease((12 - Math.abs(i - j)) / 6));
          q.shoulder = Math.max(q.shoulder, 5);
        }
      }
    }
    // Give the outer wheels a longer transition where there is
    // room. Keep the taper inside the verified clear section.
    const span = i >= 6 && i + 6 < line.length && clear.slice(i - 6, i + 7).every(Boolean) ? 6 : 4;
    for (let j = i - span; j <= i + span; j++) {
      const q = line[j];
      q.kerb = Math.max(q.kerb ?? 0, ease((span - Math.abs(i - j)) / (span - 1)));
    }
  }
}

// A surface reconstructed across a terrace can develop a short,
// full-width pitch change even when no individual kerb is broken.
// Round the transition only if its flanks and centre move together.
function roundKinks(line: Station[], profile: Section[], clear: boolean[], half: number, box: Bounds) {
  for (let i = 7; i + 7 < profile.length; i++) {
    const p = profile[i];
    const bend = (d: number) => Math.abs((profile[i - d].mid + profile[i + d].mid) / 2 - p.mid);
    if (bend(2) < .24 && bend(5) < .55) continue;
    const run = profile.slice(i - 7, i + 8);
    if (run.some(({ x, y, spread, mid }, j) => !clear[i + j - 7] || spread > .5 ||
      Math.abs(mid - p.mid) > 3 || Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < half + 1)) continue;
    for (let j = i - 7; j <= i + 7; j++) {
      const q = line[j];
      q.kerb = Math.max(q.kerb ?? 0, ease((7 - Math.abs(i - j)) / 5));
    }
  }
}

function smooth(profile: Section[], [x0, y0, x1, y1]: Bounds, read: Read, half: number, length: number,
  clear: boolean[], shoulders: Float32Array) {
  // Crossing a tile edge is safe where its profile is already flat
  // across the street. Otherwise run out gradually before that edge.
  const border = profile.map(({ x, y, dx, dy }) => {
    const ex = x < x0 ? x0 : x > x1 ? x1 : x, ey = y < y0 ? y0 : y > y1 ? y1 : y;
    if (ex === x && ey === y) return false;
    const vx = y === ey ? 0 : 1, vy = x === ex ? 0 : 1;
    if (Math.abs(dx * vy + dy * vx) < .5) return true;
    const s = vx ? (ey - y) / dy : (ex - x) / dx, cx = vx ? x + dx * s : ex, cy = vy ? y + dy * s : ey;
    const r = (half + 1) / Math.max(.5, Math.abs(dx * vy + dy * vx));
    const a = read(cx, cy);
    return Math.max(Math.abs(read(cx + vx * r, cy + vy * r) - a), Math.abs(read(cx - vx * r, cy - vy * r) - a)) > .15;
  });
  const cross = profile.reduce((v, p) => Math.max(p.cross, v), 0);
  const seam = cross > .45 && profile.some(({ x, y }, i) => !border[i] && (x < x0 || y < y0 || x > x1 || y > y1));
  const line: Station[] = [];
  for (let i = 0; i < profile.length; i++) {
    const { x, y, s } = profile[i];
    let weight = 0, shoulder = shoulders[i], room = Math.min(s, length - s);
    for (let j = Math.max(0, i - 44); j <= Math.min(profile.length - 1, i + 44); j++) {
      const p = profile[j], d = Math.abs(p.s - s);
      if (!clear[j] || border[j]) room = Math.min(room, d);
      shoulder = Math.min(shoulder, shoulders[j] + d * .5);

      if (p.bad) weight = Math.max(weight, ease((15 - d) / 10));
    }
    weight *= ease(room / Math.min(43, 10 + cross * 65));
    // A symmetric fit keeps a constant climb. A median removes a
    // single bad triangle before averaging along the lane.
    let z = 0, slope = 0, total = 0;
    const span = Math.min(18, i, profile.length - 1 - i);
    for (let j = i - span; j <= i + span; j++) {
      const p = profile[j], w = Math.exp(-((s - p.s) ** 2) / (cross > .4 ? 150 : 50));
      const a = profile[j - 1]?.mid ?? p.mid, b = profile[j + 1]?.mid ?? p.mid;
      z += w * Math.max(Math.min(a, b), Math.min(Math.max(a, b), p.mid));
      slope += w * p.slope;
      total += w;
    }
    line.push({ x, y, h: z / total, slope: slope / total, weight, shoulder });
  }
  return { line, seam };
}

// Bridge a short, full-width hollow only where intact sections on both
// sides agree on the grade. A sustained valley, a change of level, a
// crossing or a breakline in this interval keeps the original surface.
function repairDips(line: Station[], profile: Section[], dips: number[], clear: boolean[], half: number, box: Bounds) {
  for (const i of dips) {
    const start = i - 9, end = i + 9, a = profile[start], b = profile[end];
    if (!a || !b || Math.abs(a.mid - b.mid) > 2 || b.s - a.s !== 18) continue;
    const run = profile.slice(start, end + 1);
    if (run.some(({ x, y, spread }, j) => !clear[start + j] || spread > .36 ||
      Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < half + 2)) continue;
    const target = (j: number) => a.mid + (b.mid - a.mid) * j / 18;
    if (target(9) - profile[i].mid < .65 || run.some((p, j) => p.mid - target(j) > .25 ||
      target(j) - p.mid > (j < 2 || j > 16 ? .32 : 2.5))) continue;
    for (let j = 0; j <= 18; j++) {
      const p = line[start + j];
      p.h = target(j);
      p.weight = Math.max(p.weight, ease(Math.min(j, 18 - j) / 4));
    }
  }
}

function repairKerbs(line: Station[], profile: Section[], half: number, length: number, [x0, y0, x1, y1]: Bounds,
  read: Read, ref: number, under: Inside, obstacles: Way[], walks?: Way[]) {
  // A triangle from a wall may poke through a single kerb while
  // the centreline stays smooth. Require sound cross-sections on
  // both sides of the defect, an uninterrupted centre grade and
  // no other carriageway. Leave the far side of the wall alone.
  for (let i = 1; i < profile.length; i++) {
    if (profile[i].spread <= .25) continue;
    const start = i - 1;
    while (i < profile.length && profile[i].spread > .25) i++;
    const a = profile[start], b = profile[i];
    if (!b || b.s - a.s > 60 || Math.min(a.s, length - b.s) < 3 || Math.abs(a.mid - b.mid) > .28 * (b.s - a.s)) continue;
    const target = (s: number) => a.mid + (b.mid - a.mid) * (s - a.s) / (b.s - a.s);
    const run = profile.slice(start, i + 1);
    if (line.slice(start, i + 1).every(p => p.weight > .85) ||
        !run.some(p => p.spread > (b.s - a.s <= 6 ? .45 : 1.15))) continue;
    if (run.some(p => p.level || Math.abs(p.mid - target(p.s)) > .33 ||
        Math.min(p.x - x0, p.y - y0, x1 - p.x, y1 - p.y) < half + .5 ||
        (b.s - a.s > 6 || (p !== a && p !== b)) && !under(p.x, p.y) && obstacles.some(w => w.pts.some((q, j) => j && segDist(p.x, p.y, w.pts[j - 1], q) < half + (w.width ?? 3) / 2)))) continue;
    // A detached spike sometimes extends across the pavement.
    // Only trim it if ground at the street grade encloses it on
    // both flanks, it falls away behind, and no path crosses it.
    if (b.s - a.s <= 5 && start >= 3 && i + 3 < profile.length) {
      const paths = [...obstacles, ...(walks ?? [])];
      const c = profile[Math.floor((start + i) / 2)];
      for (const sign of [-1, 1]) {
        const at = (d: number, along = 0) => read(c.x - sign * c.dy * d + c.dx * along, c.y + sign * c.dx * d + c.dy * along) + ref;
        const extent = half + 7;
        if (!(at(half + 4) > c.mid + 3 && Math.abs(at(extent) - c.mid) < 2)) continue;
        let safe = true;
        for (let d = half; d <= extent; d++) {
          const x = c.x - sign * c.dy * d, y = c.y + sign * c.dx * d;
          if (!(Math.abs(at(d, -5) - c.mid) < 2.5 && Math.abs(at(d, 5) - c.mid) < 2.5) ||
            Math.min(x - x0, y - y0, x1 - x, y1 - y) < 6 || under(x, y) ||
            paths.some(w => w.pts.some((q, j) => j && segDist(x, y, w.pts[j - 1], q) < 2))) safe = false;
        }
        if (safe) for (let j = start - 3; j <= i + 3; j++) line[j].spur = sign * extent;
      }
    }
    for (let j = Math.max(0, start - 7); j <= Math.min(line.length - 1, i + 7); j++) {
      const p = line[j];
      p.kerb = Math.max(p.kerb ?? 0, ease(Math.min(i + 7 - j, j - start + 7) / 7));
      if (j >= start && j <= i) {
        p.h = target(profile[j].s);
        p.slope = a.slope + (b.slope - a.slope) * (profile[j].s - a.s) / (b.s - a.s);
      }
    }
  }
}

function joinDeck(line: Station[], profile: Section[], levels: [number, number][], half: number,
  box: Bounds, under: Inside, decks: Roads['structures'], heights: Float32Array[] | undefined, ref: number) {
  const [x0, y0, x1, y1] = box;
  // A skew abutment can leave a notch before the deck polygon.
  // Continue a sound approach just through the lip. Never bridge
  // the space below the span, or change the deck itself.
  for (const [k, [s, level]] of levels.entries()) {
    if (!k) continue;
    const prev = levels[k - 1][1], dir = level > 0 && !prev ? 1 : !level && prev > 0 ? -1 : 0;
    if (!dir) continue;
    const i = profile.findIndex(p => p.s >= s), a = profile[i - 5 * dir], b = profile[i - 3 * dir];
    const tip = profile[i + dir];
    if (!a || !b || !profile[i] || Math.abs(profile[i].s - s) > 1 || !tip || !under(tip.x, tip.y)) continue;
    // The ground inside the span can already be the lower street.
    // Use the deck itself to close a notch at an oblique landing.
    const slot = decks?.findIndex(d => d.kind === 'bridge' && d.level === (level || prev)) ?? -1;
    const hm = heights?.[slot];
    const onDeck = hm && onPolygons(decks![slot].polys ?? [])(tip.x, tip.y);
    const n = hm ? Math.sqrt(hm.length) : 0;
    const deck = onDeck ? heightSampler(hm!, box, n, (x1 - x0) / (n - 1))(tip.x, tip.y) + ref : NaN;
    if (Number.isFinite(deck)) {
      const start = profile[i - 8 * dir], check = profile[i - 10 * dir];
      const approach = Array.from({ length: 8 }, (_, j) => profile[i - j * dir]);
      if (start && check && start.spread < .3 && check.spread < .3 &&
          Math.abs(deck - start.mid) < .75 && Math.abs(start.mid - check.mid) < .21 &&
          ((b.spread < .35 && approach.slice(4).some(p => p.spread > .8)) ||
           (tip.spread > .8 && Math.abs(tip.mid - deck) > 1)) &&
          approach.every((p, j) => Math.abs(p.mid - (deck + (start.mid - deck) * j / 8)) < .35 &&
            Math.min(p.x - x0, p.y - y0, x1 - p.x, y1 - p.y) > half + 3)) {
        for (let j = -1; j < 8; j++) {
          const p = line[i - j * dir];
          p.h = deck + (start.mid - deck) * j / 8;
          p.kerb = ease((8 - j) / 3);
          p.slope = 0;
        }
        continue;
      }
    }
    if (Math.abs(tip.mid - b.mid) > .6 || tip.spread < .8 ||
        Math.min(tip.x - x0, tip.y - y0, x1 - tip.x, y1 - tip.y) < half + 8) continue;
    let back = 3, z = b.mid, rise = (b.mid - a.mid) / 2;
    if (a.spread > .25 || b.spread > .25 || Math.abs(rise) > .12) {
      // A skew cut can start farther back on one side of a short span.
      // Only extend the fit when the actual deck confirms a shallow
      // grade from an intact section and the centre stays on that line.
      const start = profile[i - 7 * dir], check = profile[i - 9 * dir];
      const other = levels[k + dir];
      if (!other || Math.abs(other[0] - s) > 30 || tip.spread < 2 ||
          !start || !check || start.spread > .25 || check.spread > .25 || Math.abs(start.mid - check.mid) > .18) continue;
      if (!(Math.abs(deck - start.mid) < .65)) continue;
      back = 7; z = start.mid; rise = (deck - z) / (back + 1);
      const middle = profile.slice(Math.min(i, i - back * dir), Math.max(i, i - back * dir) + 1);
      if (middle.some(p => Math.abs(p.mid - (z + rise * (back + dir * (p.s - profile[i].s)))) > .55)) continue;
    }
    for (let j = -back - 1; j <= 3; j++) {
      const p = line[i + dir * j];
      if (!p) continue;
      p.kerb = ease(Math.min(j + back + 1, 3 - j) / 2);
      p.h = z + rise * (j + back);
      p.slope = 0;
    }
  }
}

// The broad fit and the short repairs share one nearest-segment lookup.
// Keep the zero-weight pieces in the index too. Otherwise the influence
// of the last corrected piece would leak into the junction beyond it.
export function withRoadGrade(raw: Read, fit: RoadGrade | undefined, ref: number): Read {
  if (!fit) return raw;
  const [x0, y0, x1, y1] = fit.box;
  const mapped = fit.protected?.length ? onPolygons(fit.protected) : undefined;
  type Segment = { line: Station[]; i: number; a: Station; b: Station; dx: number; dy: number; len: number; seam: boolean; left: number; right: number };
  const cells = new Map<number, Segment[]>(), cell = (x: number) => Math.floor(x / 6);
  for (const { line, left, right, seam } of fit.strips) for (let i = 1; i < line.length; i++) {
    const a = line[i - 1], b = line[i], dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy);
    if (len > 1.01 || len < .01) continue;
    const seg = { line, i, a, b, dx: dx / len, dy: dy / len, len, seam, left, right };
    const r = Math.max(Math.max(left, right) + Math.max(a.shoulder, b.shoulder), Math.abs(a.spur ?? 0), Math.abs(b.spur ?? 0), a.verge || b.verge ? 8 : 0) + 1;
    for (let u = cell(a.x - r); u <= cell(a.x + r); u++) for (let v = cell(a.y - r); v <= cell(a.y + r); v++) {
      const key = u * 65536 + v;
      if (!cells.has(key)) cells.set(key, []);
      cells.get(key)!.push(seg);
    }
  }
  return (x, y, side = false) => {
    let h = raw(x, y, side);
    if (side) return h;
    const list = cells.get(cell(x) * 65536 + cell(y));
    if (!list && !fit.crossings?.length) return h;
    let best = Infinity, t = 0, v = 0, offset = 0, shoulder = 0;
    let nearest: Segment | undefined;
    const edge = Math.min(x - x0, y - y0, x1 - x, y1 - y);
    // Only a fit derived from shared samples may change the boundary.
    // Explicit side zero also owns the foot of a wall on its cut line.
    if (side === false && mapped?.(x, y)) return h;
    if (edge < 24 && fit.crossings) for (const c of fit.crossings) {
      const px = x - c.x, py = y - c.y, v = py * c.dx - px * c.dy;
      if ('half' in c) {
        const along = Math.abs(px * c.dx + py * c.dy);
        if (along >= 21 || Math.abs(v) > c.half + 4) continue;
        // Measure the centre on the same side of the border, even
        // where the perpendicular projection would land on another tile.
        const center = c.horizontal ? raw(c.x + py * c.dx / c.dy, y) : raw(x, c.y + px * c.dy / c.dx);
        const target = center + c.slope * v;
        if (Number.isFinite(target)) h += (target - h) * c.weight * ease((c.half + 4 - Math.abs(v)) / 4) * ease((21 - along) / 13);
        continue;
      }
      const d = c.sign * v;
      if (edge >= 12 || d <= 1 || d >= 8 || Math.abs(px * c.dx + py * c.dy) > 16) continue;
      // Stay on this tile even for an oblique crossing.
      const z = Math.abs(c.dx) > Math.abs(c.dy) ? raw(x, c.y + px * c.dy / c.dx) : raw(c.x + py * c.dx / c.dy, y);
      const target = edge < 1e-5 ? c.h - ref : z;
      if (target < h) h += (target - h) * ease(d - 1) * ease((8 - d) / 4) * ease((12 - edge) / 6);
    }
    if (!list || edge < 1e-5) return h;
    for (const seg of list) {
      const { a, b, dx, dy, len, left, right } = seg;
      const px = x - a.x, py = y - a.y, u = px * dx + py * dy, across = py * dx - px * dy;
      const f = Math.max(0, Math.min(1, u / len)), end = u - f * len;
      const d2 = across * across + end * end;
      if (d2 >= best) continue;
      const dist = Math.sqrt(d2), extra = dist - (across < 0 ? right : left);
      const spur = a.spur ?? b.spur, width = a.shoulder + f * (b.shoulder - a.shoulder);
      if (extra >= width && !((a.verge || b.verge) && dist < 8) && !(spur && spur * across > 0 && dist < Math.abs(spur))) continue;
      best = d2; nearest = seg; t = f; v = across; offset = extra; shoulder = width;
    }
    if (!nearest) return h;
    const { a, b, seam } = nearest, spur = a.spur ?? b.spur, dist = Math.sqrt(best);
    const weight = (a.weight + t * (b.weight - a.weight)) * ease(1 - offset / shoulder);
    const target = a.h + t * (b.h - a.h) - ref + v * (a.slope + t * (b.slope - a.slope));
    let goal = target;
    const bend = (a.bend ?? 0) * (1 - t) + (b.bend ?? 0) * t;
    if (bend) {
      let total = 0, sum = 0;
      for (let j = Math.max(0, nearest.i - 16); j <= Math.min(nearest.i + 16, nearest.line.length - 1); j++) {
        const p = nearest.line[j], d2 = (p.x - x) ** 2 + (p.y - y) ** 2;
        const w = Math.exp(-d2 / 28);
        total += w;
        sum += w * (p.h - ref);
      }
      goal += bend * (sum / total - goal);
    }
    if (edge < 14 && seam) {
      const ex = edge === x - x0 ? x0 : edge === x1 - x ? x1 : x;
      const ey = edge === y - y0 ? y0 : edge === y1 - y ? y1 : y;
      const anchor = raw(ex, ey, side);
      if (Number.isFinite(anchor)) goal += (anchor - target) * (1 - ease(edge / 14));
    }
    const width = spur && spur * v > 0 && h > goal ? Math.abs(spur) - dist : 1.2 - offset;
    const kerb = ((a.kerb ?? 0) * (1 - t) + (b.kerb ?? 0) * t) * ease(width / 1.1);
    const fill = kerb * ease(edge / 2);
    const bank = (a.verge ?? 0) * (1 - t) + (b.verge ?? 0) * t;
    const downhill = (a.downhill ?? 0) * (1 - t) + (b.downhill ?? 0) * t;
    const sideWeight = ease(Math.sign(bank) * v);
    const uphill = Math.abs(bank) * sideWeight * ease((8 - dist) / 4);
    const verge = ease(edge / 4) * (uphill + downhill * (1 - sideWeight) * ease((8 - dist) / 2.5));
    const blend = Math.max(verge, fill, weight * (seam ? 1 : ease((edge - 3) / 20)));
    return h + (goal - h) * blend;
  };
}

// Two independently simplified meshes can disagree at their edge.
// The original height lattice supplies a common anchor. Only extend
// it into the tile when a full-width hollow separates that anchor
// from a sound continuation. Keep other levels and crossings intact.
export interface RoadJoint {
  x: number; y: number; dx: number; dy: number; half: number; z: number; slope: number; length: number;
}
export function roadJoints(tile: Roads, box: Bounds, raw: Read, lattice: Read, ref: number) {
  const result: RoadJoint[] = [];
  const occupied = onPolygons([...(tile.terraces ?? []), ...(tile.structures ?? [])].flatMap(t => t.polys ?? []));
  for (const e of tile.drive ?? []) {
    if (!e.width || e.width < 6 || e.width > 12 || e.level || e.levels || e.bridge || e.tunnel) continue;
    const half = e.width / 2;
    for (let j = 1; j < e.pts.length; j++) for (let k = 0; k < 4; k++) {
      const axis = k % 2, sign = k < 2 ? 1 : -1;
      let a = e.pts[j - 1], b = e.pts[j];
      if ((a[axis] - b[axis]) * sign > 0) [a, b] = [b, a];
      if ((a[axis] - box[k]) * sign >= 0 || (b[axis] - box[k]) * sign < 4) continue;
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]), dx = (b[0] - a[0]) / len, dy = (b[1] - a[1]) / len;
      const normal = axis ? dy : dx;
      if (Math.abs(normal) < .84) continue;
      const t = (box[k] - a[axis]) / normal;
      const x = axis ? a[0] + dx * t : box[k], y = axis ? box[k] : a[1] + dy * t;
      if (Math.min((axis ? x : y) - box[1 - axis], box[3 - axis] - (axis ? x : y)) < 24 ||
        result.some(p => Math.hypot(x - p.x, y - p.y) < 1)) continue;
      const z = lattice(x, y);
      const at = (s: number, v = 0) => raw(x + dx * s - dy * v, y + dy * s + dx * v);
      const hollow = z - at(1);
      const shallow = hollow > .35 && hollow < .7 && Math.abs(z - at(6)) < .12 && at(6) > at(1) + .3 &&
        Math.abs(z - at(12)) < .25 && Math.abs(lattice(x + dx, y + dy) - z) < .1;
      if (!shallow && !(Math.max(z - raw(x, y), lattice(x + 4 * dx, y + 4 * dy) - at(4)) > .55)) continue;
      const length = Math.abs(at(12) - z) < .7 ? 12 : 24;
      const slope = (at(length) - z) / length;
      // A lower continuation may be a genuine descent on both tiles.
      // Lifting just this half would turn a continuous slope into a step.
      if (!(at(length) >= z - (shallow ? .25 : .15) && slope < .18 && Math.abs(at(length) - lattice(x + dx * length, y + dy * length)) < .45)) continue;
      const along = (u: number) => [x + dx * u, y + dy * u] as Point2;
      if (![4, length].every(s => e.pts.some((q, i) => i && segDist(...along(s), e.pts[i - 1], q) < .9))) continue;
      const obstacles = [...(tile.rails ?? []), ...(tile.drive ?? []).filter(w => w !== e && !(w.u === e.v && w.v === e.u))];
      let safe = true;
      for (let s = 0; s <= length && safe; s += 2) {
        const [u, v] = along(s);
        if (obstacles.some(w => w.pts.some((q, i) => i && segDist(u, v, w.pts[i - 1], q) < half + (w.width ?? 3) / 2 + 1))) safe = false;
        if (occupied(u, v)) safe = false;
        if (s < 2) continue;
        for (const d of [1 - half, 0, half - 1]) {
          const gap = z + slope * s - at(s, d);
          if (occupied(u - dy * d, v + dx * d) || !(gap > -.65 && gap < 2 && (s < length || Math.abs(gap) < .4))) safe = false;
        }
      }
      if (safe) result.push({ x, y, dx, dy, half, z: z + ref, slope, length });
    }
  }
  return result.length ? result : undefined;
}

// Narrow ridges can survive the broad terrain fit, especially where a
// bank meets only one tyre line. Use the centre of the carriageway as a
// longitudinal reference and blend overlapping sections at bends.
export interface RoadSection {
  x: number; y: number; dx: number; dy: number; left: number; right: number;
  z: number; slope: number; grade: number; rough: boolean; bankRise?: number; steady?: boolean; underpass?: boolean; dip?: boolean; shoulder?: boolean; rail?: boolean; crossing?: boolean; chord?: boolean; shared?: boolean;
}

export function roadSections(tile: Roads, box: Bounds, read: Read, ref: number, lattice?: Read) {
  const sections: RoadSection[] = [], seen = new Set<string>();
  const [x0, y0, x1, y1] = box;
  // Where bare earth slopes across a track, the two rails still share
  // a bed. Fit the centre along the line, keeping separate decks intact.
  const tracks = (tile.rails ?? []).filter(t => t.kind === 'rail' && !t.bridge && !t.tunnel && !t.level);
  const roads = (tile.drive ?? []).filter(e => e.id && e.width && !e.level && !e.bridge && !e.tunnel && !e.levels);
  for (const track of tracks) {
    const { out } = stations(track.pts, box);
    // Keep multi-track yards out of the fit unless there is a crossing.
    if (tracks.length !== 2 && !out.some((p,i) => i % 2 === 0 && roads.some(e => e.pts.some((q,j) =>
      j && segDist(p.x,p.y,e.pts[j-1],q) < 3 &&
      Math.abs(p.dx*(q[0]-e.pts[j-1][0])+p.dy*(q[1]-e.pts[j-1][1])) <
        .5*Math.hypot(q[0]-e.pts[j-1][0],q[1]-e.pts[j-1][1]))))) continue;
    const line = out.filter(p => Math.min(p.x-x0, p.y-y0, x1-p.x, y1-p.y) > 0)
      .map(p => ({ ...p, z: read(p.x,p.y) + ref }));
    for (let i = 0; i < line.length; i += 2) {
      const {x,y,dx,dy,s,z} = line[i];
      const a = line[Math.max(0,i-6)], b = line[Math.min(line.length-1,i+6)];
      if (b.s-a.s < 4 || b.s-a.s > 12 || Math.abs(b.z-a.z) > .085*(b.s-a.s)) continue;
      const side = (t: number) => read(x-dy*t,y+dx*t) + ref - z;
      const tilt = Math.abs(side(1.6)-side(-1.6));
      if (!(tilt > .25 && tilt < 2)) continue;
      const grade = clamp((b.z-a.z)/(b.s-a.s), .035);
      const target = a.z + (b.z-a.z)*(s-a.s)/(b.s-a.s);
      if (Math.abs(target-z) > .55) continue;
      sections.push({x,y,dx,dy,z:target,grade,slope:0,left:1.9,right:1.9,rough:true,rail:true});
    }
  }
  // Parallel lines normally share one formation. A different height
  // on each would put the same hillside back between their sleepers.
  const beds = sections.map(p => {
    let z = p.z, weight = 1;
    for (const q of sections) {
      const along = (q.x-p.x)*p.dx + (q.y-p.y)*p.dy;
      const gap = Math.abs((q.y-p.y)*p.dx - (q.x-p.x)*p.dy);
      if (Math.abs(along) > 2 || gap < 3 || gap > 6 || Math.abs(q.z-p.z) > 1.65 ||
        Math.abs(p.dx*q.dx + p.dy*q.dy) < .96) continue;
      const w = 1-Math.abs(along)/2;
      z += w*(q.z-along*p.grade);
      weight += w;
    }
    return z/weight;
  });
  sections.forEach((p,i) => {
    let z = 0, total = 0;
    for (const [j,q] of sections.entries()) {
      const along = (q.x-p.x)*p.dx + (q.y-p.y)*p.dy;
      const gap = Math.abs((q.y-p.y)*p.dx - (q.x-p.x)*p.dy);
      if (Math.abs(along) > 12 || gap > 6 || Math.abs(beds[j]-beds[i]) > 1 || Math.abs(p.dx*q.dx + p.dy*q.dy) < .96) continue;
      const w = Math.exp(-along*along/48);
      total += w;
      z += w*beds[j];
    }
    p.z = z/total;
  });
  const rails = sections.splice(0);
  // Continue across adjoining tiles where a sustained hillside runs
  // through a pair of tracks. Stay clear of parallel roads.
  const active = new Set<RoadSection>();
  const paired = tracks.length !== 2 ? [] : rails.filter((p,i) => Math.abs(p.z-beds[i]) < .4 && rails.some(q => {
    const gap = Math.abs((q.y-p.y)*p.dx - (q.x-p.x)*p.dy);
    return gap > 3 && gap < 6 && Math.hypot(p.x-q.x,p.y-q.y) < 6 &&
      Math.abs(p.dx*q.dx+p.dy*q.dy) > .98 && Math.abs(q.z-p.z) < .35;
  }));
  if (paired.length > 32) for (const p of paired) {
    if (!(tile.drive ?? []).some(e => !e.bridge && !e.tunnel && e.pts.some((q,i) =>
      i && segDist(p.x,p.y,e.pts[i-1],q) < 10 + (e.width ?? 0)/2))) active.add(p);
  }
  for (const e of tile.drive ?? []) {
    if (!e.id || !e.width || e.width < 3 || e.width > 16 || e.level || e.bridge || e.tunnel) continue;
    const key = [e.u, e.v].sort().join('>') + '>' + e.id.split('>')[2];
    if (seen.has(key)) continue;
    seen.add(key);
    const half = e.width / 2, left = Math.min(e.kerb?.[1] ?? half, half), right = Math.min(e.kerb?.[0] ?? half, half);
    const { out, length } = stations(e.pts, box);
    if (length < 12) continue;
    // A wide carriageway crossing the tile edge can inherit the bank's
    // full crossfall there. Both tiles have the same way and edge samples.
    // Use only those shared inputs so the two sides meet at the same grade.
    if (e.oneway && half >= 5 && (e.hw === 'trunk' || e.hw === 'motorway') && !e.levels) {
      for (let i=1; i<e.pts.length; i++) {
        const [a,b] = e.pts[i-1], [u,v] = e.pts[i];
        const len = Math.hypot(u-a,v-b);
        if (len < 10) continue;
        const acrossX = Math.abs(u-a) > .95*len;
        if (!acrossX && Math.abs(v-b) <= .95*len) continue;
        for (const edge of acrossX ? [x0,x1] : [y0,y1]) {
          const f = acrossX ? (edge-a)/(u-a) : (edge-b)/(v-b);
          if (Math.min(f,1-f)*len < 4) continue;
          const x = acrossX ? edge : a+(u-a)*f, y = acrossX ? b+(v-b)*f : edge;
          if ((acrossX ? Math.min(y-y0,y1-y) : Math.min(x-x0,x1-x)) < 14) continue;
          const dx = acrossX ? Math.sign(u-a) : 0, dy = acrossX ? 0 : Math.sign(v-b);
          const z = read(x,y), l = read(x-3*dy,y+3*dx), r = read(x+3*dy,y-3*dx);
          if (!(Math.abs(l-r) > .6 && Math.abs(l-r) < 1.5 && Math.abs(l+r-2*z) < .1)) continue;
          sections.push({x,y,dx,dy,z:z+ref,slope:Math.sign(l-r)*.015,grade:0,rough:true,shared:true,
            left:Math.max(half,Math.min(11,e.kerb?.[1] ?? half)),
            right:Math.max(half,Math.min(11,e.kerb?.[0] ?? half))});
        }
      }
    }
    const profile = out.map(({ x, y, dx, dy, s }) => {
      const at = (o: number) => {
        const a = x - dy * o, b = y + dx * o;
        return a < x0 || a > x1 || b < y0 || b > y1 ? NaN : read(a, b) + ref;
      };
      if (lattice && s > 3 && length - s > 3 && !e.levels) {
        const vertical = Math.abs(dx) < .42;
        const sign = vertical ? (x - x0 < x1 - x ? 1 : -1) : (y - y0 < y1 - y ? 1 : -1);
        const edge = vertical ? (sign > 0 ? x0 : x1) : (sign > 0 ? y0 : y1);
        const dist = sign * ((vertical ? x : y) - edge);
        if ((vertical || Math.abs(dy) < .42) && dist > -half && dist < half + 4 &&
          (vertical ? Math.min(y - y0, y1 - y) : Math.min(x - x0, x1 - x)) > 8) {
          const across = (d: number): Point2 => vertical ? [edge + d * sign, y] : [x, edge + d * sign];
          const start = Math.max(0, dist - half + .6), end = Math.max(2, dist + half - .6);
          const slope = (read(...across(end)) - read(...across(start))) / (end - start);
          const flat = (lattice(...across(end)) - lattice(...across(start))) / (end - start);
          if (Math.abs(flat) < .075 && Math.abs(slope) > .12 && Math.abs(slope) < .32) {
            const grade = (lattice(x + dx, y + dy) - lattice(x - dx, y - dy)) / 2;
            if (Number.isFinite(grade)) sections.push({ x, y, dx, dy, z: read(...across(Math.max(0, dist))) + ref,
              grade, slope: 0, left, right, rough: true, steady: true });
          }
        }
      }
      const l = at(left - .65), r = at(.65 - right), z = at(0);
      // A smooth lane can still have a corrugated kerb where a hillside
      // starts just inside the road edge. Continue its crossfall over the stones.
      if (e.hw === 'residential' && !e.levels && s > 3 && length - s > 3 && half >= 2.4 &&
        Math.abs(l-r) < .24 && Math.abs(z-(l+r)/2) < .09 && s % 2 === 0) {
        const rise = Math.max(Math.abs(at(left+.3)-l),Math.abs(at(-right-.3)-r));
        const grade = (read(x+dx,y+dy)-read(x-dx,y-dy))/2;
        if (rise > .12 && rise < 1.4 && Math.abs(grade) < .25)
          sections.push({x,y,dx,dy,z,grade,slope:clamp((l-r)/(left+right-1.3), .04),left,right,rough:true,shoulder:true});
      }
      const slope = (l - r) / (left + right - 1.3);
      return { x, y, dx, dy, s, l, r, z, slope };
    });
    // A trench across a bend, or a short ridge on a continuous
    // descent, can evade the two-metre roughness check. Compare the
    // centre with both approaches. Keep genuine crests and valleys.
    if (!e.levels && half >= 3 && !e.oneway) {
      for (let i = 7; i + 7 < profile.length; i++) {
        const a = profile[i-7], b = profile[i+7], p = profile[i];
        if (b.s-a.s !== 14) continue;
        const grade = (b.z-a.z)/14, mid = (a.z+b.z)/2;
        if (!(Math.abs(grade) > .025 && Math.abs(grade) < .1)) continue;
        const trench = mid-p.z > .45 && mid-p.z < 1.2 && Math.max(p.l,p.r) < mid-.12 &&
          a.dx*b.dx + a.dy*b.dy < .92;
        const ridge = p.z-mid > .18 && p.z-mid < .45 && Math.abs(p.l-p.r) < .25 &&
          (profile[i-4].z-p.z)*(profile[i+4].z-p.z) < 0;
        if (!trench && !ridge) continue;
        const before = (profile[i-5].z-a.z)/2, after = (b.z-profile[i+5].z)/2;
        if (!(before*grade > 0 && after*grade > 0 && Math.max(Math.abs(before),Math.abs(after)) < (trench ? .23 : .12))) continue;
        const slope = clamp(Number.isFinite(a.slope+b.slope) ? (a.slope+b.slope)/2 : p.slope,.035);
        if (!Number.isFinite(slope)) continue;
        for (let j = -4; j <= 4; j++) {
          const {x,y,dx,dy} = profile[i+j];
          sections.push({x,y,dx,dy,left,right,z:mid+j*grade,grade,slope,rough:true,chord:true});
        }
        i += 10;
      }
    }
    if (rails.length && !e.levels) {
      // Carry the shared rail grade onto the road with a vertical curve.
      // Using a narrow blend here makes a step on a steep approach.
      const crossings = rails.filter(r => e.pts.some((q,i) => i &&
        segDist(r.x,r.y,e.pts[i-1],q) < 1.3));
      const hits = profile.filter(p => crossings.some(r => Math.hypot(p.x-r.x,p.y-r.y) < 1.5 &&
        Math.abs(p.dx*r.dx+p.dy*r.dy) < .45 && Math.abs(p.z-r.z) < 1.6));
      if (hits.length && hits.at(-1)!.s - hits[0].s < 10) {
        const mid = (hits[0].s + hits.at(-1)!.s)/2;
        for (const r of rails) if (hits.some(p => Math.hypot(p.x-r.x,p.y-r.y) < 70 &&
          Math.abs(p.dx*r.dx+p.dy*r.dy) < .55)) active.add(r);
        const near = crossings.filter(r => hits.some(p => Math.hypot(p.x-r.x,p.y-r.y) < 1.5));
        const centre = near.reduce((sum,p) => sum+p.z,0)/near.length;
        const zAt = (s: number) => {
          const d = s-mid;
          const q = profile[Math.max(0,Math.min(profile.length-1,Math.round(s-profile[0].s)))];
          return centre + (q.z-centre)*(.36 + .64*ease(Math.abs(d)/26));
        };
        for (const p of profile) if (Math.abs(p.s-mid) <= 26 && Number.isFinite(p.z)) {
          const z = zAt(p.s), grade = (zAt(p.s+2)-zAt(p.s-2))/4;
          if (Number.isFinite(grade+z)) sections.push({...p,z,grade,slope:0,left,right,rough:true,crossing:true});
        }
      }
    }
    if (lattice && !e.levels) {
      // A low pocket between two nearly level approaches can affect
      // both tyre lines equally. Check for an independent, uninterrupted
      // profile, or for a sharp trough across the entire carriageway.
      for (let i = 9; i + 9 < profile.length; i++) {
        const p = profile[i], a = profile[i - 9], b = profile[i + 9];
        if (b.s - a.s !== 18 || !(Math.min(a.z, b.z) - p.z > .55 && Math.abs(a.z - b.z) < .7)) continue;
        const z = (a.z + b.z) / 2, grade = (b.z - a.z) / 18;
        if (!(z - p.z < 2.5 && Math.max(p.l, p.r) < z - .3)) continue;
        const supports = (d: number) => {
          const q = profile[i + d];
          return Math.abs(lattice(q.x, q.y) + ref - z - grade * d) < .4;
        };
        if (![-8, 0, 8].every(supports)) {
          if (!(z - p.z > 1.4 && i >= 16 && i + 16 < profile.length &&
            Math.abs(profile[i - 16].z - a.z) < .4 && Math.abs(profile[i + 16].z - b.z) < .4 &&
            Math.abs(p.l - p.r) < .25 && !tile.rails?.length)) continue;
        }
        for (let d = -5; d <= 5; d++) {
          const q = profile[i + d];
          sections.push({ ...q, left, right, z: z + d * grade, slope: 0, grade, rough: false, dip: true });
        }
        i += 9;
      }
    }
    // Where a simplified mesh has climbed onto a crossing deck, the
    // original lattice can still carry the lower road from end to end.
    if (lattice && tile.structures?.length && !e.levels && e.pts.length === 2 && length > 30 && length < 80 &&
      profile.every(p => Math.min(p.x - x0, p.y - y0, x1 - p.x, y1 - p.y) > half + 3)) {
      const first = profile[0], last = profile.at(-1)!;
      const low = lattice(first.x, first.y) + ref, high = lattice(last.x, last.y) + ref;
      const grade = (high - low) / last.s;
      const on = onPolygons(tile.structures.flatMap(d => d.kind === 'bridge' ? d.polys ?? [] : []));
      const delta = (p: typeof first) => p.z - low - p.s * grade;
      if (Math.abs(grade) < .085 && Math.abs(delta(first)) < 1 && Math.abs(delta(last)) < 1 &&
          profile.every(p => Math.abs(lattice(p.x, p.y) + ref - low - grade * p.s) < .45) &&
          profile.filter(p => delta(p) > 2.5 && on(p.x, p.y)).length > 8) {
        for (const p of profile) if (p.s >= 5 && p.s <= length - 5)
          sections.push({ ...p, left, right, z: low + grade * p.s, slope: 0, grade, rough: false, underpass: true });
        continue;
      }
    }
    for (let i = 2; i < profile.length - 2; i++) {
      const { x, y, dx, dy, s, l, r, z, slope } = profile[i];
      if (!Number.isFinite(z) || Math.min(s, length - s) < 3) continue;
      if (e.levels?.some(([from, level], j, all) => level && s > from - 4 && s < (all[j + 1]?.[0] ?? length) + 4)) continue;
      const prev = profile[i - 2], next = profile[i + 2];
      const wave = (v: number, a: number, b: number) => Math.abs(v - (a + b) / 2) > .19;
      if (next.s - prev.s !== 4) continue;
      const rough = wave(z, prev.z, next.z) || wave(l, prev.l, next.l) || wave(r, prev.r, next.r);
      if (!rough && !(Math.abs(slope) > .135 || Math.abs(next.slope - prev.slope) > .11)) continue;
      let total = 0, sum = 0, along = 0, squared = 0, rise = 0;
      for (let j = Math.max(0, i - 5); j <= Math.min(profile.length - 1, i + 5); j++) {
        const p = profile[j], d = p.s - s;
        if (!Number.isFinite(p.z) || Math.abs(d) > 5 || Math.abs(p.z - z) > 2) continue;
        const w = Math.exp(-d * d / 10);
        total += w;
        sum += w * p.z;
        along += w * d;
        squared += w * d * d;
        rise += w * d * p.z;
      }
      const grade = (rise * total - along * sum) / (squared * total - along * along);
      if (!(Math.abs(grade) < .35) || total < 2) continue;
      const target = (sum - grade * along) / total;
      const cross = Number.isFinite(slope) ? clamp(slope, .04) : 0;
      const steady = Math.abs(slope) > .195 && prev.slope * slope > .035 && next.slope * slope > .035 && Math.abs(next.z + prev.z - 2 * z) < .1;
      sections.push({ x, y, dx, dy, z: target, grade, slope: cross, left, right, rough, steady });
    }
  }
  sections.push(...active, ...lawnSections(tile, box, read, ref));
  return sections.length ? sections : undefined;
}

export function withRoadSections(raw: Read, sections: RoadSection[] | undefined, box: Bounds, ref: number): Read {
  if (!sections) return raw;
  const cells = new Map<number, RoadSection[]>(), cell = (x: number) => Math.floor(x / 8);
  for (const p of sections) {
    if (p.bankRise === 0) continue; // Level pavement only needs trunk clearance.
    // Pavement coverage extends only to the left of the surveyed edge.
    const mid = p.bankRise ? (p.left + 2.5) / 2 : 0;
    const x = p.x - mid * p.dy, y = p.y + mid * p.dx;
    const radius = mid ? Math.hypot(mid, 3) : Math.max(p.left, p.right) + (p.rail ? 11 : 7);
    for (let i = cell(x - radius); i <= cell(x + radius); i++) for (let j = cell(y - radius); j <= cell(y + radius); j++) {
      const k = i * 65536 + j;
      if (!cells.has(k)) cells.set(k, []);
      cells.get(k)!.push(p);
    }
  }
  return (x, y, side = false) => {
    const h = raw(x, y, side);
    const list = cells.get(cell(x) * 65536 + cell(y));
    if (!list || side === true || side === WATER) return h;
    const edge = Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y);
    let xx = 0, xy = 0;
    let correction = 0, weights = 0, peak = 0, road = 0, count = 0, share = 0;
    let total = 0, sum = 0, blend = 0, cut = 0, fill = 0, amount = 0;
    for (const p of list) {
      const u = x - p.x, v = y - p.y, d = u * p.dx + v * p.dy;
      if (Math.abs(d) >= 6) continue;
      const offset = v * p.dx - u * p.dy, extra = Math.max(offset - p.left, -offset - p.right);
      if (extra >= (p.rail ? 10 : 2.5)) continue;
      const delta = p.z - ref + d * p.grade + offset * p.slope - h;
      if (p.bankRise) {
        if (side || offset <= 0 || Math.abs(d) >= 3) continue;
        const strength = ease(offset / .7) * ease((2.5 - extra) / 2.2) * ease(edge / 3)
          * ease((3 - Math.abs(d)) / 2) * ease((1.6 - Math.abs(delta)) / .6);
        const w = strength * Math.exp(-d*d/3);
        correction += delta * w;
        weights += w;
        peak = Math.max(peak, strength);
        continue;
      }
      if (p.shared) {
        // The two halves of a bridge pad can carry different terrace
        // labels. Align both near the road, leaving the level below alone.
        const w = ease((6-Math.abs(d))/5)*ease((2.5-extra)/2.5)*ease((2.5-Math.abs(delta))/.8);
        if (w) return h + delta*w;
        continue;
      }
      if (p.chord) {
        const weight = Math.exp(-d*d/6);
        road += delta*weight;
        count += weight;
        share = Math.max(share, ease((2.5-extra)/2.5)*ease(edge)*ease((6-Math.abs(d))/5)*ease((1.6-Math.abs(delta))/.6));
        continue;
      }
      if (p.crossing) {
        const weight = Math.exp(-d*d/8);
        road += delta*weight;
        count += weight;
        share = Math.max(share,ease((2.5-extra)/2)*ease(edge/3)*ease((6-Math.abs(d))/5));
        continue;
      }
      if (p.shoulder || p.rail) {
        if (side || Math.abs(d) >= 4) continue;
        const across = p.rail ? ease((10-extra)/10) : ease((extra+1.1)/.7)*ease((1.6-extra)/1.15);
        const strength = across * ease((4-Math.abs(d))/2.8) * ease(edge/3) * (p.rail ? ease((4-Math.abs(delta))/1.2) : ease((1.8-Math.abs(delta))/.65));
        const w = strength * Math.exp(-d*d/5 - (p.rail ? .35 * Math.max(0,extra) : 0));
        correction += delta*w;
        weights += w;
        peak = Math.max(peak,strength);
        continue;
      }
      if (p.dip) {
        fill = Math.max(fill, delta * ease((6 - Math.abs(d)) / 5) * ease((2.5 - extra) / 2.5) * ease(edge / 3) * ease((3 - delta) / .7));
        continue;
      }
      if (p.underpass) {
        cut = Math.min(cut, delta * ease((6 - Math.abs(d)) / 5) * ease((2.5 - extra) / 2.5));
        continue;
      }
      // Prefer the road inside its own kerbs. Two neighbouring branches
      // can run almost parallel while climbing in opposite directions.
      const taper = p.rough ? ease(edge / 1.5) : ease((edge - 4) / 24);
      const strength = taper * ease((6 - Math.abs(d)) / 5) * ease((2.5 - extra) / 2.8) * ease((1.8 - Math.abs(delta)) / 1.2);
      const weight = strength * Math.exp(-d * d / 6 - .8 * extra);
      // Doubling the angle gives both traffic directions the same axis.
      // Conflicting axes at a crossing reduce the final correction.
      xx += weight * (p.dx * p.dx - p.dy * p.dy);
      xy += weight * 2 * p.dx * p.dy;
      amount += weight * (p.steady && (p.rough || Math.abs(p.grade) < .19) ? .75 : p.rough && Math.abs(p.grade) < .1 ? .6 : .43);
      sum += delta * weight;
      total += weight;
      blend = Math.max(blend, strength);
    }
    if (fill > 0) return h + fill * .65;
    if (cut < 0) return h + cut;
    if (count && !side) return h + share * road / count + (weights ? (1-share)*peak*correction/weights : 0);
    if (weights) return h + peak * correction / weights;
    if (!total) return h;
    const agreement = Math.hypot(xx, xy) / total;
    return h + (.4 + .6 * agreement) * amount / total * blend * .44 * Math.tanh(sum / total / .44);
  };
}
