#!/usr/bin/env node
// Do the railway's and the trams' tracks run on without steps? Reads a built map's tiles as
// the game reads them (src/terrain.ts, the tiles' meshes), with no browser, and lays every
// track as src/ground.ts does: the stretches the map puts on a bridge (`bridgeTracks` for
// the railway, `deckRails` for the trams) on that bridge's level, a tunnel's track
// (negative level) on the tunnel's floor, the rest on the ground,
// and a railway over a dip the map has no bridge for at its own grade (carriedRails). Each
// stretch is walked a metre at a time.
//
//   node scripts/check-rails.mjs [area, praha] [--data public/data] [--overlay path/to/praha_now] [--near lat,lon[,metres]]
//        [--rail-only] [--heads] [--bends] [--worst 20] [--save now.json] [--against before.json] [--strict]
//        [--max-break 0.5] [--max-join 0.5]
//
// --write-grades FILE generates a fresh network profile from the uncorrected
// railway, with absolute heights for the mesh worker and the stopblocks.
// --heads probes both railway heads on the same level as the centre and
// reports missing support separately from the grade checks.
// --bends also checks horizontal railway corners over 8 degrees and 20 cm
// sideways on a 5 m approach, including where pieces or tiles meet. Use
// --against with a previous --bends run to distinguish new bends from mapped ones.
// A "break" is a jump between two samples a metre apart along one stretch, beyond the 5 %
// a track may climb in a metre; a "join" the step where two stretches meet: a deck and the
// ground (deck/ground), a tunnel's floor and the ground (ground/tunnel), the ground and a carried stretch (carried/ground), two decks, or the
// same track in two tiles laid differently (seam, `seam carried/ground`: carriedRails is
// worked out a tile at a time). "Off its deck": metres of a track the map puts on a bridge
// where that bridge's level isn't there (drawn nowhere, or on the ground).
// --against: the places over the limits that weren't in that run's --save (within 5 m).
// --strict fails on those (on all of them without --against) and, with --heads, on any unsupported probe.
// --near: only the tiles round a place (600 m either way unless given), which takes seconds.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { join } from 'node:path';
import { decodeHeights, decodeLevels, pointLabels, heightSampler, terraceAt, flatTerraces, stepLineIndex, lineReach } from '../src/terrain.ts';
import { withStreetProfile, withDeckProfile } from '../src/magistrala.ts';
import { onPolygons } from '../src/map/geo.ts';
import { railContinuations, alignRailDecks, railDeckJoints, splitByLevel, splitTrams, tramApproaches, tramPortalHeights, carriedRails, underCover, endsOn, staysOn } from '../src/ground.ts';
import { fitNetwork } from './rail-grades.mjs';
import { railBends } from './rail-bends.mjs';
import { gradeSampler, railData } from '../src/map/railGrades.ts';
import { meshGround } from './tin-ground.mjs';

const args = {}, pos = [];
const rest = process.argv.slice(2);
for (let i = 0; i < rest.length; i++) {
  if (rest[i].startsWith('--')) args[rest[i].slice(2)] = rest[i + 1] && !rest[i + 1].startsWith('--') ? rest[++i] : true;
  else pos.push(rest[i]);
}
const root = new URL('..', import.meta.url).pathname;
const area = pos[0] || 'praha', dir = join(args.data || join(root, 'public/data'), `${area}_now`);
const folders = args.overlay ? [args.overlay, dir] : [dir];
const locate = (...parts) => folders.map(root => join(root, ...parts)).find(path => existsSync(path));
const index = JSON.parse(readFileSync(locate('index.json'), 'utf8'));
const withMesh = meshGround(dir, index, args);
const { tile: T, origin: [ox, oy], terrain } = index;
const mapBounds = [-ox,-oy,index.size[0]-ox,index.size[1]-oy];
const REF = 100; // heights here are metres above 100 m a.s.l.
const BREAK = Number(args['max-break'] ?? 0.5), JOIN = Number(args['max-join'] ?? 0.5), GRADE = 0.05, WORST = Number(args.worst ?? 20);
// As src/ground.ts matches a tile's tracks with the map's stretches on a deck (builtGround).
const RAIL_MATCH = 0.25;

