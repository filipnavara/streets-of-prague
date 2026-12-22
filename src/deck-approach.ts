// Some bridge profiles were tied to the floor of a valley rather than
// the road on its rim. Requiring two independent carriageways to show
// the same sharp reversal distinguishes this from a climbing slip road.
import { Polyline, segDist } from './network.ts';
import { heightSampler, withRamps, type Ramp } from './terrain.ts';
import { onPolygons, type Bounds, type Point2, type Polygons } from './map/geo.ts';

type Way = { pts: Point2[]; kerb?: [number | null, number | null]; oneway?: boolean; hw?: string; kind?: string; width?: number; bridge?: boolean; tunnel?: boolean; level?: number; levels?: [number, number][] };
type Deck = { level?: number; kind: string; polys?: Polygons; ramps?: Ramp[] };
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

export interface Landing extends ApproachPair { shoulder?: boolean; length: number; grade: number; tracks?: [Point2, Point2][]; cover?: boolean; continuation?: number; shortSpan?: boolean; span?: { level: number; length: number; box: Bounds } }

// Some short spans are level at the higher bank, even though the road
// beneath the slab follows the slope between the two approach roads.
// Others have one end sunk to the stream bed. Fit both landings together.
export function shortBridges(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number, rails: Way[] = []) {
  const result: Landing[] = [];
  for (const w of ways) {
    if (!w.bridge || !w.level || w.levels || !w.width || w.width < 4 || w.pts.length < 2) continue;
    const [x, y] = w.pts[0], [u, v] = w.pts.at(-1)!;
    const len = Math.hypot(u - x, v - y), half = w.width / 2;
    if (len < 4 || len > 24 || result.some(p => Math.hypot(p.x - x, p.y - y) < 1)) continue;
    const dx = (u - x) / len, dy = (v - y) / len;
    const margin = Math.min(x - box[0], box[2] - x, y - box[1], box[3] - y, u - box[0], box[2] - u, v - box[1], box[3] - v);
    if (margin < half + 2 || w.pts.some(p => segDist(...p, [x, y], [u, v]) > .8)) continue;
    const k = decks.findIndex(d => d.level === w.level && d.kind === 'bridge');
    if (!levels[k]) continue;
    const deck = decks[k], n = Math.sqrt(levels[k].length);
    const at = heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1));
    const a = at(x + dx, y + dy), b = at(u - dx, v - dy);
    const ground = (s: number) => read(x + s * dx, y + s * dy);
    const left = ground(-1), right = ground(len + 1);
    const gap = Math.max(Math.abs(a - left), Math.abs(b - right));
    if (!(gap > 1.45 && gap < 4.5 && Math.min(Math.abs(a - left), Math.abs(b - right)) < .8)) continue;
    const mid: Point2 = [(x + u) / 2, (y + v) / 2];
    const near = (pts: Point2[], radius: number) => pts.some((p, i) => i && segDist(...mid, pts[i - 1], p) < radius);
    if (rails.some(r => near(r.pts, half + 2)) ||
        ways.some(e => !e.bridge && near(e.pts, len / 2 - 1)) ||
        deck.ramps?.some(r => near(r.pts.map(([a, b]) => [a, b]), len / 2 + r.w / 2))) continue;
    const attached = (a: number, b: number) => ways.some(e => !e.bridge && !e.level && !e.tunnel &&
      [e.pts[0], e.pts.at(-1)!].some(([c, d]) => Math.hypot(a - c, b - d) < .3));
    if (!attached(x, y) || !attached(u, v)) continue;
    const grade = (right - left) / (len + 2);
    if (!(Math.abs(grade) < .38)) continue;
    const z = left + grade + ref;
    // Do not lower a span onto a valley floor. Only trust a descending
    // profile when independent samples beneath the span follow it.
    if (a > left + 1 || b > right + 1) {
      if (Math.abs(a - b) > .3 || ![.2, .5, .8].every(f => Math.abs(ground(len * f) + ref - z - grade * len * f) < .6)) continue;
    }
    const point = (s: number): Ramp['pts'][number] => [x + dx * s, y + dy * s, z + grade * s];
    (deck.ramps ??= []).push({ w: w.width + 6, pts: [point(-2), point(len + 2)] });
    const span = { level: w.level, length: len, box };
    // Finish the taper before a side road joins a short approach.
    const reach = (a: number, b: number) => {
      let length = Math.min(12, margin - 1);
      for (const e of ways) {
        if (e.bridge || e.tunnel || e.level) continue;
        for (const [c, d] of [e.pts[0], e.pts.at(-1)!]) {
          const dist = Math.hypot(a - c, b - d);
          if (dist > .3) length = Math.min(length, Math.max(3, dist - half));
        }
      }
      return length;
    };
    result.push({ x, y, dx: -dx, dy: -dy, half, z, grade: -grade, length: reach(x, y), shortSpan: true, span },
      { x: u, y: v, dx, dy, half, z: z + len * grade, grade, length: reach(u, v), shortSpan: true, span });
  }
  return result;
}

// Look from a bridge onto its continuation, in both travel directions.
// The deck may be correct and the approach sunk to the level below, or the
// last part of the deck may dive under an otherwise continuous upper road.
// Never pull a sound span down to the valley floor to close a join.
export function deckLandings(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number, rails: Way[] = []) {
  const [x0, y0, x1, y1] = box;
  const n = Math.sqrt(levels[0].length), step = (x1 - x0) / (n - 1);
  const inside = (x: number, y: number, margin: number) => Math.min(x - x0, y - y0, x1 - x, y1 - y) > margin;
  const result: Landing[] = [];
  for (const e of ways) {
    if (!e.bridge || !e.level || !e.width || e.width < 3 || e.pts.length < 2) continue;
    const k = decks.findIndex(d => d.kind === 'bridge' && d.level === e.level);
    if (!levels[k]) continue;
    const deck = heightSampler(levels[k], box, n, step);
    for (const reverse of [false, true]) {
      const [x, y] = reverse ? e.pts.at(-1)! : e.pts[0];
      const half = e.width / 2, margin = half + 6;
      if (!inside(x, y, margin) || result.some(p => Math.hypot(p.x - x, p.y - y) < 1)) continue;
      const path = reverse ? [...e.pts].reverse() : e.pts;
      const span = path.find(([u, v]) => Math.hypot(u - x, v - y) >= 5);
      if (!span) continue;
      const distance = Math.hypot(span[0] - x, span[1] - y), ux = (x - span[0]) / distance, uy = (y - span[1]) / distance;
      const tip = deck(x - ux, y - uy);
      if (!Number.isFinite(tip)) continue;
      for (const road of ways) {
        if (road.bridge || road.tunnel || road.level || road.pts.length < 2) continue;
        const pts = road.pts, near = ([u, v]: Point2) => Math.hypot(u - x, v - y) < .3;
        const continuation = near(pts[0]) ? pts : near(pts.at(-1)!) ? [...pts].reverse() : null;
        const far = continuation?.find(([u, v]) => Math.hypot(u - x, v - y) >= 10);
        if (!far) continue;
        const len = Math.hypot(far[0] - x, far[1] - y), dx = (far[0] - x) / len, dy = (far[1] - y) / len;
        if (ux * dx + uy * dy < .95 || !inside(far[0], far[1], margin)) continue;
        const at = (d: number, cross = 0) => read(x + dx * d - dy * cross, y + dy * d + dx * cross);
        const mismatch = at(1) - tip;
        if (!(Math.abs(mismatch) > 1.8)) continue;
        const on = onPolygons(decks[k].polys ?? []);
        const along = (s: number) => on(x - dx * s, y - dy * s) ? deck(x - dx * s, y - dy * s) : NaN;
        let length: number, grade: number, z: number;
        if (mismatch > 0) {
          // A sound road right up to the lip and an independent anchor
          // well out on the same deck. Leave the underside open.
          grade = (at(9) - at(2)) / 7;
          z = at(2) - 2 * grade;
          if (!(mismatch < 8 && Math.abs(grade) < .1 && Math.abs(at(1) - z) < .25 &&
            Math.abs(at(6) - z - grade * 6) < .15 && inside(x - 40 * dx, y - 40 * dy, margin) &&
            Math.abs(along(32) - z) < 2 && along(12) < z - .8 && along(24) > tip + 2)) continue;
          const slope = (z - along(32)) / 32;
          const hm = levels[k];
          for (let j = 1; j < n - 1; j++) for (let i = 1; i < n - 1; i++) {
            const u = x0 + i * step - x, v = y0 + j * step - y, s = -u * dx - v * dy;
            if (s < -6 || s > 36 || Math.abs(v * dx - u * dy) > margin) continue;
            const id = j * n + i;
            hm[id] += Math.max(0, z - slope * s - hm[id]) * fade((s - 24) / 12);
          }
          length = 4;
        } else {
          // The deck and the road beyond the hole must agree. Check
          // both edges as well so a crossing street cannot be the anchor.
          length = 22;
          z = tip;
          grade = (at(length) - z) / length;
          if (!(mismatch > -8 && inside(x + length * dx, y + length * dy, margin) &&
            continuation!.some(([u, v]) => (u - x) * dx + (v - y) * dy >= length) &&
            Math.abs(grade) < .075 && Math.abs(along(5) - tip) < .65 &&
            Math.abs(at(18) - z - grade * 18) < .55 && at(5) < z - .75 &&
            [-.6, .6].every(f => Math.abs(at(length, f * half) - at(length)) < .4))) continue;
        }
        // A tram track may enter its own tunnel beside the landing.
        // Taper the shoulder before it reaches the lower track.
        const tracks: [Point2, Point2][] = [];
        for (const w of rails) for (let j = 1; j < w.pts.length; j++) {
          const a = w.pts[j - 1], b = w.pts[j];
          if (segDist(x, y, a, b) < length + margin) tracks.push([a, b]);
        }
        result.push({ x, y, dx, dy, z: z + ref, length, grade, half, tracks });
        break;
      }
    }
  }
  return result;
}

function ends(pts: Point2[]) {
  return [[pts[0], pts[1]], [pts[pts.length - 1], pts[pts.length - 2]]];
}

