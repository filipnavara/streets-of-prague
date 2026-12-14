import type { Bounds, Point2, Polygons } from './geo.ts';
import { onPolygons } from './geo.ts';

export interface Platforms { seats: [number, number, number][]; tops: Polygons; edges: Point2[][]; warning: Point2[][] }
export const HEAD = .16, PLATFORM = HEAD + .55;
export const TIE_SPACING = .6;
type Height = (x: number, y: number, side?: number | boolean) => number;

// Suppress local pits in the paving without sampling another tile's terrain
// or letting an adjacent cutting pull the platform down. Fade at seams.
export function platformGrade(ground: Height, [west,south,east,north]: Bounds): Height {
  return (x,y) => {
    const z = ground(x,y);
    const d = Math.min(2,x-west,east-x,y-south,north-y);
    if (d < .01) return z;
    let sum = 0;
    for (const h of [ground(x-d,y),ground(x+d,y),ground(x,y-d),ground(x,y+d)]) {
      if (Math.abs(h-z) < .6) sum += h-z;
    }
    return z + sum/6;
  };
}

export function platformFloor(data: Platforms, ground: Height, box: Bounds): Height {
  const inside = onPolygons(data.tops), grade = platformGrade(ground,box);
  return (x,y,side) => !side && inside(x,y) ? grade(x,y) + PLATFORM : ground(x,y,side);
}

type Path = { pts: Point2[]; distance: number[]; normals: Point2[]; length: number; ends: End[] };
type End = { path: Path; reverse: boolean; direction: Point2; peer?: End; branch?: boolean };
const dot = (a: Point2, b: Point2) => a[0]*b[0] + a[1]*b[1];
const unit = (x: number, y: number): Point2 => {
  const length = Math.hypot(x, y) || 1;
  return [x/length, y/length];
};
const left = ([x, y]: Point2): Point2 => [-y, x];

function sample(end: End, d: number): Point2 {
  const { pts, distance, length } = end.path;
  const s = end.reverse ? length - d : d;
  let i = end.reverse ? pts.length - 1 : 1;
  if (end.reverse) while (i > 1 && distance[i-1] > s) i--;
  else while (i < pts.length - 1 && distance[i] < s) i++;
  const f = (s - distance[i-1]) / (distance[i] - distance[i-1]);
  const a = pts[i-1], b = pts[i];
  return [a[0]+f*(b[0]-a[0]), a[1]+f*(b[1]-a[1])];
}

// Connectivity, common switch sections and through timbers follow Semmering's
// turnouts.js. Work in map metres, independently for each surface and level.
export function trackLayout(lines: Point2[][]) {
  const nodes = new Map<string, End[]>(), paths: Path[] = [], guards: Point2[][] = [];
  for (const line of lines) {
    const pts = line.filter(([x,y], i) => !i || x !== line[i-1][0] || y !== line[i-1][1]);
    if (pts.length < 2) continue;
    const distance = [0], normals: Point2[] = [], last = pts.length-1;
    for (let i=0; i<=last; i++) {
      const a = pts[Math.max(0,i-1)], b = pts[Math.min(last,i+1)];
      if (i) distance.push(distance[i-1] + Math.hypot(pts[i][0]-a[0], pts[i][1]-a[1]));
      normals.push(left(unit(b[0]-a[0], b[1]-a[1])));
    }
    const path: Path = { pts, normals, distance, length: distance[last], ends: [] };
    paths.push(path);
    for (const reverse of [false,true]) {
      const p = pts[reverse ? last : 0], q = pts[reverse ? last-1 : 1];
      const key = Math.round(p[0]*100) + ',' + Math.round(p[1]*100);
      const end = { path, reverse, direction: unit(q[0]-p[0],q[1]-p[1]) };
      path.ends.push(end);
      const node = nodes.get(key);
      if (node) node.push(end); else nodes.set(key,[end]);
    }
  }
  for (const node of nodes.values()) {
    // At a diamond each leg shares a tangent only with its opposite.
    for (const e of node) {
      const opposite = node.filter(o => dot(e.direction,o.direction) < -.94);
      if (!opposite.length) continue;
      const through = opposite.reduce((a,b) => dot(e.direction,a.direction) < dot(e.direction,b.direction) ? a : b);
      const sign = e.reverse ? -1 : 1;
      e.path.normals[e.reverse ? e.path.pts.length-1 : 0] = left(unit(
        sign*(e.direction[0]-through.direction[0]), sign*(e.direction[1]-through.direction[1])));
    }
    if (node.length !== 3) continue;
    const forks = node.filter(e => node.some(o => o !== e && dot(e.direction,o.direction) > .94));
    if (forks.length !== 2) continue;
    const stem = node.find(e => !forks.includes(e))!;
    if (forks.some(e => dot(stem.direction,e.direction) > -.94)) continue;
    const [main, branch] = forks.sort((a,b) => dot(a.direction,stem.direction)-dot(b.direction,stem.direction));
    branch.branch = true;
    main.peer = branch;
    branch.peer = main;
    for (const e of forks) e.path.normals[e.reverse ? e.path.pts.length-1 : 0] =
      left(e.reverse ? stem.direction : [-stem.direction[0],-stem.direction[1]]);
    stem.path.normals[stem.reverse ? stem.path.pts.length-1 : 0] =
      left(stem.reverse ? [-stem.direction[0],-stem.direction[1]] : stem.direction);
    const limit = Math.min(42,main.path.length,branch.path.length);
    for (let s=.5; s<=limit; s+=.5) {
      const a = sample(main,s), b = sample(branch,s);
      const gap = dot([b[0]-a[0],b[1]-a[1]],left(main.direction));
      if (Math.abs(gap) < 1.51) continue;
      for (const e of forks) {
        const n = left(e.direction);
        guards.push([-2.3,-1.6,1.6,2.3].map(d => {
          const p = sample(e,Math.max(0,Math.min(e.path.length,s+d)));
          const off = (e.branch ? 1 : -1)*Math.sign(gap)*(Math.abs(d)>2 ? .51 : .62);
          return [p[0]+off*n[0],p[1]+off*n[1]];
        }));
      }
      break;
    }
  }
  return { paths, guards };
}

