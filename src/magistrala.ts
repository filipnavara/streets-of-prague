import { stairInfluence, type StairFit } from './map/stairFit.ts';
import type { Bounds } from './map/geo.ts';
import { withRamps, type Ramp } from './terrain.ts';

// Survey profiles have ten entries, or null weights and a height limit at
// a covered walk. Fitted segments add a blend percentage at each end.
// Negative percentages reserve the neighbouring street's grade.
export type RoadGrade = [level: number, halfWidth: number,
  ax: number, ay: number, azCm: number, aCross: number,
  bx: number, by: number, bzCm: number, bCross: number, aWeight?: number | null, bWeight?: number | null, verticalReach?: number | null,
  branch?: boolean, abutment?: boolean, forkWeight?: number,
  shoulderLimits?: [right: number | null, left: number | null], confirmedLevel?: boolean,
  approachLane?: [side: number, reach: number, opposite?: number]];
type Height = (x: number, y: number, side?: number | boolean) => number;

const shoulder = 3;
// The fitted half width ends 12 cm beyond the wheel line, sampled 75 cm
// inside the kerb. Carry the plane through the kerb before easing into the bank.
export const WHEEL_INSET = .75;
export const PROFILE_MARGIN = .12;
const toKerb = WHEEL_INSET - PROFILE_MARGIN;
const bankBlend = 1.65;
// Separate a projected landing earlier where the survey also puts the
// through road on the lower level. Both fades span one vertical metre.
const splitHeight = 3;
const measuredSplitHeight = 2.1;
const cellKey = (i: number, j: number) => i * 65536 + j;

// Two disjoint spans often share a level number. A fitted approach
// should grade the road's own pavement but cannot cross open air to a
// footbridge. Its independently supported profile has a polygon mask.
export function withDeckProfile(base: Height, ramps: Ramp[] | undefined,
  parts: RoadGrade[] | undefined, level: number, ref: number): Height {
  const separate = ramps?.some(r => r.detached);
  const slab = withRamps(base, separate ? ramps!.filter(r => !r.detached) : ramps, ref);
  const road = withMagistrala(slab, parts, level, ref);
  return separate ? withRamps(road, ramps!.filter(r => r.detached), ref) : road;
}

function bounds([, halfWidth, ax, ay, , , bx, by]: RoadGrade): Bounds {
  const pad = halfWidth + shoulder;
  return [Math.min(ax, bx) - pad, Math.min(ay, by) - pad, Math.max(ax, bx) + pad, Math.max(ay, by) + pad];
}

// Group short segments so mesh refinement and tunnel occlusion follow the road through the tile.
export function gradeBoxes(parts?: RoadGrade[]): Bounds[] {
  const boxes = new Map<number, Bounds>();
  for (const part of parts ?? []) {
    if (part[0] !== 0) continue;
    const box = bounds(part);
    const key = cellKey(Math.floor((box[0] + box[2]) / 96), Math.floor((box[1] + box[3]) / 96));
    const prev = boxes.get(key);
    boxes.set(key, prev ? [Math.min(prev[0], box[0]), Math.min(prev[1], box[1]),
      Math.max(prev[2], box[2]), Math.max(prev[3], box[3])] : box);
  }
  return [...boxes.values()];
}

// A legacy street profile is the last grading pass after the terrain
// mesh. Its shoulder must ease out around a fitted stair just as the
// bridge and underpass approaches do. Raised decks stay independent.
export function withStreetProfile(base: Height, parts: RoadGrade[] | undefined, level: number, ref: number,
  stairs?: StairFit[]): Height {
  const street = withMagistrala(base, parts, level, ref);
  if (level || street === base || !stairs?.length) return street;
  return (x, y, side) => {
    const mix = stairInfluence(stairs, x, y);
    if (!mix) return street(x, y, side);
    const h = base(x, y, side);
    return mix === 1 ? h : h + (street(x, y, side)-h)*(1-mix);
  };
}

