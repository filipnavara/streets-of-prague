// Which way a paved surface is laid. Setts, pavement mosaic, slabs and concrete panels
// run with the edges of what they cover (the kerb, the wall, the quay), not with the
// map's north. Each joined piece of a layer's mesh gets one direction, from its outline:
// the long sides weigh most, and a square grid fits both arms of an L-shaped pavement
// round a corner. Where two pieces meet at an angle their joints meet at a seam, as on
// the street.
//
// The angle goes to the shader per vertex (the `lay` attribute, radians from the world's
// x axis towards its y = north): the same over a piece, so the pattern is turned about
// the world's origin and stays put however the piece is cut into triangles.

export const LAID_PATTERNS = new Set(['setts', 'mosaic', 'pavement', 'slabs', 'concrete', 'tactileStuds', 'tactileRibs']);
// Road paint on setts carries their laying plus this (0 off setts): ground.ts, pPaint in webgpu.ts.
export const PAINT_ON_SETTS = 10;

// Pieces of the same pavement in two tiles may come out a hair apart; rounded to a
// degree they agree, and their joints run on across the tile's edge.
const STEP = Math.PI / 180;

// `box`: the tile [x0, y0, x1, y1]. Its edges cut the pieces and say nothing of how they
// are laid, so outline along them is left out.
export function layingAngles(position: Float32Array, index: Uint32Array, box?: readonly number[]): Float32Array {
  const n = position.length / 3, out = new Float32Array(n);
  if (!index.length) return out;
  // Vertices at one place are one corner (a mesh refined over the terrain can repeat them).
  // (Keys: centimetres, offset to be positive, packed into one number below 2^53.)
  const where = new Map<number, number>(), at = new Int32Array(n);
  for (let i = 0; i < n; i++) {
    const key = (Math.round(position[i * 3] * 100) + 2 ** 25) * 2 ** 26 + Math.round(position[i * 3 + 2] * 100) + 2 ** 25;
    let k = where.get(key);
    if (k === undefined) where.set(key, (k = where.size));
    at[i] = k;
  }
  const parent = new Int32Array(where.size).map((_, i) => i);
  const root = (i: number): number => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; };
  // An edge of only one triangle is on the outline.
  const uses = new Map<number, [number, number, number]>();
  for (let t = 0; t < index.length; t += 3) {
    for (let e = 0; e < 3; e++) {
      const a = index[t + e], b = index[t + ((e + 1) % 3)], ka = at[a], kb = at[b];
      if (ka === kb) continue;
      const ra = root(ka), rb = root(kb);
      if (ra !== rb) parent[ra] = rb;
      const key = ka < kb ? ka * 2 ** 26 + kb : kb * 2 ** 26 + ka;
      const seen = uses.get(key);
      if (seen) seen[2]++; else uses.set(key, [a, b, 1]);
    }
  }
  // Per piece: the outline's directions, summed as a square grid (4θ) and as an axis (2θ).
  const sums = new Map<number, number[]>();
  const [x0, y0, x1, y1] = box ?? [NaN, NaN, NaN, NaN];
  const onBox = (x: number, y: number, u: number, v: number) =>
    (Math.abs(x - x0) < .05 && Math.abs(u - x0) < .05) || (Math.abs(x - x1) < .05 && Math.abs(u - x1) < .05)
    || (Math.abs(y - y0) < .05 && Math.abs(v - y0) < .05) || (Math.abs(y - y1) < .05 && Math.abs(v - y1) < .05);
  for (const [a, b, count] of uses.values()) {
    if (count !== 1) continue;
    const ax = position[a * 3], ay = -position[a * 3 + 2], bx = position[b * 3], by = -position[b * 3 + 2];
    if (onBox(ax, ay, bx, by)) continue;
    const dx = bx - ax, dy = by - ay, len = Math.hypot(dx, dy);
    if (len < 1e-4) continue;
    const u = dx / len, v = dy / len, c2 = u * u - v * v, s2 = 2 * u * v;
    const r = root(at[a]);
    let s = sums.get(r);
    if (!s) sums.set(r, (s = [0, 0, 0, 0]));
    s[0] += len * (c2 * c2 - s2 * s2); s[1] += len * 2 * c2 * s2; s[2] += len * c2; s[3] += len * s2;
  }
  const angle = new Map<number, number>();
  for (const [r, [c4, s4, c2, s2]] of sums) {
    // The grid, then which of its two ways the stones run along: the longer sides'.
    let phi = Math.atan2(s4, c4) / 4;
    if (c2 * Math.cos(2 * phi) + s2 * Math.sin(2 * phi) < 0) phi += Math.PI / 2;
    angle.set(r, Math.round(phi / STEP) * STEP);
  }
  for (let i = 0; i < n; i++) out[i] = angle.get(root(at[i])) ?? 0;
  return out;
}

