import { union } from 'polyclip-ts';
import type { GroundLevel } from '../ground.ts';
import type { TinMesh } from '../tin.ts';
import { heightSampler, type Ramp } from '../terrain.ts';
import type { TileJSON } from '../contracts.ts';
import { segDist } from '../network.ts';
import { onPolygons, type Point2 } from './geo.ts';

export interface StairPortal {
  floor: number; x: number; y: number; dx: number; dy: number; level: number; half: number; rise: number;
}

// A buried stair can emerge onto a pavement below several staggered
// retaining faces. Require a transverse street, a matching lower floor
// and actual cover uphill. Neither a tile cut nor a through stair qualifies.
export function stairPortals(tile: Pick<TileJSON, 'structures' | 'drive' | 'walk'>, mesh: TinMesh, heights: Float32Array[],
  read: (x: number, y: number) => number, ref: number) {
  const portals: StairPortal[] = [];
  const structures = tile.structures?.slice() ?? [];
  const [west,south,east,north] = mesh.box;
  for (const e of tile.walk ?? []) {
    if (!e.tunnel || e.hw !== 'steps' || !e.level || e.pts.length < 2) continue;
    const k = structures.findIndex(s => s.kind === 'tunnel' && s.level === e.level);
    if (!heights[k]) continue;
    const n = Math.sqrt(heights[k].length);
    const floor = heightSampler(heights[k], mesh.box, n, (east-west)/(n-1));
    for (const start of [true,false]) {
      const [x,y] = start ? e.pts[0] : e.pts.at(-1)!;
      const [u,v] = start ? e.pts[1] : e.pts.at(-2)!;
      const len = Math.hypot(u-x,v-y);
      const s = structures[k];
      const inside = onPolygons(s.polys);
      if (len < 5 || Math.min(x-west,east-x,y-south,north-y) < 10) continue;
      const dx = (u-x)/len, dy = (v-y)/len;
      const at = (d: number): Point2 => [x+dx*d,y+dy*d];
      const z = read(...at(-3)), end = floor(...at(5));
      const rise = read(...at(4))-z;
      if (!inside(...at(1)) || inside(...at(-2)) || !inside(...at(5)) || !(rise > 4 && Math.abs(z-floor(x,y)) < .6 &&
        Math.abs(z-read(x,y)) < .5 && end > z && end-z < 2)) continue;
      const road = tile.drive?.find(r => !r.bridge && !r.tunnel && !r.level && r.pts.some((p,i) =>
        i && segDist(...at(-4),r.pts[i-1],p) < r.width/2 && segDist(x,y,r.pts[i-1],p) > r.width/2));
      if (!road) continue;
      const half = Math.min(e.width,3);
      const grade = (read(x-4*dx+5*dy,y-4*dy-5*dx)-read(x-4*dx-5*dy,y-4*dy+5*dx))/10;
      if (!(Math.abs(grade) < .15)) continue;
      // Flatten only the lower survey returns. Preserve the garden and
      // any separate floor above or below the pavement.
      for (let i=0; i+1<mesh.first.length; i++) {
        const a = mesh.coords[i*2]+west-x, b = mesh.coords[i*2+1]+south-y;
        const along = a*dx+b*dy, side = a*dy-b*dx;
        if (along < -road.width/2-1 || along > half || Math.abs(side) > half+2) continue;
        const h = z+ref+grade*side;
        for (let j=mesh.first[i]; j<mesh.first[i+1]; j++) {
          if (mesh.height[j] > h-1 && mesh.height[j] < h+Math.min(4.3,rise-.5)) mesh.height[j] = h;
        }
      }
      const landing: Ramp = { w: 2*half+.2, pts: [[...at(-2),z+ref],[...at(2),z+ref],[...at(5),end+ref]] };
      // A buffered bore may stop just behind the retaining face.
      // Continue it to the front of the frame, across the full landing.
      const side = (d: number, w: number): Point2 => [x+dx*d+dy*w,y+dy*d-dx*w];
      const mouth = [[side(-1.5,-half),side(-1.5,half),side(2,half),side(2,-half)]];
      structures[k] = { ...s, polys: union(s.polys, mouth), ramps: [...s.ramps ?? [], landing] };
      portals.push({floor: z,x,y,dx,dy,level:e.level,half,rise});
    }
  }
  return { tile: portals.length ? { ...tile, structures } : tile, portals };
}

// A portal is open even when viewed from the street. Use the same
// clearance for the paving, the parapets and the concrete frame.
export const STAIR_HEADROOM = 3.05;
const FRONT = -1.6, BACK = 3;
export function stairOpening({ x, y, dx, dy, half }: StairPortal) {
  const corner = (d: number, w: number): Point2 => [x + dx*d + dy*w, y + dy*d - dx*w];
  return [[[corner(FRONT, -half), corner(FRONT, half), corner(BACK, half), corner(BACK, -half)]]];
}

export function throughStairOpening(p: StairPortal, x: number, y: number, height: number) {
  const along = (x-p.x)*p.dx + (y-p.y)*p.dy;
  return along >= FRONT && along <= BACK && Math.abs((x-p.x)*p.dy - (y-p.y)*p.dx) <= p.half &&
    height >= p.floor-1 && height < p.floor+STAIR_HEADROOM;
}

export function stairFrame({x,y,dx,dy,level,half,rise}: StairPortal, levels: GroundLevel[],
  panel: (a: number[], b: number[], c: number[], d: number[], normal: number[]) => void) {
  const floor = levels.find(l => l.level === level)?.height(x+.5*dx,y+.5*dy);
  if (floor === undefined || !Number.isFinite(floor)) return;
  const corner = (s: number, h: number, depth = FRONT) =>
    [x+dy*s+dx*depth, floor+h, -(y-dx*s+dy*depth)];
  const front = [-dx, 0, dy];
  const inner = half-.2, outer = half+.5, top = STAIR_HEADROOM, cap = Math.min(4.3,rise);
  panel(corner(-outer,cap,.1),corner(outer,cap,.1),corner(outer,rise,.1),corner(-outer,rise,.1),front);
  for (const sign of [-1, 1]) {
    const i = inner * sign, o = outer * sign;
    panel(corner(i, -.3), corner(o, -.3), corner(o, top), corner(i, top), front);
    for (const s of [i, o]) {
      const n = s === i ? -sign : sign;
      const h = s === i ? top : cap;
      panel(corner(s, -.3), corner(s, -.3, BACK), corner(s, h, BACK), corner(s, h), [dy * n, 0, dx * n]);
    }
  }
  panel(corner(-outer, top), corner(outer, top), corner(outer, cap), corner(-outer, cap), front);
  for (const h of [top, cap]) {
    const s = h === top ? inner : outer;
    panel(corner(-s, h), corner(s, h), corner(s, h, BACK), corner(-s, h, BACK), [0, h === top ? -1 : 1, 0]);
  }
}
