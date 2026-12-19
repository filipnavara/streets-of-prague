import type { Point2 } from './geo.ts';
import data from './railGrades.json' with { type: 'json' };

type Sample = [number,number,number];
export type RailGrades = [number,Sample[]][];
export interface RailProfile {
  built: string;
  origin: Point2;
  tile: number;
  tiles: Record<string,RailGrades>;
  stops: Record<string,number[][]>;
}

// A terrain overlay can have its own profile even when the underlying
// survey has the same build stamp as the default map.
export function railData(index: {built?:string; origin:Point2; tile:number; railProfile?:RailProfile}, key: string) {
  const profile = index.railProfile ?? (data as unknown as RailProfile);
  if (!index.built || index.built !== profile.built || index.tile !== profile.tile
    || !index.origin.every((v,i)=>v===profile.origin?.[i])) return {};
  return { grades: profile.tiles[key], stops: profile.stops[key] };
}

// The deck axis may be sampled at different intervals in the map,
// the mesh and the checker. Interpolate by distance on the same level.
export function gradeSampler(runs: RailGrades, ref: number) {
  return (level: number, x: number, y: number, raw: number) => {
    let best = .1*.1, z = raw;
    for (const [k,line] of runs) {
      if (k !== level) continue;
      for (let i=1;i<line.length;i++) {
        const [u,v,h] = line[i-1], [a,b,g] = line[i], dx = a-u, dy = b-v;
        const t = Math.max(0,Math.min(1,((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy || 1)));
        const d = (x-u-dx*t)**2 + (y-v-dy*t)**2;
        if (d < best) {
          best = d;
          z = h+(g-h)*t-ref;
        }
      }
    }
    return z;
  };
}
