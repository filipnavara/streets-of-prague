import { segDist } from '../network.ts';
import type { Bounds, Point2, Polygons } from './geo.ts';

type Read = (x: number, y: number, side?: number | boolean) => number;
type Line = { pts: Point2[]; kind?: string; bridge?: boolean; tunnel?: boolean; level?: number };
export type Post = { x: number; y: number; z: number; half: number };
const distance = (a: Point2,b: Point2) => Math.hypot(a[0]-b[0],a[1]-b[1]);
const fade = (x: number) => x <= 0 ? 1 : x >= 1 ? 0 : 1-x*x*(3-2*x);

function chain(pts: Point2[]) {
  const d = [0];
  for (let i=1;i<pts.length;i++) d.push(d[i-1]+distance(pts[i-1],pts[i]));
  const length = d.at(-1)!;
  return {length, at(t: number): Point2 {
    const s = t*length;
    let i = 1;
    while (i+1 < pts.length && d[i] < s) i++;
    const f = (s-d[i-1])/(d[i]-d[i-1] || 1);
    return [pts[i-1][0]*(1-f)+pts[i][0]*f,pts[i-1][1]*(1-f)+pts[i][1]*f];
  }};
}

// Two through tracks share a formation. Follow its longitudinal curve
// instead of projecting the two rails independently onto a hillside.
// Require a consistent pair all the way through, excluding yards and forks.
export function railBed(lines: Line[], box: Bounds, read: Read, ref: number, roads: Line[] = []) {
  const tracks = lines.filter(e => e.kind === 'rail');
  if (tracks.length !== 2 || tracks.some(e => e.level || e.bridge || e.tunnel || e.pts.length < 2)) return;
  const [a,b] = tracks.map(e => e.pts);
  const c = distance(a[0],b[0]) < distance(a[0],b.at(-1)!) ? b : [...b].reverse();
  const edge = ([x,y]: Point2) => [x-box[0],y-box[1],box[2]-x,box[3]-y].findIndex(v => Math.abs(v)<.05);
  for (const i of [0,-1]) if (edge(a.at(i)!) < 0 || edge(a.at(i)!) !== edge(c.at(i)!)) return;
  const one = chain(a), two = chain(c);
  if (one.length < 45 || Math.abs(one.length-two.length)>12) return;
  const n = Math.ceil(one.length/2), posts: Post[] = [];
  let tilted = 0;
  for (let i=0;i<=n;i++) {
    const p = one.at(i/n), q = two.at(i/n), width = distance(p,q);
    if (width < 3 || width > 6.5) return;
    const h = read(...p), k = read(...q);
    if (!Number.isFinite(h+k) || Math.abs(h-k)>2.5) return;
    if (Math.abs(h-k)>.4) tilted++;
    posts.push({x:(p[0]+q[0])/2,y:(p[1]+q[1])/2,z:(h+k)/2+ref,half:width/2+1.6});
  }
  // Level crossings need flush panels and a break in the kerb even
  // where the surveyed bed already has little crossfall. Posts are
  // at most 2 m apart, so a crossing passes within 1 m of one.
  if (tilted < n/5 && !roads.some(e => !e.level && !e.bridge && !e.tunnel &&
    e.pts.some((q,i) => i && posts.some(p => segDist(p.x,p.y,e.pts[i-1],q) <= 1)))) return;
  // Extend the chord at each end while smoothing, so a tile edge
  // doesn't introduce a flat spot. Both neighbours keep the same end.
  const smooth = posts.map((p,i) => {
    let z = 0, sum = 0;
    for (let j=i-14;j<=i+14;j++) {
      const w = Math.exp(-((j-i)**2)/72);
      z += w*(j<0 ? 2*posts[0].z-posts[-j].z : j>n ? 2*posts[n].z-posts[2*n-j].z : posts[j].z);
      sum += w;
    }
    // Keep an unrelated ravine on the original carried-rail solver.
    const delta = z/sum-p.z;
    return {...p,z:p.z + delta*fade((Math.abs(delta)-.3)/.55)};
  });
  // Reject a sustained cliff, not a local bump the filter just removed.
  if (smooth.some((p,i) => i >= 5 &&
    Math.abs(p.z-smooth[i-5].z) > .08*5*one.length/n)) return;
  return smooth;
}

