import { fitStairs, stairLinks, withStairs, type StairFit } from './map/stairFit.ts';
import type { SurveyedStair } from './map/stairs.ts';
import { withMagistrala, type RoadGrade as StreetGrade } from './magistrala.ts';
import { railBed, railEnds, withRailBed } from './map/railBed.ts';
import { dividedSlabs, jointHeight, type Joint, tramJoints, tramJointHeight, type TramJoint } from './map/deckJoints.ts';
// Recover roadside walls from the tile's ground mesh, before the game and
// the workers sample it. The input files stay untouched. Heights in a fit
// are absolute so every consumer can choose its own zero (ref).
import { vinohradyCutting, withVinohradyCutting } from './map/vinohradyCutting.ts';
import { tinGrid, tinNearSteps, type TinMesh } from './tin.ts';
import { segCross, onPolygons, type Point2 } from './map/geo.ts';
import { offsetLine, segDist } from './network.ts';
import {
  type Flyover, flyoverWall, flyover, ringPlane, flyoverHeight, deckEdges, recoverDeck, approachHeight, type ApproachPair, bridgePortals, overlappingRamps, sunkenJoins, motorwayClearance, tunnelTurns, shortBridges, bridgeShoulders, deckLandings, dividedLandings, landingHeight, type Landing,
  openCuttings, boxPasses, boxWalls, boxHeight, type BoxPass, railCrossings, underpassSeams, seamHeight, seamWalls, type Underpass,
} from './deck-approach.ts';
import { roadSections, withRoadSections, type RoadSection, roadJoints, type RoadJoint, roadGrade, withRoadGrade, type RoadGrade } from './road-grade.ts';
import { WATER, heightSampler, withRamps, type Ramp, type Terrace } from './terrain.ts';

// A two-metre chord can miss a steep bank by metres. Mark the cells where
// the drape needs a closer look. Compare heights on the triangle's own side
// so a step across two flat terraces alone never triggers refinement.
const CELL = 2;
export function steepGround(m: TinMesh, grade?: RoadGrade) {
  const { coords: p, tri, height, first, side, labels, box: [x0, y0, x1, y1] } = m;
  const cols = Math.ceil((x1 - x0) / CELL), rows = Math.ceil((y1 - y0) / CELL);
  let cells: Uint8Array | undefined;
  const h = (v: number, label: number) => {
    for (let k = first[v]; k < first[v + 1]; k++) if (side[k] === label) return height[k];
    return height[first[v]];
  };
  for (let i = 0; i < tri.length; i += 3) {
    const a = tri[i], b = tri[i + 1], c = tri[i + 2], s = labels[i / 3];
    const ha = h(a, s), hb = h(b, s), hc = h(c, s);
    if (Math.max(ha, hb, hc) - Math.min(ha, hb, hc) < .5) continue;
    const ax = p[2 * a], ay = p[2 * a + 1], bx = p[2 * b], by = p[2 * b + 1], cx = p[2 * c], cy = p[2 * c + 1];
    const dx = (hb - ha) * (cy - ay) - (hc - ha) * (by - ay), dy = (hc - ha) * (bx - ax) - (hb - ha) * (cx - ax);
    const det = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay);
    if (dx * dx + dy * dy < .75 ** 2 * det * det) continue;
    cells ??= new Uint8Array(cols * rows);
    const left = Math.max(0, Math.floor(Math.min(ax, bx, cx) / CELL)), right = Math.min(cols - 1, Math.floor(Math.max(ax, bx, cx) / CELL));
    const low = Math.max(0, Math.floor(Math.min(ay, by, cy) / CELL)), high = Math.min(rows - 1, Math.floor(Math.max(ay, by, cy) / CELL));
    for (let j = low; j <= high; j++) for (let k = left; k <= right; k++) cells[j * cols + k] = 1;
  }
  // The fitted shoulder can bend away from a flat input triangle.
  // Ask the renderer to test these edges against the corrected ground.
  for (const { line, left, right } of grade?.strips ?? []) {
    for (const p of line) {
      if (p.weight < .25) continue;
      cells ??= new Uint8Array(cols * rows);
      const r = Math.max(left, right) + p.shoulder + 1;
      const lo = Math.max(0, Math.floor((p.x - x0 - r) / CELL));
      const hi = Math.min(cols - 1, Math.floor((p.x - x0 + r) / CELL));
      const bottom = Math.max(0, Math.floor((p.y - y0 - r) / CELL));
      const top = Math.min(rows - 1, Math.floor((p.y - y0 + r) / CELL));
      if (lo > hi) continue;
      for (let j = bottom; j <= top; j++) cells.fill(1, j * cols + lo, j * cols + hi + 1);
    }
  }
  // The fit moves the bend from the path into the lawn. Mark that strip
  // separately so grass and the base layer both follow the new slope.
  for (const p of m.fit?.sections ?? []) {
    if (!p.bankRise || p.bankRise < .15) continue;
    const i = Math.floor((p.x - p.dy * (p.left + 1) - x0) / CELL);
    const j = Math.floor((p.y + p.dx * (p.left + 1) - y0) / CELL);
    cells ??= new Uint8Array(cols * rows);
    for (let row = Math.max(0, j - 1); row <= Math.min(rows - 1, j + 1); row++) {
      if (i >= -1 && i <= cols) cells.fill(2, row * cols + Math.max(0, i - 1), row * cols + Math.min(cols, i + 2));
    }
  }
  if (!cells) return null;
  const near = (x: number, y: number, minimum = 1) => {
    const i = Math.floor((x - x0) / CELL), j = Math.floor((y - y0) / CELL);
    return i >= 0 && j >= 0 && i < cols && j < rows && cells[j * cols + i] >= minimum;
  };
  return { near, cells, cols };
}

type Read = (x: number, y: number, side?: number | boolean) => number;

// The first metres of a tunnel floor are exposed. A park mapped above
// the bore often reaches the road here. Keep plants and soft footing on
// the actual roof, away from the exposed asphalt below the headwall.
export function tunnelApron(caps: TerrainFit['tunnelCaps'], x: number, y: number, height: Read) {
  if (!caps) return false;
  for (const { start, end, half, floor, deck, merged } of caps) {
    // A deck normally has its own surface. At a merged opening the
    // short ground connectors between the lanes also meet the floor.
    if (!floor || (deck && !merged)) continue;
    const dx = end[0] - start[0], dy = end[1] - start[1], length = Math.hypot(dx, dy);
    if (length < .1) continue;
    const along = ((x - start[0]) * dx + (y - start[1]) * dy) / length;
    if (along < -3 || along > length) continue;
    if (Math.abs((x - start[0]) * dy - (y - start[1]) * dx) > half * length) continue;
    const h = floor[0] + (floor[1] - floor[0]) * along / length;
    if (Math.abs(height(x, y) - h) < .5) return true;
  }
  return false;
}
interface Way { kerb?: [number | null, number | null]; pts: Point2[]; hw?: string; kind?: string; u?: string; v?: string; width?: number; bridge?: boolean; tunnel?: boolean; level?: number; id?: string }
interface RoadCut {
  origin: Point2;
  forward: Point2;
  apron: number;
  slots: (Terrace & { start: number; end: number; left: number; right: number; mouth: number; slope: number })[];
}

interface Tile {
  fences?: import('./map/fences.ts').FenceTile['fences'];
  corridorWalls?: Station[][];
  corridorHalo?: Station[][];
  bankSlopes?: Station[][];
  quayWalks?: Ramp[];
  tunnelRoofs?: Ramp[];
  tunnelLandings?: Ramp[];
  corridorPaint?: { replaced: [string, string][]; lines: Point2[][]; arrowAxes?: Record<string, import('./laneMiddle.ts').Carriageway> };
  flights?: SurveyedStair[];
  stairFits?: StairFit[];
  stairHalo?: StairFit[]; // walking surface owned by another tile
  pathMargins?: [number, number, number, number][][]; // x, y, clearance, weight
  roadGrades?: StreetGrade[];
  railGradesV2?: StreetGrade[];
  roadCut?: RoadCut;
  tunnelCaps?: { level: number; start: Point2; end: Point2; half: number;
    deck?: number; tram?: boolean; merged?: boolean; crest?: number[]; continuations?: number[]; floor?: [number, number] }[];
  areas?: Record<string, Terrace['polys'] | undefined>;
  roads?: Record<string, Terrace['polys'] | undefined>;
  deckRails?: {level: number; pts: Point2[]; cut?: boolean}[];
  drive?: Way[]; walk?: Way[]; rails?: Way[]; terraces?: Terrace[];
  pathBridges?: { pts: Point2[]; ends: number[] }[];
  structures?: { kind: string; level?: number; ramps?: Ramp[]; polys?: Terrace['polys'] }[];
  walls?: { kind: string; pts: Point2[] }[];
}
interface Station {
  // Fraction of a surveyed waterside wall carried through the end blend.
  shelf?: number;
  // The upper shelf follows parallel cross sections through a bend.
  section?: boolean;
  cut?: Terrace['polys']; // tile-local outline on the first shared station
  abutment?: boolean; // surveyed crest includes the whole return under a bridge
  // Distance available on the lower bench before the next obstacle.
  foot?: number;
  // The pavement below can meet the old slope later than the rim.
  lowerBlend?: number;
  graded?: boolean;
  // Survey heights at metre intervals, from 3 m outside to 1 m inland.
  slope?: number[];
  forkTip?: boolean;
  x: number;
  y: number;
  lo: number;
  hi: number;
  joined?: boolean;
  back?: Point2;
  shoulder?: { label: number; grade: number; depth: number };
}
interface Banks { terrace: Terrace; runs: Station[][] }

// Surveyed wall brackets are near the wall in plan. Mount them on its
// face, looking out over the lower street, even if the survey point is
// a few centimetres behind the crest on the upper street.
export interface WallMount { x: number; y: number; z: number; angle: number }
export function bankMount(banks: Banks | undefined, x: number, y: number, ref: number) {
  if (!banks) return;
  let best = 1.25 ** 2, mount: WallMount | undefined;
  for (const run of banks.runs) for (let i = 1; i < run.length; i++) {
    const a = run[i - 1], b = run[i], dx = b.x - a.x, dy = b.y - a.y;
    if (Math.min(a.hi - a.lo, b.hi - b.lo) < 4.5) continue;
    if ((i === 1 && !a.joined) || (i === run.length - 1 && !b.joined)) continue;
    const t = ((x - a.x) * dx + (y - a.y) * dy) / (dx * dx + dy * dy);
    if (t < 0 || t > 1) continue;
    const u = a.x + dx * t, v = a.y + dy * t, d2 = (u - x) ** 2 + (v - y) ** 2;
    if (d2 >= best) continue;
    best = d2;
    mount = { x: u, y: v, z: a.lo + (b.lo - a.lo) * t - ref, angle: Math.atan2(-dx, dy) };
  }
  return mount;
}

const MAX_ASPHALT_RISE = 0.5;
const REACH = 1.6; // measured towards either side from the middle of the face
const RISE = 2;
const RUN = 9;

// Share the metre grid already used by the hill shading. Never infer a
// wall over a mapped breakline, even one too thin to hit a grid point.
export function bankGrid(mesh: TinMesh) {
  const [x0, , x1] = mesh.box, stride = Math.round(x1 - x0) + 1;
  return { stride, ...tinGrid(mesh, 0, 0, stride, stride, 1), near: tinNearSteps(mesh, stride, 1, .8) };
}

// The zero contour of height minus the local mid-height. The mid-height
// follows the grade along the street, unlike a fixed elevation contour.
// Work only in 1 m squares touched by a steep triangle, on plain ground.
function contours(mesh: TinMesh, steep: NonNullable<ReturnType<typeof steepGround>>, grid: ReturnType<typeof bankGrid>) {
  const [x0, y0, x1, y1] = mesh.box;
  const { stride, tri, h, near } = grid;
  const field = new Map<number, number>();
  const value = (id: number) => {
    const cached = field.get(id);
    if (cached !== undefined) return cached;
    let lo = h[id], hi = lo;
    scan: for (let j = -2; j <= 2; j++) for (let i = -2; i <= 2; i++) {
      const k = id + j * stride + i;
      if (near[k] || mesh.labels[tri[k]] !== 0) { lo = NaN; break scan; }
      lo = Math.min(lo, h[k]); hi = Math.max(hi, h[k]);
    }
    const v = hi - lo >= RISE ? h[id] - (lo + hi) / 2 : NaN;
    field.set(id, v);
    return v;
  };
  // The key of a crossing is the grid edge, shared between its two cells.
  const points = new Map<number, Point2>(), links = new Map<number, number[]>();
  const link = (a: number, b: number) => {
    if (!links.has(a)) links.set(a, []);
    links.get(a)!.push(b);
  };
  const { cells, cols } = steep;
  for (let k = 0; k < cells.length; k++) if (cells[k]) {
    const u = k % cols * CELL, v = Math.floor(k / cols) * CELL;
    for (let x = u; x < u + CELL; x++) for (let y = v; y < v + CELL; y++) {
      if (x < 3 || y < 3 || x + 4 > x1 - x0 || y + 4 > Math.min(stride - 1, y1 - y0)) continue;
      const p = y * stride + x;
      const z = h[p], w = h[p + 1], r = h[p + stride], s = h[p + stride + 1];
      if (Math.max(z, w, r, s) - Math.min(z, w, r, s) < .45) continue;
      const cut: number[] = [];
      const edge = (a: number, vertical: number) => {
        const b = a + (vertical ? stride : 1);
        const va = value(a), vb = value(b);
        if (!Number.isFinite(va + vb) || (va >= 0) === (vb >= 0)) return;
        const id = a * 2 + vertical, t = va / (va - vb);
        points.set(id, [x0 + a % stride + (vertical ? 0 : t), y0 + Math.floor(a / stride) + (vertical ? t : 0)]);
        cut.push(id);
      };
      edge(p, 0); edge(p, 1); edge(p + 1, 1); edge(p + stride, 0);
      if (cut.length === 2) { link(cut[0], cut[1]); link(cut[1], cut[0]); }
    }
  }
  const lines: Point2[][] = [];
  for (const [k, ends] of links) {
    if (ends.length !== 1) continue;
    const line: Point2[] = [];
    let q: number | undefined = k;
    while (q !== undefined) {
      line.push(points.get(q)!);
      const next: number | undefined = links.get(q)!.find(n => links.has(n));
      links.delete(q);
      q = next;
    }
    if (line.length >= RUN) lines.push(line);
  }
  return lines;
}

