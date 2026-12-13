// Is a map's road and ground worse than the one it replaces? Runs the two offline checks
// (scripts/check-road-flatness.mjs and scripts/check-bridge-decks.mjs) on a built map,
// groups what they find by place, compares each place with a saved baseline (the live
// map's report) and fails when a car street gets a new break or a known one gets worse.
//
//   node scripts/road-gate.mjs [area, praha] [--data public/data]
//        [--baseline deploy/road-baseline-praha.json | off] [--save report.json] [--md report.md]
//        [--road road.json] [--bridges bridges.json]   reuse saved reports instead of running the checks
//        [--allow scripts/road-gate-allow.json] [--top 50] [--warn] [--scan off | <LiDAR dir>]
//        [--write-baseline deploy/road-baseline-praha.json [--version <data version>]]
//
// A finding is one measure of one street over its hard limit (the check's LIMIT), at the
// place the check names: a step, a bump, a lean, a ridge, a twist or a wave on a street,
// a break along a deck or a join at a deck's end over 1 m, a tunnel's street steeper than
// 15 % or more than 4 m off its level. Findings within PLACE metres of each other are one
// place. A car street's finding blocks when its own street had no finding of the same
// measure in the baseline, or the baseline's was smaller by more than WORSE of the hard
// limit; a footway's or a path's is listed only. A street the baseline didn't walk (its
// way was split or renumbered) is matched by place instead: any finding of the same
// measure within PLACE metres. Reported places
// (scripts/road-places.json) block when any of their measures gets worse by WORSE, even
// under the limit. Fewer streets, decks or tunnels walked than in the baseline blocks too
// (a check that walks less finds less). --warn reports all of it and exits 0.
//
// The allow list (scripts/road-gate-allow.json) names reviewed places a map may keep:
// { at: [lat, lon], radius, measure, max, reason }. A candidate map can't add to it; only a
// commit can, with its reason.
//
// The review queue: the top --top findings of every measure (by how far over its limit),
// plus the worst deck joins and breaks, grouped by place and ranked by the worst of each,
// with a link that starts the game there.

import { readFileSync, writeFileSync, existsSync, mkdtempSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import proj4 from 'proj4';
import { execFileSync } from 'node:child_process';

const argv = process.argv.slice(2), args = {}, pos = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i].startsWith('--')) args[argv[i].slice(2)] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true;
  else pos.push(argv[i]);
}
const root = new URL('..', import.meta.url).pathname;
const area = pos[0] || 'praha';
const data = args.data || join(root, 'public/data');
const TOP = Number(args.top || 50);
const PLACE = 40;   // m: findings this close are one place
const ALONG = 120;  // m: a finding on the same street this far from the baseline's is the same one
const WORSE = 0.25; // of the hard limit: how much worse a place may get before it blocks
// The road check's hard limits (scripts/check-road-flatness.mjs LIMIT), and the decks'.
const LIMIT = { step: 1, bump: 0.5, lean: 15, crown: 1, twist: 12, off: 10, wave2: 0.3, wave5: 0.6, wave12: 1.5, scan: 2,
  deckBreak: 1, deckJoin: 1, tunnelGrade: 15, tunnelOff: 4 };
const UNIT = { lean: '%', twist: '%', tunnelGrade: '%' };
const WHAT = { step: 'step along the street', bump: 'bump', lean: 'leaning across', crown: 'ridge or trough across',
  twist: 'twisting', off: 'off the carriageway', wave2: 'wave (2 m)', wave5: 'wave (5 m)', wave12: 'dip or crest (12 m)',
  scan: 'off the LiDAR', deckBreak: 'break along a deck', deckJoin: 'join at a deck end', tunnelGrade: 'tunnel grade',
  tunnelOff: 'tunnel off its level' };
const ROAD_KINDS = ['step', 'bump', 'lean', 'crown', 'twist', 'off', 'wave2', 'wave5', 'wave12', 'scan'];
// A car street: the drive network's edges; a walk: edge (a pavement, or the walk network's
// copy of a street) is not one, whatever its highway tag.
const isCar = (r) => r.id.startsWith('drive') || (!r.id.startsWith('walk') && CAR.has(r.hw));
const CAR = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street',
  'service', 'busway', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link']);

