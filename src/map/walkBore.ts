import { walkBoreProfile, type TunnelWay } from '../ground.ts';
import type { Ramp } from '../terrain.ts';
import type { Bounds, Point2 } from './geo.ts';

type Read = (x: number, y: number) => number;

// The level mask ends where the survey stopped seeing the floor. In a
// cutting this can leave a strip of the steep bank between the mask and
// the footway. Follow a mapped through path out to its measured landing.
export function walkLanding(rings: Point2[][], walks: TunnelWay[], traffic: Point2[][], level: number,
  box: Bounds, floor: Read, ground: Read, ref: number) {
  if (rings.length !== 1 || rings[0].length !== 4) return;
  const ring = rings[0];
  const distance = (a: Point2, b: Point2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const [a, b, c, d] = distance(ring[0], ring[1]) > distance(ring[1], ring[2]) ? ring : ring.slice(1).concat([ring[0]]);
  const length = distance(a, b), width = distance(a, d);
  if (width < 1 || width > 8 || length < width || length > 64 ||
    ring.some(([x,y]) => Math.min(x-box[0],box[2]-x,y-box[1],box[3]-y) < .5)) return;
  const dx = (b[0]-a[0])/length, dy = (b[1]-a[1])/length;
  const offset = ([x,y]: Point2, s: number): Point2 => [x+dx*s,y+dy*s];
  const x = (a[0]+d[0])/2, y = (a[1]+d[1])/2;
  const walk = walks.find(w => {
    if (w.level !== level || w.pts.length < 2 ||
      w.pts.some(([u,v]) => Math.abs((u-x)*dy-(v-y)*dx) > width/4)) return false;
    const along = w.pts.map(([u,v]) => (u-x)*dx+(v-y)*dy);
    return Math.min(...along) <= length/4 && Math.max(...along) >= 3*length/4;
  });
  if (!walk) return;
  const centre = (s: number) => offset([x,y],s);
  // Only infer a missing passage when both ends are still fully under
  // cover. A lone low end can be a door into a building or a stairwell.
  // For a passage already open at both ends, repair only steps at least
  // half a metre high. Preserve the existing outline for ordinary kerbs.
  const cover = [0,length].map(s => ground(...centre(s))-floor(...centre(s)));
  if (!cover.every(h => h >= 2.7) &&
    (!cover.some(h => Math.abs(h) >= .5) || !walkBoreProfile(rings, walks, traffic, level, box, floor, ground))) return;
  const reach = (s: number, direction: number) => {
    const beyond = Math.max(...walk.pts.map(([u,v]) => direction*((u-x)*dx+(v-y)*dy-s)));
    const at = (t: number) => centre(s+direction*t);
    const gap = (t: number) => Math.abs(ground(...at(t))-floor(...at(t)));
    if (gap(0) < .25 && beyond < 0) return 0;
    // Allow half a collision cell either side of the lip. A match on
    // the face itself would still give a large step in one direction.
    let best = Infinity, reach = 0;
    for (let t = 0; t <= Math.min(6, Math.max(0,beyond)+2); t += .25) {
      if (t <= beyond) continue;
      const error = gap(t) + Math.abs(ground(...at(t-.25))-ground(...at(t+.25)));
      if (error < best) { best = error; reach = t; }
      if (best < .1) break;
    }
    return reach;
  };
  const before = reach(0,-1), after = reach(length,1);
  if (!before && !after) return;
  const extended = [[offset(a,-before), offset(b,after), offset(c,after), offset(d,-before)]];
  const profile = walkBoreProfile(extended, walks, traffic, level, box, floor, ground);
  if (!profile) return;
  const { sections, n } = profile;
  if ([sections[0],sections[n]].some(p => Math.abs(p.ground-p.h) > .6)) return;
  // Share the lining's cross sections with the collision sampler. Run
  // the terminal height past the end for cells straddling the cut.
  const pts: Ramp['pts'] = sections.map(({ at, h }, i) => {
    const end = i < n/2 ? 0 : n;
    const p = sections[end];
    const blend = Math.max(0,1-Math.abs(i-end)/3);
    return [...at(.5), h+(p.ground-p.h)*blend+ref];
  });
  pts.unshift([...centre(-before-.5),pts[0][2]]);
  pts.push([...centre(length+after+.5),pts.at(-1)![2]]);
  return { rings: extended, ramp: { pts, w: width+.5 }, profile };
}

// A mapped subway can pass under a bridge already modelled as a deck.
// Artificial cover below that deck sinks its floor twice. Reconnect only
// isolated, straight pedestrian passages, with a continuous low surface
// on each side and a measured overhead deck along most of the path.
export function viaductWalk(polys: Point2[][][], ways: TunnelWay[], box: Bounds, floor: Read, ground: Read,
  decks: { on: (x: number, y: number) => boolean; height: Read }[], ref: number) {
  if (ways.length !== 1 || ways[0].pts.length !== 2 || !decks.length || !polys.length) return;
  const [a,b] = ways[0].pts;
  const length = Math.hypot(b[0]-a[0], b[1]-a[1]);
  if (length < 10 || length > 64) return;
  const dx = (b[0]-a[0])/length, dy = (b[1]-a[1])/length;
  const at = (s: number, v = 0): Point2 => [a[0]+s*dx-v*dy,a[1]+s*dy+v*dx];
  // Every fragment must be centred on this walk. Reject junctions,
  // adjoining chambers or a second floor sharing the same level.
  let half = 0;
  for (const rings of polys) {
    if (rings.length !== 1 || rings[0].length !== 4) return;
    for (const [x,y] of rings[0]) {
      const along = (x-a[0])*dx+(y-a[1])*dy, side = Math.abs((y-a[1])*dx-(x-a[0])*dy);
      if (along < -length/4 || along > length*1.25 || side < 1 || side > 4 || (half && Math.abs(half-side) > .1)) return;
      half = side;
    }
  }
  const rings = [[at(0,-half),at(length,-half),at(length,half),at(0,half)]];
  if (rings[0].some(([x,y]) => Math.min(x-box[0],box[2]-x,y-box[1],box[3]-y) < 1)) return;
  const h0 = ground(...a), h1 = ground(...b);
  if (!Number.isFinite(h0+h1) || Math.abs(h1-h0) > .05*length) return;
  const n = Math.ceil(length);
  let under = 0, sunk = 0;
  const pts: Ramp['pts'] = [];
  for (let i=0; i<=n; i++) {
    const p = at(i*length/n), h = h0+(h1-h0)*i/n, g = ground(...p);
    const bridge = decks.some(d => d.on(...p) && d.height(...p)-h > 3);
    if (bridge) under++;
    if (floor(...p) < h-1.25) sunk++;
    if (!Number.isFinite(g) || g < h-1 || (!bridge && Math.abs(g-h) > 1 && g-h < 3)) return;
    if (Math.min(i,n-i) <= 2 && Math.abs(g-h) > .25) return;
    pts.push([...p,Math.min(h,g)+ref]);
  }
  if (under < .7*n || sunk < .7*n) return;
  // Mask cells straddling a boundary still need the fitted floor.
  pts.unshift([...at(-.5),h0+ref]);
  pts.push([...at(length+.5),h1+ref]);
  return { rings, ramp: { pts, w: 2*half+1 } };
}
