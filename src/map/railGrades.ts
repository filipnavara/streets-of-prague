import type { Point2 } from './geo.ts';
import data from './railGrades.json' with { type: 'json' };

type Sample = [number,number,number];
export type RailGrades = [number,Sample[]][];
export function railData(index: {built?:string; origin:Point2; tile:number}, key: string) {
  if (index.built !== data.built || index.tile !== data.tile || !index.origin.every((v,i)=>v===data.origin[i])) return {};
  return {
    grades: (data.tiles as unknown as Record<string,RailGrades>)[key],
    stops: (data.stops as Record<string,number[][]>)[key],
  };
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
