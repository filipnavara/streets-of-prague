import type { Bounds, Point2, WallBand } from './geo.ts';
import type { SurveyedStair, StairTurn } from './stairs.ts';

type Read = (x: number, y: number, side?: number | boolean) => number;
type Path = { pts: Point2[]; width?: number; hw?: string; bridge?: boolean; tunnel?: boolean; level?: number };
export interface StairFit {
  reoriented?: boolean; // mapped ascent confirmed across the original survey strips
  path?: string; // mapped walk edge when the survey omitted a usable footprint
  profile?: Point2[]; // [distance along flight, absolute elevation] including landings
  margin?: number;
  approaches?: Point2[]; // [length, outer height] at each end
  fades?: Point2[]; // start and end of the return to ground at each landing
  sides?: (number[] | null)[]; // adjacent shelves at the profile stations
  turn?: StairTurn & { other: number }; // length of the other flight at a walled landing
  wallSide?: 0 | 1; // surveyed masonry continuing along the upper walk
  lowerWall?: 0 | 1; // the lower walk has its own vertical cut under the coping
  sideWidths?: Point2; // separately confirmed width of flat upper paving
  lowerSides?: [boolean, boolean]; // independently surveyed lower walks beside the high landing
  edges?: Point2[]; // signed offsets at the front and back of each tread
  index: number; x: number; y: number; dx: number; dy: number;
  length: number; half: number; low: number; high: number; count: number;
}

// The survey records the outline, not the individual steps. A transverse error in
// its heights can slice both ends into wedges. Only square up compact rectangular
// flights where a single mapped path segment confirms the direction and width.
export function fitStairs(flights: SurveyedStair[], paths: Path[], box: Bounds, read: Read, ref: number, blocked?: (x: number, y: number) => boolean, paved?: (x: number, y: number) => boolean) {
  const fits: StairFit[] = [];
  flights.forEach(({ t, n }, index) => {
    if (t.length < 3 || t.length > 32 || n.length !== t.length - 1) return;
    const points: Point2[] = [];
    let area = 0;
    for (const ring of t) {
      let twice = 0;
      for (let i = 1, j = ring.length - 2; i < ring.length; j = i, i += 2) {
        points.push([ring[i], ring[i + 1]]);
        twice += ring[j] * ring[i + 1] - ring[j + 1] * ring[i];
      }
      area += Math.abs(twice) / 2;
    }
    if (!points.length) return;
    const [ox, oy] = points[0];
    let best: StairFit | undefined, score = Infinity;
    for (const path of paths) {
      if (path.bridge || path.tunnel || path.level || !['footway','steps','path'].includes(path.hw ?? '')) continue;
      const width = path.width ?? 0;
      if (width < 1 || width > 4) continue;
      for (let i = 1; i < path.pts.length; i++) {
        const [u,v] = path.pts[i-1], [a,b] = path.pts[i];
        const span = Math.hypot(a-u,b-v);
        if (span < 1) continue;
        let dx = (a-u)/span, dy = (b-v)/span;
        if (Math.abs((ox-u)*dy - (oy-v)*dx) > width) continue;
        let start = Infinity, end = -Infinity, left = Infinity, right = -Infinity;
        for (const [px,py] of points) {
          const s = (px-u)*dx + (py-v)*dy, w = (py-v)*dx - (px-u)*dy;
          start = Math.min(start,s); end = Math.max(end,s);
          left = Math.min(left,w); right = Math.max(right,w);
        }
        const length = end-start, offset = Math.abs(left+right)/2;
        if (start < -.65 || end > span+.65 || length < 1.2 || length > 12 || offset > .4 ||
            right-left < .65*width || right-left > 1.15*width || area < .83*length*(right-left)) continue;
        let x = u+dx*start, y = v+dy*start;
        if ([start,end].some(s => Math.min(u+s*dx-box[0],box[2]-u-s*dx,v+s*dy-box[1],box[3]-v-s*dy) < 5)) continue;
        let low = read(x,y)+ref, high = read(u+dx*end,v+dy*end)+ref;
        if (low > high) {
          [low,high] = [high,low];
          x += length*dx; y += length*dy; dx = -dx; dy = -dy;
        }
        const rise = high-low, count = Math.round(rise/.16);
        if (!(rise >= .36 && Math.abs(rise - (t[t.length-1][0]-t[0][0])) < .5 &&
              length/count >= .23 && length/count <= .65)) continue;
        const half = width/2;
        // Don't grade across a retaining wall or another level.
        if (points.some(([px,py]) => Math.abs(read(px,py)+ref-low-
            rise*((px-x)*dx+(py-y)*dy)/length) > .6)) continue;
        const error = offset + 1-area/(length*(right-left));
        if (error < score) {
          score = error;
          best = { index,x,y,dx,dy,length,half,low,high,count };
        }
      }
    }
    if (!best) return;
    if (paved) matchPaving(best, paved);
    const { x, y, dx, dy, length, half } = best;
    // Keep the approaches off carriageways, including the end of the blend.
    for (let s = -3; s <= length + 3; s += .5) {
      for (const w of [-half, 0, half]) {
        if (blocked?.(x + dx*s - dy*w, y + dy*s + dx*w)) return;
      }
    }
    fits.push(best);
  });
  // Two flights sharing a short landing could pull it to different heights.
  // Leave both alone if their areas of influence intersect.
  const radius = (f: StairFit) => Math.hypot(f.length/2 + 3, f.half + 1.5);
  return fits.filter(f => !fits.some(g => g !== f && Math.hypot(
    f.x + f.dx*f.length/2 - g.x - g.dx*g.length/2,
    f.y + f.dy*f.length/2 - g.y - g.dy*g.length/2,
  ) < radius(f) + radius(g)));
}