const distance = (a: Point2, b: Point2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
function resample(line: Point2[], limit = Infinity) {
  // Stations 1 m apart so the smoothing window is independent of the bearing.
  const points: Point2[] = [];
  let d = 0;
  for (let k = 1; k < line.length && points.length < limit; k++) {
    const a = line[k - 1], b = line[k], len = distance(a, b);
    for (; d < len && points.length < limit; d++) points.push([a[0] + (b[0] - a[0]) * d / len, a[1] + (b[1] - a[1]) * d / len]);
    d -= len;
  }
  return points.map(([x, y], i): Point2 => {
    const n = Math.min(3, i, points.length - 1 - i);
    for (let j = 1; j <= n; j++) { x += points[i - j][0] + points[i + j][0]; y += points[i - j][1] + points[i + j][1]; }
    return [x / (2 * n + 1), y / (2 * n + 1)];
  });
}

function normal(line: Point2[], i: number): Point2 {
  const a = line[Math.max(0, i - 1)], b = line[Math.min(line.length - 1, i + 1)], len = distance(a, b) || 1;
  return [(a[1] - b[1]) / len, (b[0] - a[0]) / len];
}

// Include the mouths of elevated paths. A foot or cycle deck can land on
// the high side of a cutting even when it has no routed walk on the ground.
function bridgeEnds(tile: Tile) {
  const ends = (tile.pathBridges ?? []).flatMap(w => w.ends.map(i => w.pts[i]));
  for (const w of [...(tile.walk ?? []), ...(tile.drive ?? [])]) {
    if (w.bridge && w.pts.length) ends.push(w.pts[0], w.pts.at(-1)!);
  }
  return ends;
}

function besideRoad(tile: Tile) {
  const landings = bridgeEnds(tile);
  const ways: { a: Point2; b: Point2; clear: number; road: boolean }[] = [];
  function add(lines: Way[], road: boolean) {
    for (const e of lines) {
      if (e.bridge || e.tunnel || e.level) continue;
      const clear = road ? Math.max(1.75, (e.width ?? 6) / 2 + .25) : 1.65;
      for (let i = 1; i < e.pts.length; i++) ways.push({ a: e.pts[i - 1], b: e.pts[i], clear, road });
    }
  }
  add(tile.drive ?? [], true); add(tile.walk ?? [], false); add(tile.rails ?? [], false);
  return (x: number, y: number, atWall = false) => {
    if (landings.some(([u, v]) => (x - u) ** 2 + (y - v) ** 2 < 5.5 ** 2)) return false;
    let near = false;
    for (const { a, b, clear, road } of ways) {
      const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((x - a[0]) * dx + (y - a[1]) * dy) / (dx * dx + dy * dy || 1)));
      const d2 = (x - a[0] - dx * t) ** 2 + (y - a[1] - dy * t) ** 2;
      const gap = atWall && road ? clear - .15 : clear;
      if (d2 < gap * gap) return false;
      if (road && d2 < 16 ** 2) near = true;
    }
    return near;
  };
}

// On a mapped wall a few consecutive survey vertices can have a single
// elevation copied to both sides, producing a V-shaped notch. Only bridge
// a short, straight gap between the same two dry terraces, at matching
// grades, with no route through it. Repair the local mesh once, before
// sampling it or passing it on to the tile workers.
export function repairWallGaps(mesh: TinMesh, tile: Tile, sample: Read, ref: number) {
  const { segs, coords, side, height, first, box: [x0, y0, x1, y1] } = mesh;
  // A synthetic flat pad can run uphill past a skew footbridge exit.
  // Change only its own side of the TIN. The opposite face remains
  // independent even at a vertex shared with the river or lower walk.
  for (const pad of tile.terraces ?? []) {
    if (!pad.pathGrade || pad.h === undefined) continue;
    const [x, y, dx, dy, deck, depth] = pad.pathGrade;
    for (let v = 0; v + 1 < first.length; v++) {
      const along = (x - x0 - coords[2*v])*dx + (y - y0 - coords[2*v+1])*dy;
      const t = Math.min(1, Math.max(0, along/depth));
      for (let i = first[v]; i < first[v+1]; i++) {
        if (side[i] === pad.label) height[i] = deck + (pad.h - deck)*t*t;
      }
    }
  }
  if (!tile.terraces?.length || !tile.drive?.length) return 0;
  const allowed = new Set(tile.terraces.filter(t => t.label > 1 && t.h === undefined).map(t => t.label));
  if (!allowed.size) return 0;
  allowed.add(0); // Plain ground can also be the foot of a tall cutting.
  const adjacent = new Map<number, number[]>();
  const add = (a: number, b: number) => {
    const list = adjacent.get(a);
    if (!list) adjacent.set(a, [b]);
    else if (!list.includes(b)) list.push(b);
  };
  for (let k = 0; k < segs.length; k += 4) {
    const a = segs[k], b = segs[k + 1], l = segs[k + 2], r = segs[k + 3];
    if (l === r || !allowed.has(l) || !allowed.has(r)) continue;
    if (first[a + 1] - first[a] !== 2 || first[b + 1] - first[b] !== 2) continue;
    add(a, b); add(b, a);
  }
  if (!adjacent.size) return 0;
  const beside = besideRoad(tile);
  const delta = (a: number) => Math.abs(height[first[a]] - height[first[a] + 1]);
  const low = (a: number) => Math.min(height[first[a]], height[first[a] + 1]);
  const xy = (a: number): Point2 => [x0 + coords[2 * a], y0 + coords[2 * a + 1]];
  // The same collapsed survey can leave a trench *behind* the repaired
  // crest. Require a solid upper pavement and a lower street along the
  // entire gap. Only lift single-sided vertices on the upper terrace.
  function shoulder(a: number, b: number, label: number, ha: number, hb: number) {
    const [x, y] = xy(a), [u, v] = xy(b), len = Math.hypot(u - x, v - y);
    const dx = (u - x) / len, dy = (v - y) / len;
    const at = (s: number, d: number) => sample(x + s * dx - d * dy, y + s * dy + d * dx) + ref;
    const sign = at(len / 2, 3) > at(len / 2, -3) ? 1 : -1;
    const n = Math.ceil(len);
    for (let i = 0; i <= n; i++) {
      const s = len * i / n;
      if (!(Math.abs(at(s, sign * 3) - ha) < 1 && Math.abs(at(s, -sign * 3) - low(a)) < 1)) return false;
      if (!beside(x + s * dx - sign * dy * 1.5, y + s * dy + sign * dx * 1.5)) return false;
    }
    for (let j = 0; j + 1 < first.length; j++) {
      const k = first[j];
      if (first[j + 1] !== k + 1 || side[k] !== label) continue;
      const rx = x0 + coords[2 * j] - x, ry = y0 + coords[2 * j + 1] - y;
      const s = rx * dx + ry * dy, d = sign * (ry * dx - rx * dy);
      if (s < 0 || s > len || d < 0 || d > 3) continue;
      const target = ha + (hb - ha) * s / len;
      height[k] += Math.max(0, target - height[k]) * fade(Math.max(0, d - 2));
    }
    return true;
  }
  let repaired = 0;
  for (const [a, links] of adjacent) {
    if (delta(a) < 2.5) continue;
    for (const b of links) {
      // Some meshes interpolate the collapse over several metres. Follow
      // a V only on a tall wall with an undisturbed foot underneath it.
      const tapered = delta(b) > .05;
      // Against unlabelled ground require the full tapered profile, with
      // the same low side throughout. A simple gap can be a real opening.
      const foot = side[first[a]] === 0 ? first[a] : side[first[a] + 1] === 0 ? first[a] + 1 : -1;
      if (foot >= 0 && (!tapered || height[foot] !== low(a))) continue;
      if (tapered && (delta(a) < 6 || delta(a) - delta(b) < .25)) continue;
      const limit = tapered ? 11 : 5, threshold = tapered ? delta(a) - .25 : .05;
      let v = b, prev = a, len = distance(xy(a), xy(b));
      const gap: { v: number; d: number }[] = [];
      while (delta(v) <= threshold && len <= limit && gap.length < 50) {
        const neighbours = adjacent.get(v)!;
        if (neighbours.length !== 2) break;
        if (tapered && Math.abs(low(v) - low(a)) > .5) break;
        const [x, y] = xy(v);
        if (Math.min(x - x0, y - y0, x1 - x, y1 - y) < 1 || !beside(x, y)) break;
        gap.push({ v, d: len });
        const next = neighbours[0] === prev ? neighbours[1] : neighbours[0];
        len += distance(xy(v), xy(next));
        prev = v; v = next;
      }
      if (len > limit || delta(v) <= threshold || delta(v) < 2.5 || distance(xy(a), xy(v)) < .98 * len) continue;
      if (!gap.some(p => delta(p.v) <= .05)) continue;
      const start = first[a], end = first[v], reverse = side[start] !== side[end];
      if (foot >= 0 && gap.some(p => {
        const i = first[p.v];
        return Math.abs(height[side[i] === 0 ? i : i + 1] - height[foot]) > .5;
      })) continue;
      const h0 = height[end + Number(reverse)], h1 = height[end + Number(!reverse)];
      if (Math.abs(height[start] - h0) > .6 || Math.abs(height[start + 1] - h1) > .6) continue;
      if (foot >= 0) {
        const top = foot === start ? start + 1 : start;
        if (!shoulder(a, v, side[top], height[top], top === start ? h0 : h1)) continue;
      }
      for (const p of gap) {
        const i = first[p.v], t = p.d / len;
        height[i + Number(side[i] !== side[start])] = height[start] * (1 - t) + h0 * t;
        height[i + Number(side[i] === side[start])] = height[start + 1] * (1 - t) + h1 * t;
      }
      repaired++;
    }
  }
  // On narrow streets a kerb can sit just centimetres from a wall.
  // Some of these thin triangles have a high intermediate vertex even
  // though the wall foot and the asphalt agree. Follow a triangle edge
  // from that foot to the kerb. Never change the wall or a real step.
  const toes = new Map<number, number>();
  for (const a of adjacent.keys()) {
    if (delta(a) < 1.5) continue;
    const k = first[a] + Number(height[first[a]] !== low(a));
    if (side[first[a]] && side[first[a] + 1]) toes.set(a, side[k]);
  }
  if (toes.size && mesh.tri) {
    // Collect first so neighbouring samples see the same surface.
    const fixes = new Map<number, number>();
    const { tri } = mesh;
    for (let i = 0; i < tri.length; i += 3) {
      const label = mesh.labels[i / 3];
      if (!label) continue;
      for (let j = 0; j < 3; j++) {
        const a = tri[i + j];
        if (toes.get(a) !== label) continue;
        for (const v of [tri[i + (j + 1) % 3], tri[i + (j + 2) % 3]]) {
          const k = first[v];
          if (first[v + 1] !== k + 2 || side[k] + side[k + 1] !== label ||
              (side[k] && side[k + 1]) || delta(v) > .02 || low(v) < low(a) + .25) continue;
          const [x, y] = xy(v), [u, w] = xy(a), d = Math.hypot(x - u, y - w);
          if (d < .02 || d > .85 || Math.min(x - x0, y - y0, x1 - x, y1 - y) < 2) continue;
          const px = x + (x - u) / d, py = y + (y - w) / d;
          const lane = sample(px, py) + ref;
          if (!(Math.abs(lane - low(a)) < .16 && low(v) < low(a) + delta(a) &&
              tile.drive.some(e => !e.bridge && !e.tunnel && !e.level && e.pts.some((q, n) =>
                n && segDist(px, py, e.pts[n - 1], q) < (e.width ?? 6) / 2)))) continue;
          fixes.set(k, (low(a) + d * lane) / (1 + d));
        }
      }
    }
    for (const [k, h] of fixes) height[k] = height[k + 1] = h;
    repaired += fixes.size;
  }
  return repaired;
}

// A contour necessarily stops a few samples before a mapped terrace.
// Connect it to the actual corner if the surveyed face carries on in the
// same direction. Snap both edges of the strip to the return, leaving
// the original terrace in charge beyond it.
function joinTerrace(run: Station[], sign: number, mesh: TinMesh, tile: Tile, sample: Read, ref: number,
  beside: ReturnType<typeof besideRoad>, mapped: (x: number, y: number) => boolean) {
  const a = sign > 0 ? run.at(-1)! : run[0], b = sign > 0 ? run.at(-7)! : run[6];
  if (a.joined || a.hi - a.lo < 4) return;
  const span = Math.hypot(a.x - b.x, a.y - b.y);
  if (span < 5.5) return;
  const dx = (a.x - b.x) / span, dy = (a.y - b.y) / span, nx = -dy * sign, ny = dx * sign;
  const [x0, y0, x1, y1] = mesh.box;
  for (const step of tile.terraces ?? []) {
    if (step.label < 2 || step.h !== undefined) continue;
    for (const poly of step.polys) for (const ring of poly) for (let j = 0; j < ring.length; j++) {
      const p = ring[j], [x, y] = p, d = (x - a.x) * dx + (y - a.y) * dy;
      if (d < 2 || d > 9 || Math.abs((x - a.x) * nx + (y - a.y) * ny) > .14 * d ||
        Math.min(x - x0, y - y0, x1 - x, y1 - y) < 3) continue;
      let q = ring[(j + 1) % ring.length], r = ring[(j + ring.length - 1) % ring.length];
      const ahead = (u: Point2) => (u[0] - x) * dx + (u[1] - y) * dy;
      if (ahead(q) < ahead(r)) [q, r] = [r, q];
      const width = distance(p, r);
      if (ahead(q) < Math.max(.4, .97 * distance(p, q)) || width < 2 || (r[0] - x) * nx + (r[1] - y) * ny < .98 * width) continue;
      const crest = sample(x, y, step.label) + ref, lo = sample(x - nx * 2.4, y - ny * 2.4) + ref;
      // The first crest reading can lie below both adjoining pavements.
      // Accept a higher return only with a continuous, level shoulder.
      const dipped = a.hi - crest >= 1.5;
      const hi = dipped ? sample(x + nx * 2.4, y + ny * 2.4, step.label) + ref : crest;
      if (dipped) {
        const beyond = sample(x + dx * 2 + nx * 2.4, y + dy * 2 + ny * 2.4) + ref;
        if (width < 4 || a.hi - crest > 3 || d > 7 || !(Math.abs(hi - a.hi) <= .6 && Math.abs(beyond - hi) < .6)) continue;
      }
      if (!(Math.abs(hi - a.hi) < 1.5 && Math.abs(lo - a.lo) < .6 && hi - lo > 4)) continue;
      const extra: Station[] = [], n = Math.ceil(d);
      for (let i = 1; i <= n; i++) {
        const t = i / n, u = a.x + (x - a.x) * t, v = a.y + (y - a.y) * t;
        if (!beside(u, v, true) || (i < n && (mapped(u, v) || mapped(u + nx, v + ny)))) break;
        const low = sample(u - nx * 2.4, v - ny * 2.4) + ref;
        const high = sample(u + nx * 2.4, v + ny * 2.4) + ref;
        if (dipped && !(Math.abs(high - hi) <= .75 && beside(u + nx * 1.5, v + ny * 1.5))) break;
        // A collapsed crest needs independent evidence of a wall here.
        if (!(Math.abs(low - a.lo) < .6) || (!(high - a.lo > 3) && !tile.walls?.some(w => w.kind === 'wall' &&
          w.pts.some((pt, k) => k && segDist(u, v, w.pts[k - 1], pt) < .6)))) break;
        extra.push({ x: u, y: v, lo: a.lo + (lo - a.lo) * t, hi: a.hi + (hi - a.hi) * t });
      }
      if (extra.length !== n) continue;
      const end = extra.at(-1)!;
      end.joined = true;
      end.back = [x + (r[0] - x) * 2 / width, y + (r[1] - y) * 2 / width];
      if (dipped) end.shoulder = { label: step.label, grade: (hi - a.hi) / d, depth: 4 };
      // The survey can carry the street floor several metres up the
      // *back* of the wall at the join. Require sound ground enclosing
      // the hollow and no path through it. Share the entire return so
      // the step cutter and parapet see the same two adjoining sides.
      if (width >= 6 && width <= 10 && Math.min(x - x0, y - y0, x1 - x, y1 - y) > 10) {
        const u = (r[0] - x) / width, v = (r[1] - y) / width;
        const point = (s: number, d: number): Point2 => [x + u * d + sign * v * s, y + v * d - sign * u * s];
        const ground = (s: number, d: number) => sample(...point(s, d)) + ref;
        let safe = ground(-1, 2) < hi - 2 && ground(1, 2) > hi - 2;
        for (let s = -6; safe && s <= 2; s++) {
          if (Math.abs(ground(s, 6) - hi) > 2) safe = false;
          for (let d = 1; safe && d <= 6; d++) {
            const pt = point(s, d);
            if (!beside(...pt) || (s < 0 && mapped(...pt)) || (s === -6 && ground(s, d) < hi - 2.7)) safe = false;
          }
        }
        if (safe) {
          end.back = r;
          end.shoulder = { label: step.label, grade: (hi - a.hi) / d, depth: 6 };
        }
      }
      if (sign > 0) run.push(...extra); else run.unshift(...extra.reverse());
      return;
    }
  }
}

