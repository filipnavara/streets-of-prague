// Test the *rendered* ground at a fixed set of surveyed quay faces. Two
// smooth walking lines can still have an unbroken slope between them.
// Supply the same quays.json to compare two maps, including missing walls.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { groundLayers } from '../src/ground.ts';
import { terrainGround } from './terrain-access-ground.mjs';

const [overlay, source = 'public/data', manifest, ...only] = process.argv.slice(2);
if (!overlay) throw Error('Usage: node scripts/check-quay-walls.mjs <overlay> [base data root] [quays.json] [i_j ...]');
const base = join(source, 'praha_now');
const { dir, ref, readers, keyAt } = terrainGround(overlay, base);
const runs = JSON.parse(readFileSync(manifest ?? join(overlay, 'quays.json')));
const work = new Map(), walls = [];
const reach = .38; // horizontal distance on either side of the surveyed crest
const levels = [.08, .2, .4, .6, .8, .92];
const empty = () => ({ metres:0, stations:0, probes:0, continuationProbes:0, missing:0, obscured:0, rim:0, foot:0 });
const totals = empty();

// A pair of new walls is checked from both sides below. At an unpaired
// full-height join, also test the first metre of *existing* masonry. A
// shared vertex can lose its upper height on just the old side, leaving
// a triangular hole even when the last new panel is perfect.
const ends = new Map();
const id = p => [p.x,p.y].join(',');
for (const [, records] of runs) for (const run of records) for (const p of [run[0],run.at(-1)]) {
  if (p?.joined && p.shelf === 1) ends.set(id(p), (ends.get(id(p)) ?? 0)+1);
}
function continuation(p,q) {
  if (!p?.joined || !q || p.shelf !== 1 || !p.back || ends.get(id(p)) !== 1) return [];
  const dx = p.back[1]-p.y, dy = p.x-p.back[0];
  const sign = Math.sign(dx*(p.x-q.x)+dy*(p.y-q.y));
  if (!sign) return [];
  const u = sign*dx/Math.hypot(dx,dy), v = sign*dy/Math.hypot(dx,dy);
  return [{ ...p, x:p.x+u, y:p.y+v, back:[p.back[0]+u,p.back[1]+v], continuation:true }];
}

// A wall shared by two tiles has one owner in the manifest. Sample it
// once, on whatever tile renders each station. Exclude the end blends,
// the slope at the end of a ramp and the part handed off to a flight.
for (const [owner, records] of runs) for (const [index, wall] of records.entries()) {
  const run = [...continuation(wall[0],wall[1]), ...wall, ...continuation(wall.at(-1),wall.at(-2))];
  const report = { owner, index, ...empty(), failures:[] };
  for (let j = 1; j < run.length; j++) {
    const a = run[j-1], b = run[j];
    const dx = b.x-a.x, dy = b.y-a.y, len = Math.hypot(dx, dy);
    if (len < .002 || (a.lowerBlend ?? 1) < .999 || (b.lowerBlend ?? 1) < .999) continue;
    const steps = Math.ceil(len/.11);
    const side = dx*(a.back[1]-a.y) < dy*(a.back[0]-a.x) ? -1 : 1;
    const nx = -side*dy/len, ny = side*dx/len;
    for (let i = 0; i < steps; i++) {
      const t = (i+.5)/steps;
      const at = k => a[k]+(b[k]-a[k])*t;
      const x = at('x'), y = at('y'), hi = at('hi'), lo = at('lo');
      if (at('shelf') < .999 || hi-lo <= .6) continue;
      const key = keyAt(x,y);
      if (only.length && !only.includes(key)) continue;
      const rays = levels.map(f => ({ z:lo+f*(hi-lo), front:-Infinity, face:-Infinity }));
      if (!work.has(key)) work.set(key, []);
      work.get(key).push({ x, y, hi, lo, nx, ny, rays, report });
      if (a.continuation || b.continuation) report.continuationProbes += levels.length;
      else report.metres += len/steps;
      report.stations++;
      report.probes += levels.length;
    }
  }
  if (report.probes) walls.push(report);
}

