import type { Point2 } from './map/geo.ts';
import type { DriveEdge, DriveGraph } from './network.ts';
import type { Traffic } from './traffic.ts';
import type { Car } from './car.ts';

export class RaceStraight {
  readonly length: number;
  readonly angle: number;
  readonly cos: number;
  readonly sin: number;
  constructor(readonly road: string, readonly a: Point2, readonly b: Point2, readonly width: number) {
    this.length = Math.hypot(b[0]-a[0], b[1]-a[1]);
    this.angle = Math.atan2(b[1]-a[1], b[0]-a[0]);
    this.cos = Math.cos(this.angle);
    this.sin = Math.sin(this.angle);
  }
  point(m: number, side = 0): Point2 {
    return [this.a[0]+m*this.cos-side*this.sin, this.a[1]+m*this.sin+side*this.cos];
  }
  distance(x: number, y: number) {
    const dx = x-this.a[0], dy = y-this.a[1];
    const m = Math.max(0, Math.min(this.length, dx*this.cos+dy*this.sin));
    return Math.hypot(dx-m*this.cos, dy-m*this.sin);
  }
}

// A temporary overlay, including streets streamed in after the start.
// Never edit the tiles or turn restrictions shared by other road users.
export class StreetEvent {
  active = false;
  private cache = new WeakMap<DriveEdge, boolean>();
  constructor(readonly course: RaceStraight[], private graph: DriveGraph, private traffic: Traffic) {}
  closed = (e: DriveEdge) => {
    const known = this.cache.get(e);
    if (known !== undefined) return known;
    const closed = !e.bridge && !e.tunnel && this.course.some(s => s.road === e.name &&
      e.pts.some(([x,y],i) => {
        if (s.distance(x,y)<s.width+3) return true;
        if (!i) return false;
        const [u,v] = e.pts[i-1];
        return s.distance((x+u)/2,(y+v)/2)<s.width+3;
      }));
    this.cache.set(e,closed);
    return closed;
  };
  set(active: boolean) {
    if (this.active === active) return;
    this.active = active;
    this.graph.closed = active ? this.closed : undefined;
    if (!active) return;
    for (const agent of [...this.traffic.agents]) {
      if (this.closed(agent.route.head)) this.traffic.release(agent);
      else if (agent.route.legs.some(l => l.edge && this.closed(l.edge))) agent.route.follow(null);
    }
  }
  // Collision against the fenced strip. Keep the pavement open to walkers.
  block(c: Car, beforeX: number, beforeY: number) {
    if (!this.active || c.level) return false;
    for (const s of this.course) {
      const d = s.distance(c.x,c.y);
      if (d >= s.width/2 + c.spec.W/2 + .65 || d >= s.distance(beforeX,beforeY)) continue;
      c.x = beforeX; c.y = beforeY;
      c.vx = c.vy = c.w = 0;
      return true;
    }
    return false;
  }
}