function kerbWalls(grade: RoadGrade, runs: Station[][], sample: Read, ref: number,
  beside: ReturnType<typeof besideRoad>, grid: ReturnType<typeof bankGrid>, mesh: TinMesh) {
  const [x0, y0] = mesh.box;
  const clear = (x: number, y: number) => {
    const k = Math.round(x - x0) + grid.stride * Math.round(y - y0);
    return !grid.near[k] && mesh.labels[grid.tri[k]] === 0;
  };
  for (const { line, left, right } of grade.strips) {
    if (!line.some(p => p.kerb === 1)) continue;
    const pts = line.map(({ x, y }): Point2 => [x, y]);
    for (const sign of [-1, 1]) {
      const offset = (sign > 0 ? left : right) + .55;
      let run: Station[] = [], repaired = false;
      const finish = () => {
        if (repaired && run.length >= RUN) {
          const wall = run.map((p, i) => {
            const neighbours = run.slice(Math.max(0, i - 2), i + 3);
            return { ...p, hi: neighbours.reduce((z, n) => z + n.hi, 0) / neighbours.length };
          });
          runs.push(sign > 0 ? wall : wall.reverse());
        }
        run = [];
        repaired = false;
      };
      for (let i = 1; i + 1 < line.length; i++) {
        const p = line[i];
        const [u, v] = normal(pts, i), nx = sign * u, ny = sign * v;
        const x = p.x + offset * nx, y = p.y + offset * ny;
        const hi = sample(x + nx * 1.6, y + ny * 1.6) + ref, lo = p.h + sign * offset * p.slope;
        const prev = run.at(-1);
        if (prev && (Math.abs(prev.hi - hi) > 1 || Math.abs(prev.lo - lo) > .25 ||
            Math.abs(Math.hypot(x - prev.x, y - prev.y) - 1) > .25)) finish();
        // A short intrusion at the kerb can be part of a much
        // longer cutting. Carry the face along the intact lane while
        // it stays at the same grade, clear of mapped or inferred walls.
        const inTile = Math.min(x - x0, y - y0, mesh.box[2] - x, mesh.box[3] - y) > REACH + 1;
        if (!(inTile && hi - lo > 3 && sample(x, y) + ref - lo > 1.5 && beside(x, y) &&
            clear(x, y) && clear(x + 2 * nx, y + 2 * ny)) ||
            (p.kerb !== 1 && (Math.abs(sample(x - nx * 1.3, y - ny * 1.3) + ref - lo) > .25 ||
              runs.some(r => r.some(q => Math.hypot(q.x - x, q.y - y) < 3.5))))) { finish(); continue; }
        if (p.kerb === 1) repaired = true;
        run.push({ x, y, lo, hi });
      }
      finish();
    }
  }
}

// At a narrow fork one street may climb while the other descends.
// Their mapped widths can overlap. Keep the two centre grades, then
// introduce a retaining face only once both lanes fit beside it.
function forkWalls(tile: Tile, runs: Station[][], box: TinMesh['box'], read: Read, ref: number) {
  const starts = new Map<string, Way[]>();
  for (const e of tile.drive ?? []) {
    if (e.bridge || e.tunnel || e.level || !e.width || e.width < 5 || e.width > 9 || e.pts.length < 2) continue;
    for (const end of [false, true]) {
      const [x, y] = end ? e.pts.at(-1)! : e.pts[0];
      if (Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 33) continue;
      const key = x + ',' + y;
      if (!starts.has(key)) starts.set(key, []);
      const group = starts.get(key)!;
      const v = end ? e.u : e.v;
      if (v && group.some(w => w.v === v)) continue;
      group.push(end ? { ...e, pts: [...e.pts].reverse(), u: e.v, v } : e);
    }
  }
  const mapped = onPolygons(tile.terraces?.flatMap(t => t.polys) ?? []);
  for (const group of starts.values()) for (const a of group) for (const b of group) {
    if (a === b) continue;
    const [p, q] = a.pts, r = b.pts[1];
    const cross = ((q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])) / (distance(p, q) * distance(p, r));
    if (!(cross > .25 && cross < .55 && distance(q, r) < Math.max(distance(p, q), distance(p, r)))) continue;
    const left = resample(b.pts, 42), right = resample(a.pts, 42);
    if (!left[28] || !right[28] || distance(left[16], right[16]) > 7) continue;
    const narrow = distance(left[26], right[26]) < 9;
    const rise = (i: number) => read(...left[i]) - read(...right[i]);
    if (Math.abs(rise(7)) > .65) continue;
    if (narrow) {
      if (!(Math.abs(rise(16)) > .55 && Math.abs(rise(23)) > 1.2 && Math.abs(rise(28)) > 1.8)) continue;
    } else if (Math.abs(rise(16)) < 1.6 || Math.abs(rise(23)) < 2.8) continue;
    const sign = Math.sign(rise(16)), run: Station[] = [];
    const branch = (e: Way) => e === a || e === b || (e.u && e.v &&
      ((e.v === a.u && (e.u === a.v || e.u === b.v)) || (e.u === a.u && (e.v === a.v || e.v === b.v))));
    const others = [...(tile.rails ?? []), ...(tile.drive ?? []).filter(e => !e.level && !e.bridge && !e.tunnel && !branch(e))];
    for (let i = 9; i <= (narrow ? 40 : 28) && left[i] && right[i]; i++) {
      const [x0, y0] = left[i], [x1, y1] = right[i], d = distance(left[i], right[i]);
      if (d < 3.5) continue;
      const share = Math.min(d - 1.8, Math.max(1.8, (d + (b.width! - a.width!) / 2) / 2)) / d;
      const x = x0 + (x1 - x0) * share, y = y0 + (y1 - y0) * share;
      if (Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < REACH + 2) break;
      if (d > 12 || mapped(x, y) || runs.some(r => r.some(q => Math.hypot(q.x - x, q.y - y) < 4))) break;
      if (others.some(e => e.pts.some((v, j) => j && segDist(x, y, e.pts[j - 1], v) < 2.5))) break;
      const on = (f: number) => read(x + f * (x0 - x1) / d, y + f * (y0 - y1) / d) + ref;
      const hi = on(sign * 1.4), lo = on(-sign * 1.4);
      if (hi < lo || Math.abs(hi - lo - sign * rise(i)) > 1.2) break;
      const weight = Math.max(0, Math.min(1, narrow ? (i - 10) / 6 : (d - 4.7) / 3.2, (12 - d) / 2));
      const mid = (hi + lo) / 2;
      run.push({ x, y, hi: mid + (hi - mid) * weight, lo: mid + (lo - mid) * weight });
    }
    if (run.length >= 14 && run.some(p => p.hi - p.lo > 2)) runs.push(sign > 0 ? run : run.reverse());
  }
}

// Wide through streets can share a junction with a much narrower uphill
// branch. The junction itself may be in the next tile. Use perpendicular
// sections of the lower road so a bend in the upper one cannot kink the wall.
export function gradedForks(tile: Tile, box: TinMesh['box'], read: Read, ref: number, runs: Station[][]) {
  if (!runs.length || !tile.roadGrades?.length) return;
  const guards = tile.roadGrades.filter((p) => p[10] === -1);
  if (!guards.length) return;
  const streets = (tile.drive ?? []).filter((e) => !e.bridge && !e.level && !e.tunnel && e.pts.length >= 2);
  const mapped = onPolygons(tile.terraces?.flatMap((t) => t.polys) ?? []);
  const inside = (x: number, y: number) => Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) > REACH + 0.5;
  for (const main of streets) {
    if (!main.width || main.width <= 9) continue;
    for (const branch of streets) {
      if (!branch.width || branch.width > main.width * 0.7 || branch.width < 3) continue;
      const start = [main.pts[0], main.pts.at(-1)!].find(
        (p) => distance(p, branch.pts[0]) < 0.1 || distance(p, branch.pts.at(-1)!) < 0.1
      );
      if (!start) continue;
      if (
        !guards.some((g) =>
          branch.pts.some((p, j) => {
            if (!j) return false;
            const q = branch.pts[j - 1];
            return (
              (p[0] === g[6] && p[1] === g[7] && q[0] === g[2] && q[1] === g[3]) ||
              (q[0] === g[6] && q[1] === g[7] && p[0] === g[2] && p[1] === g[3])
            );
          })
        )
      )
        continue;
      const points = resample(start === main.pts[0] ? main.pts : [...main.pts].reverse(), 60);
      const half = main.width / 2;
      for (const sign of [-1, 1]) {
        const run: Station[] = [];
        for (let i = 6; i + 1 < points.length; i++) {
          const [a, b] = points[i],
            [nx, ny] = normal(points, i);
          const dx = sign * nx,
            dy = sign * ny;
          let gap = Infinity;
          for (let j = 1; j < branch.pts.length; j++) {
            const [u, v] = branch.pts[j - 1],
              ex = branch.pts[j][0] - u,
              ey = branch.pts[j][1] - v;
            const cross = dx * ey - dy * ex;
            if (Math.abs(cross) < 0.8 * Math.hypot(ex, ey) || !cross) continue;
            const t = ((u - a) * dy - (v - b) * dx) / cross;
            const d = ((u - a) * ey - (v - b) * ex) / cross;
            if (t >= 0 && t <= 1 && d > 0) gap = Math.min(gap, d);
          }
          if (
            // The mapped widths can overlap before the two roads diverge.
            // Keep at least 1.8 m to the uphill centre at the narrowest tip.
            gap < half + Math.max(1.15, branch.width / 2 - 1.6) ||
            gap > half + branch.width / 2 + 5 ||
            !inside(a, b) ||
            !inside(a + dx * gap, b + dy * gap)
          ) {
            if (run.length) break;
            continue;
          }
          const offset = Math.min(half + 1.5, Math.max(half - 0.65, (gap + half - branch.width / 2) / 2));
          const x = a + dx * offset,
            y = b + dy * offset;
          const lo = read(a + dx * (half - 2), b + dy * (half - 2)) + ref,
            hi = read(a + dx * gap, b + dy * gap) + ref;
          if (!run.length && hi - lo <= MAX_ASPHALT_RISE) continue;
          if (
            !(hi - lo > MAX_ASPHALT_RISE && hi - lo < 7) ||
            mapped(x, y) ||
            (tile.rails ?? []).some((e) => e.pts.some((v, j) => j && segDist(x, y, e.pts[j - 1], v) < 3))
          )
            break;
          run.push({ x, y, lo, hi, graded: true });
        }
        if (run.length < 14 || !run.some((p) => p.hi - p.lo > 2)) continue;
        if (
          !tile.roadGrades.some(
            (g) =>
              g[10] != null &&
              g[10] >= 0 &&
              main.pts.some((p, i) => i && segDist(g[2], g[3], main.pts[i - 1], p) < 0.1) &&
              run.some((p) => Math.hypot(p.x - g[2], p.y - g[3]) < half + 2)
          )
        )
          continue;
        // Continue a face already visible farther up the bank. Avoid
        // introducing walls along an ordinary grassy slope.
        const match = runs.findIndex(
          (r) =>
            !r.some((p) => p.graded || p.joined || p.back || p.shoulder) &&
            r.filter((p) => run.some((q) => Math.hypot(p.x - q.x, p.y - q.y) < 2 && Math.abs(p.hi - q.hi) < 1))
              .length >= Math.max(4, r.length / 2)
        );
        if (match < 0) continue;
        run[0].forkTip = true;
        runs[match] = sign > 0 ? run : run.reverse();
      }
    }
  }
}

// A contour drawn down the middle of a steep slope can continue well
// past the last surveyed railing. Keep the continuation. Where both
// floors agree, meet the crest at its last cross section instead of
// leaving two parallel walls with a narrow strip of high ground between.
function meetCrest(run: Station[], wall: Station[]): Station[] {
  const agrees = (p: Station, q: Station) => Math.abs(p.hi - q.hi) < .4 && Math.abs(p.lo - q.lo) < .4;
  const covered = (p: Station) => wall.some(q => q.shelf === 1 && agrees(p, q) && Math.hypot(p.x-q.x, p.y-q.y) < REACH);
  if (!run.length || (!covered(run[0]) && !covered(run.at(-1)!))) return run;
  if (run.every(covered)) return [];
  for (const direction of [1, -1]) {
    const line = direction === 1 ? run : [...run].reverse();
    if (!covered(line[0])) continue;
    for (const end of [wall, [...wall].reverse()]) {
      const tip = end[0];
      if (!tip.back) continue;
      const len = Math.hypot(tip.back[0] - tip.x, tip.back[1] - tip.y);
      const nx = (tip.back[0] - tip.x) / len, ny = (tip.back[1] - tip.y) / len;
      const along = (p: Station) => direction * ((p.x - tip.x) * ny - (p.y - tip.y) * nx);
      if (along(end[1]) >= 0 || along(line[0]) > -2) continue;
      const i = line.findIndex(p => along(p) > .5);
      if (i < 2 || line.length-i < 4 || !line.slice(0, i-1).every(covered)) continue;
      const part = line.slice(i, i+4);
      const offset = (p: Station) => (p.x-tip.x)*nx + (p.y-tip.y)*ny;
      if (part.some((p, j) => !agrees(p, tip) || Math.abs(offset(p)) > REACH ||
          along(p)-along(line[i+j-1]) < .85)) continue;
      // The end fade protects a free end. This one now meets the
      // matching high and low surfaces of its neighbour.
      for (const q of end) {
        if (q.shelf === 1) break;
        q.shelf = 1;
      }
      tip.joined = true;
      const rest: Station[] = [{ x: tip.x, y: tip.y, hi: tip.hi, lo: tip.lo, joined: true,
        back: [tip.x + 2*nx, tip.y + 2*ny] }];
      for (const p of line.slice(i)) {
        const w = Math.max(0, 1-Math.hypot(p.x-tip.x, p.y-tip.y)/5);
        const d = w * w * (3 - 2*w) * offset(p);
        rest.push({ ...p, x: p.x-d*nx, y: p.y-d*ny });
      }
      return direction === 1 ? rest : rest.reverse();
    }
  }
  return run;
}