const binary = (name) => {
  const path = folders.flatMap(root => [name+'.gz', name].map(file => join(root, 'tiles', file))).find(path => existsSync(path));
  if (!path) return null;
  const raw = readFileSync(path);
  const out = raw[0] === 0x1f && raw[1] === 0x8b ? gunzipSync(raw) : raw;
  return out.buffer.slice(out.byteOffset, out.byteOffset + out.byteLength);
};
const readJson = (path) => {
  const raw = readFileSync(path);
  return JSON.parse((raw[0] === 0x1f && raw[1] === 0x8b ? gunzipSync(raw) : raw).toString('utf8'));
};
const tiles = new Map();
function tileOf(i, j, trackOnly = false) {
  const k = `${i}_${j}`;
  if (tiles.has(k)) return tiles.get(k);
  let out = null;
  const path = locate('tiles', `${k}.json`);
  if (path) {
    const t = readJson(path);
    // Inspect every tile but only fit terrain in the railway/tram corridor.
    // Neighbour probes can still request an adjacent tile without tracks.
    if (trackOnly && !t.rails?.some(r => r.kind === 'rail' || r.kind === 'tram')
        && !t.bridgeTracks?.length) return null;
    const structures = t.structures || [];
    const height = binary(`${k}.height.bin`), levels = structures.length ? binary(`${k}.levels.bin`) : null;
    const heights = levels ? decodeLevels(levels, terrain.n, structures.length, REF) : [];
    const side = terraceAt(t.terraces);
    const lattice = height ? heightSampler(decodeHeights(height, terrain.n, REF, terrain.unit), t.box, terrain.n, terrain.step,
      pointLabels(height, terrain.n), side, flatTerraces(t.terraces, REF), stepLineIndex(t.stepLines, REF, lineReach(terrain.step), terrain.unit)) : () => NaN;
    let stairs;
    const base = height ? withMesh(k, t, lattice, REF, heights, mesh => { stairs = mesh?.fit?.stairs; }) : lattice;
    out = {
      k, t, ground: withStreetProfile(base, t.magistrala, 0, REF, stairs),
      levels: structures.map((s, n) => {
        const raw = heightSampler(heights[n], t.box, terrain.n, terrain.step);
        return { level: s.level, kind: s.kind, on: onPolygons(s.polys), sample: withDeckProfile(raw, s.ramps, t.magistrala, s.level, REF) };
      }),
    };
  }
  tiles.set(k, out);
  if (tiles.size > 400) tiles.delete(tiles.keys().next().value);
  return out;
}
const at = (x, y) => tileOf(Math.floor((x + ox) / T), Math.floor((y + oy) / T));
const groundAt = (x, y) => at(x, y)?.ground(x, y) ?? NaN;
// (A point counts as on a level within 0.4 m of its outline, as in check-bridge-decks.mjs.)
const NEAR = [[0, 0], [0.4, 0], [-0.4, 0], [0, 0.4], [0, -0.4]];
function levelAt(x, y, level) {
  for (const [dx, dy] of NEAR) {
    for (const l of at(x + dx, y + dy)?.levels ?? []) {
      if (l.level !== level || !l.on(x + dx, y + dy)) continue;
      const h = l.sample(x + dx, y + dy);
      return Number.isNaN(h) ? NaN : h;
    }
  }
  return NaN;
}

const [bw, bs, be, bn] = index.bbox_wgs84, lat0 = (bs + bn) / 2, lon0 = (bw + be) / 2, rad = Math.PI / 180;
const mLat = 111132.92 - 559.82 * Math.cos(2 * lat0 * rad), mLon = (lat) => 111412.84 * Math.cos(lat * rad) - 93.5 * Math.cos(3 * lat * rad);
const toWgs = (x, y) => { const lat = lat0 + y / mLat; return [+lat.toFixed(5), +(lon0 + x / mLon(lat)).toFixed(5)]; };
const near = args.near ? String(args.near).split(',').map(Number) : null;
const centre = near ? [(near[1] - lon0) * mLon(near[0]), (near[0] - lat0) * mLat, near[2] || 600] : null;

