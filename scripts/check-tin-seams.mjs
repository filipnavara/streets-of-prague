// Do neighbouring tiles' ground meshes meet? Each tile's mesh (index.json's "tin") is
// built on its own, so two tiles can put a seam's ground at different heights: a step a
// car feels where it crosses from one tile to the next. Samples every shared edge every
// half metre from both sides and reports where they differ by more than --limit metres
// (0.10), on car streets' carriageways and elsewhere. Points with a different terrace on
// each side (a wall along the seam) are left out.
//
//   node scripts/check-tin-seams.mjs [area, praha] [--data public/data] [--tiles i_j,…]
//        [--limit 0.10] [--vs <other data dir>] [--save seams.json] [--list 20]
//
// --tiles: only the seams between two of these tiles (a window built on its own). --vs: the same seams on
// another build of the map, and which steps are new or worse there.
import { readFileSync, existsSync, writeFileSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { join } from 'node:path';
import { buildTin, decodeTin, tinSampler } from '../src/tin.ts';

const argv = process.argv.slice(2), args = {}, pos = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i].startsWith('--')) args[argv[i].slice(2)] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true;
  else pos.push(argv[i]);
}
const root = new URL('..', import.meta.url).pathname;
const area = pos[0] || 'praha';
const LIMIT = Number(args.limit ?? 0.1);
const STEP = 0.5; // m between samples along a seam
const REF = 100;

function map(data) {
  const dir = join(data, `${area}_now`);
  const index = JSON.parse(readFileSync(join(dir, 'index.json'), 'utf8'));
  const listed = new Set(index.tin?.tiles || []);
  const cache = new Map();
  const tile = (k) => {
    if (cache.has(k)) return cache.get(k);
    let out = null;
    const json = join(dir, 'tiles', `${k}.json`), mesh = join(dir, 'tiles', `${k}.tin.bin.gz`);
    if (listed.has(k) && existsSync(json) && existsSync(mesh)) {
      const t = JSON.parse(readFileSync(json, 'utf8'));
      const raw = gunzipSync(readFileSync(mesh));
      const m = buildTin(decodeTin(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), t.box));
      const s = tinSampler(m, REF, () => NaN);
      // The car streets' carriageways, kerb to kerb, as segments with their half widths.
      const cars = [];
      for (const e of t.drive || []) {
        if ((e.level || 0) !== 0 || e.bridge || e.tunnel) continue;
        const w = e.width || 6, [kl, kr] = (e.kerb || [w / 2, w / 2]).map((x) => x || w / 2);
        for (let n = 1; n < e.pts.length; n++) cars.push([e.pts[n - 1], e.pts[n], Math.max(kl, kr)]);
      }
      out = { box: t.box, sample: s.sample, labelAt: s.labelAt, cars };
    }
    cache.set(k, out);
    return out;
  };
  return { index, listed, tile };
}
const onCar = (cars, x, y) => cars.some(([[ax, ay], [bx, by], half]) => {
  const dx = bx - ax, dy = by - ay, L = dx * dx + dy * dy || 1, u = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / L));
  return Math.hypot(ax + dx * u - x, ay + dy * u - y) <= half;
});

// One seam: tile a and its neighbour b to the east (dx 1) or north (dy 1).
function seam(m, a, b, east) {
  const A = m.tile(a), B = m.tile(b);
  if (!A || !B) return null;
  const out = [];
  const [x0, y0, x1, y1] = A.box;
  const len = east ? y1 - y0 : x1 - x0;
  const e = 1e-3;
  for (let s = 0; s <= len + 1e-6; s += STEP) {
    const x = east ? x1 : x0 + s, y = east ? y0 + s : y1;
    const [xa, ya, xb, yb] = east ? [x - e, y, x + e, y] : [x, y - e, x, y + e];
    if (A.labelAt(xa, ya) !== B.labelAt(xb, yb)) continue;
    const ha = A.sample(xa, ya), hb = B.sample(xb, yb);
    if (!Number.isFinite(ha) || !Number.isFinite(hb)) continue;
    out.push({ x, y, d: hb - ha, car: onCar(A.cars, x, y) || onCar(B.cars, x, y) });
  }
  return out;
}