function inferBanks(mesh: TinMesh, tile: Tile, sample: Read, ref = 0, grid?: ReturnType<typeof bankGrid>, mouths: Portal[] = [], grade?: RoadGrade, seams?: Underpass[], cuts: BoxPass[] = [], levels?: Float32Array[]) {
  if (!tile.drive?.length) return;
  const steep = steepGround(mesh);
  if (!steep) return;
  const paths = contours(mesh, steep, grid ?? bankGrid(mesh));
  if (!paths.length && !mouths.length && !grade && !seams?.length) return;
  const beside = besideRoad(tile);
  const id = Math.max(1, ...(tile.terraces ?? []).map(t => t.label)) + 1;
  if (id > 255) return;
  const banks: Banks = { terrace: { label: id, polys: [] }, runs: [] };
  const crests = tile.corridorWalls?.filter(r => r[0].shelf !== undefined);
  // Where a survey smears both sides right across the carriageway, the
  // mapped walls and road together are a better guide than the contours.
  for (const p of mouths) banks.runs.push(...straightCutting(tile, mesh.box, p, sample, ref, beside, levels));
  const cuttings = mouths.filter(p => p.cut);
  for (const path of paths) {
    const line = resample(path);
    let run: Station[] = [], sign = 0, last = -1;
    // One noisy shoulder measurement can split a long wall in two.
    // Only continue on the same contour through a short gap with intact
    // lips on both sides. A crossing or a bend always ends the run.
    const continuous = (i: number, prev: Station) => {
      if (i - last > 3 || run.length < 4) return false;
      const [u, v] = normal(line, last);
      for (let j = last + 1; j <= i; j++) {
        const [x, y] = line[j], [nx, ny] = normal(line, j);
        if (nx * u + ny * v < .98 || distance(line[j - 1], line[j]) < .75 || !beside(x, y)) return false;
        const d = (prev.hi - prev.lo > 4.5 ? 2.4 : REACH) * sign;
        if (!(Math.abs(sample(x + d * nx, y + d * ny) + ref - prev.hi) < .7 &&
          Math.abs(sample(x - d * nx, y - d * ny) + ref - prev.lo) < .7)) return false;
      }
      return true;
    };
    const finish = () => {
      if (run.length >= RUN) {
        if (sign < 0) run.reverse();
        // Smooth both lips along the face. Keep the end stations where
        // sampled so a constant grade and the tie-in are unchanged.
        run = run.map((p, i, all) => {
          const n = Math.min(i, all.length - 1 - i, 2);
          let { lo, hi } = p;
          for (let j = 1; j <= n; j++) {
            lo += all[i - j].lo + all[i + j].lo;
            hi += all[i - j].hi + all[i + j].hi;
          }
          return { ...p, lo: lo / (2 * n + 1), hi: hi / (2 * n + 1) };
        });
        // The contour stops short of an existing portal. Where both
        // shoulders continue to it, carry the sides right up to the face.
        for (const mouth of mouths) if (!mouth.cut) joinPortal(run, mouth, sample, ref, beside);
        // The middle of a triangulated slope can yield a second contour
        // parallel to the surveyed crest.
        if (crests) for (const wall of crests) run = meetCrest(run, wall);
        if (run.length) banks.runs.push(run);
      }
      run = [];
    };
    for (let i = 0; i < line.length; i++) {
      const [x, y] = line[i], [nx, ny] = normal(line, i);
      if (cuttings.some(p => {
        const d = (p.x - x) * p.dx + (p.y - y) * p.dy;
        return d >= -p.depth && d < p.cut!.floor.length + 2 && Math.abs((x - p.x) * p.dy - (y - p.y) * p.dx) < p.half + 6;
      })) { finish(); continue; }
      const h = (d: number) => sample(x + d * nx, y + d * ny);
      // A high cutting often spans extra samples either side, smeared
      // by the survey. Use the wider shoulders only for a tall, steep face.
      const wide = Math.abs(h(REACH) - h(-REACH)) > 4.5;
      const reach = wide ? 2.4 : REACH, outer = wide ? 3 : 2.4, inner = wide ? 1.2 : .8;
      const left = h(reach), right = h(-reach), rise = left - right;
      const lo = Math.min(left, right), hi = Math.max(left, right);
      const prev = run.at(-1);
      if (prev && (sign * rise < 0 || Math.abs(lo + ref - prev.lo) > .65 || Math.abs(hi + ref - prev.hi) > .65 || distance(line[i - 1], line[i]) < .75)) finish();
      // The strip's inside edge must not fold over on a tight turn.
      const [px, py] = normal(line, Math.max(i - 1, 0));
      if (!(px * nx + py * ny > .97 && hi - lo >= RISE && Math.abs(h(outer) - left) < .45 && Math.abs(h(-outer) - right) < .45 &&
        (h(inner) - h(-inner)) / rise > .6 && Math.abs(h(0) - (hi + lo) / 2) < .38 * (hi - lo) && beside(x, y))) {
        continue;
      }
      if (prev && run.length && i > last + 1) {
        if (!continuous(i, prev)) finish();
        else for (let j = last + 1; j < i; j++) {
          const t = (j - last) / (i - last);
          run.push({ x: line[j][0], y: line[j][1], lo: prev.lo * (1 - t) + (lo + ref) * t, hi: prev.hi * (1 - t) + (hi + ref) * t });
        }
      }
      last = i;
      sign = Math.sign(rise);
      run.push({ x, y, lo: lo + ref, hi: hi + ref });
    }
    finish();
  }
  // If the original incline covered a lane, its contour is inside the
  // road. Use the recovered kerb as the foot of the wall in that case.
  if (grade && grid) kerbWalls(grade, banks.runs, sample, ref, beside, grid, mesh);
  forkWalls(tile, banks.runs, mesh.box, sample, ref);
  if (cuts.length) banks.runs = banks.runs.filter(run => !cuts.some(p =>
    run.every(q => Math.hypot(q.x-p.x-p.dx*p.length/2,q.y-p.y-p.dy*p.length/2)<16)));
  gradedForks(tile, mesh.box, withMagistrala(sample, tile.roadGrades, 0, ref), ref, banks.runs);
  const mapped = banks.runs.length && tile.terraces?.length ? onPolygons(tile.terraces.flatMap(t => t.polys)) : null;
  for (const run of banks.runs) {
    if (!run[0].graded && mapped && run.length >= RUN) for (const sign of [-1, 1]) joinTerrace(run, sign, mesh, tile, sample, ref, beside, mapped);
    const face = run.map(({ x, y }): Point2 => [x, y]);
    const back = face.map(([x, y], i): Point2 => {
      if (run[i].back) return run[i].back!;
      const [nx, ny] = normal(face, i);
      return [x + nx * (REACH + .4), y + ny * (REACH + .4)];
    });
    banks.terrace.polys.push([[...face, ...back.reverse()]]);
  }
  for (const p of seams ?? []) banks.terrace.polys.push(...seamWalls(p, mesh.box));
  return banks.terrace.polys.length ? banks : undefined;
}

// The outline is a closed strip on the upper side. At the back the two
// sides already read the same ground. At the ends the foot blends back
// into the original slope and the top returns into the bank.
function wallOutline(run: Station[]) {
  const face = run.map(({x, y}): Point2 => [x, y]);
  return [[...face, ...run.map(p => p.back!).reverse()]];
}

function withBanks(raw: Read, banks: Banks | undefined, ref: number, beforeRoad?: Read, halo?: Station[][]): Read {
  if (!banks) return raw;
  const { terrace, runs } = banks;
  const high = onPolygons(terrace.polys);
  // The upper slope can extend past its owner's clip. At a shared
  // height anchor the renderer may ask for side 0 from either tile.
  const haloTop = halo?.length ? onPolygons(halo.map(wallOutline)) : undefined;
  // Two independently clipped faces can share an oblique end section.
  // Near it, the closest face can be across the joint. Its end plane must
  // not expose the original terrain if the same section continues there.
  const continuous = new Set<Station>();
  if (terrace.priorityCuts) {
    const ends = new Map<string, Station>();
    for (const run of runs) for (const p of [run[0], run.at(-1)!]) {
      if (!p?.joined || !p.back || p.shelf !== 1) continue;
      const id = [p.x, p.y, ...p.back, p.hi, p.lo].join(',');
      const other = ends.get(id);
      if (other) { continuous.add(other); continuous.add(p); }
      else ends.set(id, p);
    }
  }
  interface Segment { a: Station; b: Station; dx: number; dy: number; length2: number; start: number; end: number; left: number; right: number }
  // The cut continues 25 cm past the blend. The width can vary along
  // a surveyed upper pavement as it approaches a second wall or road.
  // The cut can narrow beside steps or an adjoining road. Finish the
  // blend inside its back edge so the next surface keeps its own grade.
  const reachAt = (p: Station) => p.slope ? 4 : p.shelf === undefined ? REACH : p.back
    ? Math.max(.5, Math.hypot(p.back[0] - p.x, p.back[1] - p.y) - .25) : 3.2;
  const cells = new Map<number, Segment[]>();
  const key = (i: number, j: number) => i * 65536 + j;
  const cell = (x: number) => Math.floor(x / 4);
  for (const run of runs) for (let i = 1; i < run.length; i++) {
    const a = run[i - 1], b = run[i], dx = b.x - a.x, dy = b.y - a.y;
    const seg = {
      a, b, dx, dy, length2: dx * dx + dy * dy, left: reachAt(a), right: reachAt(b),
      start: run[0].joined ? Infinity : i - 1, end: run.at(-1)!.joined ? Infinity : run.length - i
    };
    const reach = Math.max(seg.left, seg.right, a.foot ?? 0, b.foot ?? 0);
    for (let j = cell(Math.min(a.y, b.y) - reach); j <= cell(Math.max(a.y, b.y) + reach); j++) {
      for (let k = cell(Math.min(a.x, b.x) - reach); k <= cell(Math.max(a.x, b.x) + reach); k++) {
        const id = key(k, j);
        if (!cells.has(id)) cells.set(id, []);
        cells.get(id)!.push(seg);
      }
    }
  }
  const faces: Read = (x, y, side = false) => {
    const raised = side === terrace.label;
    // The final road-wall pass shares its label with unrelated terraces.
    // Forward their explicit high side through the original bank sampler.
    const h = raw(x, y, raised && !beforeRoad ? 0 : side);
    const other = !raised && side !== 0 && side !== false;
    if (other && (!terrace.priorityCuts || side === true || side === WATER)) return h;
    const list = cells.get(key(cell(x), cell(y)));
    if (!list) return h;
    let dist2 = Infinity, nearest: Segment | undefined, t = 0;
    let upper: boolean | undefined;
    for (const seg of list) {
      const px = x - seg.a.x, py = y - seg.a.y;
      if (seg.a.section && seg.a.back && (upper ??= raised || (side === false && high(x, y)))) {
        // The nearest point on a curved face may lie on the short return.
        // Intersect the actual surveyed section instead, so the pavement
        // does not inherit the end fade of a different arm of the bend.
        const nx = seg.a.back[0] - seg.a.x, ny = seg.a.back[1] - seg.a.y;
        const det = seg.dx * ny - seg.dy * nx;
        if (Math.abs(det) < 1e-8) continue;
        const at = (px * ny - py * nx) / det;
        if (at < -1e-6 || at > 1 + 1e-6 || (seg.dx * py - seg.dy * px) / det < -1e-6) continue;
        const u = Math.max(0, Math.min(1, at));
        const d = (px - u * seg.dx) ** 2 + (py - u * seg.dy) ** 2;
        if (d > (seg.left + u * (seg.right - seg.left)) ** 2) continue;
        t = u;
        dist2 = d;
        nearest = seg;
        break;
      }
      const projection = (px * seg.dx + py * seg.dy) / seg.length2;
      const u = Math.max(0, Math.min(1, projection));
      const d = (px - u * seg.dx) ** 2 + (py - u * seg.dy) ** 2;
      const reach = seg.left + (seg.right - seg.left) * u;
      if (d >= dist2) continue;
      if (d >= reach * reach) {
        // A wide lower promenade never extends the upper cut or wraps
        // around the end of the retaining wall.
        const { a, b } = seg;
        if (!a.back || !a.foot || !b.foot || raised || (seg.start === 0 && projection < 0) || (seg.end === 1 && projection > 1) ||
            d >= (a.foot + (b.foot - a.foot) * u) ** 2 ||
            px * (a.back[0] - a.x) + py * (a.back[1] - a.y) >= 0) continue;
      }
      dist2 = d; nearest = seg; t = u;
    }
    if (!nearest) return h;
    const { a, b, start, end } = nearest;
    if (other && a.shelf === undefined) return h;
    if (a.slope && b.slope && a.back && b.back) {
      // The road mesh can already be flat beyond the kerb. Reconstruct
      // this bank from the two measured sections, without a step edge.
      // The vectors towards the carriageway are two metres long.
      const px = x-a.x-t*nearest.dx, py = y-a.y-t*nearest.dy;
      const nx = a.back[0] - a.x + t*(b.back[0]-a.back[0]-nearest.dx);
      const ny = a.back[1] - a.y + t*(b.back[1]-a.back[1]-nearest.dy);
      const at = 3 + .5*(px*nx+py*ny);
      const weight = Math.max(0, Math.min(1, (start+t)/2, (end-t)/2, at+1, 4-at));
      if (!weight) return h;
      const j = Math.max(0, Math.min(3, Math.floor(at))), u = Math.max(0, at-j);
      const left = a.slope[j] + u*(a.slope[j+1]-a.slope[j]);
      const right = b.slope[j] + u*(b.slope[j+1]-b.slope[j]);
      const change = left + t*(right-left)-ref-h;
      // Fade out before reaching a different floor at a bridge end.
      const sameLevel = Math.max(0, Math.min(1, (3-Math.abs(change))/.8));
      return h + change * weight*weight*(3-2*weight) * sameLevel;
    }
    // Do not project the last cross section past the tunnel face. A road
    // continuing along the roof there belongs to the original ground.
    let sharedTop = false;
    if (a.joined || b.joined) {
      // A slanting approach ends on the actual return of the wall,
      // not on the perpendicular to the last metre of the approach.
      const outside = (p: Station, sign: number) => {
        const u = x - p.x, v = y - p.y;
        if (!p.back) return sign * (u * nearest.dx + v * nearest.dy) < -1e-6;
        const dx = p.back[0] - p.x, dy = p.back[1] - p.y;
        // Survey lines may be digitised in either direction. Orient
        // the end cut towards the rest of this particular segment.
        const orientation = p.shelf !== undefined && nearest.dx * dy < nearest.dy * dx ? -1 : 1;
        const along = orientation * sign * (u * dy - v * dx);
        // The two upper polygons share this return. The polygon test
        // can put the edge outside both, leaving a one-point hole.
        if (along < -1e-6) return !continuous.has(p);
        // A pre-existing terrace can continue the wall. At their shared
        // vertex the old high label must keep the crest, and the old
        // low label the toe. Treating both as low opens a triangular hole
        // in the first panel of the adjoining terrace.
        if (other && p.shelf === 1 && !continuous.has(p) && u*u + v*v < 1e-8 && Math.abs(h + ref - p.hi) < .45) {
          sharedTop = true;
          return false;
        }
        if (along < 1e-6 && u * dx + v * dy > 1e-6 && !raised) {
          if (side !== false || p.shelf === undefined) return true;
          sharedTop = true;
        }
        return false;
      };
      if ((a.joined && outside(a, 1)) || (b.joined && outside(b, -1))) return h;
    }
    const s = raised || sharedTop || (side === false && high(x, y)) ||
      (dist2 > .0001 && haloTop?.(x, y)) ? 'hi' : 'lo';
    const target = a[s] + (b[s] - a[s]) * t - ref;
    const d = Math.sqrt(dist2);
    if (a.shelf !== undefined && b.shelf !== undefined) {
      const foot = (a.foot ?? 1) * (1 - t) + (b.foot ?? 1) * t;
      // On the inside of a bend the back of the polygon can be
      // closer than the straight cut. It is still the upper pavement.
      if (s === 'lo' && d > .25 && a.back && b.back) {
        const px = x - a.x - t * nearest.dx, py = y - a.y - t * nearest.dy;
        const dx = (a.back[0] - a.x) * (1 - t) + (b.back[0] - b.x) * t;
        const dy = (a.back[1] - a.y) * (1 - t) + (b.back[1] - b.y) * t;
        if (px * dx + py * dy > 0) return h;
      }
      const reach = nearest.left + (nearest.right - nearest.left) * t;
      const across = s === 'hi' ? (reach - d) / Math.min(1.9, reach * .36) : (foot - d) / Math.min(1, .65 * foot);
      const startBlend = s === 'lo' ? a.lowerBlend ?? a.shelf : a.shelf;
      const endBlend = s === 'lo' ? b.lowerBlend ?? b.shelf : b.shelf;
      const weight = Math.max(0, Math.min(across, startBlend + (endBlend - startBlend) * t));
      let base = h;
      if (beforeRoad && s === 'hi' && weight < 1 && h < target - .25) {
        // The end cap tapers into the pavement. If the road below has
        // spread across the wall, use the bank from before that blend.
        const top = beforeRoad(x, y, side);
        const support = Math.max(0, Math.min(1, across, (top - h) / .6, (1.2 - Math.abs(top - target)) / .5));
        base += (top - h) * support * support * (3 - 2 * support);
      }
      if (s === 'hi' && d < .25 && weight < 1 && base < target - .8 && a.back && b.back) {
        // The new label does not exist in the source TIN. Right on a
        // shared breakline it may return the foot, folding the end cap
        // down across the pavement. Check the original top just inland.
        const u = a.back[0] - a.x, v = a.back[1] - a.y;
        const scale = .25 / Math.hypot(u, v);
        const top = raw(x + u * scale, y + v * scale);
        if (Math.abs(top - target) < .5) base = top;
      }
      return base + (target - base) * weight * weight * (3 - 2 * weight);
    }
    const along = a.graded ? Math.min(start + t, end - t) / (s === 'lo' ? 3.5 : 7)
      : s === 'hi' ? 1 : Math.min(start + t, end - t) / 2;
    const blend = Math.min(1, (REACH - d) / .6, along);
    const fitted = h + (target - h) * blend;
    if (!a.graded || s !== 'lo') return fitted;
    // At the junction the two surfaces must meet. Spread any remaining
    // rise over the shoulder, then let the wall take the full difference.
    const weight = Math.min(1, (REACH - d) / .6);
    const excess = Math.max(0, fitted - target - MAX_ASPHALT_RISE);
    const foot = fitted - excess * Math.min(weight, start + t, end - t);
    const tip = a.forkTip ? a : b.forkTip ? b : undefined;
    if (!tip) return foot;
    const lip = raw(tip.x, tip.y, 0) - target - MAX_ASPHALT_RISE;
    if (lip <= 0) return foot;
    const u = tip === a ? t : 1 - t;
    const slope = target + MAX_ASPHALT_RISE * (1 - d) + lip * (1 - u);
    return foot + Math.max(0, slope - foot) * weight;
  };
  const corners = runs.flatMap(run => [run[0], run.at(-1)!].flatMap((a, i) => {
    if (!a.back || a.shoulder === undefined) return [];
    const dx = a.back[0] - a.x, dy = a.back[1] - a.y, width = Math.hypot(dx, dy);
    return [{ a, ...a.shoulder, nx: dx / width, ny: dy / width, sign: i ? 1 : -1 }];
  }));
  if (!corners.length) return faces;
  return (x, y, side = false) => {
    const h = faces(x, y, side);
    for (const { a, nx, ny, sign, label, grade, depth } of corners) {
      if (side && side !== terrace.label && side !== label) continue;
      const d = (x - a.x) * nx + (y - a.y) * ny, s = sign * ((x - a.x) * ny - (y - a.y) * nx);
      // A slanted return can put the first few samples of the mapped
      // crest just outside the fitted face. Never lift the street below.
      if (d < (side === label ? -.15 : -1e-6) || d >= depth || s <= -7 || s >= 3) continue;
      if (d < 1.5 && (side === 0 || (side === false && !high(x, y) && (s < 0 || d < .001)))) continue;
      const weight = fade(Math.max(0, 3 * d / depth - 2, (-s - 5) / 2, (s - 1) / 2));
      const target = a.hi - ref + s * grade;
      return h + (target - h) * weight;
    }
    return h;
  };
}

