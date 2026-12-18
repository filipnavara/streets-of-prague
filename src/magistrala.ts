import type { Bounds } from './map/geo.ts';

// Survey profiles have ten entries. Fitted segments add a blend percentage
// at each end. Negative percentages reserve the neighbouring street's grade.
export type RoadGrade = [level: number, halfWidth: number,
  ax: number, ay: number, azCm: number, aCross: number,
  bx: number, by: number, bzCm: number, bCross: number, aWeight?: number, bWeight?: number, verticalReach?: number | null, branch?: boolean, abutment?: boolean, forkWeight?: number];
type Height = (x: number, y: number, side?: number | boolean) => number;

const cellSize = 24;
const shoulder = 3;
// The fitted half width ends 12 cm beyond the wheel line, sampled 75 cm
// inside the kerb. Carry the plane through the kerb before easing into the bank.
export const WHEEL_INSET = .75;
export const PROFILE_MARGIN = .12;
const toKerb = WHEEL_INSET - PROFILE_MARGIN;
const bankBlend = 1.65;
const cellKey = (i: number, j: number) => i * 65536 + j;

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

export function withMagistrala(base: Height, parts: RoadGrade[] | undefined, level: number, ref: number, onDeck?: (x: number, y: number) => boolean): Height {
  if (!parts?.length) return base;
  // A branch may diverge from a fitted deck. Blend its local planes
  // into the deck grade instead of the raw grid beneath both roads.
  if (parts.some(p => p[0] === level && p[13])) {
    base = withMagistrala(base, parts.filter(p => !p[13]), level, ref, onDeck);
    parts = parts.filter(p => p[13]);
  }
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
    let low = Infinity, high = -Infinity, landing = -Infinity, portal = false;
    let original: number | undefined, shareSum = 0, shareWeight = 0;
    for (const part of list) {
      const [, halfWidth, ax, ay, az, ac, bx, by, bz, bc, start, end] = part;
      const dx = bx - ax, dy = by - ay, length2 = dx * dx + dy * dy;
      const along = ((x - ax) * dx + (y - ay) * dy) / length2;
      const u = Math.max(0, Math.min(1, along));
      const ex = x - ax - u * dx, ey = y - ay - u * dy, distance2 = ex * ex + ey * ey;
      if (start !== undefined && end !== undefined) {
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
          if (part[12] != null) {
            // A full-weight segment must not extend by a whole lane into
            // its taper. Otherwise the end of the taper becomes a step.
            const span = Math.max(0, 1 - Math.sqrt(beyond) / 2);
            const fade = span * span * (3 - 2 * span);
            // The projected approach must average the same planes as
            // the deck. Limit its footprint without biasing their weights.
            if (part[14]) footprint = fade;
            else influence *= fade;
          }
        }
        const lateral = (dy * ex - dx * ey) / Math.sqrt(length2);
        const plane = (az + along * (bz - az)) * .01 - ref + lateral * (ac + u * (bc - ac)) * .001;
        if (part[12] != null) {
          if (part[14] && beyondKerb <= 0 && beyond < 9) landing = Math.max(landing, plane);
          // Reject a foreign level before accumulating its height. An
          // unrelated portal must not veto an adjacent road or roof.
          original ??= base(x, y, side);
          const t = Math.max(0, Math.min(1, 2 - 2 * Math.abs(plane - original) / part[12]));
          influence *= t * t * (3 - 2 * t);
        }
        // A projected landing and the road beneath it both have ground
        // segments. Only average planes on the same side of the surveyed
        // step. Do this after detecting a real split so a lone fitted road
        // can still correct a large error in the original terrain.
        if (floor !== undefined) {
          const accept = Math.min(1, Math.max(0, 3 - Math.abs(plane - floor)));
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
      height = (az + u * (bz - az)) * .01 - ref + lateral * (ac + u * (bc - ac)) * .001;
      const w = Math.min(1, (halfWidth + shoulder - Math.sqrt(distance2)) / shoulder);
      weight = w * w * (3 - 2 * w);
    }
    if (shareWeight) peak *= shareSum / shareWeight;
    if (weight === 1) return height;
    original ??= base(x, y, side);
    if (onDeck && !portal && floor === undefined && high - low > 3 && Number.isFinite(original)) {
      // A setback in the surveyed bank can expose the lower road in
      // the last metres before the deck. Carry the upper approach up
      // to the actual slab edge, never across the underpass.
      const apron = landing > low + 3 && !onDeck(x, y);
      return sample(x, y, side, apron ? landing : original);
    }
    const share = Math.max(0, Math.min(1, .5 + (inside + guard + .25) / 2.5));
    const fitted = total ? original + share * peak * (sum / total - original) : original;
    return weight ? fitted + (height - fitted) * weight : fitted;
  }
  return sample;
}
