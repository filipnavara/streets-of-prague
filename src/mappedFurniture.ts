// One citywide file carries the furniture points and the memorial-plaque rays used
// by shopfronts. Read and decode it once per world, before the tile workers start.
import type { Point2 } from './map/geo.ts';
import { KIND, MAPPED } from './map/furniture.ts';

export interface StreetFurnitureFile { kinds?: unknown; points?: unknown; plaques?: unknown }
export async function readStreetFurniture(url: string, timeout = 10000, fetcher: typeof fetch = fetch): Promise<StreetFurnitureFile | null> {
  const controller = new AbortController();
  let timer: ReturnType<typeof setTimeout> | undefined;
  const read = async () => {
    try {
      const res = await fetcher(url, { signal: controller.signal, priority: 'high' });
      if (!res.ok) return null;
      const data: unknown = await res.json();
      return data && typeof data === 'object' && !Array.isArray(data) ? data as StreetFurnitureFile : null;
    } catch { return null; }
  };
  try {
    return await Promise.race([read(), new Promise<null>(resolve => {
      timer = setTimeout(() => { controller.abort(); resolve(null); }, timeout);
    })]);
  } finally { if (timer !== undefined) clearTimeout(timer); }
}

// [kind, x, y, angle (radians)] per item, in the game's kinds (FurnitureKind).
export function furniturePoints(file: StreetFurnitureFile | null, sizes?: Map<number, Point2>): Float32Array | null {
  const { kinds, points } = file ?? {};
  if (!Array.isArray(kinds) || !Array.isArray(points)) return null;
  const game = kinds.map(name => MAPPED[String(name)] ?? -1);
  const out = new Float32Array(points.length * 4);
  let at = 0;
  for (const row of points) {
    if (!Array.isArray(row)) continue;
    const [x, y, kind, degrees] = row as number[];
    if (!(game[kind] >= 0) || !Number.isFinite(x) || !Number.isFinite(y)) continue;
    // Only traced sandpits have dimensions. Keep the much larger point array at its original stride.
    const width = row[4], depth = row[5];
    if (game[kind] === KIND.sandpit && width >= .9 && width <= 10 && depth >= .9 && depth <= 10)
      sizes?.set(at, [width / 2, depth / 2]);
    out[at++] = game[kind]; out[at++] = x; out[at++] = y; out[at++] = (degrees || 0) * Math.PI / 180;
  }
  return out.subarray(0, at);
}

export async function mappedFurniture(url: string, timeout?: number, fetcher?: typeof fetch) {
  return furniturePoints(await readStreetFurniture(url, timeout, fetcher));
}
