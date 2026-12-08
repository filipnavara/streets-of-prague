#!/usr/bin/env node
// Is the ground whole, with no holes to see the sky through? Reads every tile's ground mesh
// (the .tin.bin.gz the game draws, src/tin.ts) the way the game builds it, with no browser,
// and counts three kinds of hole:
//
// - lost steps: a wall's outline that the triangulation couldn't keep as an edge of its
//   triangles, so the ground runs across the wall's foot instead of stopping at it;
// - cracks: an edge between triangles of two different sides (two terraces, or a terrace
//   and the plain ground) that is no step, where the two sides' heights differ by more than
//   5 cm: no wall is drawn there, and the ground has a slit in it;
// - bare steps: a step with a rise of 10 cm or more that no terrace outline of the tile runs
//   along. The game draws its walls on the outlines only (src/ground.ts stepWalls), so the
//   face there is missing. (Not the water's banks, which are drawn of their own.)
//
//   node scripts/check-ground-cracks.mjs [area, praha] [--data public/data] [--near lat,lon[,metres]]
//        [--worst 25] [--save now.json] [--against before.json]
//
// --near: only the tiles round a place (600 m either way unless given), which takes seconds.
// --against: a --save of an earlier map, the tiles both have; the script fails when this
// map has more of any kind than that one did (a new hole somewhere, even if another closed).
// The tram's ramp by Mezi Vodami had 205 cracks in one tile, a hole in its side that showed
// the sky (December 2026).
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { join } from 'node:path';
import { buildTin, decodeTin, TIN_FORMAT } from '../src/tin.ts';
import { WATER } from '../src/terrain.ts';

const args = {}, pos = [];
const rest = process.argv.slice(2);
for (let i = 0; i < rest.length; i++) {
  if (rest[i].startsWith('--')) args[rest[i].slice(2)] = rest[i + 1] && !rest[i + 1].startsWith('--') ? rest[++i] : true;
  else pos.push(rest[i]);
}
const area = pos[0] || 'praha', dir = join(args.data || 'public/data', `${area}_now`), worst = Number(args.worst ?? 25);
const CRACK = 0.05, WIDE = 0.5, RISE = 0.1, ON_OUTLINE = 0.15; // m (the last: the mesh thins an outline's points, a chord a few cm off it)
const index = JSON.parse(readFileSync(join(dir, 'index.json'), 'utf8'));
if (index.tin?.format !== TIN_FORMAT) { console.log(`${area}: no ground mesh of this format in the map (the lattice draws the ground): nothing to check`); process.exit(0); }
const { tile: T, origin: [ox, oy] } = index;
const [bw, bs, be, bn] = index.bbox_wgs84, lat0 = (bs + bn) / 2, lon0 = (bw + be) / 2, rad = Math.PI / 180;
const mLat = 111132.92 - 559.82 * Math.cos(2 * lat0 * rad), mLon = (lat) => 111412.84 * Math.cos(lat * rad) - 93.5 * Math.cos(3 * lat * rad);
const toWgs = (x, y) => { const lat = lat0 + y / mLat; return [lat.toFixed(5), (lon0 + x / mLon(lat)).toFixed(5)]; };
const near = args.near ? String(args.near).split(',').map(Number) : null;
const centre = near ? [(near[1] - lon0) * mLon(near[0]), (near[0] - lat0) * mLat, near[2] || 600] : null;