// A road can change to the tunnel level a few metres before the retaining
// wall across it. The ground triangulated between the two may ramp up into
// the lintel. Carry the road under that gap, up to the face, on the low side
// alone. Require a matching at-grade approach and a transverse, high step.
export interface Portal {
  x: number; y: number; dx: number; dy: number; half: number; z: number; depth: number; skew: number;
  cut?: { drift: number; floor: number[] };
  left?: boolean; right?: boolean; elevated?: boolean;
  level?: number;
}
function portals(tile: Tile, sample: Read, ref: number, [x0, y0, x1, y1]: TinMesh['box']) {
  const found: Portal[] = [];
  if (!tile.terraces?.length || !tile.drive?.some(e => e.tunnel)) return found;
  for (const e of tile.drive) {
    if (!e.tunnel || e.pts.length < 2) continue;
    for (const pts of [e.pts, [...e.pts].reverse()]) {
      const [[x, y], next] = pts, len = distance(pts[0], next);
      if (len < .5 || found.some(p => p.x === x && p.y === y)) continue;
      if (!tile.drive.some(w => !w.tunnel && !w.bridge && !w.level && w.pts.length &&
        (distance(pts[0], w.pts[0]) < .2 || distance(pts[0], w.pts.at(-1)!) < .2))) continue;
      const dx = (next[0] - x) / len, dy = (next[1] - y) / len, half = (e.width ?? 6) / 2;
      if (Math.min(x - x0, y - y0, x1 - x, y1 - y) < half + 6) continue;
      const z = sample(x, y);
      if (!(Math.abs(sample(x - dx, y - dy) - z) < .3)) continue;
      let depth = Infinity, skew = 0;
      for (const step of tile.terraces) {
        if (step.label < 2 || step.h !== undefined) continue;
        for (const poly of step.polys) for (const ring of poly) for (let i = 0; i < ring.length; i++) {
          const a = ring[i], b = ring[(i + 1) % ring.length], ux = b[0] - a[0], uy = b[1] - a[1];
          const cross = dx * uy - dy * ux;
          if (Math.abs(cross) < .99 * Math.hypot(ux, uy)) continue;
          const u = ((a[0] - x) * dy - (a[1] - y) * dx) / cross;
          const d = ((a[0] - x) * uy - (a[1] - y) * ux) / cross;
          if (!(u >= 0 && u <= 1 && d > .1 && d < Math.min(depth, len, 5))) continue;
          const sx = x + d * dx, sy = y + d * dy, low = sample(sx, sy, 0), high = sample(sx, sy, step.label);
          if (high - z > 4.5 && low - z > .3 && low - z < 3.5 && high - low > 2.5) {
            depth = d;
            skew = (dx * ux + dy * uy) / cross;
          }
        }
      }
      if (!Number.isFinite(depth)) continue;
      // A deck may land on the hill at the very lip of an underpass.
      // Its access takes priority over an inferred opening below it.
      const overlaps = ([a, b]: Point2) => {
        const u = (a - x) * dx + (b - y) * dy;
        return u >= -1 && u <= depth + .75 && Math.abs((a - x) * dy - (b - y) * dx) < half + 2;
      };
      if (bridgeEnds(tile).some(overlaps)) continue;
      found.push({ x, y, dx, dy, half, z: z + ref, depth, skew, level: e.level });
    }
  }
  return found;
}

// A survey triangle spanning the walls can lift even the centre of the
// road (Letenský tunel). Trust the tunnel only when its grade extrapolates
// to the open road, and that road runs straight back from the mouth.
function portalGrade(p: Portal, tile: Tile, levels: Float32Array[] | undefined, box: TinMesh['box'], sample: Read, ref: number) {
  if (!levels || p.level === undefined || p.elevated) return;
  const k = tile.structures?.findIndex(s => s.kind === 'tunnel' && s.level === p.level);
  if (k === undefined || !levels[k]) return;
  const n = Math.sqrt(levels[k].length);
  const deck = heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1));
  const at = (d: number): Point2 => [p.x + d * p.dx, p.y + d * p.dy];
  const z = deck(...at(0)) + ref, slope = (z - deck(...at(5)) - ref) / 5;
  if (!(p.z - z > .35 && p.z - z < 3 && Math.abs(slope) < .1)) return;
  const grade = (sample(...at(-16)) + ref - z) / 16;
  if (Math.abs(grade - slope) < .02 && Math.abs(sample(...at(-10)) + ref - z - grade * 10) < .2)
    return (d: number) => z + grade * d;
}

// A straight, walled cutting can be wider than the height survey's
// resolution. Trace it outwards from a confirmed portal, following the
// approach until a turn, a crossing, a mapped step or a missing shoulder.
function straightCutting(tile: Tile, box: TinMesh['box'], p: Portal, sample: Read, ref: number,
  beside: (x: number, y: number) => boolean, levels?: Float32Array[]): Station[][] {
  if (!tile.walls?.length) return [];
  const [x0, y0, x1, y1] = box;
  const walls = tile.walls.filter(w => w.kind === 'wall').flatMap(w => w.pts.slice(1).map((b, i) => [w.pts[i], b]))
    .filter(([a, b]) => Math.abs((b[0] - a[0]) * p.dx + (b[1] - a[1]) * p.dy) > .96 * distance(a, b));
  if (!walls.length) return [];
  const protectedSide = onPolygons((tile.terraces ?? []).flatMap(t => t.polys));
  for (const w of tile.drive ?? []) {
    if (w.bridge || w.tunnel || w.level || w.pts.length < 2) continue;
    const forward = distance([p.x, p.y], w.pts[0]) < .2;
    if (!forward && distance([p.x, p.y], w.pts.at(-1)!) >= .2) continue;
    const [ex, ey] = forward ? w.pts[1] : w.pts.at(-2)!;
    const len = (p.x - ex) * p.dx + (p.y - ey) * p.dy;
    const drift = ((ey - p.y) * p.dx - (ex - p.x) * p.dy) / len;
    if (len < 12 || Math.abs(drift) > .05) continue;
    const profile = len >= 20 ? portalGrade(p, tile, levels, box, sample, ref) : undefined;
    const runs: Station[][] = [[], []], floor: number[] = [];
    let pairs = 0, broken = 0;
    for (let d = 0; d <= len; d++) {
      const at = (q: number): Point2 => [p.x - d * p.dx - (q + drift * d) * p.dy, p.y - d * p.dy + (q + drift * d) * p.dx];
      const lo = profile && d <= 20 ? profile(d) : sample(...at(0)) + ref;
      if (protectedSide(...at(0)) || Math.abs(lo - (floor.at(-1) ?? profile?.(0) ?? p.z)) > .2) break;
      const sides = [-1, 1].map((s, i) => {
        const [x, y] = at(s * (p.half + REACH));
        const hi = [4.5, 5, 5.5].map(q => sample(...at(s * (p.half + q))) + ref).sort((a, b) => a - b)[1];
        if (Math.min(x - x0, x1 - x, y - y0, y1 - y) < 3 || !beside(x, y) || protectedSide(x, y) ||
          !(hi - lo > RISE && Math.abs(hi - (runs[i].at(-1)?.hi ?? hi)) < .6)) return;
        return { x, y, lo, hi };
      });
      if (!sides[0] || !sides[1]) break;
      if (sides.every(v => walls.some(([a, b]) => segDist(v!.x, v!.y, a, b) < 1))) pairs++;
      if ([-1, 1].every(s => sample(...at(s * (p.half - .3))) + ref - lo > .6)) broken++;
      runs[0].push(sides[0]); runs[1].push(sides[1]); floor.push(lo);
    }
    if (floor.length < 12 || pairs < .7 * floor.length || (!profile && broken < 3)) continue;
    if (profile) p.z = floor[0];
    // At a pinched mouth even the last few metres of the centre can
    // turn uphill. Extend a steady grade through that small reversal.
    const grade = (floor[10] - floor[5]) / 5, end = floor[5] - 5 * grade;
    if (!profile && grade > 0 && grade < .1 && end < p.z && p.z - end < .35) {
      p.z = end;
      for (let j = 0; j < 5; j++) floor[j] = runs[0][j].lo = runs[1][j].lo = end + grade * j;
    }
    for (const [i, run] of runs.entries()) {
      const top = run.map(v => v.hi);
      for (let j = 0; j < run.length; j++) {
        const window = top.slice(Math.max(0, j - 4), j + 5);
        run[j].hi = window.reduce((a, b) => a + b) / window.length;
      }
      const across = (i ? 1 : -1) * (p.half + REACH), along = p.depth + p.skew * across;
      run.unshift({ x: p.x + p.dx * along - p.dy * across, y: p.y + p.dy * along + p.dx * across, lo: p.z, hi: run[0].hi, joined: true });
    }
    p.cut = { floor, drift };
    runs[1].reverse();
    return runs;
  }
  return [];
}

function joinPortal(run: Station[], p: Portal, sample: Read, ref: number, beside: (x: number, y: number) => boolean) {
  // Runs have high ground on the left. On the left of the tunnel the
  // last station faces in, on the right it is the first.
  for (const sign of [-1, 1]) {
    const a = sign > 0 ? run.at(-1)! : run[0], b = sign > 0 ? run.at(-2)! : run[1];
    if (a.joined || (a.x - b.x) * p.dx + (a.y - b.y) * p.dy < .85) continue;
    const across = sign * (p.half + 1.6), along = p.depth + p.skew * across;
    const x = p.x + p.dx * along - p.dy * across, y = p.y + p.dy * along + p.dx * across;
    const len = (x - a.x) * p.dx + (y - a.y) * p.dy;
    if (len < 1 || len > 16 || Math.abs((x - a.x) * p.dy - (y - a.y) * p.dx) > 1.25) continue;
    const extra: Station[] = [], n = Math.ceil(len);
    for (let i = 1; i <= n; i++) {
      const t = i / n, u = a.x + (x - a.x) * t, v = a.y + (y - a.y) * t;
      const lo = a.lo + (p.z - a.lo) * t;
      const outer = sample(u - sign * p.dy * 2.5, v + sign * p.dx * 2.5) + ref;
      const inner = sample(u + sign * p.dy * 2.5, v - sign * p.dx * 2.5) + ref;
      const inside = along - len * (1 - t) >= 0;
      if (!beside(u, v) || !(Math.abs(outer - a.hi) < 1 && (inside || Math.abs(inner - lo) < 1))) break;
      extra.push({ x: u, y: v, lo, hi: a.hi, joined: i === n });
    }
    if (extra.length === n) {
      extra[n - 1].back = [x + 2 * sign * (p.skew * p.dx - p.dy), y + 2 * sign * (p.skew * p.dy + p.dx)];
      if (sign > 0) p.left = true; else p.right = true;
      if (sign > 0) run.push(...extra); else run.unshift(...extra.reverse());
    }
  }
}

