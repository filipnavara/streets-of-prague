// Some bridge profiles were tied to the floor of a valley rather than
// the road on its rim. Requiring two independent carriageways to show
// the same sharp reversal distinguishes this from a climbing slip road.
import { segDist } from './network.ts';
import { heightSampler, type Ramp } from './terrain.ts';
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

export interface Landing extends ApproachPair { length: number; grade: number; tracks?: [Point2, Point2][]; cover?: boolean; shortSpan?: boolean; climb?: { level: number; shoulder: number } }

// Some short junction links absorb the entire climb to a flat deck.
// Share it with the first 20 m of the span, ending with zero grade.
function steepLink(end: Point2, ways: Way[], deck: Deck, read: Read, at: Read, ref: number,
  x: number, y: number, dx: number, dy: number, width: number, span: number, box: Bounds, rails: Way[]): Landing | undefined {
  const [u, v] = end, len = Math.hypot(u - x, v - y);
  if (!deck.level || width < 6 || width > 10 || span < 32 || len < 5 || len > 10 ||
      (u - x) * dx + (v - y) * dy < .98 * len || Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 27) return;
  const top = at(x, y), rise = top - read(u, v);
  if (!(rise > len * .28 && rise < 3.5 && Math.abs(read(x, y) - top) < .25)) return;
  const arms = ways.filter(w => w.oneway && !w.bridge && !w.tunnel && !w.level &&
    w.pts.some(([a, b]) => Math.hypot(a - u, b - v) < .3));
  if (arms.length < 2) return;

  const point = (s: number, d = 0): Point2 => [x - s * dx - d * dy, y - s * dy + d * dx];
  const on = onPolygons(deck.polys ?? []);
  for (const s of [4, 8, 12, 16, 20]) {
    const p = point(s);
    if (!on(...p) || !(Math.abs(at(...p) - top) < .3) ||
        deck.ramps?.some(r => r.pts.some(([a, b]) => Math.hypot(a - p[0], b - p[1]) < width + r.w / 2))) return;
  }

  // The parabolic part gains half as much height as a constant slope.
  const grade = rise / (len + 10), half = width / 2 + 3.5;
  const height = (s: number) => top - grade * (s < 0 ? 10 - s : (20 - s) ** 2 / 40);
  // Keep the crossing below clear. Reject nearby tracks or roads where
  // the ground would be lifted or the span would leave too little room.
  for (const w of [...rails, ...ways]) {
    if (w.bridge || w.tunnel || w.level) continue;
    for (let j = 1; j < w.pts.length; j++) {
      const a = w.pts[j - 1], b = w.pts[j];
      if (segDist(x, y, a, b) > 32) continue;
      for (let s = 6; s <= 20; s += 2) {
        const p = point(s);
        if (segDist(...p, a, b) > (w.width ?? 2) / 2 + 1) continue;
        if (!(height(s) - read(...p) > 6)) return;
      }
    }
  }

  // On the side where the bank drops away, carry the footway back
  // to the junction. Leave the cross street's own grade on the other.
  const hollow = (d: number) => height(-len * .7) - read(...point(-len * .7, d));
  const shoulder = hollow(half - 1) > 1 ? 1 : hollow(1 - half) > 1 ? -1 : 0;
  const pts: Ramp['pts'] = [];
  for (let s = -6; s <= 20; s += 2) pts.push([...point(s), height(s) + ref]);
  (deck.ramps ??= []).push({ pts, w: 2 * half + 5, feather: 2 });
  return { x, y, dx, dy, z: height(0) + ref, grade: -grade, length: len + .5, half, climb: { level: deck.level, shoulder } };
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
        if (continuation?.length === 2 && !e.oneway && !road.oneway && road.width && Math.abs(road.width - e.width) <= .5) {
          const climb = steepLink(continuation[1], ways, decks[k], read, deck, ref, x, y, ux, uy, e.width, distance, box, rails);
          if (climb) { result.push(climb); break; }
        }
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

export function landingHeight(p: Landing, x: number, y: number, h: number, ref: number) {
  const s = (x - p.x) * p.dx + (y - p.y) * p.dy;
  if (p.climb) {
    if (s < -6 || s >= p.length + 7) return h;
    const d = (y - p.y) * p.dx - (x - p.x) * p.dy;
    const widen = fade((5 - p.climb.shoulder * d) / 4);
    const weight = fade((Math.abs(d) - p.half) / 4) * fade((-s - 3) / 3) *
      fade((s - p.length + 5 - 5 * widen) / (5 + 2 * widen));
    return h + weight * (p.z - ref + p.grade * s - h);
  }
  if (s < -3 || s > p.length) return h;
  const offset = Math.abs((y - p.y) * p.dx - (x - p.x) * p.dy) - p.half;
  if (offset >= 2.9) return h;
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
