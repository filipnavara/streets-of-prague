// Measure landings on the actual fitted road, rail and terrace surfaces.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { heightSampler, withRamps } from '../src/terrain.ts';
import { withDeckProfile, withStreetProfile } from '../src/magistrala.ts';
import { fittedHeight } from '../src/terrain-banks.ts';
import { tinSampler } from '../src/tin.ts';
import { terrainGround } from './terrain-access-ground.mjs';

const [overlay, base] = process.argv.slice(2);
const { dir, ref, keyAt, readers, index } = terrainGround(overlay, base);
const { ends, count, step, decks, paths, spans, climbs } = JSON.parse(readFileSync(0,'utf8'));
const measureFloor = climbs || spans?.some(([, , floor]) => floor);
const surfaces = new Map();
function surface(x,y) {
  const key = keyAt(x,y);
  if (!surfaces.has(key)) {
    const file = join(dir,'tiles',key+'.json');
    if (climbs && !existsSync(file)) return;
    const tile = JSON.parse(readFileSync(file));
    if (!decks && !spans) {
      // Suppress the compact-flight estimator in older tiles.
      delete tile.flights;
      delete tile.stairFits;
      delete tile.stairHalo;
    }
    // Keep owners and their neighbours, not every decoded TIN in Prague.
    if (surfaces.size >= 64) surfaces.delete(surfaces.keys().next().value);
    const { ground, levels, tin, lattice } = readers(key,tile);
    // Both samples include the same banks, rails, paths and overpasses.
    // Isolate only the grade and apron added by the road fit.
    const before = measureFloor && tin?.fit ? withStreetProfile(fittedHeight(tinSampler(tin, ref, lattice).sample,
      { ...tin.fit, roadGrades: [], roadCut: undefined }, ref), tile.magistrala, 0, ref, tin.fit.stairs) : ground;
    surfaces.set(key, { tile, ground, levels, before });
  }
  return surfaces.get(key);
}
function height(x,y) {
  const h = surface(x,y).ground(x,y)+ref;
  if (!Number.isFinite(h)) throw Error('No landing surface in ' + keyAt(x,y));
  return h;
}

// Compare the unmodified slab with the actual roadway and with the
// stair landing. Short paths are wholly inside a single tile.
function span([level, points, floor]) {
  const { tile, levels, ground, before } = surface(...points[0]);
  const k = tile.structures.findIndex(s => s.level === level);
  const { n, step } = index.terrain;
  const grid = heightSampler(levels[k], tile.box, n, step), ramps = tile.structures[k].ramps;
  const raw = withRamps(grid, ramps?.filter(r => !r.detached), ref);
  const fitted = withDeckProfile(grid, ramps, tile.magistrala, level, ref);
  return points.map(([x, y]) => {
    const row = [raw(x,y) + ref, fitted(x,y) + ref, ground(x,y) + ref];
    if (floor) row.push(before(x,y) + ref);
    return row;
  });
}

// A stair leading to a bridge has two different heights at its top.
// Return the lower one too so the builder can require real separation.
const rows = climbs ? climbs.map(line => line.map(([x, y]) => {
  const tile = surface(x, y);
  if (!tile) return [null, null];
  const { ground, before } = tile;
  return [before(x, y) + ref, ground(x, y) + ref];
})) : spans ? spans.map(span) : paths ? paths.map(points => points.map(([x, y]) => height(x, y))) :
  decks ? decks.map(([[a,b],[x,y],level]) => {
  const { tile, levels } = surface(x,y);
  const k = tile.structures.findIndex(s => s.level === level);
  const { n, step } = index.terrain;
  const raw = heightSampler(levels[k],tile.box,n,step);
  const deck = withDeckProfile(raw,tile.structures[k].ramps,tile.magistrala,level,ref);
  return [height(a,b),height(x,y),deck(x,y)+ref];
}) : ends.map(([x,y,dx,dy,offset]) =>
  Array.from({length:count}, (_,j) => [-offset,0,offset].map(w =>
    height(x+dx*j*step-dy*w, y+dy*j*step+dx*w))));
process.stdout.write(JSON.stringify(rows));
