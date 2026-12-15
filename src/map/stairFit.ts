import type { Bounds, Point2 } from './geo.ts';
import type { SurveyedStair } from './stairs.ts';

type Read = (x: number, y: number, side?: number | boolean) => number;
type Path = { pts: Point2[]; width?: number; hw?: string; bridge?: boolean; tunnel?: boolean; level?: number };
export interface StairFit {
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

export function squareFlight({x, y, dx, dy, length, half, low, high, count, edges}: StairFit): SurveyedStair {
  const at = (s: number, w: number) => [x + dx*s - dy*w, y + dy*s + dx*w];
  const t = [], n = [];
  const run = length / count;
  for (let i = 0; i < count; i++) {
    const h = low + (high - low) * (i + 1) / count;
    const [a, b] = edges?.[i] ?? [-half, half];
    const [c, d] = edges?.[i + 1] ?? [-half, half];
    const s = i * run, end = (i + 1) * run;
    t.push([h, ...at(s, a), ...at(s, b), ...at(end, d), ...at(end, c)]);
    n.push([h, ...at(s + .03, a + (c - a) * .03 / run), ...at(s + .03, b + (d - b) * .03 / run)]);
  }
  return { t, n };
}

export function withStairs(read: Read, fits: StairFit[] | undefined, ref: number): Read {
  if (!fits?.length) return read;
  return (x,y,side) => {
    const h = read(x,y,side);
    if (side) return h;
    let weight = 0, target = h;
    for (const f of fits) {
      const u = x-f.x, v = y-f.y;
      const w = Math.abs(v*f.dx-u*f.dy), s = u*f.dx+v*f.dy;
      if (w >= f.half+1.5 || s < -3 || s > f.length+3) continue;
      const z = f.low-ref+(f.high-f.low)*Math.max(0,Math.min(1,s/f.length));
      // Leave a level metre at both ends, then ease back into the existing grade.
      const d = Math.max(0,(w-f.half)/1.5,(-s-1)/2,(s-f.length-1)/2,(Math.abs(h-z)-.6)/.4);
      const mix = d >= 1 ? 0 : 1-d*d*(3-2*d);
      if (mix > weight) { weight = mix; target = z; }
    }
    return h + weight*(target-h);
  };
}
