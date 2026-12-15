#!/usr/bin/env node
// Compare actual groundLayers triangles to the height a pedestrian samples.
// check-ground-cracks checks the input mesh. This catches a different problem:
// an intact input mesh can still have pavement suspended above the road.
//   node scripts/check-ground-drape.mjs praha --tiles 56_69,68_53 --compare [--data public/data] [--save report.json]
// Counts projected area once per opaque layer (overlap counts twice), using
// the centroid as a probe. No decks, tunnels, paint, kerb offsets or shadows.
// --compare uses the same input without fitting or bank refinement.
// --coarse checks the low tier. --strict fails on an aggregate increase.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { parseArgs } from 'node:util';
import { gunzipSync } from 'node:zlib';
import { join } from 'node:path';
import proj4 from 'proj4';
import { groundLayers } from '../src/ground.ts';
import { decodeLevels, decodeHeights, pointLabels, heightSampler, terraceAt, flatTerraces, stepLineIndex, lineReach } from '../src/terrain.ts';
import { buildTin, decodeTin, tinSampler, TIN_FORMAT } from '../src/tin.ts';
import { gradeBoxes } from '../src/magistrala.ts';
import { fitTerrain, fittedHeight, repairWallGaps, portalRoads } from '../src/terrain-banks.ts';

const { values, positionals } = parseArgs({
  allowPositionals: true, options: {
    tiles: { type: 'string' }, data: { type: 'string', default: 'public/data' }, save: { type: 'string' }, compare: { type: 'boolean' },
    coarse: { type: 'boolean' }, strict: { type: 'boolean' },
  }
});
if (!/^\d+_\d+(,\d+_\d+)*$/.test(values.tiles ?? '')) throw new Error('Provide --tiles i_j,i_j,... for the tiles to check');
const area = positionals[0] ?? 'praha', dir = join(values.data, area + '_now');
const index = JSON.parse(readFileSync(join(dir, 'index.json')));
if (index.tin?.format !== TIN_FORMAT) throw new Error('This map does not have a supported terrain mesh');
const { n, step, unit } = index.terrain, ref = 100;
const [west, south, east, north] = index.bbox_wgs84;
const wgs = proj4(`+proj=tmerc +lat_0=${(south + north) / 2} +lon_0=${(west + east) / 2} +ellps=WGS84 +units=m`, 'EPSG:4326');
function located(point) {
  if (!point) return null;
  const [lon, lat] = wgs.forward([point.x, point.y]);
  return { ...point, lat, lon };
}
function binary(k, kind) {
  const path = join(dir, 'tiles', k + '.' + kind + '.bin');
  const buf = existsSync(path + '.gz') ? gunzipSync(readFileSync(path + '.gz')) : readFileSync(path);
  return buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength);
}

