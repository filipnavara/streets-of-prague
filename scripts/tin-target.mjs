#!/usr/bin/env node
// The ground a TIN has to match in stage 1 of docs/terrain-tin-plan.md: today's heights,
// read through the game's own sampler (src/terrain.ts) as the worker drapes the ground
// with them, so pipeline/tin.py triangulates exactly what is drawn. Per tile it writes
//   <k>.grid.bin: float32 heights on a grid every GRID m, each on its own side of the
//                 steps, then a uint8 side label per point and a uint8 1 where it is
//                 paved (carriageways, pavements, paths, car parks), row by row from the
//                 south-west corner;
//   <k>.lines.bin: the steps' outlines inside the tile, a point every LINE m, as float32
//                 x, y (local m), the heights on the left and right, and the labels on
//                 the left and right (float32 too);
//   <k>.json: the box, the grid's size and how many line points there are in each piece.
//
//   node scripts/tin-target.mjs [area, ujezd] [--data public/data] [--out pipeline/.cache/tin/target] [--tiles i_j,…]
import { readFileSync, readdirSync, existsSync, writeFileSync, mkdirSync } from 'node:fs';
import { gunzipSync, gzipSync } from 'node:zlib';
import { decodeHeights, pointLabels, heightSampler, terraceAt, flatTerraces, stepLineIndex, lineReach } from '../src/terrain.ts';
import { stepSides } from '../src/stepEdges.ts';
import { clipLine, onPolygons } from '../src/map/geo.ts';

const GRID = 0.5, LINE = 0.25, ASIDE = 0.05, CORNER = 0.1, NODE = 0.02;
const PAVED_ROADS = ['road', 'sett', 'pavement', 'pavement_asphalt', 'path', 'dirt'], PAVED_AREAS = ['parking'];
const options = {}, positional = [];
const args = process.argv.slice(2);
for (let i = 0; i < args.length; i++) {
  if (args[i].startsWith('--')) options[args[i]] = args[++i];
  else positional.push(args[i]);
}
const area = positional[0] ?? 'ujezd';
const dir = `${options['--data'] ?? new URL('../public/data', import.meta.url).pathname}/${area}_now/`;
const out = `${options['--out'] ?? new URL('../pipeline/.cache/tin/target', import.meta.url).pathname}/${area}`;
mkdirSync(out, { recursive: true });
const index = JSON.parse(readFileSync(`${dir}index.json`, 'utf8')), { n, step, unit } = index.terrain;
const selected = options['--tiles']?.split(',');

// Where the segments of the outlines ([rings][]) cross each other inside both: the points.
// (Segments sharing an end, or touching end to segment, are left to `noded`.)
function crossings(outlines, size = 4) {
  const segs = [], grid = new Map(), out = [];
  for (const rings of outlines) for (const ring of rings) for (let i = 0; i < ring.length; i++) {
    const a = ring[i], b = ring[(i + 1) % ring.length];
    if (a[0] !== b[0] || a[1] !== b[1]) segs.push([a, b]);
  }
  segs.forEach(([a, b], s) => {
    for (let cx = Math.floor(Math.min(a[0], b[0]) / size); cx <= Math.floor(Math.max(a[0], b[0]) / size); cx++)
      for (let cy = Math.floor(Math.min(a[1], b[1]) / size); cy <= Math.floor(Math.max(a[1], b[1]) / size); cy++) {
        const c = `${cx},${cy}`;
        if (!grid.has(c)) grid.set(c, []);
        grid.get(c).push(s);
      }
  });
  const done = new Set();
  for (const list of grid.values()) for (let p = 0; p < list.length; p++) for (let q = p + 1; q < list.length; q++) {
    const s = Math.min(list[p], list[q]), u = Math.max(list[p], list[q]), id = `${s}|${u}`;
    if (s === u || done.has(id)) continue;
    done.add(id);
    const [a, b] = segs[s], [c, d] = segs[u];
    const rx = b[0] - a[0], ry = b[1] - a[1], sx = d[0] - c[0], sy = d[1] - c[1], den = rx * sy - ry * sx;
    if (Math.abs(den) < 1e-12) continue;
    const t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den, v = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den;
    const lenA = Math.hypot(rx, ry), lenB = Math.hypot(sx, sy), m = 1e-3;
    if (t * lenA > m && (1 - t) * lenA > m && v * lenB > m && (1 - v) * lenB > m) out.push([a[0] + rx * t, a[1] + ry * t]);
  }
  return out;
}