// A simplified walk line can drift across the paved strip. Measure each side
// independently and reject the whole adjustment if the paving opens into a
// plaza, branches, or stops short. Adjacent steps share exactly the same cut.
function matchPaving(f: StairFit, paved: (x: number, y: number) => boolean) {
  const { x, y, dx, dy, length, count, half } = f;
  const limit = Math.min(.4, half * .3);
  const edges: Point2[] = [];
  for (let i = 0; i <= count; i++) {
    const s = length * i / count;
    const inside = (w: number) => paved(x + dx * s - dy * w, y + dy * s + dx * w);
    if (!inside(0)) return;
    const pair: Point2 = [0, 0];
    for (const side of [0, 1]) {
      const sign = side ? 1 : -1;
      let lo = half - limit, hi = half + limit;
      if (!inside(sign * lo) || inside(sign * hi)) return;
      while (hi - lo > .0005) {
        const mid = (lo + hi) / 2;
        if (inside(sign * mid)) lo = mid;
        else hi = mid;
      }
      pair[side] = sign * hi;
      if (i && Math.abs(pair[side] - edges[i - 1][side]) > .2 * length / count) return;
    }
    edges.push(pair);
  }
  f.edges = edges;
  // The level landing must cover even the widest corner of the stone.
  f.half = Math.max(half, ...edges.map(([a, b]) => Math.max(-a, b)));
}

export function squareFlight({x, y, dx, dy, length, half, low, high, count, edges, profile, sides, turn, wallSide, approaches}: StairFit): SurveyedStair {
  const at = (s: number, w: number) => [x + dx*s - dy*w, y + dy*s + dx*w];
  const t = [], n = [];
  const pitch = length / count;
  for (let i = 0; i < count; i++) {
    const h = profile?.[i+1][1] ?? low + (high - low) * (i + 1) / count;
    const [a, b] = edges?.[i] ?? [-half, half];
    const [c, d] = edges?.[i + 1] ?? [-half, half];
    const s = profile?.[i][0] ?? i * pitch, end = profile?.[i+1][0] ?? (i + 1) * pitch;
    const run = end - s;
    t.push([h, ...at(s, a), ...at(s, b), ...at(end, d), ...at(end, c)]);
    if (profile?.[i][1] === h) continue; // flat landing
    n.push([h, ...at(s + .03, a + (c - a) * .03 / run), ...at(s + .03, b + (d - b) * .03 / run)]);
  }
  if (turn && sides && approaches && edges) {
    const { end, side, skew, depth } = turn;
    return { t, n, sides, profile, masonry: true, turn: { end, side, skew, depth, gap: approaches[end][0], dx, dy, half } };
  }
  return sides ? { t, n, sides, profile, masonry: wallSide != null } : { t, n };
}

function interval(profile: Point2[], s: number) {
  let i = 0, j = profile.length-1;
  while (j > i+1) {
    const mid = (i+j) >> 1;
    if (profile[mid][0] <= s) i = mid;
    else j = mid;
  }
  return i;
}

