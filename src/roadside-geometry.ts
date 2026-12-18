import type { Point2 } from './map/geo.ts';

// Offset both incident segments by the same distance. Averaging the raw
// chords biases a corner towards the longer segment. Limit sharp mitres
// and avoid folding a strip back over a very short survey segment.
export function edgeOffset(points: Point2[], width: number): Point2[] {
  const last = points.length - 1;
  const closed = last > 2 && points[0][0] === points[last][0] && points[0][1] === points[last][1];
  return points.map(([x, y], i) => {
    const a = points[i ? i - 1 : closed ? last - 1 : 0];
    const b = points[i < last ? i + 1 : closed ? 1 : last];
    const u = Math.hypot(x - a[0], y - a[1]), v = Math.hypot(b[0] - x, b[1] - y);
    const ax = (x - a[0]) / (u || 1), ay = (y - a[1]) / (u || 1);
    const bx = (b[0] - x) / (v || 1), by = (b[1] - y) / (v || 1);
    const dot = ax * bx + ay * by;
    let scale = width / Math.max(.5, 1 + dot);
    const turn = ax * by - ay * bx;
    if (turn * scale < 0 && Math.abs(turn * scale) > .45 * Math.min(u, v))
      scale = -.45 * Math.min(u, v) / turn;
    return [x + (ay + by) * scale, y - (ax + bx) * scale];
  });
}

// Sample the foundation on both sides, then fit a continuous coping over
// short changes in bank height. Preserve straight grades and tile endpoints.
export function wallSections(points: Point2[], half: number, rise: number, height: (x: number, y: number) => number) {
  const left = edgeOffset(points, -half), right = edgeOffset(points, half);
  const sections: { s: number; top: number; l: number[]; r: number[]; corner: boolean }[] = [];
  let distance = 0;
  for (let i = 1; i < points.length; i++) {
    const len = Math.hypot(points[i][0] - points[i-1][0], points[i][1] - points[i-1][1]);
    if (len < .001) continue;
    const steps = Math.ceil(len / .75);
    for (let j = sections.length ? 1 : 0; j <= steps; j++) {
      const t = j / steps;
      const foot = (side: Point2[]) => {
        const a = side[i-1], b = side[i];
        const x = a[0] + t * (b[0] - a[0]), y = a[1] + t * (b[1] - a[1]);
        return [x, y, height(x, y)];
      };
      const l = foot(left), r = foot(right);
      sections.push({ l, r, s: distance + len * t, top: Math.max(l[2], r[2]) + rise, corner: j === steps });
    }
    distance += len;
  }
  // Integrate over metres so closely spaced points at a corner don't
  // dominate. Symmetric samples keep a linear hillside exactly linear.
  return sections.map(({ l, r, s, top, corner }, i) => {
    const radius = Math.min(4, s, distance - s);
    let sum = 0, weights = 0;
    for (const dir of [-1, 1]) {
      for (let j = i; sections[j + dir] && Math.abs(sections[j].s - s) < radius; j += dir) {
        const a = sections[j], b = sections[j + dir];
        const x = Math.abs(a.s - s), y = Math.min(radius, Math.abs(b.s - s));
        const w = (y - x) * (radius - (x + y) / 2);
        // Exact first moment of the triangular weight on this interval.
        const span = y - x;
        const moment = span * span * ((radius - x) / 2 - span / 3);
        sum += w * a.top + (b.top - a.top) * moment / Math.abs(b.s - a.s);
        weights += w;
      }
    }
    const crown = weights ? Math.max(top - .45 * rise, sum / weights) : top;
    return { s, corner, l: [l[0], l[1], l[2] - .2], r: [r[0], r[1], r[2] - .2],
      lt: [l[0], l[1], crown], rt: [r[0], r[1], crown] };
  });
}
