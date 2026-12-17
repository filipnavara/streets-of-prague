// What OpenStreetMap says about the ends of the pedestrian crossings: whether they have
// tactile paving and whether the kerb is lowered there (pipeline/build_crossings.py:
// data/<area>_now/crossings.json). The game draws its zebras from the tiles' crossing
// lines (ground.ts zebras); each zebra end takes what the nearest end here says.
import type { Bounds } from './map/geo.ts';

// [x, y, tactile paving: 1 some, 0 none, null not said, kerb: 0 raised, 1 lowered, 2 flush, null not said]
export type CrossingRecord = [number, number, 0 | 1 | null, 0 | 1 | 2 | null];
export interface CrossingInfo { within(box: Bounds, pad: number): CrossingRecord[] }

const CELL = 50; // m: the index's squares
const MATCH = 5; // m from a zebra's end to the OSM node at that end of its crossing

export async function loadCrossingInfo(url: string): Promise<CrossingInfo | null> {
  try {
    const res = await fetch(url);
    if (!res.ok) return null;
    const { ends } = await res.json() as { ends?: CrossingRecord[] };
    if (!Array.isArray(ends)) return null;
    const cells = new Map<string, CrossingRecord[]>();
    for (const e of ends) {
      const key = `${Math.floor(e[0] / CELL)},${Math.floor(e[1] / CELL)}`;
      (cells.get(key) ?? cells.set(key, []).get(key)!).push(e);
    }
    return {
      within([x0, y0, x1, y1], pad) {
        const out: CrossingRecord[] = [];
        for (let i = Math.floor((x0 - pad) / CELL); i <= Math.floor((x1 + pad) / CELL); i++)
          for (let j = Math.floor((y0 - pad) / CELL); j <= Math.floor((y1 + pad) / CELL); j++)
            for (const e of cells.get(`${i},${j}`) ?? [])
              if (e[0] >= x0 - pad && e[0] <= x1 + pad && e[1] >= y0 - pad && e[1] <= y1 + pad) out.push(e);
        return out;
      },
    };
  } catch {
    return null;
  }
}

// The record for a zebra's end at (x, y): the nearest within MATCH, or undefined.
export function crossingAt(records: CrossingRecord[] | undefined, x: number, y: number): CrossingRecord | undefined {
  let best: CrossingRecord | undefined, d = MATCH;
  for (const r of records ?? []) {
    const e = Math.hypot(r[0] - x, r[1] - y);
    if (e < d) { d = e; best = r; }
  }
  return best;
}