// A connected mosaic often follows several streets. Pick a straight run locally,
// preferring a kerb to the garden or building side. Never interpolate different
// rotations within a triangle: UVs rotate about the map origin, kilometres away.
type Point = [number, number];
type Run = { x: number; y: number; dx: number; dy: number; len: number; angle: number; kerb: boolean };
type Mosaic = { position: Float32Array; normal: Float32Array; index: Uint32Array; lay?: Float32Array };

export function layMosaic(mesh: Mosaic, outlines: Point[][], kerbs: Point[][], box: readonly number[]) {
  const { position, index } = mesh;
  const fallback = layingAngles(position, index, box);
  mesh.lay = fallback;
  if (!index.length) return;
  const cells = new Map<number, Run[]>(), cell = 12;
  const key = (x: number, y: number) => x * 100003 + y;
  function collect(lines: Point[][], kerb: boolean) {
    for (const line of lines) for (let i = 0; i + 1 < line.length; i++) {
      const [x,y] = line[i];
      let [u,v] = line[i+1];
      // The kerb maker can subdivide a straight side into metre pieces.
      // Rejoin collinear fragments before testing the minimum useful length.
      while (i + 2 < line.length) {
        const [a,b] = line[i+2];
        if ((u-x)*(a-u) + (v-y)*(b-v) <= 0 ||
            Math.abs((u-x)*(b-y) - (v-y)*(a-x)) > .002 * Math.hypot(a-x,b-y)) break;
        u = a; v = b; i++;
      }
      const len = Math.hypot(u-x, v-y);
      if (len < 5) continue;
      if ([box[0],box[2]].some(a => Math.abs(x-a)<.05 && Math.abs(u-a)<.05) ||
          [box[1],box[3]].some(a => Math.abs(y-a)<.05 && Math.abs(v-a)<.05)) continue;
      const dx = (u-x)/len, dy = (v-y)/len;
      const angle = Math.round(Math.atan2(dy,dx) / STEP * 4);
      const run = { x, y, dx, dy, len, angle: ((angle + 720) % 720) * STEP / 4, kerb };
      for (let a = Math.floor((Math.min(x,u)-6)/cell); a <= Math.floor((Math.max(x,u)+6)/cell); a++)
        for (let b = Math.floor((Math.min(y,v)-6)/cell); b <= Math.floor((Math.max(y,v)+6)/cell); b++) {
          const k = key(a,b), list = cells.get(k);
          if (list) list.push(run); else cells.set(k,[run]);
        }
    }
  }
  collect(outlines, false);
  collect(kerbs, true);
  function direction(x: number, y: number, original: number) {
    const runs = cells.get(key(Math.floor(x/cell), Math.floor(y/cell)));
    if (!runs) return original;
    let best: Run | undefined, cost = Infinity;
    for (const r of runs) {
      if (r.kerb) continue;
      const s = (x-r.x)*r.dx + (y-r.y)*r.dy;
      const d = Math.abs((x-r.x)*r.dy - (y-r.y)*r.dx);
      const score = d + 2*Math.max(0,-s,s-r.len);
      if (score < cost && score <= 5) { best = r; cost = score; }
    }
    if (!best) return original;
    // Both sides of a gently tapering strip should select the same axis.
    let guide = best;
    for (const r of runs) {
      if (Math.abs(r.dx*best.dy - r.dy*best.dx) > (r.kerb ? .14 : .055)) continue;
      const s = (x-r.x)*r.dx + (y-r.y)*r.dy;
      if (s < -1 || s > r.len+1 || Math.abs((x-r.x)*r.dy - (y-r.y)*r.dx) > 5) continue;
      if (r.kerb !== guide.kerb ? r.kerb : r.len > guide.len) guide = r;
    }
    return Math.fround(guide.angle);
  }

  layByTriangle(mesh, fallback, (x, y, i) => direction(x, y, fallback[i]));
}

