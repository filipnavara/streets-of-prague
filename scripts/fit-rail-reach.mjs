// The rail mesh continues up to 60 m beyond its own tile. Its saved
// samples must describe the same ground as the neighbouring mesh.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { terrainGround } from './terrain-access-ground.mjs';

export function updateReach(runs, height) {
  let changed = 0;
  for (const { pts, deck } of runs) {
    // The last sample on a bridge is its deck anchor. In particular
    // it must not follow the road or railway crossing underneath it.
    const end = pts.length - (deck ? 1 : 0);
    for (let i = 1; i < end; i++) {
      const p = pts[i], z = height(p[0], p[1]);
      if (!Number.isFinite(z)) continue;
      const rounded = Number(z.toFixed(2));
      if (p[2] === rounded) continue;
      p[2] = rounded;
      changed++;
      // The boundary sample itself is evaluated in the renderer.
      if (i === 1) pts[0][2] = rounded;
    }
  }
  return changed;
}

function fit(overlay, base) {
  const { dir, ref, readers, keyAt } = terrainGround(overlay, base);
  const files = new Set(readdirSync(join(dir, 'tiles')).filter(f => f.endsWith('.json')).sort());
  const cache = new Map();
  function height(x, y) {
    const k = keyAt(x, y);
    // In a local build, preserve reaches leaving the fitted window.
    if (!files.has(k+'.json')) return;
    if (!cache.has(k)) {
      const data = JSON.parse(readFileSync(join(dir, 'tiles', k+'.json')));
      cache.set(k, readers(k, data).ground);
      if (cache.size > 64) cache.delete(cache.keys().next().value);
    }
    return ref + cache.get(k)(x, y);
  }
  let tiles = 0, points = 0;
  for (const file of files) {
    const path = join(dir, 'tiles', file), data = readFileSync(path);
    if (!data.includes('"railReach"')) continue;
    const tile = JSON.parse(data);
    const changed = updateReach(tile.railReach, height);
    if (!changed) continue;
    writeFileSync(path, JSON.stringify(tile));
    tiles++;
    points += changed;
  }
  console.log('rail continuations', tiles, 'tiles', points, 'heights');
}

if (import.meta.main) {
  const [overlay, base] = process.argv.slice(2);
  if (!overlay) throw Error('Usage: node scripts/fit-rail-reach.mjs <overlay> [base map directory]');
  fit(overlay, base);
}