const segDist = (x, y, [ax, ay], [bx, by]) => {
  const dx = bx - ax, dy = by - ay, len2 = dx * dx + dy * dy;
  const f = len2 ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / len2)) : 0;
  return Math.hypot(ax + dx * f - x, ay + dy * f - y);
};
// The level of the stretch on a deck (or in a railway tunnel) that a track's piece a→b lies along, or null.
function deckLevel(stretches, tol, x, y, a, b, rail = false) {
  for (const { level, pts } of stretches) {
    for (let i = 0; i < pts.length - 1; i++) {
      const p = pts[i], q = pts[i + 1];
      if (segDist(x, y, p, q) > tol) continue;
      const dot = (b[0] - a[0]) * (q[0] - p[0]) + (b[1] - a[1]) * (q[1] - p[1]);
      if (Math.abs(dot) > 0.9 * Math.hypot(b[0] - a[0], b[1] - a[1]) * Math.hypot(q[0] - p[0], q[1] - p[1]) && (rail ? endsOn(pts, a, b) : true)) return level;
    }
  }
  return null;
}

// Every stretch as the game lays it: { kind, how ('ground' | 'carried' | 'deck'), level, tile, pts: [x, y, h][] }.
if (args['write-grades'] && (args.near || typeof args['write-grades'] !== 'string'))
  throw new Error('--write-grades requires a filename and a whole map');