export function tieSpan(path: Path, s: number, x: number, y: number, nx: number, ny: number) {
  let lo = -1.26, hi = 1.26;
  for (const end of path.ends) {
    const d = end.reverse ? path.length-s : s;
    if (!end.peer || d > 42 || d > end.peer.path.length) continue;
    const p = sample(end.peer,d), offset = (p[0]-x)*nx + (p[1]-y)*ny;
    if (Math.abs(offset)>2.55) continue;
    if (end.branch) return null;
    lo += Math.min(offset,0);
    hi += Math.max(offset,0);
  }
  return [lo,hi];
}

// Older surveys sometimes jump between parallel axes along a single way.
// Detect a short diagonal flanked by parallel tangents and ease it across
// the available straight approach. Input is sampled at most every 2 m and
// ends at every switch, deck cut and tile seam.
export function easeRailJog(pts: Point2[]) {
  const out = pts.slice(), distances = [0], dirs: Point2[] = [];
  for (let i=1; i<pts.length; i++) {
    const x = pts[i][0]-pts[i-1][0], y = pts[i][1]-pts[i-1][1];
    dirs.push(unit(x,y));
    distances.push(distances[i-1]+Math.hypot(x,y));
  }
  for (let i=1; i<dirs.length-1; i++) {
    const before = dirs[i-1], diagonal = dirs[i];
    if (dot(before,diagonal) > .94 || dot(before,diagonal) < .6) continue;
    let j = i+1;
    while (j < dirs.length && dot(diagonal,dirs[j]) > .995) j++;
    if (j === dirs.length || dot(before,dirs[j]) < .997) continue;
    const length = distances[j]-distances[i];
    const offset = Math.abs(dot(left(before),diagonal))*length;
    if (length > 13 || offset < 1.5 || offset > 6) continue;
    let a = i, b = j;
    while (a>1 && distances[i]-distances[a]<23 && dot(before,dirs[a-1]) > .996) a--;
    while (b<dirs.length-1 && distances[b]-distances[j]<23 && dot(dirs[j],dirs[b]) > .996) b++;
    const span = distances[b]-distances[a];
    if (span < 7*offset || a===i || b===j) continue;
    for (let k=a+1; k<b; k++) {
      const t = (distances[k]-distances[a])/span, f = t*t*(3-2*t);
      const coord = (m: number) => pts[a][m]*(1-f)+pts[b][m]*f
        + span*t*(1-t)*((1-t)*dirs[a][m]-t*dirs[b-1][m]);
      out[k] = [coord(0),coord(1)];
    }
    i = b;
  }
  return out;
}