// ---------- run or read the checks ----------
const tmp = mkdtempSync(join(tmpdir(), 'road-gate-'));
function check(script, extra, saved) {
  if (saved) return JSON.parse(readFileSync(saved, 'utf8'));
  const out = join(tmp, `${script}.json`);
  try {
    execFileSync(process.execPath, [join(root, 'scripts', script), area, '--data', data, '--save', out, '--worst', '1', ...extra],
      { stdio: ['ignore', 'ignore', 'pipe'], maxBuffer: 1 << 26 });
  } catch (e) {
    // check-bridge-decks fails on named bridges over its limits; its saved report is what we want.
    if (!existsSync(out)) throw new Error(`${script} failed: ${e.stderr?.toString().slice(-2000)}`);
  }
  return JSON.parse(readFileSync(out, 'utf8'));
}
const scan = args.scan === undefined ? 'off' : args.scan;
let road, bridges;
try {
  road = check('check-road-flatness.mjs', ['--scan', String(scan), '--places', join(root, 'scripts/road-places.json')], args.road);
  bridges = check('check-bridge-decks.mjs', [], args.bridges);
} finally {
  rmSync(tmp, { recursive: true, force: true });
}

// ---------- street ids ----------
// (A street's id as 32 bits, FNV-1a; a list of them sorted, as base64. 57 000 streets in
// 300 kB, where their ids would take 1.5 MB.)
function idHash(id) {
  let h = 0x811c9dc5;
  for (let i = 0; i < id.length; i++) h = Math.imul(h ^ id.charCodeAt(i), 0x01000193) >>> 0;
  return h;
}
const packIds = (hs) => Buffer.from(new Uint32Array([...new Set(hs)].sort((a, b) => a - b)).buffer).toString('base64');
const unpackIds = (b64) => { const b = Buffer.from(b64, 'base64'); return [...new Uint32Array(b.buffer, b.byteOffset, b.length / 4)]; };

// ---------- findings ----------
const num = (s) => Number(s);
const findings = [];
const add = (f) => { if (f.at && f.at.every(Number.isFinite)) findings.push({ ...f, ratio: Math.abs(f.value) / LIMIT[f.measure] }); };
for (const r of road.rows) {
  for (const k of ROAD_KINDS) {
    const v = r[k];
    if (typeof v !== 'number' || !r[`${k}At`]) continue;
    // (Each place on the street, where the check lists more than its worst.)
    const each = r.peaks?.[k]?.length ? r.peaks[k].map(([pv, lat, lon]) => [pv, [lat, lon]]) : [[v, r[`${k}At`]]];
    for (const [pv, at] of each) {
      if (Math.abs(pv) < LIMIT[k] * 0.5) continue; // half the limit and up is kept, to compare with later
      add({ measure: k, value: pv, at: at.map(num), id: r.id, name: r.name, hw: r.hw, car: isCar(r), level: r.level ?? 0 });
    }
  }
}
for (const r of bridges.rows) {
  const car = isCar(r), level = r.level ?? 1;
  if (r.break >= 0.5 && r.hw !== 'steps') add({ measure: 'deckBreak', value: r.break, at: r.breakPlace.map(num), id: r.id, name: r.name, hw: r.hw, car, level });
  r.joins.forEach((j, e) => { if (Math.abs(j) >= 0.5) add({ measure: 'deckJoin', value: j, at: r.ends[e].map(num), id: r.id, name: r.name, hw: r.hw, car, level }); });
}
for (const r of bridges.tunnels || []) {
  if (r.grade >= LIMIT.tunnelGrade * 0.5) add({ measure: 'tunnelGrade', value: r.grade, at: r.gradePlace.map(num), id: r.id, name: r.name, hw: r.hw, car: true, level: -1 });
  if (r.off >= LIMIT.tunnelOff * 0.5) add({ measure: 'tunnelOff', value: r.off, at: r.gradePlace.map(num), id: r.id, name: r.name, hw: r.hw, car: true, level: -1 });
}

// Places: findings within PLACE metres, grouped through a grid (single linkage).
const mLat = 111320, mLon = (lat) => 111320 * Math.cos(lat * Math.PI / 180);
const xy = (at) => [at[1] * mLon(50.08), at[0] * mLat];
const dist = (a, b) => { const [ax, ay] = xy(a), [bx, by] = xy(b); return Math.hypot(ax - bx, ay - by); };
function grid(list) {
  const cells = new Map();
  for (const f of list) {
    const [x, y] = xy(f.at), key = `${Math.floor(x / PLACE)},${Math.floor(y / PLACE)}`;
    (cells.get(key) ?? cells.set(key, []).get(key)).push(f);
  }
  return (at, r = PLACE) => {
    const [x, y] = xy(at), cx = Math.floor(x / PLACE), cy = Math.floor(y / PLACE), n = Math.ceil(r / PLACE), out = [];
    for (let i = -n; i <= n; i++) for (let j = -n; j <= n; j++) for (const f of cells.get(`${cx + i},${cy + j}`) || []) if (dist(at, f.at) <= r) out.push(f);
    return out;
  };
}
function places(list) {
  const near = grid(list), parent = new Map(list.map((f) => [f, f]));
  const find = (f) => { while (parent.get(f) !== f) { parent.set(f, parent.get(parent.get(f))); f = parent.get(f); } return f; };
  for (const f of list) for (const g of near(f.at)) parent.set(find(f), find(g));
  const groups = new Map();
  for (const f of list) { const r = find(f); (groups.get(r) ?? groups.set(r, []).get(r)).push(f); }
  return [...groups.values()].map((fs) => {
    fs.sort((a, b) => b.ratio - a.ratio);
    return { at: fs[0].at, worst: fs[0], findings: fs, car: fs.some((f) => f.car) };
  }).sort((a, b) => b.worst.ratio - a.worst.ratio);
}

