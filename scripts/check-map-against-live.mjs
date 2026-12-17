#!/usr/bin/env node
// Is a whole kind of data missing from a map that the live map has?
//
//   node scripts/check-map-against-live.mjs public/data --live https://data.streetsofprague.com/2026-12-03/ [--live-files list.txt]
//   node scripts/check-map-against-live.mjs public/data --live <another data folder>
//
// A pipeline step that can't find an optional input (a cache, a download, a file another
// checkout has) often carries on without it, and the map comes out whole in format and
// shape but without, say, the paid-parking zones: two betas went out like that in
// December 2026, with white bay lines and no paid-parking signs, because the build
// worktree had no public/data/praha_parking.json. This compares Prague's map with the
// live one and fails when the new map lacks something the live one has:
//   - a flag in index.json that is true there (ipr, graphs, parkingInTiles, …);
//   - a file in praha_now/ (the list comes from --live-files, one name a line, when the
//     live map is a URL: rclone lsf gives it);
//   - a terrain or mesh option (index.json's terrainOptions, tin) it was built with;
//   - road profiles (roadGrades) in no tile of a meshed map: the road fit didn't run;
//   - a field of the tiles (sections, trees, shrubs, …) that some of a sample of the live
//     map's tiles have and none of the same tiles in the new map.
// A field the new map has much less of (under a third of the live map's in the sample)
// is printed as a warning only: rebuilds move things between tiles.
import { readFileSync, readdirSync, existsSync, statSync } from 'node:fs';
import { join } from 'node:path';

const args = process.argv.slice(2);
const opt = (name) => { const i = args.indexOf(name); return i >= 0 ? args[i + 1] : undefined; };
const base = args[0], live = opt('--live'), liveFiles = opt('--live-files');
const SAMPLE = Number(opt('--sample') ?? 60);
if (!base || !live) { console.error('Usage: node scripts/check-map-against-live.mjs <data folder> --live <data folder or URL> [--live-files list.txt] [--sample 60]'); process.exit(1); }
const remote = /^https?:\/\//.test(live);
const area = 'praha';

const readLocal = (dir, path) => {
  const p = join(dir, `${area}_now`, path);
  return existsSync(p) ? JSON.parse(readFileSync(p, 'utf8')) : null;
};
const readLive = async (path) => {
  if (!remote) return readLocal(live, path);
  const res = await fetch(new URL(`${area}_now/${path}`, live.endsWith('/') ? live : `${live}/`));
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`${path}: ${res.status} from the live map`);
  return res.json();
};

const keysOf = (ix) => (ix.tiles || []).map((t) => Array.isArray(t) ? `${t[0]}_${t[1]}` : String(t));
const problems = [], warnings = [];
const index = readLocal(base, 'index.json'), liveIndex = await readLive('index.json');
if (!index) { console.error(`${base} has no ${area}_now/index.json`); process.exit(1); }
if (!liveIndex) { console.error(`the live map ${live} has no ${area}_now/index.json`); process.exit(1); }

for (const [k, v] of Object.entries(liveIndex))
  if (v === true && index[k] !== true) problems.push(`index.json: the live map has ${k}, this one ${index[k] === undefined ? "doesn't say" : index[k]}`);
// The build options the index records: a terrain or mesh option the live map was made with
// and this one wasn't (the road model, `tin.road`, left out of a rebuild on 17 December).
for (const group of ['terrainOptions', 'tin'])
  for (const [k, v] of Object.entries(liveIndex[group] || {}))
    if (v === true && index[group]?.[k] !== true) problems.push(`index.json: the live map was built with ${group}.${k}, this one wasn't`);

// The road fit (road_grades.py) runs after the last assembly, which drops its profiles:
// a meshed Prague map without any was assembled again and not fitted.
if (index.tin) {
  const dir = join(base, `${area}_now`, 'tiles');
  if (!keysOf(index).some((k) => { const p = join(dir, `${k}.json`); return existsSync(p) && readFileSync(p, 'utf8').includes('"roadGrades"'); }))
    problems.push('tiles: no tile has roadGrades; run road_grades.py after the last assembly');
}

const names = (dir) => readdirSync(dir).filter((f) => f !== '.DS_Store');
let theirs = null;
if (liveFiles) theirs = readFileSync(liveFiles, 'utf8').split('\n').map((s) => s.trim().replace(/\/$/, '')).filter(Boolean);
else if (!remote) theirs = names(join(live, `${area}_now`));
if (theirs) {
  const ours = new Set(names(join(base, `${area}_now`)));
  for (const f of theirs) if (f !== '.DS_Store' && !ours.has(f)) problems.push(`${area}_now/${f}: the live map has it, this one doesn't`);
} else warnings.push(`no list of the live map's files (--live-files): files not compared`);

// The same tiles from both: spread over the index's list, every n-th.
const keys = keysOf(index);
const step = Math.max(1, Math.floor(keys.length / SAMPLE));
const sample = keys.filter((_, n) => n % step === 0).slice(0, SAMPLE);
const count = { ours: {}, theirs: {} };
const filled = (v) => Array.isArray(v) ? v.length > 0 : v && typeof v === 'object' ? Object.keys(v).length > 0 : !!v;
await Promise.all(sample.map(async (k) => {
  const [a, b] = [readLocal(base, `tiles/${k}.json`), await readLive(`tiles/${k}.json`)];
  for (const [t, c] of [[a, count.ours], [b, count.theirs]])
    for (const [f, v] of Object.entries(t || {})) if (filled(v)) c[f] = (c[f] || 0) + 1;
}));
for (const [f, n] of Object.entries(count.theirs)) {
  const m = count.ours[f] || 0;
  if (n >= 2 && m === 0) problems.push(`tiles: ${n} of ${sample.length} sampled tiles of the live map have ${f}, none of this map's`);
  else if (n >= 6 && m * 3 < n) warnings.push(`tiles: ${f} in ${m} of ${sample.length} sampled tiles, the live map's in ${n}`);
}

console.log(`${area}: against the live map ${live}, ${sample.length} tiles sampled`);
for (const w of warnings) console.log(`  warning: ${w}`);
if (problems.length) {
  console.error(`This map lacks what the live map has:\n${problems.map((p) => `  ${p}`).join('\n')}`);
  console.error('A build step ran without one of its inputs. Find it, rebuild that layer, and check again.');
  process.exit(1);
}
console.log('  nothing the live map has is missing');
