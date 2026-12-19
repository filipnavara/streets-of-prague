// The checks read the ground as the game does: from a tile's mesh where the map has one
// (index.json's "tin", src/tin.ts), else from the lattice. `--tin off` keeps the lattice.
import { readFileSync, existsSync } from 'node:fs';
import { gunzipSync } from 'node:zlib';
import { join } from 'node:path';
import { decodeLevels } from '../src/terrain.ts';
import { fitTerrain, fittedHeight, repairWallGaps, portalRoads } from '../src/terrain-banks.ts';
import { buildTin, decodeTin, tinSampler, TIN_FORMAT } from '../src/tin.ts';

export function meshGround(dir, index, args) {
  const listed = args.tin !== 'off' && index.tin?.format === TIN_FORMAT ? new Set(index.tin.tiles) : null;
  // Appends any inferred steps and road aprons to this tile for the checks that read the outlines.
  // The lattice sampler `base` for tile k, with the mesh in front of it where there is one.
  return (k, t, base, ref, heights, inspect) => {
    const file = join('tiles', `${k}.tin.bin.gz`);
    const path = args.overlay && existsSync(join(args.overlay, file)) ? join(args.overlay, file) : join(dir, file);
    if (!listed?.has(k)) return base;
    // (A tile the index lists with no mesh file is a broken map, not the lattice's to stand
    // in for: the game would find no mesh either.)
    if (!existsSync(path)) throw new Error(`${k}: index.json lists a ground mesh, but ${path} is missing`);
    const raw = gunzipSync(readFileSync(path));
    const mesh = buildTin(decodeTin(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), t.box));
    const { sample, labelAt } = tinSampler(mesh, ref, base);
    if (args.banks !== 'off') repairWallGaps(mesh, t, sample, ref);
    if (!heights && args.banks !== 'off' && t.structures?.length) {
      const file = join(dir, 'tiles', k + '.levels.bin');
      const data = existsSync(file + '.gz') ? gunzipSync(readFileSync(file + '.gz')) : readFileSync(file);
      heights = decodeLevels(data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength), index.terrain.n, t.structures.length, ref);
    }
    const fit = args.banks === 'off' ? null : fitTerrain(mesh, t, sample, ref, undefined, heights, base);
    if (!fit) {
      inspect?.(undefined, labelAt);
      return sample;
    }
    if (fit.portals.length && t.roads) t.roads.road = [...(t.roads.road ?? []), ...portalRoads(fit.portals)];
    if (fit.banks) t.terraces = [...(t.terraces ?? []), fit.banks.terrace];
    if (fit.cutting) t.terraces = [fit.cutting, ...(t.terraces ?? [])];
    inspect?.({ ...mesh, fit }, labelAt);
    return fittedHeight(sample, fit, ref);
  };
}
