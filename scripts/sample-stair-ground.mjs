// Measure landings on the actual fitted road, rail and terrace surfaces.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { heightSampler, withRamps } from '../src/terrain.ts';
import { withMagistrala } from '../src/magistrala.ts';
import { terrainGround } from './terrain-access-ground.mjs';

const [overlay, base] = process.argv.slice(2);
const { dir, ref, keyAt, readers, index } = terrainGround(overlay, base);
const { ends, count, step, decks, paths, spans } = JSON.parse(readFileSync(0,'utf8'));
const surfaces = new Map();
function surface(x,y) {
  const key = keyAt(x,y);
  if (!surfaces.has(key)) {
    const tile = JSON.parse(readFileSync(join(dir,'tiles',key+'.json')));
    if (!decks && !spans) {
      // Suppress the compact-flight estimator in older tiles.
      delete tile.flights;
      delete tile.stairFits;
      delete tile.stairHalo;
    }
    // Keep owners and their neighbours, not every decoded TIN in Prague.
    if (surfaces.size >= 64) surfaces.delete(surfaces.keys().next().value);
    const { ground, levels } = readers(key,tile);
    surfaces.set(key, { tile, ground, levels });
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
function span([level, points]) {
  const { tile, levels, ground } = surface(...points[0]);
  const k = tile.structures.findIndex(s => s.level === level);
  const { n, step } = index.terrain;
  const raw = withRamps(heightSampler(levels[k], tile.box, n, step), tile.structures[k].ramps, ref);
  const fitted = withMagistrala(raw, tile.magistrala, level, ref);
  return points.map(([x, y]) => [raw(x,y) + ref, fitted(x,y) + ref, ground(x,y) + ref]);
}

// A stair leading to a bridge has two different heights at its top.
// Return the lower one too so the builder can require real separation.
const rows = spans ? spans.map(span) : paths ? paths.map(points => points.map(([x, y]) => height(x, y))) :
  decks ? decks.map(([[a,b],[x,y],level]) => {
  const { tile, levels } = surface(x,y);
  const k = tile.structures.findIndex(s => s.level === level);
  const { n, step } = index.terrain;
  const raw = heightSampler(levels[k],tile.box,n,step);
  const deck = withMagistrala(withRamps(raw,tile.structures[k].ramps,ref),tile.magistrala,level,ref);
  return [height(a,b),height(x,y),deck(x,y)+ref];
}) : ends.map(([x,y,dx,dy,offset]) =>
  Array.from({length:count}, (_,j) => [-offset,0,offset].map(w =>
    height(x+dx*j*step-dy*w, y+dy*j*step+dx*w))));
process.stdout.write(JSON.stringify(rows));