const kinds = args['rail-only'] ? ['rail'] : ['rail','tram'];
const stretches = [];
const metre = (pts) => {
  const out = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const [ax, ay] = pts[i], [bx, by] = pts[i + 1], n = Math.max(1, Math.round(Math.hypot(bx - ax, by - ay)));
    for (let k = 0; k < n; k++) out.push([ax + (bx - ax) * k / n, ay + (by - ay) * k / n, i + k / n]);
  }
  const [lx, ly] = pts[pts.length - 1];
  out.push([lx, ly, pts.length - 1]);
  return out;
};
let offDeck = { rail: 0, tram: 0 }, walked = { rail: 0, tram: 0 };
const alignment = [];
for (const [i, j] of index.tiles) {
  if (centre && (Math.abs((i + 0.5) * T - ox - centre[0]) > centre[2] + T || Math.abs((j + 0.5) * T - oy - centre[1]) > centre[2] + T)) continue;
  const tile = tileOf(i, j, true);
  if (!tile) continue;
  const runs = !args['write-grades'] && railData(index,tile.k).grades;
  const grade = runs && gradeSampler(runs,REF);
  const { t, levels } = tile, bridges = new Set(levels.filter((l) => l.kind === 'bridge').map((l) => l.level));
  const tunnels = new Set(levels.filter((l) => l.kind === 'tunnel').map((l) => l.level));
  for (const kind of kinds) {
    const raw = (t.rails || []).filter((r) => r.kind === kind && r.pts.length > 1).map((r) => r.pts);
    if (!raw.length && !(kind === 'rail' && (t.bridgeTracks ?? []).some((r) => r.level < 0))) continue;
    const onDecks = (kind === 'rail' ? t.bridgeTracks : t.deckRails) ?? [];
    // (A railway tunnel's track is on its level, and the tiles' rails have none in it: the
    // stretch is the map's own line, and the open track's metres along it out of a portal,
    // as the game lays them, are on it too.)
    // (A tunnel's track from where the ground stands over it, the ground's in front: underCover.
    // The tile's rails are cut where the map's tunnel starts, as builtGround cuts them.)
    const assigned = onDecks.filter((r) => bridges.has(r.level) || tunnels.has(r.level));
    const {lines, tracks: mapped} = kind === 'rail' ? alignRailDecks(raw, assigned, t.structures ?? [], t.box, mapBounds)
      : {lines:raw, tracks:assigned};
    const tramParts = kind === 'tram' ? splitTrams(lines, mapped, t.structures ?? []) : null;
    // The tram mesh follows the tunnel floor even when a street or a
    // second bridge crosses it. Only the exposed approach follows the street.
    const tramLevels = tramParts && (t.structures ?? []).map((s, i) => ({ ...s, height: levels[i].sample }));
    const street = tramParts ? tramApproaches(tile.ground, tramLevels, tramParts) : tile.ground;
    const bores = tramParts && mapped.filter(r => r.level < 0);
    const portal = bores?.length && tramPortalHeights(bores, t.box, tramLevels, street);
    const ground = portal ? portal(street) : street;
    const floors = new Map();
    if (portal) for (const {level} of bores) {
      if (!floors.has(level)) floors.set(level, portal((x,y) => levelAt(x,y,level), level));
    }
    const floor = (level,x,y) => floors.has(level) ? floors.get(level)(x,y) : levelAt(x,y,level);
    const { tracks: decks, open } = underCover(mapped, ground, floor);
    const split = tramParts ?? splitByLevel(kind === 'rail' ? railDeckJoints(lines, mapped) : lines, (x, y, a, b) => {
      const level = mapped.length ? deckLevel(mapped, RAIL_MATCH, x, y, a, b, kind === 'rail') : null;
      return level === null ? 0 : 1000 + level;
    });
    const add = (how, level, pts, h) => {
      if (args.bends && kind === 'rail') alignment.push(pts);
      const samples = metre(pts).map(([x, y, s]) => [x, y, h(x, y, s)]);
      if (args['write-grades'] && how === 'carried') for (const p of samples) p.push(ground(p[0],p[1]));
      if (grade && kind === 'rail') for (const p of samples) {
        if (Number.isFinite(p[2])) p[2] = grade(level,p[0],p[1],p[2]);
      }
      for (let n = 1; n < samples.length; n++) walked[kind] += Math.hypot(samples[n][0] - samples[n - 1][0], samples[n][1] - samples[n - 1][1]);
      stretches.push({ kind, how, level, tile: tile.k, pts: samples });
    };
    for (const { level, pts } of decks) if (level < 0) add('tunnel', level, pts, (x, y) => floor(level,x,y));
    if (kind === 'rail') {
      const { onGround, extensions } = railContinuations(split.get(0) ?? [], mapped,
        (level,x,y) => levels.find(l => l.level === level)?.on(x,y));
      split.set(0, onGround);
      for (const {level,pts} of extensions) {
        const key = 1000 + level;
        split.set(key, [...(split.get(key) ?? []), pts]);
        decks.push({level,pts});
      }
    }
    if (open.length) {
      const down = split.get(0) ?? [];
      const laid = (x, y) => down.some((pts) => pts.some((p, n) => n + 1 < pts.length && segDist(x, y, p, pts[n + 1]) <= 0.25));
      split.set(0, [...down, ...(splitByLevel(open, (x, y) => laid(x, y) ? -1 : 0).get(0) ?? [])]);
    }
    for (const [key, parts] of split) {
      if (!tramParts && key - 1000 < 0 && key !== 0) continue; // (in a tunnel: its own stretch, above)
      if (key === 0) {
        // The railway over a dip: carried at its grade (carriedRails); a tram lies on the street.
        // (As builtGround's railDecks: a deck the track runs along, not one crossing over it.)
        const deckAt = (x, y, dx, dy) => {
          for (const { level, pts } of decks) for (let n = 0; n < pts.length - 1; n++) {
            if (segDist(x, y, pts[n], pts[n + 1]) > 0.5) continue;
            const ex = pts[n + 1][0] - pts[n][0], ey = pts[n + 1][1] - pts[n][1];
            if (Math.abs(dx * ex + dy * ey) < 0.9 * Math.hypot(dx, dy) * Math.hypot(ex, ey)) continue;
            if (!staysOn(pts, x, y, dx, dy)) continue;
            const len = Math.hypot(ex, ey) || 1, inward = Math.sign(dx * ex + dy * ey) || 1;
            for (const k of [0, 0.5, 1, 2]) {
              const h = levelAt(x + (ex / len) * k * inward, y + (ey / len) * k * inward, level);
              if (Number.isFinite(h)) return h;
            }
          }
          return NaN;
        };
        const { onGround, carried } = kind === 'rail' ? carriedRails(parts, ground, deckAt, (t.railReach ?? []).map((r) => ({ ...r, pts: r.pts.map(([x, y, z]) => [x, y, z - REF]) }))) : { onGround: parts, carried: [] };
        for (const pts of onGround) add('ground', 0, pts, (x, y) => ground(x, y));
        for (const { pts, h } of carried) add('carried', 0, pts, (x, y, s) => {
          const n = Math.min(Math.floor(s), h.length - 2), f = s - n;
          return h[n] * (1 - f) + h[n + 1] * f;
        });
      } else {
        const level = tramParts ? key : key - 1000;
        for (const pts of parts) add('deck', level, pts, (x, y) => levelAt(x, y, level));
      }
    }
  }
}