// ---------- baseline, allow list, reported places ----------
const baselineFile = args.baseline === undefined ? join(root, `deploy/road-baseline-${area}.json`) : args.baseline;
const baseline = baselineFile !== 'off' && existsSync(baselineFile) ? JSON.parse(readFileSync(baselineFile, 'utf8')) : null;
// (A baseline without each finding's kind of way and level can't be matched fairly: it
// excuses a car street's finding with a footway's, or a deck's with the street under it.)
if (baseline && baseline.findings.some((f) => f.length < 6)) {
  console.error(`The baseline ${baselineFile} is from an older gate (findings without car and level): write it again with --write-baseline.`);
  process.exit(2);
}
if (baselineFile !== 'off' && !baseline && !args['write-baseline']) {
  console.error(`No baseline at ${baselineFile}: write one from the live map with --write-baseline, or pass --baseline off.`);
  process.exit(2);
}
const allowFile = args.allow || join(root, 'scripts/road-gate-allow.json');
const allow = existsSync(allowFile) ? JSON.parse(readFileSync(allowFile, 'utf8')).places || [] : [];
const allowed = (f) => allow.find((a) => a.measure === f.measure && dist(a.at, f.at) <= (a.radius || PLACE) && Math.abs(f.value) <= a.max);

const coverage = { streets: road.rows.length, deckWays: bridges.rows.length, tunnels: (bridges.tunnels || []).length,
  lineKm: road.lines?.waves?.wave2?.km ?? null };
// How much less may be walked than in the baseline: a map's streets change a little from
// build to build, but no more than this (a check that walks less finds less).
const SLACK = { streets: (v) => v * 0.001, deckWays: (v) => v * 0.002, tunnels: () => 0, lineKm: (v) => v * 0.002 };
const blocking = [], notes = [];
if (baseline) {
  // Fewer things walked: the check lost part of the map.
  // (A count the check no longer gives fails too: it can't be compared.)
  for (const [k, v] of Object.entries(baseline.coverage)) {
    if (typeof v !== 'number') continue;
    if (typeof coverage[k] !== 'number' || !Number.isFinite(coverage[k])) blocking.push({ kind: 'coverage', text: `${k}: not counted, ${v} in the baseline` });
    else if (coverage[k] < v - (SLACK[k] || ((x) => x * 0.001))(v)) {
      blocking.push({ kind: 'coverage', text: `${k}: ${coverage[k]} walked, ${v} in the baseline` });
    }
  }
  // (A baseline finding is the same one if it's the same measure on the same kind of way,
  // car street or not, at the same level: a footbridge's join over a street, or a deck's
  // over a street under it, doesn't excuse the street. Older baselines say neither.)
  // (By its own street first: matched by place alone, Průmyslová's tunnel went from 14.7 %
  // to 95.5 % unseen, its twin carriageway 26 m away having 96.7 %; December 2026.)
  const before = baseline.findings.map(([measure, value, lat, lon, car, level, id]) => ({ measure, value, at: [lat, lon], car, level, id }));
  const near = grid(before), byId = new Map();
  for (const b of before) if (b.id) (byId.get(b.id) ?? byId.set(b.id, []).get(b.id)).push(b);
  const walked = baseline.walked ? new Set(unpackIds(baseline.walked)) : null;
  const same = (f, b) => b.measure === f.measure && (b.car === undefined || b.car === f.car) && (b.level === undefined || b.level === f.level);
  const known = (id) => byId.has(id) || (walked ? walked.has(idHash(id)) : false);
  for (const f of findings) {
    if (f.ratio < 1) continue;
    // (Along its own street, within ALONG: a long street's old bump at one end doesn't excuse a new one at the other.)
    const candidates = known(f.id) ? (byId.get(f.id) || []).filter((b) => dist(b.at, f.at) <= ALONG) : near(f.at);
    const was = candidates.filter((b) => same(f, b)).reduce((m, b) => Math.max(m, Math.abs(b.value) / LIMIT[f.measure]), 0);
    if (f.ratio <= was + WORSE) continue;
    const a = allowed(f);
    if (a) { notes.push({ kind: 'allowed', f, reason: a.reason }); continue; }
    (f.car ? blocking : notes).push({ kind: was ? 'worse' : 'new', f, was: was * LIMIT[f.measure] });
  }
  for (const p of road.places || []) {
    const old = baseline.reported?.find((q) => q.name === p.name);
    if (!old) continue;
    for (const [k, w] of Object.entries(p.worst)) {
      const o = old.worst[k];
      if (!o || !(k in LIMIT)) continue;
      if (Math.abs(w[0]) - Math.abs(o[0]) > WORSE * LIMIT[k]) {
        blocking.push({ kind: 'reported place', text: `${p.name}: ${WHAT[k]} ${fmt(k, o[0])} → ${fmt(k, w[0])} at ${w[1].join(', ')}` });
      }
    }
  }
}