// The distance from a point to a segment [ax, ay, bx, by].
const toSeg = (x, y, s) => {
  const dx = s[2] - s[0], dy = s[3] - s[1], k = Math.max(0, Math.min(1, ((x - s[0]) * dx + (y - s[1]) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(x - s[0] - dx * k, y - s[1] - dy * k);
};

function tile(k) {
  const tj = JSON.parse(readFileSync(join(dir, 'tiles', `${k}.json`), 'utf8'));
  const path = join(dir, 'tiles', `${k}.tin.bin.gz`);
  if (!existsSync(path)) throw new Error(`${k}: index.json lists a ground mesh, but ${path} is missing`);
  const raw = gunzipSync(readFileSync(path));
  const f = decodeTin(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), tj.box);
  const m = buildTin(f), [bx, by] = tj.box, n = f.xy.length, T3 = m.tri, nt = T3.length / 3;
  const hOf = (v, s) => { for (let q = m.first[v]; q < m.first[v + 1]; q++) if (m.side[q] === s) return m.height[q]; return null; };
  const at = (a, b) => [bx + (m.coords[2 * a] + m.coords[2 * b]) / 2, by + (m.coords[2 * a + 1] + m.coords[2 * b + 1]) / 2];
  const key = (a, b) => Math.min(a, b) * n + Math.max(a, b);
  const steps = new Set();
  for (let q = 0; q < m.segs.length / 4; q++) steps.add(key(m.segs[4 * q], m.segs[4 * q + 1]));
  const byEdge = new Map();
  for (let t = 0; t < nt; t++) for (let e = 0; e < 3; e++) {
    const kk = key(T3[3 * t + e], T3[3 * t + (e + 1) % 3]);
    (byEdge.get(kk) ?? byEdge.set(kk, []).get(kk)).push(t);
  }
  const out = { lost: [], cracks: [], bare: [] };
  for (const [kk, ts] of byEdge) {
    if (ts.length !== 2 || m.labels[ts[0]] === m.labels[ts[1]] || steps.has(kk)) continue;
    const a = Math.floor(kk / n), b = kk % n, [s, u] = [m.labels[ts[0]], m.labels[ts[1]]];
    const gap = Math.max(...[a, b].map((v) => Math.abs((hOf(v, s) ?? m.height[m.first[v]]) - (hOf(v, u) ?? m.height[m.first[v]]))));
    if (gap > CRACK) out.cracks.push({ at: at(a, b), size: gap });
  }
  const outlines = [];
  for (const t of tj.terraces ?? []) for (const poly of t.polys) for (const ring of poly) {
    for (let i = 0; i < ring.length; i++) {
      const p = ring[i], q = ring[(i + 1) % ring.length];
      if (p[0] !== q[0] || p[1] !== q[1]) outlines.push([p[0], p[1], q[0], q[1]]);
    }
  }
  for (let q = 0; q < m.segs.length / 4; q++) {
    const a = m.segs[4 * q], b = m.segs[4 * q + 1], l = m.segs[4 * q + 2], r = m.segs[4 * q + 3];
    const [x, y] = at(a, b);
    if (!byEdge.has(key(a, b))) {
      out.lost.push({ at: [x, y], size: Math.hypot(m.coords[2 * b] - m.coords[2 * a], m.coords[2 * b + 1] - m.coords[2 * a + 1]) });
      continue;
    }
    if (l === r || l === WATER || r === WATER) continue; // (a bank: the water's edge is drawn of its own)
    const rise = Math.max(Math.abs((hOf(a, l) ?? 0) - (hOf(a, r) ?? 0)), Math.abs((hOf(b, l) ?? 0) - (hOf(b, r) ?? 0)));
    if (rise >= RISE && !outlines.some((s) => toSeg(x, y, s) < ON_OUTLINE)) out.bare.push({ at: [x, y], size: rise });
  }
  return out;
}

const KINDS = { lost: 'lost steps', cracks: 'cracks', bare: 'bare steps' };
const tiles = {}, t0 = Date.now();
const listed = new Set(index.tin.tiles);
for (const [i, j] of index.tiles) {
  const k = `${i}_${j}`;
  if (!listed.has(k)) continue;
  if (centre && (Math.abs((i + 0.5) * T - ox - centre[0]) > centre[2] + T || Math.abs((j + 0.5) * T - oy - centre[1]) > centre[2] + T)) continue;
  const r = tile(k);
  tiles[k] = { lost: r.lost.length, cracks: r.cracks.length, bare: r.bare.length, wide: r.cracks.filter((c) => c.size > WIDE).length,
    worst: Object.fromEntries(Object.keys(KINDS).map((kind) => [kind, r[kind].sort((p, q) => q.size - p.size)[0] ?? null])) };
}
const keys = Object.keys(tiles), sum = (kind, ks = keys) => ks.reduce((s, k) => s + tiles[k][kind], 0);
console.log(`${area}: ${keys.length} tiles' ground meshes${centre ? ` within ${centre[2]} m of ${near[0]}, ${near[1]}` : ''} in ${((Date.now() - t0) / 1000).toFixed(0)} s`);
for (const [kind, name] of Object.entries(KINDS)) console.log(`  ${name}: ${sum(kind)} in ${keys.filter((k) => tiles[k][kind]).length} tiles${kind === 'cracks' ? `, ${sum('wide')} of them over ${WIDE} m high in ${keys.filter((k) => tiles[k].wide).length} tiles` : ''}`);
for (const [kind, name] of Object.entries(KINDS)) {
  const ranked = keys.filter((k) => tiles[k][kind]).sort((a, b) => tiles[b][kind] - tiles[a][kind]).slice(0, worst);
  if (!ranked.length) continue;
  console.log(`\nMost ${name} (tile: how many, the largest ${kind === 'lost' ? 'in m' : 'in m of height'} and where):`);
  for (const k of ranked) {
    const w = tiles[k].worst[kind];
    console.log(`  ${k.padEnd(8)} ${String(tiles[k][kind]).padStart(5)}  ${w.size.toFixed(2)} m  ${toWgs(...w.at).join(', ')}`);
  }
}
if (args.save) writeFileSync(args.save, JSON.stringify({ area, built: index.built, tiles }));
if (args.against) {
  const before = JSON.parse(readFileSync(args.against, 'utf8')).tiles, both = keys.filter((k) => before[k]);
  let worse = false;
  console.log(`\nAgainst ${args.against}, the ${both.length} tiles both have:`);
  for (const [kind, name] of Object.entries(KINDS)) {
    const was = both.reduce((s, k) => s + before[k][kind], 0), now = sum(kind, both);
    const grew = both.filter((k) => tiles[k][kind] > before[k][kind]);
    console.log(`  ${name}: ${was} → ${now}${grew.length ? ` (more in ${grew.length} tiles: ${grew.slice(0, 8).join(', ')}${grew.length > 8 ? ', …' : ''})` : ''}`);
    if (now > was) worse = true;
  }
  if (worse) { console.log('\nMore holes than before.'); process.exit(1); }
}