let count = 0;
for (const f of selected ? selected.map((k) => `${k}.json`) : readdirSync(`${dir}tiles`)) {
  if (!/^\d+_\d+\.json$/.test(f)) continue;
  const k = f.slice(0, -5), t = JSON.parse(readFileSync(`${dir}tiles/${f}`, 'utf8'));
  const hb = [`${dir}tiles/${k}.height.bin.gz`, `${dir}tiles/${k}.height.bin`].find(existsSync);
  if (!hb) continue;
  const raw = readFileSync(hb), buf = hb.endsWith('.gz') ? gunzipSync(raw) : raw;
  const ab = buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
  const hm = decodeHeights(ab, n, 0, unit), labels = pointLabels(ab, n);
  const H = heightSampler(hm, t.box, n, step, labels, terraceAt(t.terraces), flatTerraces(t.terraces, 0), stepLineIndex(t.stepLines, 0, lineReach(step), unit));
  // A tile can have a river without any retaining walls, as in the tile worker.
  const sides = stepSides(t.terraces ?? (labels ? [] : null), t.areas?.water ?? []);
  const at = sides ? sides.at : () => 0;
  const height = (x, y, s) => H(x, y, sides ? s : false);
  const [x0, y0, x1, y1] = t.box;
  // (A side is read a millimetre inside the tile: the water's and the terraces' outlines
  // are clipped to it, and a sample on its edge lies on theirs.)
  const inX = (x) => Math.min(Math.max(x, x0 + 1e-3), x1 - 1e-3), inY = (y) => Math.min(Math.max(y, y0 + 1e-3), y1 - 1e-3);
  const sideAt = (x, y) => at(inX(x), inY(y));
  const nx = Math.round((x1 - x0) / GRID) + 1, ny = Math.round((y1 - y0) / GRID) + 1;
  const gx = (i) => (i === nx - 1 ? x1 : x0 + i * GRID), gy = (j) => (j === ny - 1 ? y1 : y0 + j * GRID);
  const grid = new Float32Array(nx * ny), side = new Uint8Array(nx * ny), paved = new Uint8Array(nx * ny);
  const onPaved = onPolygons([...PAVED_ROADS.flatMap((r) => t.roads?.[r] ?? []), ...PAVED_AREAS.flatMap((a) => t.areas?.[a] ?? [])]);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) {
    const x = gx(i), y = gy(j), s = sideAt(x, y);
    side[j * nx + i] = s;
    paved[j * nx + i] = onPaved(x, y) ? 1 : 0;
    grid[j * nx + i] = height(x, y, s);
  }
  // The outlines, each segment once (two terraces side by side, or a terrace at the
  // water, share theirs), clipped to the tile.
  const seen = new Set(), pieces = [];
  const key = (p) => `${p[0].toFixed(3)},${p[1].toFixed(3)}`;
  // Each segment split where another outline's corner lies on it (within NODE): two
  // terraces side by side along a stretch with corners of their own put both outlines
  // there, a point every few centimetres between them (the tram's ramp by Mezi Vodami and
  // the foot beside it), which the mesh couldn't keep as edges.
  const corners = new Map(), cell = (x, y) => `${Math.floor(x)},${Math.floor(y)}`;
  const corner = (p) => {
    const c = cell(p[0], p[1]);
    if (!corners.has(c)) corners.set(c, []);
    corners.get(c).push(p);
  };
  for (const rings of sides?.outlines ?? []) for (const ring of rings) for (const p of ring) corner(p);
  // And where two outlines cross between corners, a corner of both: a bridge's pad laid
  // over a terrace's edge crossed it mid-segment, neither line had a point there, and the
  // mesh left slits up to 10 m high where the three sides met (Palackého most's ends).
  for (const p of crossings(sides?.outlines ?? [])) corner(p);
  const noded = (a, b) => {
    const dx = b[0] - a[0], dy = b[1] - a[1], L2 = dx * dx + dy * dy, on = [];
    if (L2 < 1e-12) return [a, b];
    for (let cx = Math.floor(Math.min(a[0], b[0]) - NODE); cx <= Math.floor(Math.max(a[0], b[0]) + NODE); cx++)
      for (let cy = Math.floor(Math.min(a[1], b[1]) - NODE); cy <= Math.floor(Math.max(a[1], b[1]) + NODE); cy++)
        for (const v of corners.get(`${cx},${cy}`) ?? []) {
          const u = ((v[0] - a[0]) * dx + (v[1] - a[1]) * dy) / L2;
          if (u <= 1e-6 || u >= 1 - 1e-6) continue;
          if (Math.abs((v[0] - a[0]) * dy - (v[1] - a[1]) * dx) / Math.sqrt(L2) < NODE) on.push([u, v]);
        }
    on.sort((p, q) => p[0] - q[0]);
    return [a, ...on.map((o) => o[1]), b].filter((p, k, all) => k === 0 || key(p) !== key(all[k - 1]));
  };
  for (const rings of sides?.outlines ?? []) for (const ring of rings) {
    const closed0 = ring.length && key(ring[0]) !== key(ring[ring.length - 1]) ? [...ring, ring[0]] : ring;
    const closed = closed0.length ? [closed0[0]] : [];
    for (let i = 0; i < closed0.length - 1; i++) closed.push(...noded(closed0[i], closed0[i + 1]).slice(1));
    let run = [];
    const flush = () => { if (run.length > 1) pieces.push(...clipLine(run, t.box)); run = []; };
    for (let i = 0; i < closed.length - 1; i++) {
      const a = closed[i], b = closed[i + 1], ka = key(a), kb = key(b);
      if (ka === kb) continue;
      const id = ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`;
      // (Nor is the tile's own edge, where an outline was clipped, a step.)
      const along = (u, v, w) => Math.abs(u - w) < 1e-4 && Math.abs(v - w) < 1e-4;
      if (along(a[0], b[0], x0) || along(a[0], b[0], x1) || along(a[1], b[1], y0) || along(a[1], b[1], y1)) { flush(); continue; }
      if (seen.has(id)) { flush(); continue; }
      seen.add(id);
      if (!run.length) run.push(a);
      run.push(b);
    }
    flush();
  }
  const lines = [], lengths = [];
  for (const pts of pieces) {
    let m = 0;
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i], b = pts[i + 1], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
      if (len < 1e-6) continue;
      const nxl = -dy / len, nyl = dx / len, steps = Math.max(1, Math.ceil(len / LINE));
      for (let s = 0; s < steps + (i === pts.length - 2 ? 1 : 0); s++) {
        const x = a[0] + (dx * s) / steps, y = a[1] + (dy * s) / steps;
        // (Its sides read a little along the segment from a corner: square off a corner, a
        // side lands outside the terrace on both sides, and the outline broke there, which
        // left the tram's ramp by Mezi Vodami a crack 7.7 m high at its end.)
        const u = s === 0 ? Math.min(CORNER, len / 2) : s === steps ? -Math.min(CORNER, len / 2) : 0;
        const sx = x + (dx / len) * u, sy = y + (dy / len) * u;
        const l = sideAt(sx + nxl * ASIDE, sy + nyl * ASIDE), r = sideAt(sx - nxl * ASIDE, sy - nyl * ASIDE);
        lines.push(x, y, height(x, y, l), height(x, y, r), l, r);
        m++;
      }
    }
    if (m) lengths.push(m);
  }
  const gridBytes = Buffer.concat([Buffer.from(grid.buffer), Buffer.from(side.buffer), Buffer.from(paved.buffer)]);
  if (options['--compress-grid'] === 'yes') writeFileSync(`${out}/${k}.grid.bin.gz`, gzipSync(gridBytes, {level: 1}));
  else writeFileSync(`${out}/${k}.grid.bin`, gridBytes);
  writeFileSync(`${out}/${k}.lines.bin`, Buffer.from(new Float32Array(lines).buffer));
  writeFileSync(`${out}/${k}.json`, JSON.stringify({ k, i: t.i, j: t.j, box: t.box, grid: GRID, nx, ny, lengths }));
  count++;
}
console.log(`${area}: ${count} tiles written to ${out}`);