// End sections use distance along the tile edge. Projecting each tile's
// last tangent instead leaves a triangular opening beside the ballast.
export function railEnds(lines: Line[], box: Bounds, read: Read, ref: number) {
  const edges: Point2[][] = [[],[],[],[]];
  for (const line of lines) {
    if (line.kind !== 'rail' || line.level || line.bridge || line.tunnel || line.pts.length < 2) continue;
    for (const p of [line.pts[0],line.pts.at(-1)!]) {
      const [x,y] = p;
      const i = [x-box[0],y-box[1],box[2]-x,box[3]-y].findIndex(v => Math.abs(v)<.05);
      if (i>=0 && Math.max(Math.min(x-box[0],box[2]-x),Math.min(y-box[1],box[3]-y)) > 12) edges[i].push(p);
    }
  }
  return edges.flatMap((points,i) => {
    if (points.length !== 2) return [];
    const [a,b] = points, width = distance(a,b);
    const h = read(...a), k = read(...b);
    if (!(width>=3 && width<6.5 && Math.abs(h-k)>.4 && Math.abs(h-k)<2)) return [];
    return [{x:(a[0]+b[0])/2,y:(a[1]+b[1])/2,z:(h+k)/2+ref,half:width/2+2.2,vertical:i%2===0}];
  });
}

export function withRailBed(raw: Read, posts: Post[] | undefined, ref: number, ends: ReturnType<typeof railEnds> = [], box?: Bounds): Read {
  const formed = withFormation(raw,posts,ref);
  if (!ends.length && !posts) return raw;
  return (x,y,side) => {
    const h = formed(x,y,side);
    if (side) return h;
    for (const p of ends) {
      const dx = Math.abs(x-p.x), dy = Math.abs(y-p.y);
      const d = p.vertical ? dx : dy, t = p.vertical ? dy : dx;
      if (d>=5 || t>=13) continue;
      const base = raw(x,y,side);
      const z = base + (p.z-ref-base)*fade((t-p.half)/6)*fade((Math.abs(p.z-ref-base)-2)/1.5);
      return h+(z-h)*fade(d/5);
    }
    if (box && posts) {
      const edge = Math.min(x-box[0],y-box[1],box[2]-x,box[3]-y);
      if (edge < 5) return h+(raw(x,y,side)-h)*fade(edge/5);
    }
    return h;
  };
}

function withFormation(raw: Read, posts: Post[] | undefined, ref: number): Read {
  if (!posts) return raw;
  const cells = new Map<number,number[]>();
  const cell = (x: number) => Math.floor(x/12);
  for (let i=1;i<posts.length;i++) {
    const p = posts[i];
    for (let x=cell(p.x-14);x<=cell(p.x+14);x++) for(let y=cell(p.y-14);y<=cell(p.y+14);y++) {
      const key = x*65536+y;
      if (!cells.has(key)) cells.set(key,[]);
      cells.get(key)!.push(i);
    }
  }
  return (x,y,side) => {
    const h = raw(x,y,side), list = cells.get(cell(x)*65536+cell(y));
    if (!list || side) return h;
    let best = Infinity, z = 0, half = 0;
    for (const i of list) {
      const p = posts[i-1], q = posts[i], dx = q.x-p.x, dy = q.y-p.y;
      const t = Math.max(0,Math.min(1,((x-p.x)*dx+(y-p.y)*dy)/(dx*dx+dy*dy || 1)));
      const d = (x-p.x-dx*t)**2+(y-p.y-dy*t)**2;
      if (d >= best) continue;
      best = d;
      z = p.z + t*(q.z-p.z) - ref;
      half = p.half + t*(q.half-p.half);
    }
    return h + (z-h)*fade((Math.sqrt(best)-half)/7)*fade((Math.abs(z-h)-2)/1.5);
  };
}

// Keep the kerb depression out of the ballast at level crossings.
export function railFootprint(posts?: Post[]): Polygons {
  if (!posts?.length) return [];
  const side = (sign:number) => posts.map((p,i): Point2 => {
    const a = posts[Math.max(0,i-1)], b = posts[Math.min(posts.length-1,i+1)];
    const dx = b.x-a.x, dy = b.y-a.y, k = sign*p.half/(Math.hypot(dx,dy)||1);
    return [p.x-dy*k,p.y+dx*k];
  });
  return [[[...side(1),...side(-1).reverse()]]];
}
