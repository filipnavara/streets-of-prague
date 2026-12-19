// Compare the same walking lines along each surveyed retaining wall.
// An optional frozen set of runs keeps a changed or rejected wall in the test.
// These are contact heights before scenery. Where a deck covers the probe,
// report it separately and check which level the in-game walker actually uses.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { onPolygons } from '../src/map/geo.ts';
import { terrainGround } from './terrain-access-ground.mjs';

const [overlay, source = 'public/data', manifest] = process.argv.slice(2);
if (!overlay) throw Error('Usage: node scripts/check-terrain-quays.mjs <overlay> [base data root] [quays.json]');
const base = join(source, 'praha_now');
const runs = JSON.parse(readFileSync(manifest ?? join(overlay, 'quays.json')));
const before = terrainGround(source, base), after = terrainGround(overlay, base);
for (const k of ['origin', 'tile', 'iprRef']) {
  if (JSON.stringify(before.index[k]) !== JSON.stringify(after.index[k])) throw Error('Map mismatch in ' + k);
}

function sampler(map) {
  const tiles = new Map();
  return (x, y) => {
    const key = map.keyAt(x, y);
    let entry = tiles.get(key);
    if (!entry) {
      const file = join(map.dir, 'tiles', key + '.json');
      const tile = JSON.parse(readFileSync(existsSync(file) ? file : join(base, 'tiles', key + '.json')));
      const covered = onPolygons((tile.structures ?? []).flatMap(s => s.level > 0 ? s.polys : []));
      const { ground } = map.readers(key, tile);
      if (tiles.size >= 24) tiles.delete(tiles.keys().next().value);
      tiles.set(key, entry = { ground, covered });
    }
    const z = entry.ground(x, y) + map.ref;
    if (!Number.isFinite(z)) throw Error('Missing ground in ' + key);
    return { z, covered: entry.covered(x, y) };
  };
}
const original = sampler(before), fitted = sampler(after);

function* stations(run, offset, field) {
  let distance = 0;
  for (let j = 1; j < run.length; j++) {
    const a = run[j-1], b = run[j];
    const length = Math.hypot(b.x-a.x, b.y-a.y);
    if (!length) continue;
    const count = Math.ceil(length / .25);
    for (let k = j === 1 ? 0 : 1; k <= count; k++) {
      const t = k/count;
      const mix = (u, v) => u + t*(v-u);
      const x = mix(a.x, b.x), y = mix(a.y, b.y);
      const dx = mix(a.back[0], b.back[0])-x, dy = mix(a.back[1], b.back[1])-y;
      const width = Math.hypot(dx, dy);
      if (!(width > 0)) throw Error('Missing inland direction at ' + [x,y]);
      yield [x + offset*dx/width, y + offset*dy/width, mix(a[field], b[field]), distance + t*length];
    }
    distance += length;
  }
}

function counts() {
  return { samples: 0, covered: 0, offBefore: 0, offAfter: 0, newOffsets: 0, checks: 0,
    stepsBefore: 0, stepsAfter: 0, newSteps: 0 };
}
// The wall has two valid heights at exactly the same XY. Sample just
// inside the upper face to catch a notch that stops before the walking
// line. The first metre on the lower side can include stonework too.
const lines = { lip: [.05, 'hi'], rim: [1, 'hi'], foot: [-1, 'lo'], promenade: [-2, 'lo'] };
const totals = Object.fromEntries(Object.keys(lines).map(name => [name, counts()]));
const results = [];
const round = v => Math.round(v*1000)/1000;
for (const [owner, walls] of runs) for (const [index, run] of walls.entries()) {
  const row = { owner, index };
  for (const [name, [offset, field]] of Object.entries(lines)) {
    const stats = counts(), added = [];
    let prev, worst, steepest;
    for (const [x, y, expected, along] of stations(run, offset, field)) {
      const a = original(x,y), b = fitted(x,y);
      const z = b.z, old = a.z;
      stats.samples++;
      if (a.covered || b.covered) {
        stats.covered++;
        prev = null;
        continue;
      }
      const point = () => ({ x: round(x), y: round(y), along: round(along), expected: round(expected),
        before: round(old), after: round(z) });
      const error = Math.abs(z-expected);
      const off = error > .5, wasOff = Math.abs(old-expected) > .5;
      stats.offBefore += Number(wasOff);
      stats.offAfter += Number(off);
      stats.newOffsets += Number(off && !wasOff);
      if (off && !wasOff) added.push({ ...point(), error: round(error) });
      if (!worst || error > worst.error) worst = { ...point(), error };
      // The reference itself can turn or change height quickly at a return.
      if (prev && Math.hypot(x-prev.x, y-prev.y) <= .35 && Math.abs(expected-prev.expected) <= .12) {
        stats.checks++;
        const delta = Math.abs(z-prev.z), prior = Math.abs(old-prev.old);
        stats.stepsBefore += Number(prior > .35);
        stats.stepsAfter += Number(delta > .35);
        stats.newSteps += Number(delta > .35 && prior <= .35);
        if (delta > .35 && prior <= .35) added.push({ ...point(), delta: round(delta), prior: round(prior) });
        if (!steepest || delta > steepest.delta) steepest = { ...point(), delta, prior: round(prior) };
      }
      prev = { x, y, z, old, expected };
    }
    for (const key of Object.keys(stats)) totals[name][key] += stats[key];
    if (worst) worst.error = round(worst.error);
    if (steepest) steepest.delta = round(steepest.delta);
    row[name] = { ...stats, worst, steepest, added };
  }
  results.push(row);
}
console.log(JSON.stringify({ walls: results.length, totals, results }, null, 2));