// A parallel pavement may share the same hollow on both sides
// of the joint. Carry the upper grade across that pavement too.
function pavementShoulders(road: Landing, walks: Way[], level: number, grid: Float32Array, box: Bounds,
  top: Read, read: Read, ref: number, out: Landing[]) {
  const { x, y, dx, dy, half, length, grade } = road;
  const z = road.z - ref, n = Math.sqrt(grid.length);
  const margin = (x: number, y: number) => Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y);
  for (const path of walks) {
    if (path.hw !== 'footway' || path.level !== level || path.pts.length < 2) continue;
    for (const [a, b] of ends(path.pts)) {
      const d = (a[0] - x) * dx + (a[1] - y) * dy, t = (a[1] - y) * dx - (a[0] - x) * dy;
      if (Math.abs(d) > 6 || Math.abs(t) > half + 3 || margin(...a) < 8 ||
          (a[0] - b[0]) * dx + (a[1] - b[1]) * dy < .97 * Math.hypot(a[0] - b[0], a[1] - b[1]) ||
          !(z - top(...a) > .6 && z - top(...a) < 2 && Math.abs(read(x + dx * 22 - dy * t, y + dy * 22 + dx * t) - z) < .6)) continue;
      const step = (box[2] - box[0]) / (n - 1);
      for (let j = 1; j < n - 1; j++) for (let i = 1; i < n - 1; i++) {
        const u = box[0] + i * step - x, v = box[1] + j * step - y;
        const along = u * dx + v * dy, side = v * dx - u * dy;
        const weight = fade((Math.abs(along - d) - 6) / 14) * fade((Math.abs(side - t) - 3) / 3);
        const delta = z + grade * along - grid[j * n + i];
        if (weight && delta > 0 && delta < 3) grid[j * n + i] += delta * weight;
      }
      out.push({ x: a[0], y: a[1], dx, dy, half: 1.6, z: z + ref + d * grade, grade, length: length - d, shoulder: true });
    }
  }
}

// A skew bridge can meet the road at its centre while the kerb still
// follows the stream bank. Test both sides of each positive level run,
// including surveyed spans that start partway along an ordinary street.
export function bridgeShoulders(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number,
  walks: Way[] = [], tracks: { pts: Point2[]; level: number; cut?: boolean }[] = [], rails: Way[] = []) {
  const result: Landing[] = [];
  const surfaces = decks.map((deck, k) => {
    if (deck.kind !== 'bridge' || !levels[k]) return;
    const n = Math.sqrt(levels[k].length);
    const top = withRamps(heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1)), deck.ramps, ref);
    return { level: deck.level, grid: levels[k], top, on: onPolygons(deck.polys ?? []) };
  });
  const edge = (x: number, y: number) => Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y);
  for (const w of ways) {
    if (!w.width || w.width < 3 || w.tunnel || w.pts.length < 2 || !(w.levels || w.bridge && w.level)) continue;
    const line = new Polyline(w.pts);
    const runs = w.levels ?? [[0, w.level!]];
    for (const [i, [start, level]] of runs.entries()) {
      const end = runs[i + 1]?.[0] ?? line.length;
      if (!(level > 0 && end - start >= 10 && end - start <= 100)) continue;
      const surface = surfaces.find(d => d?.level === level);
      if (!surface) continue;
      const { top, on, grid } = surface;
      for (const sign of [-1, 1]) {
        const s = sign < 0 ? start : end;
        if (runs[i + sign]?.[1]) continue;
        const { x, y } = line.at(s), inner = line.at(s - sign * 3);
        const len = Math.hypot(x - inner.x, y - inner.y), half = w.width / 2;
        if (len < 2.8 || edge(x, y) < half + 3 || !on(inner.x, inner.y)) continue;
        const dx = (x - inner.x) / len, dy = (y - inner.y) / len;
        const at = (d: number, t = 0): Point2 => [x + dx * d - dy * t, y + dy * d + dx * t];
        const z = top(inner.x, inner.y), anchor = read(...at(3));
        if (!(Math.abs(anchor - z) < .5 && Math.abs(read(x, y) - z) < .5)) continue;
        // A drop as deep as a road clearance is evidence for a lower
        // route. Extending the bank there can put a wall across it.
        if ([-half, half].some(t => z - read(...at(0, t)) >= 4)) continue;
        const uncovered = [-1, 1].some(side => {
          const t = side * (Math.min(half, w.kerb?.[sign * side > 0 ? 1 : 0] ?? half) - .4);
          return [0, -1, -1.5].some(d => {
            const p = at(d, t);
            return !on(...p) && z - read(...p) > .65;
          });
        });
        // A hollow farther back must be bounded by a straight ground
        // continuation at the same grade. Never extrapolate down a ramp.
        const sag = edge(...at(24)) > half + 2 && Math.abs(read(...at(22)) - z) < .6 &&
          Math.abs(read(...at(24)) - read(...at(20))) < .25 &&
          [-.7, 0, .7].every(f => z - read(...at(10, f * half)) > .65 && Math.abs(read(...at(22, f * half)) - z) < .65) &&
          ways.some(e => !e.bridge && !e.level && !e.levels && !e.tunnel && e.hw === w.hw &&
            ends(e.pts).some(([a, b]) => b && Math.hypot(a[0] - x, a[1] - y) < .1 && segDist(...at(21), a, b) < 1));
        if (!uncovered && !sag) continue;
        const length = sag ? 24 : 7;
        if (edge(...at(length)) < half + 2) continue;
        const grade = (read(...at(length)) - z) / length;
        if (Math.abs(grade) > .065) continue;
        const road = { x, y, dx, dy, half, z: z + ref, grade, length, shoulder: true };
        if (sag) pavementShoulders(road, walks, level, grid, box, top, read, ref, result);
        result.push(road);
      }
    }
  }
  // On a divided bridge the central tram reservation has its own,
  // often staggered, ends. Require a matching ground track and a
  // level continuation beyond the depression on the same bearing.
  for (const track of tracks) {
    const surface = surfaces.find(d => d?.level === track.level);
    if (!surface || track.pts.length < 2) continue;
    const { top } = surface;
    for (const [[x, y], [u, v]] of ends(track.pts)) {
      const len = Math.hypot(x - u, y - v);
      if (len < .2 || edge(x, y) < 5) continue;
      const dx = (x - u) / len, dy = (y - v) / len, z = top(x, y);
      const at = (d: number): Point2 => [x + dx * d, y + dy * d];
      const delta = z - read(x, y);
      // A surveyed cut is partway along a continuous track. Match the
      // approach against its segments, not just the two polyline ends.
      // Ignore a low sample confined to the cut itself. The first
      // metre of the ground track must also fall short of the slab.
      if (track.cut && z - read(...at(1)) < .3) continue;
      const reach = track.cut ? 6 : 10, length = reach + 2;
      if (!(delta > .6 && delta < (track.cut ? 2 : 5) && edge(...at(length)) > 5 &&
          Math.abs(top(...at(-3)) - z) < .3 && Math.abs(read(...at(reach)) - z) < .5 &&
          Math.abs(read(...at(reach)) - read(...at(reach - 2))) < .25)) continue;
      const follows = (r: Way) => {
        if (r.kind !== 'tram' || r.pts.length < 2) return false;
        if (!track.cut) return ends(r.pts).some(([a, b]) =>
          Math.hypot(a[0] - x, a[1] - y) < .1 && segDist(...at(reach), a, b) < .5);
        return [0, reach / 2, reach].every(s => r.pts.some((b, i) =>
          i > 0 && segDist(...at(s), r.pts[i - 1], b) < .25));
      };
      if (!rails.some(follows)) continue;
      result.push({ x, y, dx, dy, half: 1.75, z: z + ref, grade: (read(...at(reach)) - z) / reach, length, shoulder: true });
    }
  }
  return result;
}

export function landingHeight(p: Landing, x: number, y: number, h: number, ref: number) {
  const s = (x - p.x) * p.dx + (y - p.y) * p.dy;
  if (s < (p.span ? -p.span.length / 2 : -3) || s > p.length) return h;
  const offset = Math.abs((y - p.y) * p.dx - (x - p.x) * p.dy) - p.half;
  if (offset >= 2.9) return h;
  if (p.shoulder) {
    // Blend under the first metres of slab only, leaving the channel open.
    const delta = p.z + s * p.grade - ref - h;
    const weight = fade((offset - .35) / 2) * fade((-s - 1.6) / 1.4) * fade((s / p.length - .65) / .35);
    return h + Math.max(0, delta) * weight;
  }
  if (p.continuation) {
    const weight = fade((offset - .3) / 2.6) * (s < 0 ? fade(-s / 3) : fade((s - p.length / 2) / (p.length / 2)));
    return h + weight * (p.z - ref + s * p.grade - h);
  }
  if (p.span) {
    const target = p.z + s * p.grade - ref;
    const [x0, y0, x1, y1] = p.span.box;
    const edge = Math.min(x - x0, y - y0, x1 - x, y1 - y);
    const delta = target - h;
    // Leave the stream bed alone. At either end bring the whole lane
    // up to the slab, including the corners of slightly skewed decks.
    const blend = delta > 0 && s < 0 ? fade((-s - .6) / 1.4) : fade((s - 1) / (p.length - 1));
    return h + delta * blend * fade((offset - .3) / 2.6) * fade(1 - edge / 2);
  }
  if (p.cover) {
    const weight = fade((offset - .4) / 2.5) * fade((5 - Math.min(s, p.length - s)) / 4);
    return h + weight * Math.max(0, p.z - ref - h);
  }
  // On a short span the crossing street can pass right beside
  // the abutment. Keep the taper beneath the end of the deck.
  const taper = p.shortSpan ? -s : (-s - .5) / 2.5;
  let weight = fade((offset - .4) / 2.5) * fade(s < 0 ? taper : (s / p.length - .8) / .2);
  if (p.tracks) for (const [a, b] of p.tracks) weight = Math.min(weight, fade(1.3 - segDist(x, y, a, b)));
  const delta = p.z + s * p.grade - ref - h;
  // Knock down a ragged lip on the lane itself, never a high bank.
  return h + (delta < 0 ? delta * fade(-delta - .8) * fade(offset + 1) : delta) * weight;
}

