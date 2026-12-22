// A stair with its own floor between a footway and a bridge. The walker's
// continuous surface and the visible treads share the very same sections.
// Using the nearest arm of a switchback gives two heights at its inside corner.
import type { Ramp } from '../terrain.ts';
import type { Point2 } from './geo.ts';

type Point = [number, number, number];
interface Section { x: number; y: number; z: number; sx: number; sy: number }

function sections({ pts, w }: Ramp, ref: number) {
  const half = w / 2;
  const tangents = pts.slice(1).map(([x, y], i) => {
    const dx = x - pts[i][0], dy = y - pts[i][1], length = Math.hypot(dx, dy);
    return { dx: dx / length, dy: dy / length, length };
  });
  const result: Section[] = [];
  let corner = 0;
  pts.forEach(([x, y, height], i) => {
    const a = tangents[i - 1] ?? tangents[0], b = tangents[i] ?? a;
    const dot = a.dx * b.dx + a.dy * b.dy;
    // At a bend, meet at the mitre of the two straight runs. The builder
    // limits the width so the inside edges cannot reverse or cross.
    const r = half / (1 + dot);
    result.push({ x, y, z: height - ref, sx: -(a.dy + b.dy) * r, sy: (a.dx + b.dx) * r });
    if (!i || (i < pts.length - 1 && dot > .99999)) return;
    // Distribute the turn over the steps as far as the next corner.
    // A landing shorter than half the width would otherwise fold back.
    const start = result[corner], end = result[i];
    for (let j = corner + 1; j < i; j++) {
      const p = result[j];
      const u = Math.hypot(p.x - start.x, p.y - start.y) / Math.hypot(end.x - start.x, end.y - start.y);
      p.sx = start.sx + u * (end.sx - start.sx);
      p.sy = start.sy + u * (end.sy - start.sy);
    }
    corner = i;
  });
  return result;
}

export function bridgeFlightHeight(ramp: Ramp, ref: number) {
  const rows = sections(ramp, ref);
  const runs = rows.slice(1).map((b, i) => {
    const a = rows[i], length = Math.hypot(b.x - a.x, b.y - a.y);
    const dx = (b.x - a.x) / length, dy = (b.y - a.y) / length;
    return { a, b, length, dx, dy, start: a.sx * dx + a.sy * dy, end: b.sx * dx + b.sy * dy };
  });
  return (x: number, y: number) => {
    for (const { a, b, length, dx, dy, start, end } of runs) {
      const u = x - a.x, v = y - a.y;
      const across = (v * dx - u * dy) / (ramp.w / 2);
      if (Math.abs(across) > 1.002) continue;
      const t = (u * dx + v * dy - start * across) / (length + (end - start) * across);
      if (t >= -.002 && t <= 1.002) return a.z + (b.z - a.z) * Math.max(0, Math.min(1, t));
    }
    return NaN;
  };
}

function mesh(masonry = false) {
  const position: number[] = [], normal: number[] = [], index: number[] = [], track: number[] = [];
  const uv: number[] = [];
  function quad(a: Point, b: Point, c: Point, d: Point, marks?: number[]) {
    const i = position.length / 3;
    const [u, v, w] = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    const [r, s, t] = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
    const nx = v * t - w * s, ny = w * r - u * t, nz = u * s - v * r;
    const len = Math.hypot(nx, ny, nz);
    if (len < 1e-8) return;
    for (const [x, y, z] of [a, b, c, d]) {
      position.push(x, z, -y);
      normal.push(nx / len, nz / len, -ny / len);
      if (masonry) uv.push((x * ny - y * nx) / (len * 6), z / 4.5);
    }
    if (marks) track.push(...marks);
    index.push(i, i + 1, i + 2, i, i + 2, i + 3);
  }
  return { quad, finish: () => ({
    position: new Float32Array(position), normal: new Float32Array(normal), index: new Uint32Array(index),
    ...(track.length ? { trackCoord: new Float32Array(track) } : {}),
    ...(uv.length ? { uv: new Float32Array(uv) } : {}),
  }) };
}