const fine = values.coarse ? 4 : 2;
const totals = () => ({ triangles: 0, area: 0, over30cm: 0, over1m: 0, paved30cm: 0, paved1m: 0, ms: 0 });
function measure(t, raw, mesh, levels, lattice) {
  const start = performance.now(), result = totals();
  const gaps = mesh && repairWallGaps(mesh, t, raw, ref);
  const fit = mesh && fitTerrain(mesh, t, raw, ref, undefined, levels, lattice), banks = fit?.banks;
  if (mesh) mesh.fit = fit; // The tile worker also receives the fit for local subdivision.
  const height = fittedHeight(raw, fit, ref), steps = [...(t.terraces ?? [])];
  if (banks) steps.push(banks.terrace);
  const roads = fit?.portals.length ? { ...t.roads, road: [...(t.roads.road ?? []), ...portalRoads(fit.portals)] } : t.roads;
  const { layers } = groundLayers({ areas: t.areas, roads, rails: [] },
    { box: t.box, height, steps, tin: mesh, roadSurfaceBoxes: gradeBoxes(fit?.roadGrades), fine, flat: 8, paint: false });
  result.ms = Math.round(performance.now() - start);
  const [x0, y0, x1, y1] = t.box;
  let worst, worstPaved;
  for (const layer of layers) {
    const { position: p, index } = layer.geometry;
    result.triangles += index.length / 3;
    if (layer.wall || layer.shade || layer.blend || /water|paint/i.test(layer.pattern)) continue;
    const paved = !layer.base && ['asphalt', 'setts', 'pavement', 'slabs', 'mosaic'].includes(layer.pattern);
    for (let i = 0; i < index.length; i += 3) {
      const a = 3 * index[i], b = 3 * index[i + 1], c = 3 * index[i + 2];
      const x = (p[a] + p[b] + p[c]) / 3, y = -(p[a + 2] + p[b + 2] + p[c + 2]) / 3;
      if (x < x0 || y < y0 || x > x1 || y > y1) continue;
      const area = Math.abs((p[b] - p[a]) * (p[c + 2] - p[a + 2]) - (p[b + 2] - p[a + 2]) * (p[c] - p[a])) / 2;
      if (area < .0001) continue;
      const error = Math.abs(height(x, y) - (p[a + 1] + p[b + 1] + p[c + 1]) / 3);
      if (!Number.isFinite(error)) throw new Error(`Invalid ground height at ${x},${y}`);
      result.area += area;
      if (error > .3) result.over30cm += area;
      if (error > 1) result.over1m += area;
      if (paved && error > .3) result.paved30cm += area;
      if (paved && error > 1) result.paved1m += area;
      if (!worst || error > worst.error) worst = { error, x, y, area, layer: layer.base ? 'base' : layer.pattern };
      if (paved && (!worstPaved || error > worstPaved.error)) worstPaved = { error, x, y, area, layer: layer.pattern };
    }
  }
  return { ...result, worst: located(worst), worstPaved: located(worstPaved), gaps,
    banks: banks?.runs.length ?? 0, ramps: fit?.ramps.length ?? 0, portals: fit?.portals.length ?? 0 };
}

const tiles = {}, total = totals(), before = values.compare || values.strict ? totals() : undefined;
const summary = r => `${r.triangles} tris, ${r.over30cm.toFixed(1)} / ${r.over1m.toFixed(1)} m², ${r.ms} ms`;
const print = (name, a, b) => console.log(name, b ? summary(b) + ' ->' : '', summary(a));
console.log(index.built, fine + ' m tier, ground layers, projected area with centroid over 30 cm / 1 m off ground');
for (const k of new Set(values.tiles.split(','))) {
  if (!index.tin.tiles.includes(k)) throw new Error(k + ' has no terrain mesh');
  const t = JSON.parse(readFileSync(join(dir, 'tiles', k + '.json')));
  const buf = binary(k, 'height'), mesh = buildTin(decodeTin(binary(k, 'tin'), t.box));
  const lattice = heightSampler(decodeHeights(buf, n, ref, unit), t.box, n, step, pointLabels(buf, n),
    terraceAt(t.terraces), flatTerraces(t.terraces, ref), stepLineIndex(t.stepLines, ref, lineReach(step), unit));
  const { sample } = tinSampler(mesh, ref, lattice);
  const old = before && measure(t, sample);
  const now = measure(t, sample, mesh, t.structures?.length ? decodeLevels(binary(k, 'levels'), n, t.structures.length, ref) : [], lattice);
  for (const field of Object.keys(total)) {
    total[field] += now[field];
    if (before) before[field] += old[field];
  }
  print(k, now, old);
  tiles[k] = { now, before: old };
}
print('Total', total, before);
const paving = r => `${r.paved30cm.toFixed(1)} / ${r.paved1m.toFixed(1)} m²`;
console.log('Of which paved layers', before ? paving(before) + ' ->' : '', paving(total));
if (values.save) writeFileSync(values.save, JSON.stringify({ area, built: index.built, fine, total, before, tiles }, null, 2) + '\n');
if (before) for (const field of ['over30cm', 'over1m', 'paved30cm', 'paved1m']) {
  for (const [k, t] of Object.entries(tiles)) {
    const change = t.now[field] - t.before[field];
    if (change > .01) console.warn(`${k} ${field} increased by ${change.toFixed(2)} m²`);
  }
  if (values.strict && total[field] > before[field] + .01) {
    console.error(`${field} increased by ${(total[field] - before[field]).toFixed(2)} m²`);
    process.exitCode = 1;
  }
}