// A bridge and the tunnel it leads straight into can be anchored to
// opposite sides of the portal wall (roof vs valley floor). Require two
// neighbouring mouths with a shared bore, and an independent approach
// on the upper street. The lower street must remain open below both.
export function bridgePortals(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number,
  landings: Landing[]) {
  const [x0, y0, x1, y1] = box;
  const n = Math.sqrt(levels[0].length), step = (x1 - x0) / (n - 1);
  const gap = ([x, y]: Point2, [u, v]: Point2) => Math.hypot(u - x, v - y);
  const from = (p: Point2, pts: Point2[]) => gap(p, pts[0]) < .2 ? pts : gap(p, pts.at(-1)!) < .2 ? [...pts].reverse() : undefined;
  const inside = (x: number, y: number, margin: number) => Math.min(x - x0, y - y0, x1 - x, y1 - y) > margin;
  const sample = (k: number) => heightSampler(levels[k], box, n, step);
  const bores = [];
  for (const w of ways) {
    if (!w.tunnel || !w.level || !w.width || w.pts.length < 2) continue;
    const floor = decks.findIndex(d => d.kind === 'tunnel' && d.level === w.level);
    if (!levels[floor]) continue;
    for (const path of [w.pts, [...w.pts].reverse()]) {
      const [mouth, next] = path, [x, y] = mouth, half = w.width / 2, len = gap(mouth, next);
      if (len < 12 || !inside(x, y, half + 7)) continue;
      const dx = (next[0] - x) / len, dy = (next[1] - y) / len;
      const base = sample(floor)(x + dx, y + dy);
      if (!(read(x + 4 * dx, y + 4 * dy) > base + 10)) continue;
      const apron = ways.find(e => !e.level && !e.bridge && !e.tunnel && e.pts.length === 2 &&
        gap(e.pts[0], e.pts[1]) < 3 && from(mouth, e.pts));
      if (!apron) continue;
      const tip = from(mouth, apron.pts)![1];
      const bridge = ways.find(e => e.bridge && e.level && e.pts.length > 1 && from(tip, e.pts));
      if (!bridge) continue;
      const k = decks.findIndex(d => d.kind === 'bridge' && d.level === bridge.level);
      if (!levels[k]) continue;
      const deck = from(tip, bridge.pts)!, start = deck.at(-1)!;
      if (!(sample(k)(...tip) > base + 11 && gap(tip, start) > 24 && deck.every(([u, v]) => inside(u, v, 3)))) continue;
      bores.push({ x, y, dx, dy, half, base, k, floor, deck, start, end: path.at(-1)! });
    }
  }
  for (const a of bores) for (const b of bores) {
    const separation = Math.hypot(a.x - b.x, a.y - b.y);
    if (a.k === b.k || a.floor === b.floor || gap(a.end, b.end) > .3 || Math.abs(a.base - b.base) > .5 ||
        separation < a.half + b.half - 1 || separation > a.half + b.half + 3 || a.dx * b.dx + a.dy * b.dy < .95) continue;
    const street = ways.find(w => !w.bridge && !w.tunnel && !w.level && w.pts.length >= 2 && from(a.start, w.pts));
    if (!street) continue;
    const [x, y] = a.start, q = from(a.start, street.pts)![1], length = gap(a.start, q);
    const dx = (q[0] - x) / length, dy = (q[1] - y) / length;
    if (length < 26 || !inside(x + 32 * dx, y + 32 * dy, 8)) continue;
    const at = (s: number, offset = 0) => read(x + dx * s - dy * offset, y + dy * s + dx * offset);
    const z = at(2), grade = (at(30) - z) / 30;
    // The survey may have continued the lower road into the outer
    // lane. One edge must carry the grade all the way up to the join.
    if (!(z - a.base > 4 && z - a.base < 7 && Math.abs(grade) < .07 && Math.abs(read(b.x, b.y) - z) < .6 &&
        [-1, 1].some(sign => [2, 6, 12, 18, 24, 28].filter(s => Math.abs(at(s, sign * a.half * .65) - z - grade * s) < .35).length >= 5))) continue;
    const rise = sample(b.k)(...b.start) - z, run = gap(b.start, b.deck[0]);
    if (!(rise > 0 && rise < .11 * run)) continue;
    const cx = (a.x + b.x) / 2, cy = (a.y + b.y) / 2;
    const axis = Math.hypot(a.end[0] - cx, a.end[1] - cy);
    const ux = (a.end[0] - cx) / axis, uy = (a.end[1] - cy) / axis;
    if (!(axis > 20 && inside(cx + 82 * ux, cy + 82 * uy, 12))) continue;
    // A divided approach can share a coarse height grid with a
    // descending slip road. Even if the two spans agree at the centre,
    // a wheel can hit a large step where their grids change. Extend the
    // incoming centre grade across its own half-width at the joint.
    const incoming = ways.find(w => w.bridge && w.level && w.level !== decks[b.k].level &&
      w.pts.length >= 2 && from(b.start, w.pts));
    if (incoming) {
      const k = decks.findIndex(d => d.kind === 'bridge' && d.level === incoming.level);
      const [p, q] = from(b.start, incoming.pts)!, len = gap(p, q);
      if (levels[k] && len > 16) {
        const dx = (q[0] - p[0]) / len, dy = (q[1] - p[1]) / len;
        const h = sample(k), top = z + rise;
        const slope = (h(p[0] + dx * 14, p[1] + dy * 14) - top) / 14;
        if (Math.abs(h(...p) - top) < .3 && Math.abs(slope) < .08) {
          // A lattice edit here would also raise the neighbouring
          // branch. Use the same narrow profile as a stair landing.
          const point = (s: number): [number, number, number] =>
            [p[0] + dx * s, p[1] + dy * s, top + ref + slope * s];
          const w = Math.min(4, incoming.width ?? 0);
          if (w >= 3 && !decks[k].ramps?.length && inside(...p, w / 2 + .1) &&
              inside(p[0] + dx * 14, p[1] + dy * 14, w / 2 + .1))
            decks[k].ramps = [{ w, feather: .7, pts: [point(-2), point(14)] }];
        }
      }
    }
    for (const p of [a, b]) {
      const hm = levels[p.k], tunnel = levels[p.floor];
      for (let j = 1; j < n - 1; j++) for (let i = 1; i < n - 1; i++) {
        const u = x0 + i * step, v = y0 + j * step, id = j * n + i;
        if (Number.isFinite(hm[id]) && p.deck.some((q, idx) => idx && segDist(u, v, p.deck[idx - 1], q) < p.half + 6)) {
          const s = ((u - p.deck[0][0]) * (p.start[0] - p.deck[0][0]) + (v - p.deck[0][1]) * (p.start[1] - p.deck[0][1])) / run;
          hm[id] = p === a ? z : z + rise * Math.max(0, Math.min(1, s / run));
        }
        // Both tunnel grids must agree where the lanes merge. Ease
        // down to the original floor before the next tile.
        const s = (u - cx) * ux + (v - cy) * uy;
        if (s >= -6 && s < 80 && Math.abs((v - cy) * ux - (u - cx) * uy) < 14)
          tunnel[id] += (z - tunnel[id]) * fade(s / 80);
      }
    }
    landings.push({ x, y, dx, dy, half: a.half, z: z + ref, length: 32, grade });
    return [a, b].map(({ x, y, dx, dy, half }) => ({ x, y, dx, dy, half, z: z + ref, depth: 3, skew: 0, left: true, right: true, elevated: true }));
  }
  return [];
}

// Where a divided highway spans a road exactly on a tile boundary,
// the seam itself can slope across the lane. Both tiles have the full
// crossing ways and the very same edge samples. Use only those as
// evidence, never the fit or a sample from the interior of either tile.
export interface Underpass extends ApproachPair { top: number; horizontal: boolean }
export function underpassSeams(ways: Way[], box: Bounds, read: Read, ref: number) {
  const decks = ways.filter(e => e.bridge && e.level && e.level > 0);
  const cuts: Underpass[] = [];
  if (!decks.length) return cuts;
  for (const e of ways) {
    if (e.bridge || e.level || e.tunnel || e.levels || !e.width || e.width < 5 || e.width > 12) continue;
    const half = e.width / 2;
    for (let i = 1; i < e.pts.length; i++) {
      const [a, b] = e.pts[i - 1], [u, v] = e.pts[i], len = Math.hypot(u - a, v - b);
      if (len < 12) continue;
      const dx = (u - a) / len, dy = (v - b) / len;
      for (let k = 0; k < 4; k++) {
        const horizontal = k % 2, normal = horizontal ? dy : dx;
        if (Math.abs(normal) < .95) continue;
        const s = (box[k] - (horizontal ? b : a)) / normal;
        if (s < 0 || s >= len) continue;
        const x = horizontal ? a + dx * s : box[k], y = horizontal ? box[k] : b + dy * s;
        const dist = horizontal ? Math.min(x - box[0], box[2] - x) : Math.min(y - box[1], box[3] - y);
        if (dist < 24 || cuts.some(c => Math.hypot(x - c.x, y - c.y) < 1)) continue;
        const at = (offset: number) => horizontal ? read(x + offset / Math.abs(dy), y) : read(x, y + offset / Math.abs(dx));
        const l = at(-half), r = at(half), low = Math.min(l, r);
        const high = Math.min(at(-half - 3.5), at(half + 3.5));
        if (!(Math.abs(l - r) > .4 * e.width && Math.abs(at(0) - (l + r) / 2) < .35 &&
          high > low + 4.5 && high < low + 12)) continue;
        if (!decks.some(d => d.pts.some((q, j) => j && segDist(x, y, d.pts[j - 1], q) < (d.width ?? 6) / 2 + 1 &&
          (q[k % 2] - box[k]) * (d.pts[j - 1][k % 2] - box[k]) < 0))) continue;
        const metres = (h: number) => Math.round((h + ref) * 100) / 100;
        cuts.push({ x, y, dx, dy, half, z: metres(low + .15), top: metres(high), horizontal: !!horizontal });
      }
    }
  }
  return cuts;
}