// Bounds for the coarse tunnel depth pass. The measured edges can
// flare and the two approaches can have different lengths. Include
// grades owned by the next tile, whether or not this tile draws stone.
export function stairBoxes(fits?: StairFit[]): Bounds[] {
  const boxes: Bounds[] = [];
  for (const f of fits ?? []) {
    if (!f.profile) continue;
    const margin = f.margin ?? 1.5;
    const reach = (i: number) => {
      if (f.turn?.end === i) return (f.approaches?.[i][0] ?? 0) + f.turn.skew*(f.half+TURN_REACH);
      return f.fades?.[i][1] ?? (f.approaches?.[i][0] ?? 0)+margin;
    };
    const a = -Math.max(reach(0), f.sideWidths ? 2 : 0), b = f.length+reach(1);
    const w = f.half+Math.max(sideReach(f, margin), f.turn ? TURN_REACH : 0);
    const span = (d: number) => Math.abs(d)*w;
    boxes.push([f.x+Math.min(a*f.dx,b*f.dx)-span(f.dy), f.y+Math.min(a*f.dy,b*f.dy)-span(f.dx),
      f.x+Math.max(a*f.dx,b*f.dx)+span(f.dy), f.y+Math.max(a*f.dy,b*f.dy)+span(f.dx)]);
  }
  return boxes;
}

// A two-metre tile-edge segment may span the whole flight. Both halves
// must refine that interval if its midpoint is within a metre of the fit.
export function stairDetail(fits?: StairFit[]) {
  const flights = fits?.filter(f => f.profile && f.edges);
  if (!flights?.length) return;
  return (x: number, y: number, border = true) => {
    for (const f of flights) {
      const u = x-f.x, v = y-f.y;
      const s = u*f.dx+v*f.dy, w = v*f.dx-u*f.dy;
      const k = s < 0 ? 0 : 1;
      const margin = f.margin ?? 1.5;
      const reach = f.fades?.[k][1] ?? (f.approaches?.[k][0] ?? 0)+margin;
      // A triangle inside the tile already has edges at most 50 cm
      // long here. Only the half-edge neighbourhood needs extra cuts.
      // The mitre extends past the landing. The masonry is wider
      // along the entire flight, including the open end where the
      // last triangle of paving can otherwise cross the wall.
      const corner = f.turn?.end === k ? (f.approaches?.[k][0] ?? 0) + f.turn.skew*(f.half+f.turn.depth) : 0;
      const along = border ? Math.max(reach, f.sideWidths ? 2 : 0)+1 : corner+.26;
      const across = border ? sideReach(f, margin)+1 : .26 + (f.turn?.depth ?? 0);
      if (s < -along || s > f.length+along || Math.abs(w) > f.half+across) continue;
      const i = interval(f.profile!,s), a = f.edges![i], b = f.edges![i+1];
      if (w >= Math.min(a[0],b[0])-across && w <= Math.max(a[1],b[1])+across) return 16;
    }
    return 1;
  };
}

// The technical map includes paths that are missing from the walking
// graph. A verified flight is a walking path for the grid's flood fill.
// The grid still stamps buildings, walls and water before visiting it.
export function stairSeeds(fits?: StairFit[]) {
  const seeds: number[] = [];
  for (const { profile, edges, x, y, dx, dy } of fits ?? []) {
    if (!profile || !edges) continue;
    for (let i=0; i<profile.length; i++) {
      const s = profile[i][0], w = (edges[i][0]+edges[i][1])/2;
      seeds.push(x+dx*s-dy*w, y+dy*s+dx*w);
    }
  }
  return seeds;
}

// Canopy measurements can straddle narrow stairways. Test the actual
// trunk position, including generated trees and the first pace off either
// end. Keep the adjoining banks planted.
export function stairClearance(fits?: StairFit[]) {
  const flights = fits?.filter(f => f.profile && f.edges);
  if (!flights?.length) return;
  return (x: number, y: number) => flights.some(f => {
    const u = x-f.x, v = y-f.y;
    const s = u*f.dx + v*f.dy, w = v*f.dx - u*f.dy;
    if (s < -1.35 || s > f.length+1.35 || Math.abs(w) > f.half+1) return false;
    const profile = f.profile!, edges = f.edges!;
    const i = interval(profile,s);
    const t = Math.max(0, Math.min(1, (s-profile[i][0])/(profile[i+1][0]-profile[i][0])));
    const a = edges[i][0]*(1-t) + edges[i+1][0]*t;
    const b = edges[i][1]*(1-t) + edges[i+1][1]*t;
    return Math.abs(w-(a+b)/2) < Math.max(1, (b-a)/2+.15);
  });
}

