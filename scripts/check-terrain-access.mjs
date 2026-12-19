// Test every generated station against the terrain sampler before scenery,
// hand-authored walkway overrides and kerb drops. The scene tests cover those.
import { readFileSync, readdirSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { terrainGround } from './terrain-access-ground.mjs';

const [overlay, base = 'public/data/praha_now'] = process.argv.slice(2);
if (!overlay) throw Error('Usage: node scripts/check-terrain-access.mjs <overlay> [base map directory]');
const { dir, index, ref, keyAt, readers } = terrainGround(overlay,base);

let flights = 0, cuts = 0, maxError = 0, acrossTiles = 0, seamProbes = 0, maxSeam = 0;
const surfaces = new Map(), owners = [];
const conflicts = [], cross = [], original = [], taper = [], originalTaper = [];
for (const name of readdirSync(join(dir, 'tiles')).filter(f => f.endsWith('.json')).sort()) {
  const tile = JSON.parse(readFileSync(join(dir, 'tiles', name)));
  if (!tile.stairFits && !tile.stairHalo && !tile.railGradesV2) continue;
  const key = name.slice(0,-5);
  for (const fit of tile.stairFits ?? []) owners.push({ key, fit });
  if (!tile.railGradesV2) continue;
  const { ground, previous } = readers(key,tile,true);
  // Each plane is copied to neighbouring tiles for blending. Count only
  // its midpoint owner and keep the intentional end tapers separate.
  const [west,south,east,north] = tile.box;
  for (const [,,ax,ay,,,bx,by,,,a,b] of tile.railGradesV2 ?? []) {
    const x = (ax+bx)/2, y = (ay+by)/2;
    if (x < west || x >= east || y < south || y >= north) continue;
    const k = .75/Math.hypot(bx-ax,by-ay), u = k*(by-ay), v = k*(ax-bx);
    const spread = read => Math.abs(read(x+u,y+v)-read(x-u,y-v));
    const full = a === 100 && b === 100;
    (full ? original : originalTaper).push(spread(previous));
    (full ? cross : taper).push(spread(ground));
  }
}
const landings = [], outliers = [], transitions = [];
function surface(key) {
  if (!surfaces.has(key)) {
    const file = join(dir,'tiles',key+'.json');
    if (!existsSync(file)) return;
    if (surfaces.size >= 64) surfaces.delete(surfaces.keys().next().value);
    surfaces.set(key,readers(key,JSON.parse(readFileSync(file))).ground);
  }
  return surfaces.get(key);
}
function at(x,y) {
  return surface(keyAt(x,y))?.(x,y) ?? NaN;
}
for (const { key, fit } of owners) {
  const { x, y, dx, dy, profile, edges } = fit;
  flights++;
  let error = 0;
  const last = [];
  profile.forEach(([s,z],k) => {
    cuts++;
    const [l,r] = edges[k];
    for (const [j,a] of [.2,.5,.8].entries()) {
      const w = l*(1-a) + r*a;
      const u = x+dx*s-dy*w, v = y+dy*s+dx*w;
      const tile = keyAt(u,v);
      if (tile !== key) acrossTiles++;
      const h = surface(tile)?.(u,v);
      if (!Number.isFinite(h)) throw Error(`Missing stair ground ${key}/${fit.index} in tile ${tile}`);
      error = Math.max(error, Math.abs(h+ref-z));
      // Check both tiles at the exact cut, interpolating the known grade.
      if (k && tile !== last[j].tile) {
        const p = last[j];
        for (const [axis,d] of [[0,u-p.u],[1,v-p.v]]) {
          if (!d) continue;
          const start = (axis ? p.v : p.u)+index.origin[axis];
          const edge = (Math.floor(start/index.tile) + Number(d > 0))*index.tile;
          const t = (edge-start)/d;
          if (t < 0 || t > 1) continue;
          const px = p.u+t*(u-p.u), py = p.v+t*(v-p.v);
          const lhs = surface(p.tile)(px,py), rhs = surface(tile)(px,py);
          const grade = p.z + t*(z-p.z) - ref;
          error = Math.max(error, Math.abs(lhs-grade), Math.abs(rhs-grade));
          maxSeam = Math.max(maxSeam, Math.abs(lhs-rhs));
          seamProbes++;
        }
      }
      last[j] = { u,v,z,tile };
    }
  });
  if (!(error <= .01)) conflicts.push({key,index:fit.index,error});
  maxError = Math.max(maxError,error);
  // An outward probe can run into a wall, water, or the next street.
  // List these for inspection separately from a broken stair surface.
  for (const end of [0,fit.count]) {
    const [l,r] = edges[end], w = (l+r)/2;
    const side = end ? 1 : 0;
    const reach = fit.fades?.[side][1] ?? (fit.approaches?.[side][0] ?? 0)+(fit.margin ?? 1.5);
    const count = Math.ceil(reach*8);
    const samples = Array.from({length:Math.max(8,count)+1},(_,i) => {
      const s = profile[end][0]+(end ? i : -i)/8;
      return at(x+dx*s-dy*w, y+dy*s+dx*w);
    });
    if (!samples.every(Number.isFinite)) continue;
    const changes = samples.slice(1).map((z,i) => Math.abs(z-samples[i]));
    const peak = Math.max(...changes.slice(0,8));
    const full = Math.max(...changes.slice(0,count));
    const id = { key, index:fit.index, end:end?'high':'low' };
    landings.push(peak);
    if (peak > .18) outliers.push({ ...id, peak });
    if (full > .18) transitions.push({ ...id, peak:full, distance:changes.indexOf(full)/8, reach });
  }
}
function summary(values) {
  if (!values.length) return null;
  if (!values.every(Number.isFinite)) throw Error('Missing ground underneath track');
  values.sort((a,b) => a-b);
  return { p95: values[Math.floor(.95*values.length)], max: values.at(-1), above50mm: values.filter(v => v > .05).length };
}
function comparison(before, after) {
  const newlyAbove50mm = after.filter((v, i) => v > .05 && before[i] <= .05).length;
  return { stations: after.length, newlyAbove50mm, before: summary(before), after: summary(after) };
}
console.log(JSON.stringify({
  flights, cuts, acrossTiles, seamProbes, maxSeam, maxError, conflicts,
  landings: { tested:landings.length, missing:2*flights-landings.length, outliers, transitions },
  track: comparison(original, cross),
  taper: comparison(originalTaper, taper),
}));
if (conflicts.length || landings.length !== 2*flights || !(flights || cross.length)) process.exitCode = 1;