// Two retaining faces, continuing through the shared edge. Start
// both outlines on the boundary itself so the two cuts meet exactly.
const VERGE = 1.4, BACK = 2, REACH = 22;
export function seamWalls(p: Underpass, box: Bounds): Polygons {
  const d = p.horizontal ? p.dy : p.dx;
  const along = Math.sign((p.horizontal ? box[1] + box[3] - 2 * p.y : box[0] + box[2] - 2 * p.x) * d) * REACH;
  return [-1, 1].map(sign => {
    const point = (s: number, extra: number): Point2 => {
      const shift = sign * (p.half + VERGE + extra) / d;
      return [p.x + s * p.dx + (p.horizontal ? shift : 0), p.y + s * p.dy + (p.horizontal ? 0 : shift)];
    };
    return [[point(0, 0), point(along, 0), point(along, BACK), point(0, BACK)]];
  });
}

export function seamHeight(p: Underpass, x: number, y: number, h: number, ref: number, high?: boolean) {
  const along = Math.abs(p.horizontal ? (y - p.y) / p.dy : (x - p.x) / p.dx);
  const offset = Math.abs((y - p.y) * p.dx - (x - p.x) * p.dy) - p.half - VERGE;
  if (along >= REACH || offset >= BACK) return h;
  const raised = high ?? offset > 0;
  const weight = fade(offset / BACK) * fade((along - 8) / (REACH - 8));
  return h + ((raised ? p.top : p.z) - ref - h) * weight;
}

// The two open ends of a railway can stop at opposite sides of a
// road with no tunnel polygon. A few rail-bed samples may spill onto
// the crossing. Only fill the gap between facing ends, never the rails.
export function railCrossings(ways: Way[], rails: Way[], box: Bounds, read: Read, ref: number): Landing[] {
  const tips = rails.filter(r => r.kind === 'rail' && r.pts.length > 1).flatMap(({ pts }) =>
    [[pts[0], pts[1]], [pts.at(-1)!, pts.at(-2)!]]);
  const counts = new Map<string, number>();
  for (const [p] of tips) counts.set(p.join(), 1 + (counts.get(p.join()) ?? 0));
  const free = tips.filter(([p]) => counts.get(p.join()) === 1);
  const result: Landing[] = [];
  for (const [[x, y], a] of free) for (const [[u, v], b] of free) {
    if (u < x || (u === x && v <= y)) continue;
    const length = Math.hypot(u - x, v - y);
    if (length < 20 || length > 55) continue;
    const dx = (u - x) / length, dy = (v - y) / length;
    const aligned = (i: number, j: number) => i * dx + j * dy > .98 * Math.hypot(i, j);
    if (!aligned(x - a[0], y - a[1]) || !aligned(b[0] - u, b[1] - v)) continue;
    const at = (s: number, o: number) => read(x + dx * s - dy * o, y + dy * s + dx * o);
    const low = Math.max(read(x, y), read(u, v));
    if (Math.abs(read(x, y) - read(u, v)) > 1.5 || !(at(length / 2, 0) > low + 4)) continue;
    if ([x, u].some(q => Math.min(q - box[0], box[2] - q) <= Math.abs(dy) * 8) ||
        [y, v].some(q => Math.min(q - box[1], box[3] - q) <= Math.abs(dx) * 8)) continue;
    const heights = [.25, .5, .75].flatMap(f => [-7, 7].map(o => at(f * length, o))).sort((a, b) => a - b);
    if (!(heights[0] > low + 3 && heights[5] - heights[0] < 2)) continue;
    const across = ([i, j]: Point2) => (j - y) * dx - (i - x) * dy;
    const crosses = ways.some(w => !w.bridge && !w.tunnel && !w.level && w.pts.some((q, k) =>
      k && across(q) * across(w.pts[k - 1]) <= 0 && segDist((x + u) / 2, (y + v) / 2, w.pts[k - 1], q) < 6));
    if (!crosses) continue;
    // Keep occupied tracks and branches clear, including lines
    // whose endpoints both lie outside the potential cover.
    const occupied = rails.some(r => r.pts.some((q, k) => {
      if (!k || q === a || q === b || r.pts[k - 1] === a || r.pts[k - 1] === b) return false;
      for (let s = 2; s < length; s += 2)
        if (segDist(x + dx * s, y + dy * s, r.pts[k - 1], q) < 7.5) return true;
      return false;
    }));
    if (occupied) continue;
    result.push({ x, y, dx, dy, length, z: (heights[2] + heights[3]) / 2 + ref, half: 4.5, cover: true, grade: 0 });
  }
  return result;
}

// A short span can begin just beyond a tile edge. Both tiles have
// the two approach roads but only one has the deck. Require a divided
// road, opposite directions and aligned endpoints. A large difference
// between two otherwise level carriageways at the common edge gives
// both tiles the same evidence for the missing upper approach.
export function dividedLandings(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number) {
  const tips = [];
  for (const w of ways) {
    if (!w.oneway || !w.width || w.width < 10 || w.level || w.bridge || w.tunnel || w.levels ||
        (w.hw !== 'trunk' && w.hw !== 'motorway') || w.pts.length < 2) continue;
    for (const start of [true, false]) {
      const [[x, y], [u, v]] = start ? w.pts : [w.pts.at(-1)!, w.pts.at(-2)!];
      const len = Math.hypot(u - x, v - y), dx = (u - x) / len, dy = (v - y) / len;
      if (len < 12) continue;
      for (let k = 0; k < 4; k++) {
        const axis = k % 2, normal = axis ? dy : dx;
        const s = (box[k] - (axis ? y : x)) / normal;
        if (Math.abs(normal) < .93 || s < 2 || s > 7 || s + 6 > len) continue;
        const a = axis ? x + dx * s : box[k], b = axis ? box[k] : y + dy * s;
        const across = axis ? a : b;
        if (Math.min(across - box[1 - axis], box[3 - axis] - across) < 30) continue;
        const h = read(a, b) + ref;
        if (![-3, 3].every(d => Math.abs(read(a + axis * d, b + (1 - axis) * d) + ref - h) < .4)) continue;
        tips.push({ x, y, dx, dy, start, k, h, half: w.width / 2, hw: w.hw });
      }
    }
  }
  const out: Landing[] = [];
  for (const a of tips) for (const b of tips) {
    if (a.k !== b.k || a.start === b.start || a.hw !== b.hw || a.dx * b.dx + a.dy * b.dy < .99) continue;
    const { x, y, dx, dy, half } = a;
    const distance = Math.abs((b.x - x) * dy - (b.y - y) * dx);
    if (distance < half + b.half - 1 || distance > half + b.half + 4 ||
        Math.abs((b.x - x) * dx + (b.y - y) * dy) > 3 || b.h - a.h < 3 || b.h - a.h > 6) continue;
    const z = Math.round(b.h * 10) / 10;
    const inside = (x: number, y: number) => x >= box[0] && y >= box[1] && x <= box[2] && y <= box[3];
    const approach = { x, y, dx, dy, half, z, grade: 0, length: 19, shortSpan: true };
    if (!inside(x, y)) {
      // The span is in the next tile. Confirm that the low road
      // really was at the companion's height before the collapse.
      if (Math.abs(read(x + dx * 18, y + dy * 18) + ref - z) < .75) out.push(approach);
      continue;
    }
    const deck = ways.find(w => w.bridge && w.level && w.width === a.half * 2 && w.pts.length === 2 &&
      w.pts.some(([u, v]) => x === u && y === v));
    if (!deck) continue;
    const k = decks.findIndex(d => d.kind === 'bridge' && d.level === deck.level);
    if (!levels[k]) continue;
    const [u, v] = deck.pts.find(([i, j]) => x !== i || y !== j) ?? [x, y];
    const len = Math.hypot(u - x, v - y), ux = (u - x) / len, uy = (v - y) / len;
    if (len < 8 || len > 24 || ux * dx + uy * dy > -.98) continue;
    const hm = levels[k], n = Math.sqrt(hm.length), step = (box[2] - box[0]) / (n - 1);
    const span = heightSampler(hm, box, n, step);
    if (!inside(u + 16 * ux, v + 16 * uy)) continue;
    const far = read(u + 16 * ux, v + 16 * uy) + ref;
    if (!(Math.abs(far - z) < 1 && span(x, y) + ref < z - 1 && span(u, v) + ref < far - 1)) continue;
    out.push(approach);
    const grade = (far - z) / (len + 16);
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const px = box[0] + i * step - x, py = box[1] + j * step - y, s = px * ux + py * uy;
      if (s < -5 || s > len + 5 || Math.abs(px * uy - py * ux) > half + 4) continue;
      const id = j * n + i;
      hm[id] = Math.max(hm[id], z - ref + grade * s);
    }
    out.push({ x: u, y: v, dx: ux, dy: uy, half, z: z + len * grade, grade, length: 16, shortSpan: true });
  }
  return out;
}

// A single lane on a divided deck can pick up the height below the
// outer kerb in the first grid cell. Only extend a level section back
// to the joint if the ground approach confirms the same centre height.
function deckEnd(w: Way, roads: Way[], box: Bounds, deck: Read, ground: Read, ref: number, ramps: Ramp[]) {
  if (!w.oneway || !w.width || w.width < 3 || w.width > 5 || !w.kerb || w.pts.length !== 2) return;
  const [right, left] = w.kerb;
  if (!left || !right || left + right < 1.4 * w.width || left + right > 2 * w.width) return;
  const half = Math.max(left, right) + 1;
  for (const end of [0, 1]) {
    const [x, y] = w.pts[end], [u, v] = w.pts[1 - end], len = Math.hypot(u - x, v - y);
    if (len < 30 || Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 20) continue;
    const dx = (u - x) / len, dy = (v - y) / len;
    const at = (s: number, d = 0) => deck(x + dx * s - dy * d, y + dy * s + dx * d);
    const cross = (s: number) => Math.abs(at(s, 1.5) - at(s, -1.5));
    const h = at(0), mid = at(8), approach = ground(x, y);
    if (!(cross(0) > .6 && cross(8) < .1 && cross(12) < .1 && Math.abs(approach - h) < .2 &&
        Math.abs(h - mid) < .45 && Math.abs(at(12) - mid) < .25 &&
        Math.abs(ground(x - dx * 2, y - dy * 2) - approach) < .25)) continue;
    if (roads.some(e => e !== w && e.pts.some((q, i) => i &&
        segDist(x + dx * 5, y + dy * 5, e.pts[i - 1], q) < half + (e.width ?? 3) / 2))) continue;
    const point = (s: number, z: number): [number, number, number] => [x + dx * s, y + dy * s, z + ref];
    ramps.push({ w: 2 * half, feather: 1.5, bounds: box, pts: [point(-4, h - (mid - h) / 2), point(8, mid), point(14, at(14))] });
  }
}

