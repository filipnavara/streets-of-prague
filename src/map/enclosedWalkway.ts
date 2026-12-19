import type { TileJSON } from '../contracts.ts';
import { heightSampler } from '../terrain.ts';
import { segCross, type Point2 } from './geo.ts';

// Some enclosed links are present twice, as a ground-height bridge
// with no routed traffic and as a building extruded through the street.
// Only remove a level when the building mesh confirms the entire span.
export interface ShellLift { feet: number[]; height: number }

export function enclosedWalkways(tile: TileJSON, heights: Float32Array[], buffer: ArrayBuffer,
  ground: (x: number, y: number) => number) {
  const structures = tile.structures?.slice() ?? [];
  const lifts: ShellLift[] = [];
  const [west, south, east] = tile.box;
  for (let k = structures.length - 1; k >= 0; k--) {
    const { level, kind, polys } = structures[k];
    if (kind !== 'bridge' || !heights[k] || polys.length !== 1 || polys[0].length !== 1) continue;
    const ring = polys[0][0];
    if (ring.length !== 4 || [tile.drive, tile.walk].some(edges => edges?.some(e =>
      e.level === level || e.levels?.some(([, l]) => l === level))) ||
      [tile.bridgeTracks, tile.deckRails].some(lines => lines?.some(e => e.level === level))) continue;
    const lengths = ring.map(([x,y], i) => Math.hypot(x-ring[(i+1)%4][0], y-ring[(i+1)%4][1]));
    const i = lengths.indexOf(Math.min(...lengths));
    if (lengths[i] < 2 || lengths[i] > 9 || Math.max(...lengths) < 3*lengths[i]) continue;
    const mid = (j: number): Point2 => [(ring[j%4][0]+ring[(j+1)%4][0])/2, (ring[j%4][1]+ring[(j+1)%4][1])/2];
    const a = mid(i), b = mid(i+2);
    const n = Math.sqrt(heights[k].length);
    const deck = heightSampler(heights[k], tile.box, n, (east-west)/(n-1));
    let road = NaN;
    for (const e of tile.drive ?? []) {
      if (e.bridge || e.tunnel || e.level) continue;
      for (let j = 1; j < e.pts.length; j++) {
        const hit = segCross(a,b,e.pts[j-1],e.pts[j]);
        if (hit && Math.abs(ground(...hit)-deck(...hit)) < 1) road = ground(...hit);
      }
    }
    if (!Number.isFinite(road)) continue;
    // Match triangles spanning both ends first. The adjoining buildings
    // can have corners within survey tolerance, but different wall feet.
    const pos = new Int16Array(buffer, 8, new DataView(buffer).getUint32(0,true)*9);
    const corner = (j: number) => ring.findIndex(([x,y]) =>
      Math.hypot(west+pos[j]/100-x, south+pos[j+2]/100-y) < 2);
    const keys = new Set<number>();
    const key = (j: number) => pos[j]*65536 + pos[j+2];
    let roof = Infinity, bottom = Infinity;
    for (let j = 0; j < pos.length; j += 9) {
      if (corner(j) < 0 || corner(j+3) < 0 || corner(j+6) < 0) continue;
      const corners = [j,j+3,j+6];
      if (!corners.some(v => Math.hypot(pos[v]-pos[j],pos[v+2]-pos[j+2]) > lengths[i]*200)) continue;
      for (const v of corners) {
        keys.add(key(v));
        const z = pos[v+1];
        bottom = Math.min(bottom,z);
        if (z > road*100+400) roof = Math.min(roof,z);
      }
    }
    if (keys.size !== 4 || !Number.isFinite(roof) || Math.abs(bottom/100-road) > 2 || roof/100-road < 7.5) continue;
    const feet: number[] = [];
    const lower = new Set<number>(), upper = new Set<number>();
    for (let j = 0; j < pos.length; j += 9) {
      if (!keys.has(key(j)) || !keys.has(key(j+3)) || !keys.has(key(j+6))) continue;
      for (let v = j+1; v < j+9; v += 3) {
        if (pos[v] === bottom) {
          feet.push(v);
          lower.add(corner(v-1));
        } else if (pos[v] >= roof) upper.add(corner(v-1));
      }
    }
    if (lower.size !== 4 || upper.size !== 4) continue;
    // Leave at least 4.2 m above traffic and up to one storey below
    // the lowest roof corner. The IPR position buffer uses centimetres.
    lifts.push({ feet, height: Math.max(Math.round(road*100)+420, roof-400) });
    structures.splice(k,1);
    heights.splice(k,1);
  }
  return { tile: lifts.length ? { ...tile, structures } : tile, lifts };
}