// Project each triangle into the vertical plane parallel to the wall.
// Its barycentric coordinates at a probe give the signed intersection
// distance. Positive is towards the lower walk. Keep the first masonry
// hit and the first hit of any kind so paving in front is detectable.
function cast({ geometry, wall }, cells) {
  const { position:p, index } = geometry;
  for (let i = 0; i < index.length; i += 3) {
    const a = 3*index[i], b = 3*index[i+1], c = 3*index[i+2];
    const low = Math.min(p[a+1], p[b+1], p[c+1])+ref;
    const high = Math.max(p[a+1], p[b+1], p[c+1])+ref;
    if (high-low < .0001) continue;
    const x0 = Math.floor(Math.min(p[a],p[b],p[c])-reach);
    const x1 = Math.floor(Math.max(p[a],p[b],p[c])+reach);
    const y0 = Math.floor(-Math.max(p[a+2],p[b+2],p[c+2])-reach);
    const y1 = Math.floor(-Math.min(p[a+2],p[b+2],p[c+2])+reach);
    const ux = p[b]-p[a], uy = p[a+2]-p[b+2], uz = p[b+1]-p[a+1];
    const vx = p[c]-p[a], vy = p[a+2]-p[c+2], vz = p[c+1]-p[a+1];
    for (let col = x0; col <= x1; col++) for (let row = y0; row <= y1; row++) {
      const near = cells.get(cell(col,row));
      if (!near) continue;
      for (const {x,y,nx,ny,rays} of near) {
        const u = ux*ny-uy*nx, v = vx*ny-vy*nx;
        const det = u*vz-v*uz;
        if (Math.abs(det) < 1e-10) continue;
        const m = (x-p[a])*ny-(y+p[a+2])*nx;
        for (const ray of rays) {
          if (ray.z < low || ray.z > high) continue;
          const h = ray.z-ref-p[a+1];
          const s = (m*vz-v*h)/det, t = (u*h-m*uz)/det;
          if (s < -1e-7 || t < -1e-7 || s+t > 1.0000001) continue;
          const d = (x-p[a]-s*ux-t*vx)*nx + (y+p[a+2]-s*uy-t*vy)*ny;
          if (Math.abs(d) > reach) continue;
          if (wall && d > ray.face) ray.face = d;
          if (d > ray.front) ray.front = d;
        }
      }
    }
  }
}

function cell(x,y) { return x*65536+y; }

// The crest and a point 15 cm to one side can belong to different
// tiles. Evaluate each against its own clipped terrace outline.
const surfaces = new Map();
function surface(key) {
  if (surfaces.has(key)) return surfaces.get(key);
  const path = join('tiles', key+'.json');
  const tile = JSON.parse(readFileSync(join(existsSync(join(dir,path)) ? dir : base, path)));
  const { ground:height, tin } = readers(key, tile);
  const result = { tile, height, tin };
  if (surfaces.size >= 4) surfaces.delete(surfaces.keys().next().value);
  surfaces.set(key, result);
  return result;
}

function elevation(x,y) {
  return surface(keyAt(x,y)).height(x,y)+ref;
}

for (const [key, stations] of work) {
  const { tile, height, tin } = surface(key);
  const { layers } = groundLayers({
    roads:tile.roads, areas:tile.areas, rails:tile.rails, flights:tile.flights, ref,
  }, { height, box:tile.box, steps:tile.terraces ?? [], tin, fine:2, flat:8 });
  const cells = new Map();
  for (const station of stations) {
    const k = cell(Math.floor(station.x), Math.floor(station.y));
    if (!cells.has(k)) cells.set(k, []);
    cells.get(k).push(station);
  }
  for (const layer of layers) {
    if (layer.geometry?.index && !layer.slab && layer.blend == null) cast(layer, cells);
  }
  for (const {x,y,hi,lo,nx,ny,rays,report} of stations) {
    const missing = rays.filter(r => Math.abs(r.face) > .08).length;
    const obscured = rays.filter(r => Math.abs(r.face) <= .08 && r.front-r.face > .022).length;
    const rim = elevation(x+.15*nx,y+.15*ny)-hi;
    const foot = elevation(x-.15*nx,y-.15*ny)-lo;
    if (!Number.isFinite(rim+foot)) throw Error('No contact surface in '+key);
    report.missing += missing;
    report.obscured += obscured;
    if (Math.abs(rim) > .2) report.rim++;
    if (Math.abs(foot) > .2) report.foot++;
    if (missing || obscured || Math.abs(rim) > .2 || Math.abs(foot) > .2) {
      report.failures.push({ key, x, y, lo, hi, missing, obscured, rim, foot, rays });
    }
  }
}
for (const wall of walls) for (const key of Object.keys(totals)) totals[key] += wall[key];
console.log(JSON.stringify({ totals, walls }));
if (!totals.probes || totals.missing || totals.obscured || totals.rim || totals.foot) process.exitCode = 1;