// Merge lanes have separate approach heights until their paths meet.
// A coarse cell can span both lanes and tip each one towards the other.
function mergingDeck(w: Way, roads: Way[], box: Bounds, at: Read, ref: number, ramps: Ramp[]) {
  if (!w.oneway || !w.width || w.width > 5 || w.width < 3 || w.pts.length < 2) return;
  const [x, y] = w.pts[0], [u, v] = w.pts[1], end = w.pts.at(-1)!;
  const length = Math.hypot(u - x, v - y);
  if (length < 26 || !roads.some(e => e !== w && e.oneway && e.pts.length > 1 &&
    Math.hypot(e.pts.at(-1)![0] - end[0], e.pts.at(-1)![1] - end[1]) < .3 &&
    Math.hypot(e.pts[0][0] - x, e.pts[0][1] - y) < 12)) return;
  const dx = (u - x) / length, dy = (v - y) / length;
  const z = (s: number, t = 0) => at(x + dx * s - dy * t, y + dy * s + dx * t);
  const pts: Ramp['pts'] = [];
  let cross = 0;
  for (let s = 0; s <= 24; s += 4) {
    const h = z(s);
    if (!Number.isFinite(h) || s && Math.abs(h - z(s - 4)) > .92) return;
    if (s > 0) cross = Math.max(cross, Math.abs(z(s, 1.4) - z(s, -1.4)));
    pts.push([x + dx * s, y + dy * s, h + ref]);
  }
  if (cross > .4 && cross < 1.2) ramps.push({ w: w.width + 1.5, feather: 1, bounds: box, pts });
}

// On a single straight span the inner wheel paths can give a stable
// grade even when the last grid cell samples a different elevation.
function straightDeck(w: Way, roads: Way[], box: Bounds, at: Read, ref: number, ramps: Ramp[]) {
  if (w.oneway || w.pts.length !== 2 || !w.width || w.width < 5 || w.width > 10) return;
  const [[x, y], [u, v]] = w.pts, length = Math.hypot(u - x, v - y);
  if (length < 25 || length > 100 || Math.min(x - box[0], box[2] - x, y - box[1], box[3] - y, u - box[0], box[2] - u, v - box[1], box[3] - v) < w.width) return;
  if (roads.some(e => e !== w && e.pts.some((p, i) => i && segDist(...p, [x, y], [u, v]) < w.width! &&
    Math.hypot(p[0] - x, p[1] - y) > .3 && Math.hypot(p[0] - u, p[1] - v) > .3))) return;
  if (ramps.some(r => r.pts.some(([a, b]) => Math.hypot(a - x, b - y) < 1))) return;
  const dx = (u - x) / length, dy = (v - y) / length;
  const z = (s: number, t = 0) => at(x + dx * s - dy * t, y + dy * s + dx * t);
  const a = z(0), b = z(length);
  if (!(Math.abs(a - b) < .07 * length)) return;
  let bad = 0;
  for (let s = 1; s < length; s++) {
    const mid = a + (b - a) * s / length;
    if (!(Math.abs(z(s) - mid) < .32 && Math.min(Math.abs(z(s, 1) - mid), Math.abs(z(s, -1) - mid)) < .22)) return;
    const edge = w.width / 2 - .7;
    if (Math.abs(z(s, edge) - z(s, -edge)) > .6) bad++;
  }
  if (bad >= 3) ramps.push({ w: w.width + 4, feather: 1.6, bounds: box, pts: [[x, y, a + ref], [u, v, b + ref]] });
}

// A coarse deck grid can mix two carriageways of a viaduct. The
// resulting teeth occur along just one kerb. Only carry the inner
// grade across when it stays nearly level across both wheel paths
// and changes gently along the deck. Never alter the shared grid.
export function deckEdges(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, ref: number, ground?: Read) {
  for (const [k, deck] of decks.entries()) {
    if (deck.kind !== 'bridge' || deck.ramps?.length || !levels[k]) continue;
    const roads = ways.filter(w => w.level === deck.level && w.bridge);
    const n = Math.sqrt(levels[k].length), step = (box[2] - box[0]) / (n - 1);
    const at = heightSampler(levels[k], box, n, step);
    const ramps: Ramp[] = [];
    for (const w of roads) {
      straightDeck(w, roads, box, at, ref, ramps);
      mergingDeck(w, roads, box, at, ref, ramps);
      if (ground) deckEnd(w, roads, box, at, ground, ref, ramps);
      if (!w.oneway || !w.width || w.width < 8) continue;
      const half = w.width / 2;
      let pts: Ramp['pts'] = [], uneven = 0;
      const finish = () => {
        if (pts.length >= 24 && uneven >= 2) {
          // Leave at least six metres at each end for the transition.
          const line = pts.filter((_, j) => j % 6 === 0 && j <= pts.length - 7 || j === pts.length - 1);
          ramps.push({ w: 2 * half + .6, feather: 1, bounds: box, pts: line });
        }
        pts = []; uneven = 0;
      };
      for (let j = 1; j < w.pts.length; j++) {
        const [x, y] = w.pts[j - 1], [u, v] = w.pts[j];
        const d = Math.hypot(u - x, v - y), dx = (u - x) / d, dy = (v - y) / d;
        const start = Math.max(0, Math.floor(Math.max(box[0] - x, box[1] - y, x - box[2], y - box[3])));
        const end = d - Math.max(0, box[0] - u, box[1] - v, u - box[2], v - box[3]);
        for (let s = start; s < end; s++) {
          const a = x + s * dx, b = y + s * dy;
          if (Math.min(a - box[0], box[2] - a, b - box[1], box[3] - b) < 1 ||
            j === 1 && s < 10 || j === w.pts.length - 1 && s > d - 10) { finish(); continue; }
          const h = (t: number) => at(a - t * dy, b + t * dx) + ref;
          const mid = h(0), last = pts.at(-1);
          if (last && (Math.abs(last[2] - mid) > .085 || Math.hypot(a - last[0], b - last[1]) > 1.1)) finish();
          if (!(Math.abs(h(-1.5) - mid) < .07 && Math.abs(h(1.5) - mid) < .07) ||
              roads.some(e => e !== w && e.pts.some((q, i) => i && segDist(a, b, e.pts[i - 1], q) < half + (e.width ?? 3) / 2))) {
            finish(); continue;
          }
          if (Math.max(Math.abs(h(half - .6) - mid), Math.abs(h(.6 - half) - mid)) > .3) uneven++;
          pts.push([a, b, mid]);
        }
      }
      finish();
    }
    if (ramps.length) deck.ramps = ramps;
  }
}

export interface Flyover {
  x: number; y: number; radius: number; z: number; gx: number; gy: number;
  centre?: { z: number; gx: number; gy: number };
  upper: Point2; axis: Point2; limit: Point2; tracks: [Point2, Point2][];
  from: number; to: number; stub: Point2; join: Point2; overlap: number;
}

// The three approach elevations describe the bank, but the fitted lane
// around an island can sit above it. Interpolate the enclosed surface
// from a full turn of lane samples. Opposite samples cancel the offset
// in the least-squares slopes. Reject partial coverage and split levels.
export function ringPlane(p: Flyover, height: Read, ref: number) {
  const count = 16;
  let z = 0, gx = 0, gy = 0;
  const samples = [];
  for (let i = 0; i < count; i++) {
    const angle = 2 * Math.PI * i / count;
    const u = Math.cos(angle) * p.radius, v = Math.sin(angle) * p.radius;
    const h = height(p.x + u, p.y + v) + ref;
    if (!(Math.abs(h - p.z) < 2)) return;
    samples.push({ u, v, h });
    z += h / count;
    gx += u * h;
    gy += v * h;
  }
  gx *= 2 / (count * p.radius ** 2);
  gy *= 2 / (count * p.radius ** 2);
  if (Math.hypot(gx, gy) < .09 && samples.every(({ u, v, h }) => Math.abs(z + u*gx + v*gy - h) < .15))
    return { z, gx, gy };
}

// Cut the bank parallel to the lower carriageway. The two sides of the
// cut need separate heights even where they share the same plan position.
export function flyoverWall(p: Flyover): Polygons {
  const [a, b] = p.axis;
  const point = (s: number, d: number): Point2 => [p.x + s * b + a * d, p.y - s * a + b * d];
  const d = (p.stub[0] - p.x) * a + (p.stub[1] - p.y) * b - .45;
  return [[[point(-28, d), point(28, d), point(28, d + 5), point(-28, d + 5)]]];
}

export function flyoverHeight(p: Flyover, x: number, y: number, h: number, ref: number, high?: boolean) {
  const u = x - p.x, v = y - p.y;
  if (Math.abs(u) > 31 || Math.abs(v) > 31) return h;
  const away = (x - p.stub[0]) * p.axis[0] + (y - p.stub[1]) * p.axis[1];
  if (away < (high === undefined ? -.45 : high ? -.55 : 2)) return h;
  const beyond = (x - p.upper[0]) * p.limit[0] + (y - p.upper[1]) * p.limit[1];
  let w = fade((Math.hypot(u, v) - 18) / 13) * fade((beyond - 2) / 3);
  if (!w) return h;
  for (const [a, b] of p.tracks) w = Math.min(w, fade((7 - segDist(x, y, a, b)) / 4));
  let z = p.z + p.gx * u + p.gy * v;
  if (p.centre) {
    const r = Math.hypot(u, v) / p.radius;
    z += (p.centre.z + p.centre.gx * u + p.centre.gy * v - z) * fade((r - .9) / .4);
  }
  return h + (z - ref - h) * w;
}