// ---------- the review queue ----------
function fmt(k, v) { return `${(Math.abs(v)).toFixed(k === 'lean' || k === 'twist' || k === 'tunnelGrade' ? 1 : 2)}${UNIT[k] || ' m'}`; }
const queueSet = new Set();
for (const k of Object.keys(LIMIT)) {
  findings.filter((f) => f.measure === k && f.ratio >= 1).sort((a, b) => b.ratio - a.ratio).slice(0, TOP).forEach((f) => queueSet.add(f));
}
const queue = places([...queueSet]);
const all = places(findings.filter((f) => f.ratio >= 1));
// Multiple measurements and the reported-place checks can flag the
// same defect. Rank the measured locations separately for scene review.
const blocked = places(blocking.flatMap(b => b.f ? [b.f] : []));
// Keep the checkers' metre approximation for comparisons with historical
// reports. Invert it before projecting the same sample into the game.
function sceneCoordinates([west, south, east, north]) {
  const lat0 = (south + north) / 2, lon0 = (west + east) / 2, rad = Math.PI / 180;
  const mLat = 111132.92 - 559.82 * Math.cos(2 * lat0 * rad);
  const projection = proj4('EPSG:4326', `+proj=tmerc +lat_0=${lat0} +lon_0=${lon0} +ellps=WGS84 +units=m`);
  return ([lat, lon]) => {
    const mLon = 111412.84 * Math.cos(lat * rad) - 93.5 * Math.cos(3 * lat * rad);
    return projection.inverse([(lon - lon0) * mLon, (lat - lat0) * mLat]).reverse().map(v => +v.toFixed(7));
  };
}
const gameAt = road.bbox_wgs84 && sceneCoordinates(road.bbox_wgs84);
const link = (at) => {
  const spot = gameAt ? gameAt(at) : at;
  return `[${spot.join(', ')}](http://localhost:5191/?go&spot=${spot.join(',')},0&tps)`;
};
if (gameAt) for (const p of blocked) p.gameAt = gameAt(p.at);

const summary = {};
for (const k of Object.keys(LIMIT)) {
  const fs = findings.filter((f) => f.measure === k && f.ratio >= 1);
  summary[k] = { over: fs.length, car: fs.filter((f) => f.car).length };
}
const report = { area, built: road.built, pipeline: road.pipeline, terrainOptions: road.terrainOptions, coverage, summary,
  placeCount: all.length, carPlaces: all.filter((p) => p.car).length, blocking: blocking.length, blockingPlaces: blocked.length,
  baseline: baseline ? { built: baseline.built, pipeline: baseline.pipeline } : null };