// A pair of measured walls along the stairs can pinch off an otherwise
// walkable flight when both are stamped at the generic collision width.
// Keep the wall itself, including a return across the path. Only change
// the stroke where both ends of a measured piece are beside the steps.
export function stairWallLines(walls: { kind: string; h?: number; pts: Point2[] }[],
  near: ReturnType<typeof stairClearance>) {
  const normal: Point2[][] = [], measured: Point2[][] = [];
  for (const { kind, h, pts } of walls) {
    if (!near || !h || kind !== 'wall' || pts.length < 2) {
      normal.push(pts);
      continue;
    }
    let start = 0, inside = near(...pts[0]), narrow = false;
    for (let i=1; i<pts.length; i++) {
      const next = near(...pts[i]);
      if (i > 1 && narrow !== (inside && next)) {
        (narrow ? measured : normal).push(pts.slice(start,i));
        start = i-1;
      }
      narrow = inside && next;
      inside = next;
    }
    (narrow ? measured : normal).push(start ? pts.slice(start) : pts);
  }
  return { normal, measured };
}

export function stairSideBands(fits?: StairFit[]) {
  const bands: WallBand[] = [];
  // Reoriented flights can place a high stringer across the former
  // approach. Follow the actual outside of the stone, never the landings.
  for (const f of fits ?? []) {
    if (!f.reoriented || !f.edges || !f.profile) continue;
    for (const side of [0, 1]) {
      const shelf = f.sides?.[side];
      if (!shelf) continue;
      let previous: Point2 | undefined;
      let drop = 0;
      for (let i = 0; i < f.profile.length; i++) {
        const [s, z] = f.profile[i], w = f.edges[i][side] + (side ? .11 : -.11);
        const point: Point2 = [f.x + s*f.dx - w*f.dy, f.y + s*f.dy + w*f.dx];
        const rise = shelf[i] - z;
        if (previous && Math.abs(rise) > .75 && Math.abs(drop) > .75 && rise*drop > 0) {
          const dx = point[0]-previous[0], dy = point[1]-previous[1], length = Math.hypot(dx, dy);
          if (length) bands.push({ x: previous[0], y: previous[1], dx: dx/length, dy: dy/length, length, half: .11 });
        }
        previous = point;
        drop = rise;
      }
    }
  }
  return bands;
}

function sideReach(f: StairFit, margin: number) {
  return f.sideWidths ? Math.max(margin, f.sideWidths[0], f.sideWidths[1]) : margin;
}

function profileAt(f: StairFit, s: number, lateral: number) {
  if (!f.profile || !f.edges) return;
  const margin = f.margin ?? 1.5;
  if (Math.abs(lateral) > f.half + sideReach(f, margin)) return;
  const endIndex = s < 0 ? 0 : 1;
  const approach = f.approaches?.[endIndex];
  const beyond = Math.max(0, -s, s-f.length);
  const reach = approach?.[0] ?? 0;
  const fade = f.fades?.[endIndex];
  const from = fade?.[0] ?? reach, to = fade?.[1] ?? reach+margin;
  if (beyond >= to && !(f.sideWidths && s < 0 && beyond < 2)) return;
  const i = interval(f.profile,s), j = i+1;
  const [start, low] = f.profile[i], [end, high] = f.profile[j];
  const t = Math.max(0, Math.min(1, (s-start)/(end-start)));
  const edge = (k: number) => f.edges![i][k]*(1-t) + f.edges![j][k]*t;
  const left = edge(0);
  const outside = Math.max(0, left-lateral, lateral-edge(1));
  const endFade = (beyond-from)/(to-from);
  const d = Math.min(1, Math.max(outside/margin, endFade));
  const side = lateral < left ? 0 : 1;
  if (f.lowerWall === side && outside > .06 && s >= 0) {
    // Let the terrace provide separate samples for both faces. Finish
    // the transition inside the stone so neither paving climbs the wall.
    if (outside >= .15) return;
    const z = low + (high-low)*t;
    return { z, outside, beyond, mix: smooth((.15-outside)/.09)*(1-d*d*(3-2*d)),
      endFade, paving: 0, wall: true };
  }
  const width = f.sideWidths?.[side] ?? 0;
  const paving = width && outside > .5 ? Math.max(0, Math.min(1,
    (outside-.5)*2, width-outside, 1+s/2, (f.length-s)/1.5)) : 0;
  if (d >= 1 && !paving) return;
  let z = low + (high-low)*t;
  if (approach && reach && beyond) z += (approach[1]-z)*Math.min(1, beyond/reach);
  const bank = !f.turn && outside > .16 && f.sides?.[side];
  const shelf = bank ? bank[i] + (bank[j]-bank[i])*t : undefined;
  return { z, outside, beyond, mix: 1-d*d*(3-2*d), shelf, endFade, paving, wall: f.wallSide === side, lower: f.lowerSides?.[side] };
}