// A mini-roundabout between spans can be mapped as ground, with a tiny
// bridge connector descending to the road underneath. Recover its plane
// only when all three arms independently agree on the elevated surface.
export function flyover(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number, rails: Way[] = []): Flyover | undefined {
  const dist = (a: Point2, b: Point2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const near = (a: Point2, b: Point2) => dist(a, b) < .3;
  const ends = (w: Way) => [w.pts[0], w.pts.at(-1)!];
  const other = (w: Way, p: Point2) => near(w.pts[0], p) ? w.pts.at(-1)! : near(w.pts.at(-1)!, p) ? w.pts[0] : undefined;
  const ground = (w: Way) => !w.bridge && !w.level && !w.tunnel;
  for (const [index, deck] of decks.entries()) for (const r of deck.ramps ?? []) {
    if (r.w < 5 || deck.kind !== 'bridge' || !deck.level || !levels[index] || r.pts.length < 2) continue;
    const [[sx, sy, lo], [jx, jy, hi]] = [r.pts[0], r.pts.at(-1)!].sort((a, b) => a[2] - b[2]);
    const stub: Point2 = [sx, sy], join: Point2 = [jx, jy], len = dist(stub, join);
    if (hi - lo < 4 || hi - lo > 10 || len > 15 || len < 3 || (hi - lo) / len < .45 || Math.abs(read(sx, sy) + ref - lo) > .5) continue;
    const onward = ways.find(w => w.bridge && w.level && w.level !== deck.level && other(w, join) && dist(other(w, join)!, join) > 30);
    if (!onward?.level) continue;
    const k = decks.findIndex(d => d.level === onward.level && d.kind === 'bridge');
    if (!levels[k] || !onPolygons(decks[k].polys ?? [])(sx, sy)) continue;
    const overlap = deck.polys?.findIndex(poly => poly[0].every(p => segDist(...p, stub, join) < r.w) &&
      onPolygons([poly])((sx + jx) / 2, (sy + jy) / 2)) ?? -1;
    // Reconciliation can move a fully covered connector onto the onward
    // deck and remove its duplicate outline. Require the actual connection
    // on that deck in its place. There is then no polygon left to hide.
    if (overlap < 0 && !ways.some(w => w.bridge && w.level === onward.level &&
        near(other(w, stub) ?? stub, join))) continue;
    const n = Math.sqrt(levels[k].length), step = (box[2] - box[0]) / (n - 1);
    const at = heightSampler(levels[k], box, n, step);
    if (!(Math.abs(at(jx, jy) + ref - hi) < .4)) continue;

    const links = ways.filter(w => w.oneway && ground(w));
    const arms = links.filter(w => other(w, stub));
    if (arms.length !== 2) continue;
    const [entry, exit] = arms.map(w => other(w, stub)!);
    const ring = links.filter(w => w.pts.every(p => dist(p, stub) < 29) && !arms.includes(w));
    if (ring.length < 3 || !ring.some(w => other(w, entry) && near(other(w, entry)!, exit)) ||
        !ring.every(w => ring.some(next => near(w.pts.at(-1)!, next.pts[0])))) continue;
    const pts = ring.flatMap(w => w.pts);
    const x = pts.reduce((a, p) => a + p[0], 0) / pts.length, y = pts.reduce((a, p) => a + p[1], 0) / pts.length;
    const centre: Point2 = [x, y], radii = pts.map(p => dist(p, centre));
    const radius = radii.reduce((a, b) => a + b) / radii.length;
    if (radius < 6 || radius > 10 || radii.some(d => Math.abs(d - radius) > 1)) continue;
    if (Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 35) continue;

    const span = ways.find(w => w.bridge && w.level === deck.level && dist(w.pts[0], w.pts.at(-1)!) > 32 && ends(w).some(p => dist(p, centre) < 19));
    if (!span) continue;
    const upper = ends(span).find(p => dist(p, centre) < 19)!, far = other(span, upper)!;
    const top = read(...upper) + ref;
    if (!(Math.abs(top - hi) < 2)) continue;
    const limit: Point2 = [(far[0] - upper[0]) / dist(far, upper), (far[1] - upper[1]) / dist(far, upper)];
    const split = ways.filter(w => ground(w) && !w.oneway && dist(w.pts[0], w.pts.at(-1)!) > 50).flatMap(ends)
      .find(p => dist(p, centre) < 35 && Math.abs(read(...p) + ref - hi) < 2 &&
        links.filter(w => other(w, p) && pts.some(q => near(other(w, p)!, q))).length === 2);
    if (!split) continue;
    const a = upper[0] - sx, b = upper[1] - sy, c = split[0] - sx, d = split[1] - sy, det = a * d - b * c;
    const dz = read(...split) + ref - hi, gx = ((top - hi) * d - b * dz) / det, gy = (a * dz - (top - hi) * c) / det;
    if (!(Math.hypot(gx, gy) < .09)) continue;

    // Require a separate low road passing under the connector, with
    // enough room between its kerb and the high end of the bank.
    let axis: Point2 | undefined;
    for (const w of ways) if (ground(w) && w.width && w.width >= 6) for (let i = 1; i < w.pts.length; i++) {
      const a = w.pts[i - 1], b = w.pts[i], d = segDist(sx, sy, a, b);
      if (d < w.width / 2 + 1.1 || d > w.width / 2 + 3 || segDist(jx, jy, a, b) > w.width / 2) continue;
      const nx = (a[1] - b[1]) / dist(a, b), ny = (b[0] - a[0]) / dist(a, b);
      const sign = Math.sign((x - a[0]) * nx + (y - a[1]) * ny);
      if (!(Math.abs(read(sx - sign * nx * d, sy - sign * ny * d) + ref - lo) < 1.5)) continue;
      axis = [sign * nx, sign * ny];
    }
    if (!axis) continue;
    const tracks = rails.flatMap(w => w.pts.slice(1).map((b, i): [Point2, Point2] => [w.pts[i], b])).filter(([a, b]) => segDist(x, y, a, b) < 40);

    // Keep the link for traffic. Ease both decoded bridge grids into the
    // same plane used for the ground between them, leaving tile seams fixed.
    for (const p of r.pts) p[2] = hi + gx * (p[0] - sx) + gy * (p[1] - sy);
    for (let j = 1; j < n - 1; j++) for (let i = 1; i < n - 1; i++) {
      const u = box[0] + i * step - sx, v = box[1] + j * step - sy, cell = j * n + i;
      const t = (u * (jx - sx) + v * (jy - sy)) / len;
      const s = (u - a) * limit[0] + (v - b) * limit[1];
      const z = hi + gx * u + gy * v - ref;
      levels[k][cell] += (z - levels[k][cell]) * fade((t - 1) / 13) * fade((Math.hypot(u, v) - 18) / 6);
      levels[index][cell] += (z - levels[index][cell]) * fade((s - 2) / 10) * fade((Math.hypot(u - a, v - b) - 10) / 5);
    }
    return { x, y, radius, z: hi + gx * (x - sx) + gy * (y - sy), gx, gy, axis, upper, limit, tracks, from: deck.level, to: onward.level, stub, join, overlap };
  }
}

// A clipped tunnel portal can cut into the inside of a sharp turn.
// Taper the notch back to the bore wall when the surveyed floor is
// continuous under the missing part of the driving lane.
export function tunnelTurns(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds) {
  for (const w of ways) {
    if (!w.tunnel || !w.level || w.pts.length < 3 || !w.width || w.width < 5) continue;
    const k = decks.findIndex(d => d.level === w.level && d.kind === 'tunnel');
    if (!levels[k]) continue;
    const n = Math.sqrt(levels[k].length), at = heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1));
    for (const pts of [w.pts, [...w.pts].reverse()]) {
      const [[a, b], [x, y], [u, v]] = pts;
      const lead = Math.hypot(a - x, b - y), run = Math.hypot(u - x, v - y);
      if (lead < 1 || lead > 8 || run < 18) continue;
      const dx = (u - x) / run, dy = (v - y) / run;
      if (Math.abs(dx * (a - x) + dy * (b - y)) > lead * .5) continue;
      const point = (s: number, d: number): Point2 => [x + dx * s - dy * d, y + dy * s + dx * d];
      const along = ([c, d]: Point2) => (c - x) * dx + (d - y) * dy;
      const side = ([c, d]: Point2) => (d - y) * dx - (c - x) * dy;
      for (const [ring] of decks[k].polys ?? []) for (let i = 0; i < ring.length; i++) {
        const p = ring[i], s = along(p), t = side(p), half = w.width / 2;
        if (s < 5 || s > 15 || Math.abs(t) < 1 || Math.abs(t) > half - .5) continue;
        const prev = ring[(i + ring.length - 1) % ring.length], next = ring[(i + 1) % ring.length];
        const outer = along(prev) > along(next) ? prev : next, lip = outer === prev ? next : prev;
        if (Math.abs(along(outer) - s) > .5 || side(outer) * Math.sign(t) < half ||
          along(lip) >= 0 || Math.abs(side(lip) - t) > 1) continue;
        const q = point(4, Math.sign(t) * (half + .3));
        if (Math.min(q[0] - box[0], q[1] - box[1], box[2] - q[0], box[3] - q[1]) < 2) continue;
        if (Math.abs(at(...q) - at(...point(4, 0))) < .2) ring[i] = q;
      }
    }
  }
}