if (args['write-grades']) {
  const profile = fitNetwork(stretches.filter(s=>s.kind==='rail'),index,REF);
  writeFileSync(args['write-grades'],JSON.stringify(profile)+'\n');
}
// Breaks within a stretch, and metres of deck stretches with no deck under them.
const places = [], unsupported = [];
for (const s of stretches) {
  let worst = 0, where = null;
  for (let n = 1; n < s.pts.length; n++) {
    const [ax, ay, ah] = s.pts[n - 1], [bx, by, bh] = s.pts[n];
    if ((s.how === 'deck' || s.how === 'tunnel') && Number.isNaN(bh)) offDeck[s.kind] += Math.hypot(bx - ax, by - ay);
    if (args.heads && s.kind === 'rail' && (s.how === 'deck' || s.how === 'tunnel')) {
      const length = Math.hypot(bx-ax,by-ay);
      if (length) for (const sample of n === 1 ? [0,1] : [n]) for (const offset of [-.755,0,.755]) {
        const [cx, cy, z] = s.pts[sample];
        const x = cx - offset*(by-ay)/length, y = cy + offset*(bx-ax)/length;
        if (!Number.isFinite(levelAt(x,y,s.level))) unsupported.push({
          tile: s.tile, level: s.level, sample, end: sample === 0 || sample === s.pts.length-1,
          offset, x, y, at: toWgs(x,y), groundDelta: groundAt(x,y)-z,
        });
      }
    }
    if (Number.isNaN(ah) || Number.isNaN(bh)) continue;
    const jump = Math.abs(bh - ah) - GRADE * Math.hypot(bx - ax, by - ay);
    if (jump > worst) { worst = jump; where = [bx, by]; }
  }
  if (worst > BREAK) places.push({ kind: s.kind, what: 'break', on: s.how, dh: +worst.toFixed(2), x: where[0], y: where[1], tile: s.tile });
}
// Joins: where one stretch's end meets another's (within 0.6 m). Each pair once.
const ends = new Map(), CELL = 2;
const cell = (x, y) => `${Math.floor(x / CELL)},${Math.floor(y / CELL)}`;
stretches.forEach((s, n) => {
  for (const end of [0, s.pts.length - 1]) {
    // (The height a metre in, where the end itself lies on the very edge of a deck's outline.)
    const p = s.pts[end], inner = s.pts[end === 0 ? Math.min(1, s.pts.length - 1) : Math.max(0, s.pts.length - 2)];
    const h = Number.isNaN(p[2]) ? inner[2] : p[2];
    const e = { n, s, x: p[0], y: p[1], h };
    const c = cell(p[0], p[1]);
    if (ends.has(c)) ends.get(c).push(e); else ends.set(c, [e]);
  }
});
// (An end that meets another exactly is that track's: two tracks 0.6 m apart where they cross a
// tile's edge by Libeň, one on the ground and one carried 9 m over it, were three joins.)
const exact = new Set();
for (const list of ends.values()) for (const e of list) for (const o of list) {
  if (o.n !== e.n && o.s.kind === e.s.kind && Math.hypot(o.x - e.x, o.y - e.y) <= 0.05) exact.add(e);
}
const seen = new Set();
for (const list of ends.values()) {
  for (const e of list) {
    const ci = Math.floor(e.x / CELL), cj = Math.floor(e.y / CELL);
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
      for (const o of ends.get(`${ci + di},${cj + dj}`) ?? []) {
        if (o.n <= e.n || o.s.kind !== e.s.kind || Math.hypot(o.x - e.x, o.y - e.y) > 0.6) continue;
        const key = `${e.n}:${o.n}`;
        if (seen.has(key)) continue;
        seen.add(key);
        if (Math.hypot(o.x - e.x, o.y - e.y) > 0.05 && exact.has(e) && exact.has(o)) continue;
        if (Number.isNaN(e.h) || Number.isNaN(o.h)) continue;
        const dh = Math.abs(e.h - o.h);
        if (dh <= JOIN) continue;
        // (Across a tile's edge: the two tiles laid the same track differently, `seam`.)
        const hows = [e.s.how, o.s.how].sort().join('/');
        const on = e.s.tile === o.s.tile ? hows : e.s.how === o.s.how ? 'seam' : `seam ${hows}`;
        places.push({ kind: e.s.kind, what: 'join', on, dh: +dh.toFixed(2), x: e.x, y: e.y, tile: e.s.tile });
      }
    }
  }
}
for (const p of places) p.at = toWgs(p.x, p.y);