// pipeline/bridge_joins.py ends a shallow extension at the lattice height.
// The finer ground mesh can put the road a kerb or two lower at that same
// point. Continue the deck tangent through the join, blending back into the
// road over a car's length behind the tip and 12 m ahead of it.
interface Approach { x: number; y: number; z: number; dx: number; dy: number; half: number; grade: number }
const BLEND = 12;

function approaches(tile: Tile, sample: Read, ref: number, [x0, y0, x1, y1]: TinMesh['box']) {
  const joins: Approach[] = [];
  for (const deck of tile.structures ?? []) {
    if (deck.kind !== 'bridge') continue;
    ramps: for (const r of deck.ramps ?? []) {
      // Only explicit shallow extensions, never stairs or the fallback
      // over a deep abutment where another street can pass underneath.
      if (r.fallback !== false || r.pts.length < 2) continue;
      const [x, y, z] = r.pts.at(-1)!, [a, b, h] = r.pts.at(-2)!;
      const len = Math.hypot(x - a, y - b), half = r.w / 2;
      if (len < 1 || !(half > 0)) continue;
      const dx = (x - a) / len, dy = (y - b) / len, grade = (z - h) / len;
      const step = sample(x, y) + ref - z;
      if (Math.abs(grade) > .06 || Math.abs(step) < .15 || Math.abs(step) > .6) continue;
      const protectedSide = onPolygons((tile.terraces ?? []).flatMap(t => t.polys));
      for (const d of [-4, 0, 3, 6, 9, BLEND]) for (const q of [-half - 1.5, -.8 * half, -.4 * half, 0, .4 * half, .8 * half, half + 1.5]) {
        const u = x + d * dx - q * dy, v = y + d * dy + q * dx;
        if (u <= x0 || v <= y0 || u >= x1 || v >= y1 || protectedSide(u, v)) continue ramps;
        const diff = sample(u, v) + ref - z;
        if (!(Math.abs(diff) < .8)) continue ramps;
        // A step on just one side can be the start of an embankment.
        if (!d && Math.abs(q) <= half * .4 && diff * Math.sign(step) < .08) continue ramps;
      }
      joins.push({ x, y, z, dx, dy, grade, half });
    }
  }
  return joins;
}

// A bridge abutment can spill over one track of a double-track
// tramway below. Project the grade from the intact track across the
// gap only where both the median and its rails support that grade.
function tramFloors(tile: Tile, box: TinMesh['box'], raw: Read, ref: number) {
  if (tile.deckRails?.length !== 0 || !tile.structures?.some(s => s.kind === 'bridge')) return;
  const tracks = tile.rails?.filter(r => r.kind === 'tram' && r.pts.length > 1);
  if (!tracks || tracks.length < 2) return;
  const under = onPolygons(tile.structures.flatMap(s => s.kind === 'bridge' ? s.polys ?? [] : []));
  const result: Ramp[] = [];
  for (const track of tracks) {
    const line = resample(track.pts);
    if (!line.some(([x, y]) => under(x, y))) continue;
    let pts: Ramp['pts'] = [], damaged = 0;
    const finish = () => {
      if (pts.length >= 16 && damaged >= 5) result.push({ pts, w: 5.2, feather: 1 });
      pts = []; damaged = 0;
    };
    for (const [i, [x, y]] of line.entries()) {
      if (Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 3) { finish(); continue; }
      const [nx, ny] = normal(line, i);
      const at = (d: number) => raw(x + nx * d, y + ny * d) + ref;
      const sign = at(3.5) < at(-3.5) ? 1 : -1;
      const z = at(sign * 3.5);
      if (!(Math.abs(at(sign * 1.8) - z) < .16 && Math.abs(at(sign * 4.2) - z) < .16 &&
        Math.abs(at(0) - z) < 3 && tracks.some(w => w !== track && w.pts.some((v, j) =>
          j && segDist(x + sign * nx * 3.5, y + sign * ny * 3.5, w.pts[j - 1], v) < .65)))) { finish(); continue; }
      if (pts.length && Math.abs(z - pts.at(-1)![2]) > .12) finish();
      if (under(x, y) && at(-sign * .75) > z + 1 && at(0) > z + .4) damaged++;
      pts.push([x, y, z]);
    }
    finish();
  }
  return result.length ? result : undefined;
}

// A separately mapped pavement can have a shorter bridge than the
// carriageway. Follow just its adjoining ground links back to dry land.
function pavementJoins(walk: Way[], landings: Landing[]): Ramp[] {
  const paths: Ramp[] = [];
  for (const p of landings) {
    if (!p.span) continue;
    const along = ([x, y]: Point2) => (x - p.x) * p.dx + (y - p.y) * p.dy;
    const side = ([x, y]: Point2) => (y - p.y) * p.dx - (x - p.x) * p.dy;
    for (const e of walk) {
      if (e.hw !== 'footway' || e.level !== p.span.level || !e.bridge || e.pts.length < 2) continue;
      const a = e.pts[0], b = e.pts.at(-1)!;
      if (Math.abs(side(a) - side(b)) > 1 || Math.abs(along(a) - along(b)) < 3) continue;
      const end = along(a) > along(b) ? a : b;
      if (along(end) < -p.span.length / 2 || along(end) > 2 ||
        Math.abs(side(end)) < p.half || Math.abs(side(end)) > p.half + 3) continue;
      for (const link of walk) {
        if (link.hw !== 'footway' || link.bridge || link.tunnel || link.level || link.pts.length < 2) continue;
        const line = link.u === (end === a ? e.u : e.v) ? link.pts : [...link.pts].reverse();
        if (Math.hypot(line[0][0] - end[0], line[0][1] - end[1]) > .1) continue;
        const [u, v] = line[1], len = Math.hypot(u - end[0], v - end[1]);
        if (len < .2 || along(line[1]) - along(end) < .9 * len) continue;
        const point = (s: number): Ramp['pts'][number] => {
          const x = end[0] + (u - end[0]) * s / len, y = end[1] + (v - end[1]) * s / len;
          return [x, y, p.z + along([x, y]) * p.grade];
        };
        paths.push({ pts: [point(-4), point(Math.min(14, 6 - along(end)))], w: 4, bounds: p.span.box, feather: 1 });
      }
    }
  }
  return paths;
}

export interface TerrainFit {
  corridorHalo?: Station[][];
  bankSlopes?: Station[][];
  corridorPaint?: Tile['corridorPaint'];
  tunnelCaps?: Tile['tunnelCaps'];
  stairPortals?: import('./map/stairPortal.ts').StairPortal[];
  stairs?: StairFit[];
  pathMargins?: Tile['pathMargins'];
  roadGrades?: StreetGrade[];
  railGradesV2?: StreetGrade[];
  deckFootprints?: Terrace['polys'];
  groundPaths?: Terrace['polys'];
  carriageways?: Terrace['polys'];
  roadCut?: RoadCut;
  railEnds?: ReturnType<typeof railEnds>;
  railBed?: ReturnType<typeof railBed>;
  cutting?: Terrace;
  joints?: RoadJoint[]; floors?: Ramp[];
  surfacePaths?: Ramp[];
  banks?: Banks; portals: Portal[]; ramps: Approach[]; grade?: RoadGrade;
  tramJoints?: TramJoint[]; deckJoints?: Joint[]; slabCaps?: Ramp[]; sections?: RoadSection[]; box?: TinMesh['box']; flyover?: Flyover; pair?: ApproachPair; landings?: Landing[]; seams?: Underpass[]; boxes?: BoxPass[];
}

// A single-lane slab can leave the outer kerbs unsupported over an
// unlevelled path. Require a short span, measured kerbs and two low
// approaches on the same transverse path before replacing its outline.
function footwayPass(way: Way, tile: Tile, box: TinMesh['box'], levels: Float32Array[], read: Read, ref: number): BoxPass | undefined {
  if (!way.bridge || !way.level || !way.width || way.pts.length < 2 || !tile.structures || !tile.walk) return;
  const length = way.pts.reduce((d, [x, y], i, p) => i ? d + Math.hypot(x-p[i-1][0], y-p[i-1][1]) : d, 0);
  if (length < 6 || length > 24) return;
  const k = tile.structures.findIndex(s => s.kind === 'bridge' && s.level === way.level);
  if (!levels[k]) return;
  const n = Math.sqrt(levels[k].length);
  const deck = heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1));
  const slab = tile.structures[k];
  const [right, left] = way.kerb ?? [];
  if (!slab.polys || !right || !left || Math.min(left, right) < 2 || Math.max(left, right) > 4) return;
  if (left + right < way.width * 1.5) return;
  for (const path of tile.walk) {
    if (path.hw !== 'footway' || path.level) continue;
    for (let i = 1; i < path.pts.length; i++) {
      const [a, b] = path.pts[i - 1], [u, v] = path.pts[i];
      const len = Math.hypot(u - a, v - b);
      if (len < 14) continue;
      const j = way.pts.findIndex((p, j) => j > 0 && segCross(p, way.pts[j-1], [a,b], [u,v]));
      if (j < 1) continue;
      const p = way.pts[j-1], q = way.pts[j];
      const [x, y] = segCross(p, q, [a,b], [u,v])!;
      const dx = (u - a) / len, dy = (v - b) / len;
      if (Math.abs((q[0]-p[0])*dx + (q[1]-p[1])*dy) > .6*Math.hypot(q[0]-p[0], q[1]-p[1])) continue;
      const index = slab.polys.findIndex(poly => onPolygons([poly])(x, y));
      if (index < 0 || Math.min(x - box[0], box[2] - x, y - box[1], box[3] - y) < 14) continue;
      const poly = slab.polys[index];
      if (poly.length !== 1 || poly[0].some(([x,y]) => !way.pts.some((p,i) =>
        i && segDist(x,y,way.pts[i-1],p) <= way.width! / 2 + .3))) continue;
      const top = deck(x, y) + ref;
      const profile = [-9, 9].map(t => read(x + t * dx, y + t * dy) + ref);
      if (!profile.every(z => top - z > 3 && top - z < 6) || Math.abs(profile[0] - profile[1]) > 1) continue;
      // Carry either end past the retaining lip by a shoulder width.
      const centre = way.pts.slice();
      const half = (path.width ?? 3) / 2 + .3;
      for (const sign of [-1, 1]) {
        const last = sign > 0 ? way.pts.at(-1)! : way.pts[0];
        const prev = sign > 0 ? way.pts.at(-2)! : way.pts[1];
        const gap = Math.abs((last[0]-x)*dy - (last[1]-y)*dx);
        const extra = half + Math.max(left,right) - gap;
        if (extra <= 0) continue;
        const ex = last[0] - prev[0], ey = last[1] - prev[1];
        const scale = extra / (Math.hypot(ex, ey) || 1);
        const end: Point2 = [last[0] + ex * scale, last[1] + ey * scale];
        if (sign > 0) centre.push(end); else centre.unshift(end);
      }
      const ring = [...offsetLine(centre, right), ...offsetLine(centre, -left).reverse()];
      slab.polys[index] = [ring];
      return { x: x - 10 * dx, y: y - 10 * dy, dx, dy, length: 20, half, level: 0,
        profile, top, deck: way.level, before: 3, after: 3 };
    }
  }
}

// A short footway can link a tunnel directly to a footbridge inside
// the projected shoulder of a higher road. Fit it to its two walkable
// floors. Where a separate deck covers the tunnel, keep the low ground
// continuous under the span, including the opposite approach.
function pedestrianLinks(tile: Tile, box: TinMesh['box'], levels: Float32Array[], ref: number,
  sample: Read, boxes: BoxPass[], margins: NonNullable<Tile['pathMargins']>): Ramp[] {
  const { walk, structures, roadGrades } = tile;
  if (!walk || !structures || !roadGrades?.some(p => p[14]) ||
      !walk.some(w => w.tunnel) || !walk.some(w => w.bridge)) return [];
  const paths = walk.filter(w => w.pts.length > 1 && ['footway', 'path', 'cycleway', 'pedestrian'].includes(w.hw ?? ''));
  const traffic = [...tile.drive ?? [], ...tile.rails ?? []].filter(e => !e.level);
  const clear = (a: Point2, b: Point2, margin: number) =>
    [a,b].every(([x,y]) => Math.min(x-box[0],box[2]-x,y-box[1],box[3]-y) > margin) &&
    !traffic.some(e => e.pts.some((p,i) => {
      if (!i) return false;
      const q = e.pts[i-1];
      return segCross(a,b,p,q) || Math.min(segDist(...p,a,b), segDist(...q,a,b),
        segDist(...a,p,q), segDist(...b,p,q)) < margin + (e.width ?? 4)/2;
    }));
  const height = (k: number) => {
    const n = Math.sqrt(levels[k].length);
    return heightSampler(levels[k], box, n, (box[2]-box[0])/(n-1));
  };
  const end = (node: string, p: Point2) => {
    const arms = paths.filter(w => w.level && (w.u === node || w.v === node));
    if (arms.length !== 1) return;
    const arm = arms[0], level = arm.level;
    if (!level || (level < 0 ? !arm.tunnel : !arm.bridge)) return;
    const k = structures.findIndex(s => s.level === level);
    if (!levels[k]) return;
    const pts = arm.u === node ? arm.pts : arm.pts.slice().reverse();
    if (Math.hypot(p[0]-pts[0][0],p[1]-pts[0][1]) > .05) return;
    const read = height(k), z = read(...p)+ref;
    if (Number.isFinite(z)) return { arm, level, pts, read, z };
  };
  const ramps: Ramp[] = [];
  for (const w of paths) {
    if (w.level || w.bridge || w.tunnel || !w.u || !w.v || w.pts.length !== 2) continue;
    const [a,b] = w.pts, length = Math.hypot(b[0]-a[0], b[1]-a[1]);
    if (length < 1 || length > 18) continue;
    const start = end(w.u,a), stop = end(w.v,b);
    if (!start || !stop || start.level*stop.level >= 0 || Math.abs(start.z-stop.z) > .1*length) continue;
    const half = Math.min(1.5, (w.width ?? 2)/2);
    if (!clear(a,b,half+1) || !roadGrades.some(p => p[14] && Math.min(p[4],p[8])*.01 > Math.max(start.z,stop.z)+2.1 &&
        segDist(p[2],p[3],a,b) < p[1]+half)) continue;
    const tunnel = start.level < 0 ? start : stop, span = start.level > 0 ? start : stop;
    const [[x,y],[u,v]] = tunnel.pts;
    const len = Math.hypot(u-x,v-y), width = (tunnel.arm.width ?? 2)/2 + .75;
    if (tunnel.pts.length !== 2 || len < 5 || len > 48 || !clear([x,y],[u,v],width+2)) continue;
    const dx = (u-x)/len, dy = (v-y)/len;
    const point = (s: number): Point2 => [x+s*dx,y+s*dy];
    const n = Math.ceil(len), profile = Array.from({length:n+1},(_,i) => tunnel.read(...point(i*len/n))+ref);
    if (profile.some((z,i) => !Number.isFinite(z) || (i && Math.abs(z-profile[i-1]) > .15))) continue;
    // Require a continuous, independently supported upper road before
    // cutting the ground. Leave ordinary tunnels with earth roofs alone.
    const probes = [.2,.5,.8].map(t => point(t*len));
    const k = structures.findIndex((s,i) => {
      if (s.kind !== 'bridge' || !levels[i] || s.level === span.level ||
          !tile.drive?.some(e => e.bridge && e.level === s.level)) return false;
      const on = onPolygons(s.polys ?? []), deck = height(i);
      return probes.every(p => on(...p) && deck(...p) > tunnel.read(...p)+3);
    });
    const deck = structures[k]?.level;
    if (!deck || boxes.some(p => p.level === tunnel.level && Math.hypot(p.x-x,p.y-y) < 1)) continue;
    const top = height(k)(...point(len/2))+ref;
    boxes.push({ x,y,dx,dy,length: len, half: width, level: tunnel.level, profile, top,
      deck, before: 1, after: 1 });
    margins.push(profile.map((_,i) => [...point(i*len/n),width+1,1]));
    const [p,q] = span.pts, scale = .6/Math.max(.6, Math.hypot(q[0]-p[0],q[1]-p[1]));
    ramps.push({ w: 2*half+.8, feather: .45, pts: [
      [...point(1),tunnel.z], [x,y,tunnel.z], [...p,span.z],
      [p[0]+scale*(q[0]-p[0]), p[1]+scale*(q[1]-p[1]), span.z],
    ] });
    const far = tunnel.arm.u === w.u || tunnel.arm.u === w.v ? tunnel.arm.v : tunnel.arm.u;
    const exits = paths.filter(e => !e.level && far && (e.u === far || e.v === far));
    if (exits.length !== 1) continue;
    const exit = exits[0], tip = exit.u === far ? exit.pts[1] : exit.pts.at(-2)!;
    const z = sample(...tip)+ref, dz = z-profile[n], d = Math.hypot(tip[0]-u,tip[1]-v);
    if (d >= 2 && d <= 18 && Math.abs(dz) < .3*d && clear([u,v],tip,half+1)) {
      ramps.push({ w: 2*half+.8, feather: .45, pts: [[...point(len-1),profile[n]], [u,v,profile[n]], [...tip,z]] });
    }
  }
  return ramps;
}