// A straight bridge spanning a motorway can be almost level with it.
// Where the crossing straddles a tile edge, both halves must derive
// the same lift from the common lattice, independent of tile order.
export function motorwayClearance(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, lattice: Read) {
  const lower = ways.filter(e => e.hw === 'motorway' && !e.bridge && !e.tunnel && !e.level && !e.levels);
  if (!lower.length) return;
  const seen = new Set<number>();
  for (const w of ways) {
    if (!w.bridge || !w.level || w.pts.length !== 2 || !w.width || w.width > 12) continue;
    const k = decks.findIndex(d => d.level === w.level && d.kind === 'bridge');
    if (!levels[k] || decks[k].ramps?.length || seen.has(k)) continue;
    const [[x, y], [u, v]] = w.pts, length = Math.hypot(u - x, v - y);
    if (length < 70 || length > 140) continue;
    const dx = (u - x) / length, dy = (v - y) / length, n = Math.sqrt(levels[k].length), step = (box[2] - box[0]) / (n - 1);
    const deck = heightSampler(levels[k], box, n, step);
    for (let side = 0; side < 4; side++) {
      const horizontal = side % 2, normal = horizontal ? dy : dx;
      if (Math.abs(normal) < .85) continue;
      const s = (box[side] - (horizontal ? y : x)) / normal;
      if (Math.min(s, length - s) < 18) continue;
      const a = x + s * dx, b = y + s * dy;
      if ((horizontal ? Math.min(a - box[0], box[2] - a) : Math.min(b - box[1], box[3] - b)) < 22) continue;
      const crosses = lower.some(e => e.pts.some((p, i) => {
        if (!i) return false;
        const q = e.pts[i - 1];
        return (p[horizontal] - box[side]) * (q[horizontal] - box[side]) < 0 &&
          Math.abs((p[0] - q[0]) * dy - (p[1] - q[1]) * dx) > .6 * Math.hypot(p[0] - q[0], p[1] - q[1]) &&
          segDist(a, b, q, p) < (e.width ?? 7) / 2 + 9;
      }));
      if (!crosses) continue;
      const gap = Math.round((deck(a, b) - lattice(a, b)) * 10) / 10;
      if (!(gap > .5 && gap < 3.5)) continue;
      const lift = Math.min(5.5 - gap, length * .05);
      for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
        const px = box[0] + i * step - x, py = box[1] + j * step - y;
        const along = px * dx + py * dy, across = Math.abs(py * dx - px * dy);
        const end = Math.min(along, length - along);
        levels[k][j * n + i] += lift * fade((across - w.width / 2 - 4) / 5) * (1 - Math.pow(1 - 2 * Math.max(0, end) / length, 1.6));
      }
      seen.add(k);
      break;
    }
  }
}

// A bridge split into two ways can have a common endpoint tied to
// the street underneath. Look for a deep V between intact shoulders.
// The outgoing way can also be mapped as ground inside the abutment.
export function sunkenJoins(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, ground: Read, ref: number) {
  const result = splitAbutments(ways, decks, levels, box, ground, ref);
  for (const w of ways) {
    if (!w.bridge || !w.level || w.levels || !w.width || w.pts.length < 2) continue;
    const k = decks.findIndex(d => d.level === w.level && d.kind === 'bridge');
    if (!levels[k]) continue;
    const [x, y] = w.pts.at(-1)!;
    if (Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 7) continue;
    const n = Math.sqrt(levels[k].length), deck = decks[k], on = onPolygons(deck.polys ?? []);
    const at = heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1));
    const back = [...w.pts].reverse().find(([a, b]) => Math.hypot(a - x, b - y) >= 26);
    if (!back || !on(x, y)) continue;
    const len = Math.hypot(x - back[0], y - back[1]), dx = (x - back[0]) / len, dy = (y - back[1]) / len;
    const start: Point2 = [x - 26 * dx, y - 26 * dy];
    const a = at(...start), low = at(x, y);
    if (!(on(...start) && a - low > 3.5 && a - low < 8)) continue;
    for (const e of ways) {
      if (e === w || e.levels || e.tunnel || !e.bridge || e.level !== w.level || !e.width || e.pts.length < 2 ||
        Math.hypot(e.pts[0][0] - x, e.pts[0][1] - y) > .1) continue;
      const end = e.pts.find(([u, v]) => Math.hypot(u - x, v - y) >= 26);
      if (!end) continue;
      const length = Math.hypot(end[0] - x, end[1] - y), ux = (end[0] - x) / length, uy = (end[1] - y) / length;
      if (dx * ux + dy * uy < .94) continue;
      const finish: Point2 = [x + 26 * ux, y + 26 * uy];
      const b = at(...finish);
      if (!(on(...finish) && b - low > 3.5 && Math.abs(b - a) < 1.8)) continue;
      const half = Math.max(w.width, e.width) / 2 + 1;
      (deck.ramps ??= []).push({ w: 2 * half + 4, feather: 2, bounds: box, pts: [[...start, a + ref], [x, y, (a + b) / 2 + ref], [...finish, b + ref]] });
      break;
    }
  }
  return result;
}

// A wide survey outline sometimes duplicates the narrower road slab
// through an entire ramp merge. Keep its outer parapets but carry the
// assigned surface through the overlap, just above the supporting slab.
export function overlappingRamps(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, ref: number) {
  const links = ways.filter(w => w.hw === 'motorway_link' && w.bridge && w.level && !w.levels && w.pts.length > 1);
  if (links.length < 3 || decks.length < 2) return;
  for (const [k, d] of decks.entries()) {
    if (d.kind !== 'bridge' || !levels[k] || d.ramps?.length ||
      ways.some(e => e.level === d.level || e.levels?.some(([, l]) => l === d.level))) continue;
    const on = onPolygons(d.polys ?? []);
    const n = Math.sqrt(levels[k].length), step = (box[2] - box[0]) / (n - 1);
    const outer = heightSampler(levels[k], box, n, step);
    for (const w of links) {
      const [x, y] = w.pts[0];
      if (!on(x, y)) continue;
      const incoming = links.filter(e => e.level === w.level && e !== w &&
        Math.hypot(e.pts.at(-1)![0] - x, e.pts.at(-1)![1] - y) < .1);
      const j = decks.findIndex(t => t.kind === 'bridge' && t.level === w.level);
      if (incoming.length !== 2 || !levels[j]) continue;
      const inner = withRamps(heightSampler(levels[j], box, n, step), decks[j].ramps, ref);
      if (!(Math.abs(inner(x, y) - outer(x, y)) < 1)) continue;
      const runs = incoming.map(e => {
        const pts: Ramp['pts'] = [[x, y, inner(x, y) + ref - .18]];
        for (let i = e.pts.length - 1; i > 0; i--) {
          const [a, b] = e.pts[i], [u, v] = e.pts[i - 1];
          const count = Math.ceil(Math.hypot(u - a, v - b) / 3);
          for (let m = 1; m <= count; m++) {
            const px = a + (u - a) * m / count, py = b + (v - b) * m / count;
            const h = inner(px, py);
            if (!Number.isFinite(h) || !on(px, py)) return pts;
            pts.push([px, py, h + ref - .18]);
          }
        }
        return pts;
      });
      if (!runs.every(r => r.length >= 11 && r.some(([a, b, z]) => z - ref - outer(a, b) > 2))) continue;
      const [a, b] = w.pts[1];
      if (Math.hypot(a - x, b - y) < 5) continue;
      if (!on(a, b) || !Number.isFinite(inner(a, b))) continue;
      d.ramps = runs.map((pts, i) => {
        pts.unshift([a, b, inner(a, b) + ref - .18]);
        return { w: (incoming[i].width ?? 4) + 10, pts, feather: 3, bounds: box };
      });
      break;
    }
  }
}

// A divided road can leave its mapped bridge before the end of the
// physical slab. At a tile cut, use the intact lane at the same cut
// as a shared datum. Both tiles have the two ground links.
function splitAbutments(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, ground: Read, ref: number) {
  const tips = [];
  for (const w of ways) {
    if (!w.oneway || w.level || w.levels || w.bridge || w.tunnel || !w.width || w.width < 6 || w.pts.length < 2) continue;
    for (const outgoing of [true, false]) {
      const [[x, y], [a, b]] = outgoing ? w.pts : [w.pts.at(-1)!, w.pts.at(-2)!];
      const len = Math.hypot(a - x, b - y), dx = (a - x) / len, dy = (b - y) / len;
      for (let side = 0; side < 4; side++) {
        const axis = side % 2, normal = axis ? dy : dx;
        const s = (box[side] - (axis ? y : x)) / normal;
        if (!(Math.abs(normal) > .75 && s >= 6 && s <= 16 && s < len + 2)) continue;
        const u = axis ? x + dx * s : box[side], v = axis ? box[side] : y + dy * s;
        const inset = side < 2 ? .2 : -.2;
        const k = decks.findIndex(d => d.kind === 'bridge' && onPolygons(d.polys ?? [])(u + (axis ? 0 : inset), v + (axis ? inset : 0)));
        if (!levels[k]) continue;
        const n = Math.sqrt(levels[k].length), at = heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1));
        tips.push({ x, y, dx, dy, s, side, outgoing, k, z: at(u, v), h: ground(u, v), w });
      }
    }
  }
  const joins: Landing[] = [];
  for (const p of tips) for (const q of tips) {
    if (p.side !== q.side || p.k !== q.k || p.outgoing === q.outgoing || p.w.hw !== q.w.hw ||
        p.dx * q.dx + p.dy * q.dy < .98 || Math.abs(p.s - q.s) > 4) continue;
    const { x, y, dx, dy } = p, separation = Math.abs((x - q.x) * dy - (y - q.y) * dx);
    if (!(separation > 5 && separation < 12 && q.z - p.z > 3 && q.z - p.z < 7 &&
      Math.abs(q.h - q.z) < .5 && Math.abs(p.h - q.h) < 2 && p.h - p.z > 1)) continue;
    const deck = decks[p.k], half = p.w.width! / 2 + 1;
    const z = Math.round((q.z + ref) * 10) / 10;
    const point = (s: number): [number, number, number] => [
      (x + q.x) / 2 + dx * s, (y + q.y) / 2 + dy * s, z,
    ];
    const start = point(-38);
    // Keep the fit between the two kerbs through the bend.
    const back = ways.find(w => w.bridge && w.level === deck.level && w.pts.at(-1)?.[0] === x && w.pts.at(-1)?.[1] === y);
    const bend = back?.pts.slice().reverse().find(([a, b]) => Math.hypot(a - x, b - y) >= 40);
    if (bend && Math.hypot(bend[0] - x, bend[1] - y) < 55) {
      start[0] = bend[0] + (q.x - x) / 2;
      start[1] = bend[1] + (q.y - y) / 2;
    }
    (deck.ramps ??= []).push({ w: 2 * half + separation + 8, feather: 4, pts: [start, point(0), point(25)] });
    joins.push({ x, y, dx, dy, z, half, grade: 0, length: 26, continuation: deck.level });
  }
  return joins;
}

