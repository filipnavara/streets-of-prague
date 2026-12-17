import type { Car } from './car.ts';
import type { MissionWorld, Spot } from './missions.ts';
import { segDist } from './network.ts';
import { parkingClearance } from './parkingClearance.ts';
import { posts } from './posts.ts';
import type { TileWorld } from './tiles.ts';
import type { TramHaltPoint } from './tramStopPaint.ts';

// A stop pole marks the front of a tram. Keep the whole boarding strip
// clear behind it, including stops where passengers cross the traffic lane.
export function atTramStop(x: number, y: number, halt: TramHaltPoint) {
  const dx = x-halt.x, dy = y-halt.y;
  const c = Math.cos(halt.ang), s = Math.sin(halt.ang);
  const along = dx*c + dy*s;
  return along >= -55 && along <= 8 && Math.abs(dx*s-dy*c) <= 10;
}

// Use the same mapped parallel bays and kerb rows as the city's parked cars.
// Work from the loaded tiles, never from the position of a tram currently in service.
export function parkAtKerb(w: MissionWorld, world: TileWorld, halts: TramHaltPoint[], car: Car, at: Spot, tileCars: Set<Car>, radius: number) {
  const {x,y} = at;
  const keys = world.around(x,y,radius+40);
  const edges = keys.flatMap(k => world.driveBy.get(k) ?? []);
  const tiles = keys.flatMap(k => world.loaded.get(k) ?? []);
  const stops = halts.filter(h => Math.hypot(h.x-x,h.y-y) < radius+65);
  const rails = tiles.flatMap(tile => tile.source.t.rails);
  // Check lane geometry once per block as the search expands. Include
  // approaches to nearby junctions and long lanes crossing the block.
  const blocks = new Map<string, ReturnType<typeof parkingClearance>>();
  function forBlock(x: number, y: number) {
    const a = Math.floor(x/48)*48, b = Math.floor(y/48)*48, key = a+','+b;
    const cached = blocks.get(key);
    if (cached) return cached;
    const nearby = edges.filter(e => e.path.pts.some(([u,v],i,pts) => {
      if (!i) return false;
      const [m,n] = pts[i-1];
      return Math.max(u,m) >= a-30 && Math.min(u,m) <= a+78 && Math.max(v,n) >= b-30 && Math.min(v,n) <= b+78;
    }));
    const clear = parkingClearance(nearby,[a-4,b-4,a+52,b+52]);
    blocks.set(key,clear);
    return clear;
  }
  const spaces = tiles.flatMap(tile => tile.kerbSpaces)
    .filter(p => Math.hypot(p.x-x,p.y-y) <= radius && Math.hypot(p.x-w.me().x,p.y-w.me().y) > 7)
    .sort((a,b) => Math.hypot(a.x-x,a.y-y)-Math.hypot(b.x-x,b.y-y));
  for (const p of spaces) {
    if (stops.some(h => atTramStop(p.x,p.y,h))) continue;
    if (w.traffic().some(a => Math.hypot(a.car.x-p.x,a.car.y-p.y) < (a.car.spec.L+car.spec.L)/2)) continue;
    car.x = p.x; car.y = p.y; car.h = p.h;
    const circles = car.circles();
    // Test the actual footprint so a neighbouring car doesn't rule out a
    // usable space. Only replace the original map car in this exact bay.
    const blockers = w.parked(p.x,p.y,10).filter(other => other.circles().some(([u,v]) =>
      circles.some(([a,b]) => Math.hypot(u-a,v-b) < other.r+car.r+.35)));
    const occupant = blockers[0];
    if (occupant && (blockers.length > 1 || !tileCars.has(occupant) || !occupant.settled ||
        occupant.damage || occupant.level || occupant.mode !== 'loose' ||
        Math.hypot(occupant.x-p.x,occupant.y-p.y) > .25)) continue;
    const clear = forBlock(p.x,p.y);
    if (circles.some(([cx,cy]) => !clear(cx,cy,car.r)) || posts.touches(car)) continue;
    const outline = car.worldOutline();
    if (outline.some(([cx,cy]) => !w.free(cx,cy) || world.noParking?.(cx,cy) || stops.some(h => atTramStop(cx,cy,h)))) continue;
    if (rails.some(r => r.pts.some((b,i) => i>0 &&
      circles.some(([cx,cy]) => segDist(cx,cy,r.pts[i-1],b) < car.r+1.65)))) continue;
    // Leave room to approach the driver's door on foot.
    if (!w.free(p.x-Math.sin(p.h)*1.6,p.y+Math.cos(p.h)*1.6)) continue;
    if (occupant) {
      w.removeCar(occupant);
      tileCars.delete(occupant);
    }
    car.level = 0;
    return true;
  }
  return false;
}
