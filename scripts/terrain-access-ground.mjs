// The same lattice, mesh, planes and level overrides for the builder's
// landing probes and the independent post-build checks. Both run before
// scenery, kerb drops and the game-specific walkway overrides.
import { readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { gunzipSync } from 'node:zlib';
import { decodeHeights, decodeLevels, heightSampler, pointLabels, terraceAt, flatTerraces, stepLineIndex, lineReach } from '../src/terrain.ts';
import { withStreetProfile } from '../src/magistrala.ts';
import { meshGround } from './tin-ground.mjs';

export function terrainGround(overlay, base = 'public/data/praha_now', area = 'praha') {
  const dir = join(overlay,area+'_now');
  // Small windows without a changed tunnel volume have no index override.
  const path = join(dir,'index.json');
  const index = JSON.parse(readFileSync(existsSync(path) ? path : join(base,'index.json')));
  const { n, step, unit } = index.terrain;
  const withMesh = meshGround(base, index, { overlay: dir });
  const ref = index.iprRef ?? 100;
  const keyAt = (x,y) => [x,y].map((v,i) => Math.floor((v+index.origin[i])/index.tile)).join('_');
  function binary(name) {
    for (const root of [dir, base]) {
      const file = join(root, 'tiles', name);
      if (!existsSync(file) && !existsSync(file + '.gz')) continue;
      const b = existsSync(file + '.gz') ? gunzipSync(readFileSync(file + '.gz')) : readFileSync(file);
      return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength);
    }
    throw Error('Missing ' + name);
  }
  function readers(key, tile, compareRails = false) {
    const height = binary(key + '.height.bin');
    const hm = decodeHeights(height, n, ref, unit);
    const lattice = heightSampler(hm, tile.box, n, step, pointLabels(height),
      terraceAt(tile.terraces), flatTerraces(tile.terraces, ref), stepLineIndex(tile.stepLines, ref, lineReach(step), unit));
    const levels = tile.structures?.length ? decodeLevels(binary(key + '.levels.bin'), n, tile.structures.length, ref) : [];
    let tin, labelAt;
    const inspect = (mesh, labels) => { tin = mesh; labelAt = labels; };
    const sample = t => withStreetProfile(withMesh(key, t, lattice, ref, levels, inspect), t.magistrala, 0, ref, tin?.fit?.stairs);
    // meshGround adds inferred outlines to its tile. Snapshot it first.
    const previous = compareRails && tile.railGradesV2 && sample({ ...structuredClone(tile), railGradesV2: undefined });
    const ground = sample(tile);
    return { ground, previous, tin, hm, levels, labelAt, lattice };
  }
  return { dir, index, ref, keyAt, readers };
}