// Give each triangle the direction `angleAt` its middle; where two triangles that share a
// corner differ, the corner is copied, so no angle is blended across a triangle.
function layByTriangle(mesh: Mosaic, fallback: Float32Array, angleAt: (x: number, y: number, corner: number) => number) {
  const { position, normal, index } = mesh;
  const lay = new Float32Array(fallback.length).fill(NaN);
  const copies = new Map<number, Map<number, number>>(), extra: number[] = [], angles: number[] = [];
  for (let i = 0; i < index.length; i += 3) {
    const a = index[i]*3, b = index[i+1]*3, c = index[i+2]*3;
    const angle = angleAt((position[a]+position[b]+position[c])/3,
      -(position[a+2]+position[b+2]+position[c+2])/3, index[i]);
    for (let j = i; j < i+3; j++) {
      const v = index[j];
      if (Number.isNaN(lay[v])) lay[v] = angle;
      if (lay[v] === angle) continue;
      let byAngle = copies.get(v);
      if (!byAngle) copies.set(v, byAngle = new Map());
      if (!byAngle.has(angle)) {
        byAngle.set(angle, lay.length + extra.length);
        extra.push(v);
        angles.push(angle);
      }
      index[j] = byAngle.get(angle)!;
    }
  }
  for (let i = 0; i < lay.length; i++) if (Number.isNaN(lay[i])) lay[i] = fallback[i];
  mesh.lay = lay;
  if (!extra.length) return;
  const extend = (source: Float32Array) => {
    const out = new Float32Array(source.length + extra.length*3);
    out.set(source);
    extra.forEach((v,i) => out.set(source.subarray(v*3,v*3+3),source.length+i*3));
    return out;
  };
  mesh.position = extend(position);
  mesh.normal = extend(normal);
  mesh.lay = new Float32Array(lay.length + angles.length);
  mesh.lay.set(lay);
  mesh.lay.set(angles, lay.length);
}

// Setts on a street are laid square to it, whichever way the paved piece's outline goes
// (a carriageway joined to its side streets and junctions has no one direction): as in
// Prague, their rows (the unbroken joints) run across the carriageway, the stones
// staggered along it, so the angle is the street's plus a quarter turn. Each triangle
// takes it from the nearest centre line within `reach` metres; one with none nearer
// takes its piece's, turned the same way (a piece is laid along its long sides).
// A centre line drawn in many short pieces round a gentle curve is taken in straight
// runs that keep within `bend` metres of it, so the stones turn at a few seams.
export function layAlongStreets(mesh: Mosaic, lines: Point[][], box?: readonly number[], reach = 18, bend = .35) {
  const { position, index } = mesh;
  const fallback = layingAngles(position, index, box).map((a) => Math.fround(a + Math.PI / 2));
  mesh.lay = fallback;
  if (!index.length || !lines.length) return;
  const cell = 16, cells = new Map<number, Run[]>();
  const key = (x: number, y: number) => x * 100003 + y;
  for (const line of lines) {
    for (let i = 0; i + 1 < line.length;) {
      // The longest run from point i whose chord stays within `bend` of the points between.
      let j = i + 1;
      while (j + 1 < line.length) {
        const [x, y] = line[i], [u, v] = line[j + 1], len = Math.hypot(u - x, v - y);
        if (len < 1e-6) break;
        let ok = true;
        for (let k = i + 1; k <= j && ok; k++) ok = Math.abs((line[k][0] - x) * (v - y) - (line[k][1] - y) * (u - x)) / len <= bend;
        if (!ok) break;
        j++;
      }
      const [x, y] = line[i], [u, v] = line[j], len = Math.hypot(u - x, v - y);
      i = j;
      if (len < .5) continue;
      const dx = (u - x) / len, dy = (v - y) / len;
      let angle = Math.atan2(dy, dx);
      if (angle < 0) angle += Math.PI;
      const run = { x, y, dx, dy, len, angle: Math.fround(((Math.round(angle / STEP) + 90) % 180) * STEP), kerb: false };
      for (let a = Math.floor((Math.min(x, u) - reach) / cell); a <= Math.floor((Math.max(x, u) + reach) / cell); a++)
        for (let b = Math.floor((Math.min(y, v) - reach) / cell); b <= Math.floor((Math.max(y, v) + reach) / cell); b++) {
          const k = key(a, b), list = cells.get(k);
          if (list) list.push(run); else cells.set(k, [run]);
        }
    }
  }
  layByTriangle(mesh, fallback, (x, y, i) => {
    const runs = cells.get(key(Math.floor(x / cell), Math.floor(y / cell)));
    let best = fallback[i], near = reach;
    for (const r of runs ?? []) {
      const s = Math.max(0, Math.min(r.len, (x - r.x) * r.dx + (y - r.y) * r.dy));
      const d = Math.hypot(x - r.x - s * r.dx, y - r.y - s * r.dy);
      if (d < near) { near = d; best = r.angle; }
    }
    return best;
  });
}
