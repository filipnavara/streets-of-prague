import { Polyline } from './network.ts';

const LOOKAHEAD = 9; // metres along the route

// Project onto the local stretch of the route, independently of vertex spacing.
// Keep the search local so a crossing cannot advance us onto a later lap.
export function followRoute(path: Polyline, progress: number, x: number, y: number) {
  const start = Math.max(0, progress - LOOKAHEAD);
  const end = Math.min(path.length, progress + LOOKAHEAD);
  let nearest = progress, distance = Infinity;
  for (let i = 1; i < path.pts.length && path.cum[i - 1] < end; i++) {
    const from = path.cum[i - 1], to = path.cum[i];
    if (to < start || to === from) continue;
    const [ax, ay] = path.pts[i - 1], [bx, by] = path.pts[i];
    const along = ((x-ax)*(bx-ax) + (y-ay)*(by-ay)) / (to-from);
    const s = Math.max(start, from, Math.min(end, to, from + along));
    const t = (s-from) / (to-from);
    const d = Math.hypot(x-ax-t*(bx-ax), y-ay-t*(by-ay));
    if (d < distance) { nearest = s; distance = d; }
  }
  const target = path.at(nearest + LOOKAHEAD);
  const arrived = nearest + LOOKAHEAD >= path.length && Math.hypot(target.x-x, target.y-y) < 6;
  return { progress: nearest, distance, target, arrived };
}