// A short underpass may be mapped twice, as a tunnel below and a bridge
// above. The bare-earth survey can then climb from the lane to the tracks
// within the width of the road. Keep the two surfaces apart at a straight
// retaining face. Only fit complete spans with daylight at road height.
export interface BoxPass extends Omit<ApproachPair, 'z'> {
  level: number; length: number; profile: number[]; top: number; deck: number; before: number; after: number;
}
export function boxPasses(ways: Way[], decks: Deck[], levels: Float32Array[], box: Bounds, read: Read, ref: number) {
  const result: BoxPass[] = [];
  if (!ways.some(w => w.tunnel) || !decks.some(d => d.kind === 'bridge')) return result;
  const sample = (k: number) => {
    const n = Math.sqrt(levels[k].length);
    return heightSampler(levels[k], box, n, (box[2] - box[0]) / (n - 1));
  };
  for (const w of ways) {
    if (!w.tunnel || !w.level || !w.width || w.width < 5 || w.width > 12 || w.pts.length !== 2) continue;
    const k = decks.findIndex(d => d.kind === 'tunnel' && d.level === w.level);
    if (!levels[k]) continue;
    const [[x, y], [u, v]] = w.pts, length = Math.hypot(u - x, v - y);
    if (length < 16 || length > 65) continue;
    // The routing graph lists both directions of a two-way street.
    if (result.some(p => Math.hypot(p.x - u, p.y - v) < .1 && Math.hypot(p.x + p.dx * p.length - x, p.y + p.dy * p.length - y) < .1)) continue;
    const dx = (u - x) / length, dy = (v - y) / length, half = w.width / 2 + .65;
    const point = (s: number, off = 0): Point2 => [x + dx * s - dy * off, y + dy * s + dx * off];
    if ([-1, 1].some(sign => [0, length].some(s => {
      const [a, b] = point(s, sign * (half + BACK));
      return Math.min(a - box[0], b - box[1], box[2] - a, box[3] - b) < .1;
    }))) continue;
    const floor = sample(k), inside = onPolygons(decks[k].polys ?? []);
    const z = floor(...point(2)), end = floor(...point(length - 2));
    if (!(Math.abs(z - end) < .08 * length && Math.abs(read(x, y) - z) < 1.5 && Math.abs(read(u, v) - end) < 1.5)) continue;
    const stations = [.25, .5, .75].map(t => length * t);
    if (!stations.every(s => inside(...point(s)) && Math.abs(read(...point(s)) - floor(...point(s))) < 1.8)) continue;
    if (!stations.some(s => [-1, 1].some(sign => read(...point(s, sign * (half - 1))) > floor(...point(s)) + 2))) continue;
    for (let j = 0; j < decks.length; j++) {
      const level = decks[j].level;
      if (decks[j].kind !== 'bridge' || !level || !levels[j]) continue;
      const on = onPolygons(decks[j].polys ?? []), deck = sample(j);
      if (!stations.every(s => on(...point(s)))) continue;
      const top = deck(...point(length / 2));
      if (!stations.every(s => {
        const clearance = top - floor(...point(s));
        return Math.abs(deck(...point(s)) - top) < .65 && clearance > 4 && clearance < 9;
      })) continue;
      const count = Math.ceil(length / 2);
      const profile = Array.from({ length: count + 1 }, (_, i) =>
        floor(...point(Math.max(1, Math.min(length - 1, i * length / count)))) + ref);
      if (!profile.every((h, i) => Number.isFinite(h) && (!i || Math.abs(h - profile[i - 1]) < .3))) continue;
      // Flatten a short apron only where a continuing street stays
      // at floor height and the whole blend fits inside this tile.
      const apron = (s: number, sign: number, height: number) => {
        const [a, b] = point(s), [c, d] = point(s + sign * 8);
        if (Math.min(c - box[0], d - box[1], box[2] - c, box[3] - d) < half + BACK ||
          Math.abs(read(c, d) - height) > .65) return 0;
        return ways.some(other => !other.level && !other.tunnel && !other.bridge &&
          other.pts.some(([i, j]) => Math.hypot(i - a, j - b) < .1) &&
          other.pts.some((q, i) => i && segDist(c, d, other.pts[i - 1], q) < 1.5)) ? 8 : 0;
      };
      result.push({ x, y, dx, dy, length, half, level: w.level, profile, top: top + ref,
        deck: level, before: apron(0, -1, z), after: apron(length, 1, end) });
      break;
    }
  }
  return result;
}

export function boxWalls(p: BoxPass): Polygons {
  return [-1, 1].map(sign => {
    const point = (s: number, offset: number): Point2 =>
      [p.x + s * p.dx - sign * offset * p.dy, p.y + s * p.dy + sign * offset * p.dx];
    return [[point(0, p.half), point(p.length, p.half), point(p.length, p.half + BACK), point(0, p.half + BACK)]];
  });
}

export function boxHeight(p: BoxPass, x: number, y: number, h: number, ref: number, high?: boolean) {
  const s = (x - p.x) * p.dx + (y - p.y) * p.dy;
  const offset = Math.abs((y - p.y) * p.dx - (x - p.x) * p.dy) - p.half;
  if (s <= -p.before || s >= p.length + p.after || offset >= BACK) return h;
  const t = Math.max(0, Math.min(1, s / p.length)) * (p.profile.length - 1);
  const i = Math.min(p.profile.length - 2, Math.floor(t));
  const floor = p.profile[i] + (p.profile[i + 1] - p.profile[i]) * (t - i);
  const reach = s < p.length / 2 ? p.before : p.after, depth = Math.min(s, p.length - s);
  const blend = fade(1 - depth / (p.level === 0 ? 8 : 2));
  const approach = reach ? fade(-depth / reach) : blend;
  const base = h + (floor - ref - h) * approach;
  const z = (high ?? offset > 0) ? base + (p.top - ref - base) * blend : base;
  return h + (z - h) * fade(offset / BACK);
}

// A deck spans this cutting. Its fitted ground and retaining faces
// are the visible passage, even after tracking switches to the tunnel.
export function inBoxPass(p: BoxPass, x: number, y: number, level: number) {
  const s = (x - p.x) * p.dx + (y - p.y) * p.dy;
  return level === p.level && s >= 0 && s <= p.length &&
    Math.abs((y - p.y) * p.dx - (x - p.x) * p.dy) <= p.half;
}

// A single open siding in a narrow cutting under a road. Fit both
// walls to the track and the measured low points at the two portals.
export function openCuttings(ways: Way[], others: Way[], decks: Deck[], levels: Float32Array[],
  box: Bounds, read: Read, ref: number, water: Polygons = []) {
  const result: BoxPass[] = [];
  const wet = onPolygons(water);
  for (const w of ways) {
    if (!w.bridge || !w.level || w.oneway || w.pts.length !== 2 || !w.width || w.width < 5 || w.width > 10) continue;
    const k = decks.findIndex(d => d.kind === 'bridge' && d.level === w.level);
    if (!levels[k] || !decks[k].polys?.length) continue;
    const [[a,b],[u,v]] = w.pts, span = Math.hypot(u-a,v-b);
    const cx = (a+u)/2, cy = (b+v)/2;
    if (span < 26 || span > 55 || Math.min(cx-box[0],cy-box[1],box[2]-cx,box[3]-cy) < 23 ||
        result.some(p => Math.hypot(p.x+p.dx*p.length/2-cx,p.y+p.dy*p.length/2-cy)<1)) continue;
    const rails = others.filter(e => e.kind === 'rail' && !e.bridge && !e.level && !e.tunnel &&
      e.pts.some((q,i) => i && segDist(cx,cy,e.pts[i-1],q) < 4));
    if (rails.length !== 1) continue;
    if ([...ways,...others].some(e => e !== rails[0] && !e.bridge && !e.level && !e.tunnel &&
      e.pts.some((q,i) => i && segDist(cx,cy,e.pts[i-1],q) < 12))) continue;
    const n = Math.sqrt(levels[k].length), deck = heightSampler(levels[k],box,n,(box[2]-box[0])/(n-1));
    const top = deck(cx,cy), floor = read(cx,cy);
    if (!(top-floor > 4.5 && top-floor < 9 && Math.abs(read(a,b)-deck(a,b)) < .8 &&
        Math.abs(read(u,v)-deck(u,v)) < .8 && onPolygons(decks[k].polys!)(cx,cy))) continue;
    let best = Infinity, chosen: BoxPass | undefined;
    for (let angle = -45; angle <= 45; angle += 3) {
      const theta = Math.atan2(v-b,u-a) + Math.PI/2 + angle*Math.PI/180;
      const dx = Math.cos(theta), dy = Math.sin(theta);
      const at = (s: number,t: number): Point2 => [cx+dx*s-dy*t,cy+dy*s+dx*t];
      const half = Math.max(6,span*.22);
      const ends = [-13,13].map(s => read(...at(s,0)));
      const grade = (ends[1]-ends[0])/26;
      if (!(Math.abs(grade)<.06 && Math.abs((ends[0]+ends[1])/2-floor)<.85)) continue;
      let error = 0;
      for (const s of [-13,-7,0,7,13]) for (const t of [-3,0,3]) {
        const p = at(s,t);
        error += (read(...p)-floor-grade*s)**2;
        if (!t) {
          const line = rails[0].pts;
          const offset = Math.min(...line.slice(1).map((q,i) => segDist(...p,line[i],q)));
          if (offset > half-2) error = Infinity;
          else error += .16*offset**2;
        }
        if (wet(...p)) error = Infinity;
      }
      if (!(error < Math.min(best,11)) || [-1,1].some(sign => read(...at(0,sign*(half+4))) < floor+1.6)) continue;
      best = error;
      const [x,y] = at(-13,0);
      chosen = { x,y,dx,dy,length:26,half,deck:w.level,level:0,top:top+ref-.45,
        profile:[floor+ref-13*grade,floor+ref+13*grade],before:4,after:4 };
    }
    if (chosen) result.push(chosen);
  }
  return result;
}
