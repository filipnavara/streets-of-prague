import proj4 from 'proj4';
import type { MapIndex, TileJSON } from '../contracts.ts';
import { boxOf, meet } from '../countrysideJoin.ts';
import { FURNITURE_SIZE, FLAT_FURNITURE, KIND, type FurnitureSpot } from './furniture.ts';
import { clipLine, onPolygons, type Bounds, type Point2 } from './geo.ts';
import { shedCorners } from './sheds.ts';

// IPR's Prague Tables & Chairs winter-season list includes all three locations:
// https://iprpraha.cz/domains/iprpraha.cz/project/118/prague-tables-chairs
// Each pin is an authored table position, not a survey of this moveable furniture.
const sites = [
  // Mariánské náměstí, in the pockets of paving beside the central footway.
  [14.4174461, 50.0871928, 24, 0], [14.4176700, 50.0869052, 102, 1], [14.4175442, 50.0869141, 57, 2],
  // Beside Galerie Rudolfinum's river-facing façade, clear of the gallery stairs.
  [14.4151771, 50.0902730, 76, 2], [14.4151492, 50.0902280, 9, 0],
  [14.4151074, 50.0901471, -24, 1], [14.4150937, 50.0899313, 48, 3],
  // Klementinum, along two sides of the eastern National Library courtyard.
  [14.4167154, 50.0863042, 121, 1], [14.4167293, 50.0863491, 165, 2],
  [14.4161843, 50.0864100, 6, 0],
] as const;

// Seat position around the table, distance to its centre, turn away from facing it, occupied.
const groups = [
  [[14, .61, -9, 1], [193, .78, 20, 0]],
  [[-12, .62, 3, 0], [106, .73, -13, 0], [216, .69, 19, 0]],
  [[11, .71, -9, 0], [91, .76, 23, 0], [182, .65, 5, 0], [282, .79, -21, 0]],
  [[25, .75, 12, 0], [153, .82, -27, 0]],
] as const;
const rad = Math.PI / 180;
const plans = new WeakMap<MapIndex, { x: number; y: number; angle: number; group: number }[]>();
function plan(index: MapIndex) {
  let seats = plans.get(index);
  if (!seats) {
    const [w,s,e,n] = index.bbox_wgs84;
    const project = proj4('EPSG:4326', `+proj=tmerc +lat_0=${(s+n)/2} +lon_0=${(w+e)/2} +ellps=WGS84 +units=m`);
    seats = sites.filter(([lon,lat]) => lon >= w && lat >= s && lon <= e && lat <= n).map(([lon,lat,turn,group]) => {
      const [x,y] = project.forward([lon,lat]);
      return { x, y, angle: turn*rad, group };
    });
    plans.set(index,seats);
  }
  return seats;
}

export function placePublicSeating(index: MapIndex, tile: TileJSON, height: (x: number,y: number) => number,
  mapped: number[], reserved: number[], kiosks: FurnitureSpot[]): FurnitureSpot[] {
  const [x0,y0,x1,y1] = tile.box, reach = 1.16;
  const here = plan(index).filter(({x,y}) => x-reach >= x0 && x+reach < x1 && y-reach >= y0 && y+reach < y1);
  if (!here.length) return [];

  const blocked = [...tile.buildings.map(b => b.rings), ...(tile.solid ?? []), ...(tile.lots ?? []).map(l => l.rings),
    ...(tile.structures ?? []).filter(l => l.kind === 'bridge').flatMap(l => l.polys),
    ...(tile.sheds ?? []).map(s => [shedCorners(s)]),
    ...['road','sett','dirt','trambed'].flatMap(k => tile.roads[k] ?? []),
    ...['water','pool','parking','lawn','ipr_lawn','dtm_green'].flatMap(k => tile.areas[k] ?? [])];
  const inside = onPolygons(blocked);
  const edges = blocked.flatMap(rings => rings.map(pts => ({ pts, box: boxOf(pts) })));
  const routes = [...(tile.walk ?? []), ...(tile.drive ?? [])].filter(e => !e.bridge && !e.tunnel)
    .map(e => ({ pts: e.pts, pad: Math.max(.75,e.width/2) + .35 }));
  routes.push(...(tile.passages ?? []).map(e => ({pts:e.pts,pad:e.w/2+.5})),
    ...[...tile.walls,...(tile.fences ?? []),...tile.rails].map(e => ({pts:e.pts,pad:.25})),
    ...(tile.crossings ?? []).map(pts => ({pts,pad:1})));
  const paths = routes.map(route => ({ ...route, box: boxOf(route.pts) }));
  const out: FurnitureSpot[] = [];
  for (const {x,y,angle,group} of here) {
    const bounds = (pad: number): Bounds => [x-reach-pad,y-reach-pad,x+reach+pad,y+reach+pad];
    const room = bounds(0);
    if (inside(x,y) || edges.some(({ pts, box }) => meet(box,room) && clipLine([...pts,pts[0]],room).length) ||
        paths.some(({ pts, pad, box }) => meet(box,room,pad) && clipLine(pts,bounds(pad)).length)) continue;
    const near = (px: number,py: number,pad: number) => Math.abs(px-x) < reach+pad && Math.abs(py-y) < reach+pad;
    if (tile.trees.some(([px,py]) => near(px,py,.55)) || tile.shrubs?.some(([px,py]) => near(px,py,.5)) ||
        kiosks.some(p => near(p.x,p.y,Math.hypot(...(p.size ?? FURNITURE_SIZE[p.kind]))))) continue;
    let taken = false;
    for (let i=0; i<reserved.length && !taken; i+=2) taken = near(reserved[i],reserved[i+1],.3);
    for (let i=0; i<mapped.length && !taken; i+=4) {
      if (!FLAT_FURNITURE.has(mapped[i])) taken = near(mapped[i+1],mapped[i+2],Math.hypot(...FURNITURE_SIZE[mapped[i]]));
    }
    const z = height(x,y);
    if (taken || !Number.isFinite(z) || ![-1,1].every(dx => [-1,1].every(dy =>
      Math.abs(height(x + dx*reach,y + dy*reach)-z) < .14))) continue;
    const cluster: FurnitureSpot[] = [{ kind:KIND.publicTable, x,y,z,angle }];
    for (const [direction,r,turn,occupied] of groups[group]) {
      const a = angle + direction*rad, cx = x + r*Math.cos(a), cy = y + r*Math.sin(a);
      // The chair faces local -Z (geographic north at zero heading).
      cluster.push({kind: occupied ? KIND.occupiedPublicChair : KIND.publicChair, x:cx, y:cy,
        z:height(cx,cy), angle:a + Math.PI/2 + turn*rad});
    }
    if (cluster.every(p => Number.isFinite(p.z))) out.push(...cluster);
  }
  return out;
}