// ---------- print ----------
const out = [];
out.push(`# Road gate: ${area}, built ${road.built}`);
out.push('');
out.push(baseline ? `Against the baseline built ${baseline.built}.` : 'No baseline: nothing is compared.');
out.push(`Walked: ${coverage.streets} car streets, ${coverage.deckWays} ways on decks, ${coverage.tunnels} streets in tunnels.`);
out.push('');
out.push('| Measure | over the hard limit | on car streets | baseline (car) |');
out.push('|---|---|---|---|');
for (const k of Object.keys(LIMIT)) {
  if (k === 'scan' && scan === 'off') continue;
  out.push(`| ${WHAT[k]} (${LIMIT[k]}${UNIT[k] || ' m'}) | ${summary[k].over} | ${summary[k].car} | ${baseline?.summary?.[k]?.car ?? '–'} |`);
}
out.push('');
out.push(`Places over a hard limit: ${all.length} (${all.filter((p) => p.car).length} on car streets)${baseline ? `; baseline ${baseline.placeCount} (${baseline.carPlaces})` : ''}.`);
out.push('');
if (baseline) {
  out.push(blocking.length ? `## Blocking (${blocking.length})` : '## Nothing blocks');
  if (blocked.length) out.push(`${blocked.reduce((n, p) => n + p.findings.length, 0)} measurements at ${blocked.length} locations, plus any coverage or reported-place checks.`);
  for (const b of blocking) {
    if (b.f) out.push(`- ${b.kind === 'new' ? 'NEW' : 'WORSE'} ${WHAT[b.f.measure]} ${fmt(b.f.measure, b.f.value)}${b.was ? ` (was ${fmt(b.f.measure, b.was)})` : ''}: ${b.f.hw} ${b.f.name || ''} (${b.f.id}) at ${link(b.f.at)}`);
    else out.push(`- ${b.kind}: ${b.text}`);
  }
  const listed = notes.filter((n) => n.kind !== 'allowed');
  if (listed.length) {
    out.push('');
    out.push(`New or worse on footways and paths (listed, not blocking): ${listed.length}`);
    for (const n of listed.slice(0, 20)) out.push(`- ${WHAT[n.f.measure]} ${fmt(n.f.measure, n.f.value)}: ${n.f.hw} ${n.f.name || ''} at ${link(n.f.at)}`);
  }
  out.push('');
}
out.push(`## Review queue: top ${TOP} of each measure, by place (${queue.length})`);
out.push('');
out.push('| # | worst | where | street | other findings here |');
out.push('|---|---|---|---|---|');
queue.slice(0, Number(args.list || 120)).forEach((p, i) => {
  const w = p.worst, others = [...new Set(p.findings.slice(1).map((f) => f.measure))].map((k) => WHAT[k]).join(', ');
  out.push(`| ${i + 1} | ${WHAT[w.measure]} ${fmt(w.measure, w.value)} | ${link(w.at)} | ${w.hw} ${w.name || ''} | ${others} |`);
});
if (road.places?.length) {
  out.push('');
  out.push('## Reported places');
  for (const p of road.places) {
    const worst = Object.entries(p.worst).filter(([k]) => k in LIMIT).sort((a, b) => Math.abs(b[1][0]) / LIMIT[b[0]] - Math.abs(a[1][0]) / LIMIT[a[0]]);
    const old = baseline?.reported?.find((q) => q.name === p.name);
    out.push(`- ${p.name}: ${worst.slice(0, 4).map(([k, w]) => `${WHAT[k]} ${fmt(k, w[0])}${old?.worst?.[k] ? ` (was ${fmt(k, old.worst[k][0])})` : ''}`).join(', ')}`);
  }
}
const text = out.join('\n');
console.log(text);
if (args.md) writeFileSync(args.md, text + '\n');
if (args.save) writeFileSync(args.save, JSON.stringify({ ...report, queue: queue.map((p) => ({ at: p.at, gameAt: gameAt?.(p.at), worst: p.worst, measures: [...new Set(p.findings.map((f) => f.measure))] })), blockingQueue: blocked, blockingItems: blocking }));
if (args['write-baseline']) {
  writeFileSync(args['write-baseline'], JSON.stringify({
    area, ...(args.version ? { version: String(args.version) } : {}), built: road.built, pipeline: road.pipeline, coverage, summary,
    placeCount: all.length, carPlaces: all.filter((p) => p.car).length,
    // The reported places' values, so a later map can be held to them.
    reported: road.places,
    // Every finding over half its limit, compactly: [measure, value, lat, lon, car, level, id].
    findings: findings.map((f) => [f.measure, Math.round(f.value * 100) / 100, f.at[0], f.at[1], f.car, f.level, f.id]),
    // Every street, deck way and tunnel walked, as hashes (see idHash).
    walked: packIds([...road.rows, ...bridges.rows, ...(bridges.tunnels || [])].map((r) => idHash(r.id))),
  }) + '\n');
  console.log(`\nBaseline written to ${args['write-baseline']} (${findings.length} findings).`);
}
if (blocking.length && !args.warn) {
  console.error(`\nThe road gate blocks: ${blocking.length} blocking checks. Fix them, add a reviewed place to ${allowFile}, or deploy with ROAD_GATE_ACCEPT="reason".`);
  process.exit(1);
}