export function fitTerrain(mesh: TinMesh, tile: Tile, sample: Read, ref: number, grid?: ReturnType<typeof bankGrid>, levels?: Float32Array[], lattice?: Read): TerrainFit {
  const slabCaps: Ramp[] = [];
  const deckJoints = tile.drive && tile.structures && levels ? dividedSlabs(tile.drive, tile.structures, mesh.box, levels, ref, sample, slabCaps) : [];
  const tramEnds = tile.deckRails && tile.structures && levels ? tramJoints(tile.deckRails, tile.structures, mesh.box, levels, ref, sample) : [];
  const mouths = portals(tile, sample, ref, mesh.box);
  if (!grid && tile.drive?.length) grid = bankGrid(mesh);
  const grade = grid ? roadGrade(mesh, tile, grid, sample, ref, levels, lattice) : undefined;
  const pair = levels?.length && tile.drive && tile.structures ? recoverDeck(tile.drive, tile.structures, levels, mesh.box, sample, ref) : undefined;
  const landings: Landing[] = [];
  const wallLabel = Math.max(1, ...(tile.terraces ?? []).map(t => t.label)) + 1;
  const raised = wallLabel <= 255 && levels?.length && tile.drive && tile.structures ? flyover(tile.drive, tile.structures, levels, mesh.box, sample, ref, tile.rails) : undefined;
  if (raised && tile.roadGrades) {
    // Only trust the fitted lane where it fully owns the height.
    const low = withMagistrala(() => raised.z - ref - 1, tile.roadGrades, 0, ref);
    const high = withMagistrala(() => raised.z - ref + 1, tile.roadGrades, 0, ref);
    raised.centre = ringPlane(raised, (x, y) => {
      const h = low(x, y);
      return Math.abs(h - high(x, y)) < .01 ? h : NaN;
    }, ref);
  }
  if (levels?.length && tile.drive && tile.structures) {
    if (lattice) motorwayClearance(tile.drive, tile.structures, levels, mesh.box, lattice);
    tunnelTurns(tile.drive, tile.structures, levels, mesh.box);
    deckEdges(tile.drive, tile.structures, levels, mesh.box, ref, sample);
    if (tile.structures.length > 1 && !tile.deckRails?.length) overlappingRamps([...tile.drive, ...(tile.walk ?? [])], tile.structures, levels, mesh.box, ref);
    landings.push(...sunkenJoins(tile.drive, tile.structures, levels, mesh.box, sample, ref));
    const ground = pair ? (x: number, y: number) => approachHeight(pair, x, y, sample(x, y), ref) : sample;
    landings.push(...shortBridges(tile.drive, tile.structures, levels, mesh.box, ground, ref, tile.rails));
    const approach = raised ? (x: number, y: number) => flyoverHeight(raised, x, y, ground(x, y), ref) : ground;
    landings.push(...deckLandings(tile.drive, tile.structures, levels, mesh.box, approach, ref, tile.rails));
    if (tile.drive.some(e => e.tunnel) && tile.drive.some(e => e.bridge))
      mouths.push(...bridgePortals(tile.drive, tile.structures, levels, mesh.box, sample, ref, landings));
  }
  if (tile.drive && tile.rails?.length && !tile.structures?.length)
    landings.push(...railCrossings(tile.drive, tile.rails, mesh.box, sample, ref));
  if (tile.drive) landings.push(...dividedLandings(tile.drive, tile.structures ?? [], levels ?? [], mesh.box, sample, ref));
  const seams = levels?.length && tile.drive ? underpassSeams(tile.drive, mesh.box, sample, ref) : undefined;
  const cuts = wallLabel <= 255 && levels?.length && tile.drive && tile.structures
    ? openCuttings(tile.drive, [...(tile.walk ?? []), ...(tile.rails ?? [])], tile.structures, levels,
      mesh.box, sample, ref, tile.areas?.water) : [];
  // Joining a contour can change the end blend. Keep tile inputs reusable.
  if (tile.corridorWalls?.some(r => r[0].shelf !== undefined))
    tile = { ...tile, corridorWalls: tile.corridorWalls.map(r => r[0].shelf !== undefined ? r.map(p => ({ ...p })) : r) };
  let banks = inferBanks(mesh, tile, sample, ref, grid, mouths, grade, seams, cuts, levels);
  const boxes = wallLabel <= 255 && levels?.length && tile.drive && tile.structures
    ? boxPasses(tile.drive, tile.structures, levels, mesh.box, sample, ref) : [];
  if (levels?.length && wallLabel <= 255) for (const way of tile.drive ?? []) {
    const pass = footwayPass(way, tile, mesh.box, levels, sample, ref);
    if (pass) boxes.push(pass);
  }
  boxes.push(...cuts);
  const margins = tile.pathMargins?.slice() ?? [];
  const links = levels?.length && tile.pathBridges?.length && wallLabel <= 255
    ? pedestrianLinks(tile, mesh.box, levels, ref, sample, boxes, margins) : [];
  if (boxes.length) {
    banks ??= { terrace: { label: wallLabel, polys: [] }, runs: [] };
    for (const p of boxes) banks.terrace.polys.push(...boxWalls(p));
  }
  if (raised) {
    banks ??= { terrace: { label: wallLabel, polys: [] }, runs: [] };
    banks.terrace.polys.push(...flyoverWall(raised));
  }
  // The fitted lip belongs to the high side. Reuse the terrace cut for
  // drawing and collision so the lower street keeps a separate floor.
  if (wallLabel <= 255) for (const run of tile.corridorWalls ?? []) {
    banks ??= { terrace: { label: wallLabel, polys: [] }, runs: [] };
    const outline = wallOutline(run);
    if (run[0].shelf !== undefined) {
      const cuts = run[0].cut ?? [outline];
      banks.terrace.polys.unshift(...cuts);
      if (run[0].abutment) (banks.terrace.abutments ??= []).push(...cuts);
      banks.terrace.priorityCuts = (banks.terrace.priorityCuts ?? 0) + cuts.length;
    } else banks.terrace.polys.push(outline);
    banks.runs.push(run);
  }
  if (banks?.terrace.priorityCuts) {
    const guards = (tile.fences ?? []).filter(f => f.quay).map(f => f.pts);
    // The flight already builds the stone coping along this portion.
    for (const f of tile.stairFits ?? []) {
      const side = f.lowerWall;
      if (side == null || !f.profile || !f.edges) continue;
      guards.push(f.profile.map(([s], i): Point2 => {
        const w = f.edges![i][side] + (side ? .18 : -.18);
        return [f.x + f.dx*s - f.dy*w, f.y + f.dy*s + f.dx*w];
      }));
    }
    if (guards.length) banks.terrace.guards = guards;
  }
  const joints = lattice ? roadJoints(tile, mesh.box, sample, lattice, ref) : undefined;
  const fit: TerrainFit = { box: mesh.box, tramJoints: tramEnds, deckJoints, slabCaps, flyover: raised, joints, floors: tramFloors(tile, mesh.box, sample, ref), pair, landings, seams, boxes, banks, portals: mouths, ramps: approaches(tile, sample, ref, mesh.box), grade };
  if (tile.walk?.length && landings.length) {
    const paths = pavementJoins(tile.walk, landings);
    if (paths.length) fit.floors = [...(fit.floors ?? []), ...paths];
  }
  if (tile.rails?.length) fit.railEnds = railEnds(tile.rails, mesh.box, sample, ref);
  if (tile.rails?.length && !tile.structures?.length) fit.railBed = railBed(tile.rails, mesh.box, sample, ref, tile.drive);
  if (tile.drive?.length) fit.sections = roadSections(tile, mesh.box, approachGround(sample, fit, ref), ref, lattice);
  if (tile.corridorPaint) fit.corridorPaint = tile.corridorPaint;
  if (tile.quayWalks || tile.tunnelRoofs || tile.tunnelLandings)
    fit.surfacePaths = [...(tile.quayWalks ?? []), ...(tile.tunnelRoofs ?? []), ...(tile.tunnelLandings ?? [])];
  if (links.length) fit.surfacePaths = [...fit.surfacePaths ?? [], ...links];
  if (tile.tunnelCaps) fit.tunnelCaps = tile.tunnelCaps.map(cap => cap.floor
    ? { ...cap, floor: [cap.floor[0]-ref, cap.floor[1]-ref] } : cap);
  if (tile.roadCut) fit.roadCut = tile.roadCut;
  if (tile.railGradesV2) fit.railGradesV2 = tile.railGradesV2;
  if (tile.roadGrades) {
    fit.roadGrades = tile.roadGrades;
    if (margins.length) fit.pathMargins = margins;
    if (tile.corridorHalo) fit.corridorHalo = tile.corridorHalo;
    if (tile.bankSlopes) fit.bankSlopes = tile.bankSlopes;
    const decks = tile.structures?.flatMap(s => s.kind === 'bridge' ? s.polys ?? [] : []);
    if (decks?.length) fit.deckFootprints = decks;
    if (tile.roadGrades.some(p => p[14])) {
      // These are ground polygons. A bridge may continue over a path
      // even where its surveyed footprint stops, or above a rising road.
      const paths = ['path', 'pavement', 'pavement_asphalt'].flatMap(k => tile.roads?.[k] ?? []);
      if (paths.length) {
        fit.groundPaths = paths;
        // A crossing is painted as a path over the road. It cannot
        // identify the floor under an abutment on its own.
        fit.carriageways = tile.roads?.road;
      }
    }
  }
  if (levels?.length && tile.drive && tile.structures)
    landings.unshift(...bridgeShoulders(tile.drive, tile.structures, levels, mesh.box, fittedHeight(sample, fit, ref), ref, tile.walk, tile.deckRails, tile.rails));
  const surveyed = [...(tile.stairFits ?? []), ...(tile.stairHalo ?? [])];
  if (tile.flights?.length && tile.walk?.length) {
    const blocked = onPolygons([...(tile.roads?.road ?? []), ...(tile.roads?.sett ?? []), ...(tile.areas?.water ?? [])]);
    const paved = onPolygons([...(tile.roads?.path ?? []), ...(tile.roads?.pavement ?? []), ...(tile.roads?.pavement_asphalt ?? [])]);
    const connectors = stairLinks(surveyed, tile.walk, mesh.box, blocked);
    if (connectors.length) fit.surfacePaths = [...fit.surfacePaths ?? [], ...connectors];
    const fallback = fitStairs(tile.flights, tile.walk, mesh.box, fittedHeight(sample, fit, ref), ref, blocked, paved);
    for (const f of fallback) if (!surveyed.some(g => g.index === f.index)) surveyed.push(f);
  }
  if (surveyed.length) fit.stairs = surveyed;
  if (wallLabel < 255 && tile.structures?.some(s => s.kind === 'tunnel'))
    fit.cutting = vinohradyCutting(mesh.box, wallLabel + 1);
  return fit;
}

const fade = (t: number) => 1 - t * t * (3 - 2 * t);

// Mark the fitted paths and measured crests at most two metres apart.
// Both the visible ground and its depth mask need the same refinement.
export function quayPoints(fit?: TerrainFit): Point2[] {
  const points: Point2[] = [];
  for (const r of fit?.surfacePaths ?? []) for (let i = 1; i < r.pts.length; i++) {
    const [x, y] = r.pts[i - 1], [u, v] = r.pts[i];
    const n = Math.max(1, Math.ceil(Math.hypot(u - x, v - y) / 2));
    for (let j = i === 1 ? 0 : 1; j <= n; j++) points.push([x + (u - x) * j / n, y + (v - y) * j / n]);
  }
  if (fit?.banks?.terrace.priorityCuts) for (const run of fit.banks.runs) {
    if (run[0].shelf === undefined) continue;
    for (let j = 0; j < run.length; j += 4) {
      const {x, y, back, foot} = run[j];
      points.push([x, y]);
      if (back && Math.hypot(back[0] - x, back[1] - y) > 3.5)
        points.push([(x + back[0]) / 2, (y + back[1]) / 2]);
      if (back && foot && foot > 3.5) {
        const k = foot / (2 * Math.hypot(back[0] - x, back[1] - y));
        points.push([x - k * (back[0] - x), y - k * (back[1] - y)]);
      }
    }
  }
  return points;
}

export function quayBoxes(fit?: TerrainFit): TinMesh['box'][] {
  return quayPoints(fit).map(([x, y]) => [x - 3.5, y - 3.5, x + 3.5, y + 3.5]);
}

