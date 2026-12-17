import { DataUtils } from 'three';
import type { HeightGrid, TileJSON } from './contracts.ts';
import { broad } from './groundNoise.ts';
import type { Bounds } from './map/geo.ts';
import { stairPortals } from './map/stairPortal.ts';
import { bankGrid, fitTerrain, fittedHeight, repairWallGaps, shadeFit } from './terrain-banks.ts';
import { buildTin, decodeTin, tinGrid, tinNearSteps, tinSampler, type TinFile, type TinMesh } from './tin.ts';

export interface TinJob {
  file: ArrayBuffer | TinFile;
  ref: number;
  heights: Float32Array[];
  lattice: HeightGrid;
  tile: Pick<TileJSON, 'box' | 'structures' | 'drive' | 'walk' | 'rails' | 'deckRails' | 'flights' | 'roadGrades'
    | 'walls' | 'pathBridges' | 'terraces' | 'areas' | 'roads'>;
}

// The same fit runs inline during loading and in a tile worker during play.
// Fits can edit deck heights and outlines. Return both with the mesh so
// collision, terrain sampling and rendering all see the same adjustments.
export function prepareTin({ file, tile, ref, heights }: TinJob, lattice: ReturnType<typeof import('./terrain.ts').heightSampler>) {
  const start = performance.now();
  const mesh = buildTin(file instanceof ArrayBuffer ? decodeTin(file, tile.box) : file);
  const { sample, labelAt } = tinSampler(mesh, ref, lattice);
  repairWallGaps(mesh, tile, sample, ref);
  if (tile.structures?.length) tile = { ...tile, structures: tile.structures.map(s => ({ ...s, polys: s.polys.slice() })) };
  const stairs = stairPortals(tile, mesh, heights, sample, ref);
  const structures = stairs.tile.structures;
  const grid = bankGrid(mesh);
  const fit = fitTerrain(mesh, { ...tile, structures }, sample, ref, grid, heights, lattice);
  if (stairs.portals.length) fit.stairPortals = stairs.portals;
  const pixels = reliefPixels(mesh, fittedHeight(sample, fit, ref), shadeFit(fit, grid, tile.box, labelAt), tile.box, 1, true, grid);
  return { mesh: { ...mesh, fit }, pixels, structures, heights, ms: Math.round(performance.now() - start) };
}

// Trial (tin.ts): the hill shading from the TIN, a texel a metre, each texel's slope on
// its own side of a step.
// The hill shade of a tile drawn from its mesh: each texel lit by the slope across it,
// the heights half a texel either side of its middle, across and along, read on the side
// its middle lies on. Those points make three grids, which tinGrid fills in one pass
// over the triangles each. Where a texel's points don't all lie in triangles of its
// side, or near a wall or the water's edge, where the sampler reads the step's line
// rather than the triangles (and past the tile's edge), it reads them from the sampler,
// as every texel did before (`fast` false: all of them, for checking).
export function reliefPixels(mesh: TinMesh, sample: (x: number, y: number, side?: number | boolean) => number, labelAt: (x: number, y: number) => number, box: Bounds, res = 1, fast = true, grid?: ReturnType<typeof bankGrid>) {
  const [x0, y0, x1] = box, m = Math.round((x1 - x0) / res) + 1, d = res / 2;
  const L = [-110, 80, 190], ll = Math.hypot(...L), lx = L[0] / ll, ly = L[1] / ll, lz = L[2] / ll;
  const px = new Uint16Array(m * m);
  const mid = fast ? grid ?? tinGrid(mesh, 0, 0, m, m, res) : null;
  const across = fast ? tinGrid(mesh, -d, 0, m + 1, m, res) : null; // (i - ½, j): texel i has i and i + 1
  const along = fast ? tinGrid(mesh, 0, -d, m, m + 1, res) : null; // (i, j - ½): texel j has j and j + 1
  const lab = mesh.labels, walls = fast ? grid?.near ?? tinNearSteps(mesh, m, res, 0.3 + d) : null;
  for (let j = 0; j < m; j++) for (let i = 0; i < m; i++) {
    const x = x0 + i * res, y = y0 + j * res;
    let dx = NaN, dy = NaN;
    const c = mid ? mid.tri[j * m + i] : -1, s = c >= 0 ? lab[c] : -1;
    if (c >= 0 && across && along && !walls![j * m + i]) {
      const w = j * (m + 1) + i, e = w + 1, n0 = j * m + i, n1 = n0 + m;
      const tw = across.tri[w], te = across.tri[e], ts = along.tri[n0], tn = along.tri[n1];
      if (tw >= 0 && te >= 0 && ts >= 0 && tn >= 0 && lab[tw] === s && lab[te] === s && lab[ts] === s && lab[tn] === s) {
        dx = (across.h[e] - across.h[w]) / (2 * d);
        dy = (along.h[n1] - along.h[n0]) / (2 * d);
      }
    }
    if (!(Number.isFinite(dx) && Number.isFinite(dy))) {
      const s = labelAt(x, y), side = s >= 0 ? s : false;
      dx = (sample(x + d, y, side) - sample(x - d, y, side)) / (2 * d);
      dy = (sample(x, y + d, side) - sample(x, y - d, side)) / (2 * d);
    }
    const ok = Number.isFinite(dx) && Number.isFinite(dy);
    const nl = Math.hypot(ok ? dx : 0, ok ? dy : 0, 1);
    const lit = ok ? (-dx * lx - dy * ly + lz) / nl / lz : 1;
    const shade = Math.round(128 * Math.max(0.55, Math.min(1.35, 1 + 1.1 * (lit - 1)))) / 127.5;
    px[j * m + i] = DataUtils.toHalfFloat(shade * broad(x, y));
  }
  return { px, m, box: [x0 - res / 2, y0 - res / 2, x0 + (m - 1) * res + res / 2, y0 + (m - 1) * res + res / 2] };
}