function seams(m, keys) {
  const pairs = new Set(), set = new Set(keys);
  for (const k of keys) {
    const [i, j] = k.split('_').map(Number);
    for (const [a, b, east] of [[`${i}_${j}`, `${i + 1}_${j}`, true], [`${i - 1}_${j}`, `${i}_${j}`, true],
      [`${i}_${j}`, `${i}_${j + 1}`, false], [`${i}_${j - 1}`, `${i}_${j}`, false]]) {
      if (m.listed.has(a) && m.listed.has(b) && set.has(a) && set.has(b)) pairs.add(`${a}|${b}|${east ? 'e' : 'n'}`);
    }
  }
  const res = new Map();
  for (const p of pairs) {
    const [a, b, dir] = p.split('|');
    const pts = seam(m, a, b, dir === 'e');
    if (pts) res.set(p, pts);
  }
  return res;
}

const data = args.data || join(root, 'public/data');
const m = map(data);
const keys = args.tiles ? String(args.tiles).split(',') : [...m.listed];
const now = seams(m, keys);
const other = args.vs ? seams(map(args.vs), keys) : null;

// Runs of samples over the limit along a seam: one place each, at its worst.
function places(res, limit) {
  const out = [];
  for (const [p, pts] of res) {
    let run = null;
    for (const q of pts) {
      if (Math.abs(q.d) > limit) {
        if (!run) { run = { seam: p, worst: q, n: 0, car: false }; out.push(run); }
        run.n++;
        run.car ||= q.car;
        if (Math.abs(q.d) > Math.abs(run.worst.d)) run.worst = q;
      } else run = null;
    }
  }
  return out.sort((a, b) => Math.abs(b.worst.d) - Math.abs(a.worst.d));
}
const [ox, oy] = m.index.origin;
const bb = m.index.bbox_wgs84, lat0 = (bb[1] + bb[3]) / 2, lon0 = (bb[0] + bb[2]) / 2, rad = Math.PI / 180;
const mLat = 111132.92 - 559.82 * Math.cos(2 * lat0 * rad);
const toWgs = (x, y) => {
  const lat = lat0 + y / mLat;
  const mLon = 111412.84 * Math.cos(lat * rad) - 93.5 * Math.cos(3 * lat * rad);
  return [+lat.toFixed(6), +(lon0 + x / mLon).toFixed(6)];
};
void ox; void oy;
const found = places(now, LIMIT);
let samples = 0, carSamples = 0;
for (const pts of now.values()) { samples += pts.length; carSamples += pts.filter((q) => q.car).length; }
const was = (q, p) => {
  const pts = other?.get(p);
  if (!pts) return null;
  let best = null, bd = Infinity;
  for (const r of pts) { const d = Math.hypot(r.x - q.x, r.y - q.y); if (d < bd) { bd = d; best = r; } }
  return bd <= STEP ? best.d : null;
};
for (const f of found) f.was = was(f.worst, f.seam);
// New: over the limit where it wasn't, or grown where it was already.
const isNew = (f) => other && (f.was === null || Math.abs(f.was) <= LIMIT || Math.abs(f.worst.d) > Math.abs(f.was) + 0.01);
const car = found.filter((f) => f.car);
console.log(`${now.size} seams, ${samples} points (${carSamples} on car streets): ${found.length} places over ${LIMIT} m, ${car.length} on car streets`
  + (other ? `; ${found.filter(isNew).length} new or worse than in ${args.vs} (${car.filter(isNew).length} on car streets)` : ''));
const list = Number(args.list ?? 20);
for (const f of found.slice(0, list)) {
  const [lat, lon] = toWgs(f.worst.x, f.worst.y);
  console.log(`  ${f.worst.d >= 0 ? '+' : ''}${f.worst.d.toFixed(2)} m over ${f.n * STEP} m${f.car ? ', car street' : ''}  ${f.seam.replace(/\|[en]$/, '').replace('|', ' / ')}  ${lat}, ${lon}`
    + (other ? `  (was ${f.was === null ? '–' : f.was.toFixed(2)})${isNew(f) ? ' NEW' : ''}` : ''));
}
if (args.save) writeFileSync(args.save, JSON.stringify({ limit: LIMIT, seams: now.size, samples, carSamples,
  places: found.map((f) => ({ seam: f.seam, at: toWgs(f.worst.x, f.worst.y), d: f.worst.d, m: f.n * STEP, car: f.car, was: f.was, new: !!isNew(f) })) }));