export function bridgeFlightGeometry(ramp: Ramp, ref: number, ground?: (x: number, y: number) => number) {
  const rows = sections(ramp, ref);
  const body = mesh(), edges = mesh(), stone = mesh(!!ramp.pier);
  const half = ramp.w / 2, inside = 1 - .14 / half;
  const at = (p: Section, q: number, z: number): Point => [p.x + q * p.sx, p.y + q * p.sy, z];
  const base = (p: Section, side: number): Point => {
    const point = at(p, side, p.z - .32);
    if (ramp.pier) {
      const z = ground?.(point[0], point[1]) ?? rows[0].z;
      point[2] = Math.min(point[2], (Number.isFinite(z) ? z : rows[0].z) - .45);
    }
    return point;
  };
  let step = 0;
  for (let i = 1; i < rows.length; i++) {
    const a = rows[i - 1], b = rows[i], rise = b.z - a.z;
    const length = Math.hypot(b.x - a.x, b.y - a.y);
    const count = Math.max(1, Math.round(rise / .17));
    const atStep = (t: number): Section => ({
      x: a.x + t * (b.x - a.x), y: a.y + t * (b.y - a.y), z: a.z + t * rise,
      sx: a.sx + t * (b.sx - a.sx), sy: a.sy + t * (b.sy - a.sy),
    });
    for (let j = 0; j < count; j++, step++) {
      const p = atStep(j / count), q = atStep((j + 1) / count);
      const h = q.z + .022, lo = p.z + .022;
      const left = step * 16 + 8 + half, right = left - 2 * half;
      body.quad(at(p, -1, h), at(q, -1, h), at(q, 1, h), at(p, 1, h), [right, right, left, left]);
      if (rise > .001) {
        body.quad(at(p, -1, lo), at(p, -1, h), at(p, 1, h), at(p, 1, lo), [right, right, left, left]);
        const nose = atStep(j / count + Math.min(.035 / length, .25 / count));
        edges.quad(at(p, -1, h + .003), at(nose, -1, h + .003), at(nose, 1, h + .003), at(p, 1, h + .003));
      }
    }
    // Keep the passage under a free span. Only a fitted masonry pier
    // continues down to the ground, on the same footprint as collision.
    if (!ramp.pier) stone.quad(base(a, 1), base(b, 1), base(b, -1), base(a, -1));
    for (const side of [-1, 1]) {
      const [p, q] = side < 0 ? [a, b] : [b, a];
      const inner = side * inside;
      stone.quad(base(p, side), base(q, side), at(q, side, q.z + .88), at(p, side, p.z + .88));
      stone.quad(at(q, inner, q.z), at(p, inner, p.z), at(p, inner, p.z + .88), at(q, inner, q.z + .88));
      edges.quad(at(p, side, p.z + .88), at(q, side, q.z + .88), at(q, inner, q.z + .88), at(p, inner, p.z + .88));
    }
  }
  for (const sign of [-1, 1]) {
    const p = sign < 0 ? rows[0] : rows.at(-1)!;
    const cap = (a: number, b: number, low: number, high: number) =>
      stone.quad(at(p, a, p.z + low), at(p, a, p.z + high), at(p, b, p.z + high), at(p, b, p.z + low));
    stone.quad(base(p, sign), at(p, sign, p.z + .022), at(p, -sign, p.z + .022), base(p, -sign));
    cap(sign, sign * inside, .022, .88);
    cap(-sign * inside, -sign, .022, .88);
  }
  return { body: body.finish(), edges: edges.finish(), stone: stone.finish() };
}

export function bridgeOpening(ramp: Ramp) {
  const [x, y] = ramp.pts.at(-1)!, [a, b] = ramp.pts.at(-2)!;
  const l = Math.hypot(x - a, y - b), dx = (x - a) / l, dy = (y - b) / l;
  const pts: Point2[] = [[x - 3 * dx, y - 3 * dy], [x + dx, y + dy]];
  return { pts, width: ramp.w, landing: true };
}

// A three-metre parapet segment can be wider than the stairs. Split it
// at the two jambs before testing its midpoint against the opening.
export function landingCuts(a: Point2, b: Point2, stairs: { pts: Point2[]; width: number }[]) {
  const cuts: number[] = [];
  for (const { pts: [[x, y], [u, v]], width } of stairs) {
    const length = Math.hypot(u - x, v - y), dx = (u - x) / length, dy = (v - y) / length;
    const d = (b[1] - a[1]) * dx - (b[0] - a[0]) * dy;
    if (Math.abs(d) < 1e-6) continue;
    for (const offset of [-width / 2, width / 2]) {
      const t = (offset - (a[1] - y) * dx + (a[0] - x) * dy) / d;
      if (t <= 0 || t >= 1) continue;
      const along = (a[0] + (b[0] - a[0]) * t - x) * dx + (a[1] + (b[1] - a[1]) * t - y) * dy;
      if (along >= 0 && along <= length) cuts.push(t);
    }
  }
  return cuts;
}