const count = (kind, what, over) => places.filter((p) => p.kind === kind && p.what === what && p.dh > over).length;
const summary = {};
for (const kind of kinds) {
  summary[kind] = {
    km: +(walked[kind] / 1000).toFixed(1),
    breaks: { over: count(kind, 'break', BREAK), over1: count(kind, 'break', 1) },
    joins: { over: count(kind, 'join', JOIN), over1: count(kind, 'join', 1) },
    joinsBy: Object.fromEntries([...new Set(places.filter((p) => p.kind === kind && p.what === 'join').map((p) => p.on))]
      .map((on) => [on, places.filter((p) => p.kind === kind && p.what === 'join' && p.on === on).length])),
    offDeck: Math.round(offDeck[kind]),
  };
}
const label = { rail: 'Railway', tram: 'Tram tracks' };
for (const kind of kinds) {
  const s = summary[kind];
  console.log(`${label[kind]}: ${s.km} km walked; breaks over ${BREAK} m: ${s.breaks.over} (over 1 m: ${s.breaks.over1}); `
    + `joins over ${JOIN} m: ${s.joins.over} (over 1 m: ${s.joins.over1}) ${JSON.stringify(s.joinsBy)}; off its deck: ${s.offDeck} m`);
}
const before = args.against ? JSON.parse(readFileSync(args.against, 'utf8')) : null;
let bends;
if (args.bends) {
  if (before && !before.bends) throw Error('Run the reference check with --bends before comparing horizontal alignment.');
  bends = railBends(alignment).map(({ x, y, angle, sag }) => ({
    x, y, at: toWgs(x, y), angle: +angle.toFixed(2), sag: +sag.toFixed(3),
  }));
  const changed = bends.filter(p => !before?.bends.some(q =>
    Math.hypot(p.x - q.x, p.y - q.y) < 5 && q.angle >= p.angle - 1));
  console.log(`Railway bends: ${bends.length} sharp corners${before ? ', ' + changed.length + ' new or sharper' : ''}`);
  for (const p of changed.slice(0, WORST)) console.log(`  ${p.at.join(',')}: ${p.angle}°, lateral offset ${p.sag} m`);
  if (args.strict && changed.length) process.exitCode = 1;
}
const isNew = (p) => !before || !before.places.some((q) => q.kind === p.kind && q.what === p.what
  && Math.hypot((q.at[0] - p.at[0]) * mLat, (q.at[1] - p.at[1]) * mLon(p.at[0])) < 5 && q.dh >= p.dh - 0.25);
if (before) {
  for (const kind of kinds) {
    const a = before.summary[kind], b = summary[kind];
    if (a) console.log(`  ${label[kind]} against ${args.against}: breaks ${a.breaks.over} → ${b.breaks.over}, joins ${a.joins.over} → ${b.joins.over}, off its deck ${a.offDeck} → ${b.offDeck} m`);
  }
}
const fresh = places.filter(isNew);
console.log(`\nWorst ${before ? 'new ' : ''}places (kind, what, where, step in metres, tile):`);
for (const p of [...fresh].sort((a, b) => b.dh - a.dh).slice(0, WORST)) {
  console.log(`  ${p.kind.padEnd(4)} ${p.what.padEnd(5)} ${p.on.padEnd(14)} ${p.at.join(',').padEnd(20)} ${String(p.dh).padStart(6)}  ${p.tile}`);
}
if (args.heads) {
  console.log(`Rail samples without support on their assigned level: ${unsupported.length}`);
  for (const p of unsupported.slice(0,WORST)) console.log(`  ${p.tile} level ${p.level} offset ${p.offset} m at ${p.at.join(',')}`);
}
if (args.save) {
  writeFileSync(args.save, JSON.stringify({ area, built: index.built, limits: { break: BREAK, join: JOIN }, summary, bends, ...(args.heads ? { unsupported } : {}),
    places: places.map(({ kind, what, on, dh, at, tile }) => ({ kind, what, on, dh, at, tile })) }));
  console.log(`\nSaved to ${args.save}`);
}
if (args.strict && unsupported.length) process.exitCode = 1;
if (args.strict && fresh.length) {
  console.error(`\n${fresh.length} place(s) over the limits${before ? ' that weren\'t before' : ''}.`);
  process.exit(1);
}