// A legacy path approximation can cross a new surveyed ground flight.
// Keep its influence outside the stair, including the same shoulder fade.
export function stairInfluence(fits: StairFit[] | undefined, x: number, y: number) {
  let weight = 0;
  if (fits) for (const f of fits) {
    const u = x-f.x, v = y-f.y;
    const at = profileAt(f,u*f.dx+v*f.dy,v*f.dx-u*f.dy);
    if (at) weight = Math.max(weight, at.mix);
  }
  return weight;
}

const TURN_REACH = 1.9;
const smooth = (v: number) => v <= 0 ? 0 : v >= 1 ? 1 : v*v*(3-2*v);

// Evaluate the turn once, in the lower flight's frame. Coordinates a,b
// point toward the bend and the high pavement. Rotate into the other
// flight's frame c,d using the tangent of half the turn angle. The two
// outward distances agree at the mitre, as do the two landing heights.
function cornerAt(f: StairFit, along: number, across: number) {
  const turn = f.turn;
  if (!turn?.end || !f.approaches || !f.sides) return;
  const gap = f.approaches[1][0];
  const a = along - f.length - gap, b = turn.side ? across : -across;
  const k = turn.skew, cos = (1-k*k)/(1+k*k), sin = 2*k/(1+k*k);
  const c = -cos*a + sin*b, d = sin*a + cos*b;
  const w = Math.max(b,d), outside = Math.abs(w)-f.half;
  if (outside >= TURN_REACH) return;
  const shelf = f.sides[w > 0 ? turn.side : 1-turn.side]?.[0];
  if (shelf === undefined) return;
  // Change level only within the masonry. Beyond the two open ends
  // the measured quay faces already supply both heights at the same XY.
  const side = smooth((outside-.08)/(turn.depth-.14));
  const landing = (1-side)*smooth(1+(Math.min(a,c)+gap)/.14);
  const bank = Math.min(along, turn.other+gap+c) > .0001 ? side : 0;
  if (!landing && !bank) return;
  return { landing, bank, level: f.high, shelf, fade: smooth((TURN_REACH-outside)/.65) };
}