// Keep the fast raster for most of the hill shade. The raw triangles
// still contain the old slope where the fit replaced the ground. Mark
// just those texels for the same per-side sampling as a mapped wall.
export function shadeFit(fit: TerrainFit, grid: ReturnType<typeof bankGrid>, [x0, y0]: TinMesh['box'],
  labelAt: (x: number, y: number) => number) {
  const { near, stride } = grid;
  const mark = (x: number, y: number, r: number) => {
    const a = Math.max(0, Math.floor(x - x0 - r)), b = Math.min(stride, Math.ceil(x - x0 + r) + 1);
    for (let j = Math.max(0, Math.floor(y - y0 - r)); j < stride && j <= y - y0 + r; j++) {
      near.fill(1, j * stride + a, j * stride + b);
    }
  };
  for (const p of fit.stairs ?? []) {
    const reach = p.fades ? Math.max(p.fades[0][1], p.fades[1][1]) : 4.5;
    mark(p.x, p.y, Math.hypot(p.length + reach, p.half + 1.5));
  }
  for (const p of fit.railBed ?? []) mark(p.x,p.y,13);
  for (const p of fit.sections ?? []) mark(p.x, p.y, Math.max(p.left, p.right) + 7);
  for (const p of fit.grade?.crossings ?? []) mark(p.x, p.y, 'half' in p ? 25 : 18);
  for (const r of fit.grade?.strips ?? []) for (const p of r.line) if (p.weight || p.kerb || p.verge) mark(p.x, p.y, Math.max(Math.max(r.left, r.right) + p.shoulder, Math.abs(p.spur ?? 0), p.verge ? 8 : 0) + 2);
  for (const p of fit.joints ?? []) mark(p.x, p.y, p.length + p.half + 4);
  for (const r of fit.floors ?? []) for (const [x, y] of r.pts) mark(x, y, r.w);
  for (const [x, y] of quayPoints(fit)) mark(x, y, 4);
  for (const p of fit.boxes ?? []) mark(p.x + p.dx * p.length / 2, p.y + p.dy * p.length / 2, p.length / 2 + 10);
  for (const p of fit.seams ?? []) mark(p.x, p.y, 26);
  for (const p of fit.landings ?? []) mark(p.x, p.y, p.length + p.half + 4);
  if (fit.flyover) mark(fit.flyover.x, fit.flyover.y, 33);
  if (fit.pair) mark(fit.pair.x, fit.pair.y, 36 + fit.pair.half);
  for (const r of fit.ramps) mark(r.x, r.y, BLEND + r.half + 2);
  for (const p of fit.portals) mark(p.x, p.y, p.depth + p.half + 3);
  if (fit.cutting) {
    for (const [x, y] of fit.cutting.polys[0][0]) mark(x, y, 20);
    const on = onPolygons(fit.cutting.polys), { label } = fit.cutting;
    const other = labelAt;
    labelAt = (x, y) => on(x, y) ? label : other(x, y);
  }
  if (fit.roadCut) {
    const { origin: [x,y], forward: [dx,dy], slots } = fit.roadCut;
    for (const slot of slots) {
      for (let d = slot.start; d <= slot.end; d += 8) mark(x+d*dx, y+d*dy, 18);
      const on = onPolygons(slot.polys), other = labelAt;
      labelAt = (x, y) => on(x, y) ? slot.label : other(x, y);
    }
  }
  if (!fit.banks) return labelAt;
  for (const run of fit.banks.runs) for (const v of run) mark(v.x, v.y, v.shoulder ? 9 : REACH + 1.5);
  for (const p of fit.portals) if (p.cut) {
    for (let d = 0; d < p.cut.floor.length; d += 4) mark(p.x - d * p.dx, p.y - d * p.dy, p.half + 4);
  }
  const { polys, label, priorityCuts } = fit.banks.terrace, high = onPolygons(polys);
  const crest = priorityCuts && onPolygons(polys.slice(0, priorityCuts));
  return (x: number, y: number) => {
    const side = labelAt(x, y);
    if (side && side !== WATER && crest && crest(x, y)) return label;
    return side || (high(x, y) ? label : 0);
  };
}

// A shared apron with separate, oppositely graded floors. The wall mesher
// requests both heights at precisely the same XY using the terrace label.
function withRoadCut(base: Read, cut: RoadCut | undefined, ref: number): Read {
  if (!cut) return base;
  const { origin: [ox,oy], forward: [dx,dy], slots, apron } = cut;
  return (x,y,side) => {
    const d = (x-ox)*dx + (y-oy)*dy, u = (x-ox)*dy - (y-oy)*dx;
    let distance = Infinity;
    for (const slot of slots) {
      const gap = Math.max(slot.start-d, d-slot.end, slot.left-u, u-slot.right);
      if (side === slot.label || (gap <= 0 && (side === false || side === undefined))) {
        return apron - ref + (d-slot.mouth)*slot.slope;
      }
      distance = Math.min(distance, gap);
    }
    const h = base(x,y,side);
    if (distance >= 5 || side === true || side === WATER) return h;
    const w = Math.min(1, (5-distance)/4);
    return h + (apron-ref-h)*w*w*(3-2*w);
  };
}

// A road shoulder can reach across a stair or right through a nearby
// footbridge. Keep the measured floor on the protected part of the path.
// All discs stop short of the active carriageway.
function keepPathGrades(road: Read, ground: Read, paths: Tile['pathMargins']): Read {
  if (!paths?.length) return road;
  const runs = paths.map(pts => ({
    pts, x0: Math.min(...pts.map(p => p[0] - p[2])), y0: Math.min(...pts.map(p => p[1] - p[2])),
    x1: Math.max(...pts.map(p => p[0] + p[2])), y1: Math.max(...pts.map(p => p[1] + p[2])),
  }));
  return (x, y, side) => {
    let mix = 0;
    for (const r of runs) {
      if (x < r.x0 || x > r.x1 || y < r.y0 || y > r.y1) continue;
      for (const [a, b, radius, weight] of r.pts) {
        const d2 = (x-a)**2 + (y-b)**2;
        if (d2 >= radius * radius) continue;
        const t = Math.min(1, (radius - Math.sqrt(d2)) / Math.min(.65, radius / 2));
        if (t === 1 && weight === 1) return ground(x, y, side);
        mix = Math.max(mix, weight * t * t * (3 - 2*t));
      }
    }
    const h = road(x, y, side);
    return mix ? h + (ground(x, y, side) - h) * mix : h;
  };
}

export function fittedHeight(raw: Read, fit: TerrainFit | undefined, ref: number): Read {
  // Grade segments extend across tile edges, but deck outlines stop at
  // the clip. A tile without any deck is entirely off deck. It still has
  // to separate a low through road from a higher approach's end cap.
  const onDeck = fit?.deckFootprints?.length ? onPolygons(fit.deckFootprints) : () => false;
  const ballast = withMagistrala(localHeight(raw, fit, ref), fit?.railGradesV2, 0, ref);
  const paths = fit?.groundPaths && onPolygons(fit.groundPaths);
  const streets = fit?.carriageways && onPolygons(fit.carriageways);
  const onPavement = paths && ((x: number, y: number) => paths(x, y) && !streets?.(x, y));
  const street = withRoadCut(withMagistrala(ballast, fit?.roadGrades, 0, ref, onDeck, onPavement, raw), fit?.roadCut, ref);
  const road = keepPathGrades(street, ballast, fit?.pathMargins);
  // Both sides must survive the final crossfall blend on the wider road.
  // Surveyed quays also have two heights at one XY, even where an
  // adjoining road's shoulder would otherwise round off the crest.
  const banks = fit?.banks;
  const runs = banks?.runs.filter(r => r[0].shelf !== undefined || (r[0].graded && fit?.roadGrades)) ?? [];
  const shared = fit?.corridorHalo?.slice() ?? [];
  if (fit?.box) {
    const [x0, y0, x1, y1] = fit.box;
    for (const r of runs) if (r[0].graded && r.some(({ back: p }) =>
      p && (p[0] < x0 || p[0] > x1 || p[1] < y0 || p[1] > y1))) shared.push(r);
  }
  if (fit?.corridorHalo) runs.push(...fit.corridorHalo);
  if (fit?.bankSlopes) runs.push(...fit.bankSlopes);
  const bank = runs.length ? withBanks(road, { terrace: banks?.terrace ?? { label: -1, polys: [] }, runs },
    ref, ballast, shared) : road;
  if (!fit?.surfacePaths?.length) return withStairs(bank, fit?.stairs, ref);
  // The ground can pass underneath a bridge approach or above a tunnel.
  // Restore that surface after the road blend, leaving other levels independent.
  const ground = withRamps(bank, fit.surfacePaths, ref);
  return withStairs((x, y, side) => side === true || side === WATER ? bank(x, y, side) : ground(x, y, side), fit.stairs, ref);
}

function localHeight(raw: Read, fit: TerrainFit | undefined, ref: number): Read {
  const ground = approachGround(raw, fit, ref);
  const roads = withRailBed(fit?.box ? withRoadSections(ground, fit.sections, fit.box, ref) : ground, fit?.railBed, ref, fit?.railEnds, fit?.box);
  const apron: Read = fit?.deckJoints?.length && fit.box ? (x,y,side) =>
    jointHeight(fit.deckJoints!, fit.box!, x,y,roads(x,y,side),ref) : roads;
  // Both halves of a clipped span have the deck profile, even when
  // only one owns the abutment. Cut protrusions on both sides of the seam.
  const ceiling = withRamps(() => NaN,fit?.slabCaps,ref);
  const joined: Read = !fit?.slabCaps?.length ? apron : (x,y,side) => {
    const h = apron(x,y,side), top = ceiling(x,y);
    return h > top && h < top+4 ? top : h;
  };
  const road: Read = fit?.tramJoints?.length && fit.box ? (x,y,side) => side ? joined(x,y,side) :
    tramJointHeight(fit.tramJoints!,fit.box!,x,y,joined(x,y,side),ref) : joined;
  const fitted = fit?.cutting ? withVinohradyCutting(road, fit.cutting, ref) : road;
  if (!fit?.floors) return fitted;
  const lower = withRamps(fitted, fit.floors, ref);
  // An explicit zero requests the lower side of a step. Keep that
  // distinction from an automatic lookup, even outside the tracks.
  const foot = withRamps((x, y) => fitted(x, y, 0), fit.floors, ref);
  return (x, y, side) => side ? fitted(x, y, side) : side === 0 ? foot(x, y) : lower(x, y);
}

function approachGround(raw: Read, fit: TerrainFit | undefined, ref: number): Read {
  const banks = fit?.banks;
  const local = banks?.runs.some(r => r[0].graded || r[0].shelf !== undefined)
    ? { ...banks, runs: banks.runs.filter(r => !r[0].graded && r[0].shelf === undefined) } : banks;
  const ground = withBanks(withRoadGrade(raw, fit?.grade, ref), local, ref);
  if (!fit || !(fit.flyover || fit.portals.length || fit.ramps.length || fit.pair || fit.landings?.length || fit.joints?.length || fit.boxes?.length || fit.seams?.length)) return ground;
  return (x, y, side = false) => {
    const h = ground(x, y, side);
    if (side === true || side === WATER) return h;
    for (const p of fit.boxes ?? []) {
      const z = boxHeight(p, x, y, h, ref, side === false ? undefined : side === fit.banks?.terrace.label);
      if (z !== h) return z;
    }
    if (fit.flyover) {
      const z = flyoverHeight(fit.flyover, x, y, h, ref, side === false ? undefined : side === fit.banks?.terrace.label);
      if (z !== h) return z;
    }
    if (!side) for (const p of fit.joints ?? []) {
      const along = (x - p.x) * p.dx + (y - p.y) * p.dy;
      const offset = Math.abs((y - p.y) * p.dx - (x - p.x) * p.dy);
      if (along < -4 || along >= p.length || offset > p.half + 2) continue;
      const weight = fade(Math.max(0, (offset - p.half) / 2, (along / p.length - .5) * 2));
      return h + weight * (p.z - ref + p.slope * Math.max(0, along) - h);
    }
    // A mapped terrace may cover part of the asphalt. Apply the same
    // landing to labelled triangles and the unlabelled driving sample.
    // Staggered road, pavement and tram approaches overlap. Do not let
    // the taper of the first one suppress the next one's full height.
    let supported = h;
    for (const p of fit.landings ?? []) {
      if (p.cover && side) continue;
      const raised = landingHeight(p, x, y, h, ref);
      if (p.shoulder) supported = Math.max(supported, raised);
      else if (raised !== h) return supported > h ? Math.max(supported, raised) : raised;
    }
    if (supported > h) return supported;
    const terrace = side !== 0 && side !== false;
    if (!terrace || side === fit.banks?.terrace.label) for (const p of fit.seams ?? []) {
      const z = seamHeight(p, x, y, h, ref, side === false ? undefined : terrace);
      if (z !== h) return z;
    }
    if (!terrace && fit.pair) {
      const raised = approachHeight(fit.pair, x, y, h, ref);
      if (raised > h) return raised;
    }
    for (const p of fit.portals) {
      if (terrace && (!p.elevated || h > p.z - ref + 1)) continue;
      const along = (x - p.x) * p.dx + (y - p.y) * p.dy;
      if (along > p.depth + .75) continue;
      const offset = (y - p.y) * p.dx - (x - p.x) * p.dy;
      if (p.cut && along < 0) {
        const { floor, drift } = p.cut, d = -along, k = Math.floor(d);
        if (k >= floor.length - 1 || Math.abs(offset - drift * d) > p.half + REACH) continue;
        const lo = floor[k] + (floor[k + 1] - floor[k]) * (d - k);
        return h + (lo - ref - h) * Math.min(1, (floor.length - 1 - d) / 2);
      }
      const across = Math.abs(offset);
      if (across >= p.half + 2) continue;
      if (side === false && along > p.depth + p.skew * offset) return raw(x, y, side);
      if (side === false && h > p.z - ref + 4.5) continue;
      // At a joined wall the apron must stay flat all the way to its
      // foot. A feathered edge here leaves a triangular fin at the door.
      const joined = p.cut || (offset > 0 ? p.left : p.right);
      const behind = p.left && p.right ? 4 : 1;
      if (along <= -behind) continue;
      const weight = Math.min(1, (along + behind) / (behind === 4 ? 2 : 1), (p.half + 2 - across) / (joined ? .4 : .75));
      return h + (p.z - ref - h) * weight;
    }
    if (terrace) return h;
    for (const r of fit.ramps) {
      const d = (x - r.x) * r.dx + (y - r.y) * r.dy;
      if (d <= -4 || d >= BLEND) continue;
      const edge = Math.abs((y - r.y) * r.dx - (x - r.x) * r.dy) - r.half;
      if (edge >= 1.5) continue;
      const weight = fade(d < 0 ? -d / 4 : d / BLEND) * fade(Math.max(edge, 0) / 1.5);
      return h + (r.z - ref + d * r.grade - h) * weight;
    }
    return h;
  };
}

// Carry the asphalt and its dropped kerbs from the road end to the face.
export function portalRoads(mouths: Portal[]) {
  return mouths.map(p => {
    const point = (side: number, inner: boolean): Point2 => {
      const across = side * p.half, along = inner ? p.depth + p.skew * across : -.5;
      return [p.x + p.dx * along - p.dy * across, p.y + p.dy * along + p.dx * across];
    };
    return [[point(-1, false), point(-1, true), point(1, true), point(1, false)]];
  });
}