export function withMagistrala(base: Height, parts: RoadGrade[] | undefined, level: number, ref: number,
  onDeck?: (x: number, y: number) => boolean, onPavement?: (x: number, y: number) => boolean,
  terrain: Height = base): Height {
  if (!parts?.length) return base;
  // A branch may diverge from a fitted deck. Blend its local planes
  // into the deck grade instead of the raw grid beneath both roads.
  if (parts.some(p => p[0] === level && p[13])) {
    base = withMagistrala(base, parts.filter(p => !p[13]), level, ref, onDeck, onPavement, terrain);
    parts = parts.filter(p => p[13]);
  }
  // The old profile supports the fit across a fork. Keep its original
  // priority at a surveyed ground/deck join, but only on the footprint
  // of that profile. A nearby parallel lane may have no survey at all.
  const landings: { x: number; y: number; half: number }[] = [];
  if (level > 0 && parts.some(p => p[0] === level && p[10] == null)
      && parts.some(p => p[0] === level && p[10] != null)) {
    const survey = parts.filter(p => p[10] == null);
    const ground = new Set<string>();
    for (const p of survey) if (!p[0]) {
      ground.add(p.slice(2, 5).join());
      ground.add(p.slice(6, 9).join());
    }
    for (const p of survey) if (p[0] === level) {
      for (const k of [2, 6] as const) if (ground.has(p.slice(k, k+3).join())) {
        landings.push({ x: p[k], y: p[k === 2 ? 3 : 7], half: p[1] });
      }
    }
    base = withMagistrala(base, survey, level, ref, onDeck, onPavement, terrain);
    if (!landings.length) parts = parts.filter(p => p[10] != null);
  }
  // Short fitted segments only affect their own shoulder. Negative weights
  // reserve an adjacent grade beyond that shoulder, so preserve the original
  // 24 m neighbourhood for layers containing those guards.
  const cellSize = parts.some(p => p[0] === level && (p[10] ?? 0) < 0) ? 24 : 8;
  const bins = new Map<number, RoadGrade[]>();
  for (const part of parts) {
    if (part[0] !== level) continue;
    const [x0, y0, x1, y1] = bounds(part);
    for (let i = Math.floor(x0 / cellSize); i <= Math.floor(x1 / cellSize); i++) {
      for (let j = Math.floor(y0 / cellSize); j <= Math.floor(y1 / cellSize); j++) {
        const key = cellKey(i, j), list = bins.get(key);
        if (list) list.push(part);
        else bins.set(key, [part]);
      }
    }
  }
  if (!bins.size) return base;
  function sample(x: number, y: number, side?: number | boolean, floor?: number): number {
    const list = bins.get(cellKey(Math.floor(x / cellSize), Math.floor(y / cellSize)));
    if (!list || side === true || side === 1) return base(x, y, side);
    let closest = Infinity, height = 0, weight = 0, sum = 0, total = 0, peak = 0, guard = 10, inside = -10;
    let low = Infinity, high = -Infinity, landing = -Infinity, portal = false, passage = false;
    let confirmed: number | undefined, street: number | undefined, streetScore = Infinity;
    let original: number | undefined, shareSum = 0, shareWeight = 0;
    for (const part of list) {
      const halfWidth = part[1], ax = part[2], ay = part[3], bx = part[6], by = part[7];
      const start = part[10], end = part[11];
      const dx = bx - ax, dy = by - ay, length2 = dx * dx + dy * dy;
      const along = ((x - ax) * dx + (y - ay) * dy) / length2;
      const u = Math.max(0, Math.min(1, along));
      const ex = x - ax - u * dx, ey = y - ay - u * dy, distance2 = ex * ex + ey * ey;
      if (start != null && end != null) {
        const d = Math.sqrt(distance2);
        if (start < 0) {
          guard = Math.min(guard, d - halfWidth);
          continue;
        }
        const beyondKerb = d - halfWidth - toKerb;
        if (beyondKerb >= bankBlend) continue;
        const w = 1 - Math.max(0, beyondKerb) / bankBlend;
        // Blend the local planes instead of snapping to the nearest
        // segment. The latter makes a step on the inside of a bend.
        inside = Math.max(inside, halfWidth - d);
        const branch = part[13];
        const taper = (start + u * (end - start)) * .01;
        const beyond = (along - u) ** 2 * length2;
        // A narrow slip lane should not take over a wide carriageway
        // just because its centre is closer to the outer wheel track.
        const lateralScale = Math.min(1, 4 / halfWidth);
        // distance2 already includes the distance past the endpoint.
        // Keep the longitudinal falloff consistent through a bend or a
        // fork. Scaling only the lateral component lets adjacent two-metre
        // stations share the wheel track without widening it along the road.
        const kernel = Math.exp(-.18 * ((distance2 - beyond) * lateralScale ** 2 + beyond));
        let influence = w * w * (3 - 2 * w);
        let footprint = 1;
        if (branch) {
          // A wheel on the outside of a bend can project beyond both
          // segments. Average the taper along the fitted branch so the
          // shared deck never pokes through between successive stations.
          shareSum += kernel * taper;
          shareWeight += kernel;
        } else {
          influence *= taper;
          if (part[12] != null && level <= 0) {
            // A full-weight segment must not extend by a whole lane into
            // a ground or tunnel taper. A shared upper deck still needs
            // the entire rounded end to carry its outer pavement.
            const span = Math.max(0, 1 - Math.sqrt(beyond) / 2);
            const fade = span * span * (3 - 2 * span);
            // The projected approach must average the same planes as
            // the deck. Limit its footprint without biasing their weights.
            if (part[14]) footprint = fade;
            else influence *= fade;
          }
        }
        const lateral = (dy * ex - dx * ey) / Math.sqrt(length2);
        const az = part[4], ac = part[5], bz = part[8], bc = part[9];
        const plane = (az + along * (bz - az)) * .01 - ref + lateral * (ac + u * (bc - ac)) * .001;
        const sideIndex = lateral > 0 ? 0 : 1;
        let limit = part[16]?.[sideIndex];
        // The shifted lane belongs to the upper approach only. Once the
        // deck covers it, preserve the original floor below the bridge.
        const lane = part[18];
        if (lane && limit != null && !onDeck?.(x, y))
          limit = Math.max(limit, lane[0] === sideIndex ? lane[1] : lane[2] ?? limit);
        let wall = part[17];
        if (!wall && limit != null && beyond > 0 && d > limit && onPavement) {
          // Past a bend a wide section can round its end onto the
          // pavement above the next, narrower one. Confirm a real
          // change of floor back towards the measured shoulder. An
          // elevated return over the entire street can be a bridge.
          original ??= base(x, y, side);
          if (original - plane > 3 && onPavement(x, y)) {
            const step = 1 - limit / d, sx = x - step * ex, sy = y - step * ey;
            // A generated approach can itself have a sharp edge.
            // Require the break on the underlying mesh as well.
            wall = original - base(sx, sy) > 3 && terrain(x, y, side) - terrain(sx, sy) > 3;
          }
        }
        if (wall && beyond > 0) {
          // A wider kerb on the previous section must not round the
          // corner through a narrower, vertical retaining face. Keep
          // its contribution to the grade but taper its end footprint.
          const span = Math.max(0, 1 - Math.sqrt(beyond) / 1.5);
          footprint *= span * span * (3 - 2 * span);
        }
        // A through road between surveyed kerbs can run under several
        // decks, or form part of a raised junction. The raw sample and
        // the gap between two deck polygons can both show the wrong floor.
        if (part[17] && beyond < 1 && limit != null && Math.abs(lateral) <= limit)
          confirmed = plane;
        // A projected abutment can overlap a through street before the
        // clipped deck begins. A wheel over an actual running lane has
        // stronger evidence than the round cap beyond an approach end.
        if (onDeck && part[12] == null && beyond < .25 && beyondKerb <= 0
            && (limit == null || Math.abs(lateral) <= limit)) {
          const score = distance2 + 16 * beyond;
          if (score < streetScore) {
            streetScore = score;
            street = plane;
          }
        }
        if (limit != null && Math.abs(lateral) > limit) {
          // A transverse survey confirmed another level on this side.
          // Keep the original sharp terrace boundary, while still
          // smoothing the road all the way to the foot of the wall.
          original ??= base(x, y, side);
          // A paired kerb under a slab ends at a vertical face. Keep
          // its transition inside the kerb, clear of the upper pavement.
          // A tapered roof gives way to a hillside, not a retaining
          // face. Start at the full roof width shared with the last
          // surveyed section, then release the rising flank over 4 m.
          const hillside = part[12] != null && !part[17];
          const blend = part[17] ? .25 : hillside ? 2 : .75;
          const release = hillside ? Math.min(1, (1 - taper) * 1.8) : 1;
          const out = Math.min(1, (Math.abs(lateral) - limit) / blend);
          const split = Math.max(0, Math.min(1, (Math.abs(plane - original) - .35) / .65));
          influence *= 1 - release * release * (3 - 2 * release) * out * out * (3 - 2 * out) * split * split * (3 - 2 * split);
        }
        if (part[12] != null) {
          // Reject a foreign level before accumulating its height. An
          // unrelated portal must not veto an adjacent road or roof.
          original ??= base(x, y, side);
          if (part[14]) {
            // A path below the deck need not have its own road plane.
            // Filter the whole overlap against this floor, including the
            // ordinary approach that extends a few metres past its end.
            if (floor === undefined && plane - original > 3 && !passage && onPavement?.(x, y))
              passage = true;
            if (beyondKerb <= 0 && beyond < 9) landing = Math.max(landing, plane);
          }
          const t = Math.max(0, Math.min(1, 2 - 2 * Math.abs(plane - original) / part[12]));
          influence *= t * t * (3 - 2 * t);
        }
        // A projected landing and the road beneath it both have ground
        // segments. Only average planes on the same side of the surveyed
        // step. Do this after detecting a real split so a lone fitted road
        // can still correct a large error in the original terrain.
        if (floor !== undefined) {
          const evidence = part[14] && original !== undefined && plane > floor
            ? Math.max(0, Math.min(1, 2 - 2 * Math.abs(original - floor))) : 0;
          const split = splitHeight + (measuredSplitHeight - splitHeight) * evidence;
          const accept = Math.min(1, Math.max(0, split - Math.abs(plane - floor)));
          influence *= accept * accept * (3 - 2 * accept);
        }
        // A narrow fork contributes less where planes overlap. Keep
        // peak independent so a lone arm still owns its fitted surface.
        const factor = influence * kernel * (part[15] ?? 1);
        if (factor > 0) {
          low = Math.min(low, plane);
          high = Math.max(high, plane);
          // An explicit roof or bore profile owns its own height gate.
          if (part[12] != null && !part[14]) portal = true;
        }
        sum += factor * plane;
        total += factor;
        peak = Math.max(peak, influence * footprint);
        continue;
      }
      // At a merge prefer the segment spanning this point over the tip of the wider road.
      const beyond = (along - u) ** 2 * length2;
      const score = (distance2 + 16 * beyond) / (halfWidth * halfWidth);
      if (score >= closest || distance2 >= (halfWidth + shoulder) ** 2) continue;
      closest = score;
      const lateral = (dy * ex - dx * ey) / Math.sqrt(length2);
      const az = part[4], ac = part[5], bz = part[8], bc = part[9];
      height = (az + u * (bz - az)) * .01 - ref + lateral * (ac + u * (bc - ac)) * .001;
      const w = Math.min(1, (halfWidth + shoulder - Math.sqrt(distance2)) / shoulder);
      weight = w * w * (3 - 2 * w);
      // A surveyed retaining face can be inside a legacy road's nominal
      // width. Hand the last metre to the fitted bank on that side. The
      // road on the opposite side of the centreline is unchanged.
      const limit = part[16]?.[lateral > 0 ? 0 : 1];
      if (limit != null) {
        const room = Math.max(0, Math.min(1, limit - Math.abs(lateral)));
        weight *= room * room * (3 - 2 * room);
      }
      if (part[12] != null && beyond > 0) {
        // A surveyed road ends at the deck. Its rounded cap can reach a
        // lower path even after that path has been fitted to the ground.
        original ??= base(x, y, side);
        const clearance = Math.min(1, Math.max(0, 2 * (height - original) / part[12] - 1));
        const span = Math.min(1, Math.sqrt(beyond) / 2);
        weight *= 1 - clearance * clearance * (3 - 2 * clearance) * span * span * (3 - 2 * span);
      }
    }
    if (shareWeight) peak *= shareSum / shareWeight;
    if (weight && landings.length) {
      let reach = 0;
      for (const p of landings) {
        const d = Math.hypot(x - p.x, y - p.y) - p.half - shoulder;
        reach = Math.max(reach, 1 - d / 15);
      }
      const t = Math.min(1, reach);
      weight *= t * t * (3 - 2 * t);
    }
    if (weight === 1) return height;
    original ??= base(x, y, side);
    // Re-evaluate the overlap from the start of the earliest fade. A hard
    // threshold here would leave a ledge across the lower lane.
    const under = floor === undefined && street !== undefined && high > street + measuredSplitHeight - 1
      && Math.abs(original - street) < 1;
    if (floor === undefined && Number.isFinite(original) && (passage || (onDeck && !portal && (under || high - low > 3)))) {
      // A setback in the surveyed bank can expose the lower road in
      // the last metres before the deck. Carry the upper approach up
      // to the actual slab edge, never across the underpass.
      const apron = !passage && landing > low + 3 && !onDeck?.(x, y);
      // A paired underpass profile has its own surveyed ends. Elsewhere
      // the original lattice often contains the overpass itself, even
      // though an ordinary street runs continuously below it.
      // Outside a deck the through road can also be the upper one.
      // A low segment ending beside it must not carve its rounded cap
      // through the running lanes. Keep any surveyed passage or landing.
      const upper = street !== undefined && street > low + 3 && !passage &&
        !Number.isFinite(landing) && !onDeck?.(x, y);
      const crossing = street !== undefined && (under || high > street + 3 || upper)
        ? street : undefined;
      return sample(x, y, side, confirmed ?? crossing ?? (apron ? landing : original));
    }
    const share = Math.max(0, Math.min(1, .5 + (inside + guard + .25) / 2.5));
    const fitted = total ? original + share * peak * (sum / total - original) : original;
    return weight ? fitted + (height - fitted) * weight : fitted;
  }
  return sample;
}