export function withStairs(read: Read, fits: StairFit[] | undefined, ref: number): Read {
  if (!fits?.length) return read;
  return (x,y,side) => {
    const h = read(x,y,side);
    if (side === true || side === 1) return h;
    let weight = 0, target = h, influence = 0;
    let corner;
    for (const f of fits) {
      if (side && !f.profile) continue;
      const u = x-f.x, v = y-f.y;
      const w = Math.abs(v*f.dx-u*f.dy), s = u*f.dx+v*f.dy;
      if (f.turn?.end) corner ??= cornerAt(f, s, v*f.dx-u*f.dy);
      if (s < -Math.max(f.fades?.[0][1] ?? 4.5, f.sideWidths ? 2 : 0) || s > f.length+(f.fades?.[1][1] ?? 4.5)) continue;
      if (f.profile && f.edges) {
        const sample = profileAt(f,s,v*f.dx-u*f.dy);
        if (!sample) continue;
        const { beyond, outside } = sample;
        let mix = sample.mix;
        // A wide approach must not pull the other side of a wall
        // through its foot. The wall itself covers this short blend.
        if (f.turn && outside > .07) mix *= smooth((.25-outside)/.18);
        let z = sample.z-ref;
        // A landing or shoulder must never pull another flight's treads
        // out of level. Ease between two close landings by distance to
        // the actual stone, independent of which tile owns the stairs.
        if (outside < 1e-7 && beyond < 1e-7) return z;
        if (sample.shelf !== undefined) {
          // A wall separates the flight from another pavement. A lower
          // walk confirmed by both surveys can be hidden under the high
          // landing in the mesh. Other shelves require local support.
          const shelf = sample.shelf-ref;
          const evidence = sample.lower ? (z-shelf-.25)/.55 :
            Math.min((h-z-.15)/.45, (shelf-z-.25)/.55, (1.3-Math.abs(h-shelf))/.45);
          // A fitted wall makes a sharp cut here. Keep the upper pavement
          // level to the masonry and preserve the separate lower surface.
          const span = sample.wall ? .06 : .22;
          const r = Math.max(0, Math.min(1, (outside-.16)/span, evidence));
          const support = r*r*(3-2*r);
          z += support*(shelf-z);
          // Return to the undisturbed bank over the outer half of the
          // shoulder. Preserve the longitudinal fade beyond the landing.
          const d = Math.min(1, Math.max(0, 2*outside/(f.margin ?? 1.5)-1, sample.endFade));
          mix += support*(1-d*d*(3-2*d)-mix);
          // Beyond the stair margin, extend only the surveyed upper
          // surface, never the grade of the flight or lower landing.
          const p = sample.paving;
          const paved = support*p*p*(3-2*p);
          if (paved > mix) {
            z += (shelf-z)*(1-mix/paved);
            mix = paved;
          }
        }
        if (!mix) continue;
        const amount = mix / (outside*outside + beyond*beyond);
        target = influence ? (influence*target + amount*z)/(influence+amount) : z;
        influence += amount;
        weight = Math.max(weight, mix);
        continue;
      }
      if (influence || w >= f.half+1.5) continue;
      const z = f.low-ref+(f.high-f.low)*Math.max(0,Math.min(1,s/f.length));
      // Leave a level metre at both ends, then ease back into the existing grade.
      const d = Math.max(0,(w-f.half)/1.5,(-s-1)/2,(s-f.length-1)/2,(Math.abs(h-z)-.6)/.4);
      const mix = d >= 1 ? 0 : 1-d*d*(3-2*d);
      if (mix > weight) { weight = mix; target = z; }
    }
    const z = h + weight*(target-h);
    if (!corner) return z;
    const { landing, bank, level, shelf, fade } = corner;
    return z + fade*(landing*(level-ref-z) + bank*(shelf-ref-z));
  };
}

// A transverse footway between two stair toes often inherits the height
// of the upper pavement between them. The two measured lower landings
// constrain its grade independently of the scan behind the steps.
export function stairLinks(fits: StairFit[], paths: Path[], box: Bounds, blocked: (x: number, y: number) => boolean) {
  const links: import('../terrain.ts').Ramp[] = [];
  const toes = fits.filter(f => f.profile && f.edges && !f.turn && f.approaches?.[0][0]);
  if (toes.length < 2) return links;
  for (const path of paths) {
    if (path.bridge || path.tunnel || path.level || path.pts.length !== 2 ||
      (path.hw !== 'footway' && path.hw !== 'path')) continue;
    const [a, b] = path.pts, dx = b[0]-a[0], dy = b[1]-a[1], length = Math.hypot(dx,dy);
    if (length < 2 || length > 24) continue;
    const match = ([x, y]: Point2) => toes.find(f => {
      const along = (f.x-x)*f.dx + (f.y-y)*f.dy;
      const across = (x-f.x)*f.dy - (y-f.y)*f.dx;
      return along > .5 && along <= f.approaches![0][0] && Math.abs(across) < f.half+.5 &&
        Math.abs(dx*f.dx + dy*f.dy) < .5*length;
    });
    const first = match(a), last = match(b);
    if (!first || !last || first === last || first.dx*last.dx + first.dy*last.dy < .8) continue;
    const start = first.approaches![0][1], end = last.approaches![0][1];
    if (Math.abs(start-end) > .08*length) continue;
    const w = Math.min(3, path.width ?? 2);
    const clear = (s: number) => {
      const x = a[0]+s*dx/length, y = a[1]+s*dy/length;
      return x > box[0]+w && y > box[1]+w && x < box[2]-w && y < box[3]-w &&
        !blocked(x,y);
    };
    let s = 0;
    while (s < length && clear(s)) s += .5;
    if (s >= length && clear(length)) links.push({ pts: [[...a,start],[...b,end]], w, feather: .7 });
  }
  return links;
}
