import { heightSampler, type Ramp } from '../terrain.ts';
import { intersection, union } from 'polyclip-ts';
import type { Bounds, Point2, Polygons } from './geo.ts';
import { onPolygons } from './geo.ts';

type Way = { kerb?: [number | null, number | null]; pts: Point2[]; width?: number; bridge?: boolean; tunnel?: boolean; level?: number; oneway?: boolean; hw?: string };
type Deck = { ramps?: Ramp[]; level?: number; kind: string; polys?: Polygons; deckSurface?: unknown };

// A diagonal crossing sometimes ends at the centreline node instead of
// the far kerb. Keep both carriageways on the slab through the overlap.
// This runs before the level masks are built, for physics and rendering.
export function dividedSlabs(ways: Way[], decks: Deck[], box: Bounds, levels: Float32Array[], ref: number, read: (x: number,y: number) => number, caps: Ramp[] = []) {
  const joints: Joint[] = [];
  const [x0, y0, x1, y1] = box;
  for (const deck of decks) {
    if (deck.kind !== 'bridge' || !deck.polys?.length || deck.deckSurface) continue;
    const spans = ways.filter(e => e.bridge && e.level === deck.level && e.oneway &&
      (e.hw === 'trunk' || e.hw === 'motorway') && (e.width ?? 0) >= 7 && e.pts.length === 2);
    const hm = levels[decks.indexOf(deck)];
    if (!hm) continue;
    const n = Math.sqrt(hm.length), height = heightSampler(hm, box, n, (x1-x0)/(n-1));
    const offset = deck.ramps?.length ?? 0;
    const strips: Polygons = [], on = onPolygons(deck.polys);
    // The adjoining tile may own only a triangular corner of the span.
    // Require a divided road ending on that edge and a drop under its
    // outside lane before completing the crossing on the approach side.
    if (!spans.length && deck.polys.length === 1 && deck.polys[0][0].length === 3) {
      const corners = deck.polys[0][0];
      for (const e of ways) {
        if (e.bridge || e.level || !e.oneway || !e.width || e.width < 7 ||
          (e.hw !== 'trunk' && e.hw !== 'motorway') || e.pts.length < 2) continue;
        const [[x,y],[a,b]] = e.pts.slice(-2).reverse(), len = Math.hypot(a-x,b-y);
        if (len < 16 || Math.abs(Math.min(x-x0,y-y0,x1-x,y1-y)) > .1 ||
          !corners.every(([u,v]) => Math.hypot(u-x,v-y) < 14) ||
          !corners.some(([u,v]) => Math.hypot(u-x,v-y) < .15)) continue;
        const dx = (a-x)/len, dy = (b-y)/len;
        const at = (s: number,t: number): Point2 => [x+dx*s-dy*t,y+dy*s+dx*t];
        const left = Math.min(e.width*.8,e.kerb?.[0] ?? e.width/2);
        const right = Math.min(e.width/2,e.kerb?.[1] ?? e.width/2);
        const tip = height(x,y), z = read(...at(14,0)), slope = (read(...at(19,0))-z)/5;
        if (!(Math.abs(tip-z)<1 && Math.abs(slope)<.09 && read(...at(2,left*.7))<tip-3)) continue;
        const pts: Ramp['pts'] = [[...at(-2,0),tip+ref],[...at(1.3,0),tip+ref],[...at(14,0),z+ref],[...at(16,0),z+ref+2*slope]];
        (deck.ramps ??= []).push({w:2*left+2,pts});
        strips.push([[at(-2,-right),at(14,-right),at(14,left),at(-2,left)]]);
        const [cx,cy] = at(14,0);
        joints.push({x:cx,y:cy,dx,dy,z:z+ref,slope,left,right,stub:deck.level});
      }
    }
    for (const e of spans) {
      const [[x, y], [u, v]] = e.pts, length = Math.hypot(u - x, v - y);
      if (length < 8 || length > 45 || !on((x + u) / 2, (y + v) / 2)) continue;
      const dx = (u - x) / length, dy = (v - y) / length, half = e.width! / 2 + .75;
      if (!spans.some(w => {
        const [[a, b], [c, d]] = w.pts;
        const cross = Math.abs((a - x) * dy - (b - y) * dx);
        return (c - a) * dx + (d - b) * dy < -.94 * Math.hypot(c - a, d - b) &&
          cross > half && cross < half * 3 && Math.hypot(a - u, b - v) < 30;
      })) continue;
      const at = (s: number, t: number): Point2 => [x + dx * s - dy * t, y + dy * s + dx * t];
      const right = Math.max(half, Math.min(half * 2, (e.kerb?.[0] ?? 0) - .35));
      const extent = (end: number, sign: number) => {
        const [a, b] = at(end, 0);
        const joins = ways.some(w => !w.bridge && !w.tunnel && !w.level && w.hw === e.hw &&
          w.pts.some(([c, d]) => Math.hypot(a - c, b - d) < .1));
        if (!joins) return end;
        let s = 0;
        for (let i = 1; i <= 12; i++) {
          if ([-right, -half, 0, half].some(t => on(...at(end + sign * i, t)))) s = i;
        }
        return end + sign * (s + 3);
      };
      const a = extent(0, -1), b = extent(length, 1);
      const start = height(...at(1,0)), end = height(...at(length-1,0));
      if (!(Math.abs(end-start) < length*.1)) continue;
      const grade = (end-start)/(length-2);
      const anchor = (s: number): [number, number, number] =>
        [...at(s,0), ref + start + grade * (s-1)];
      const pts = [anchor(a-1),anchor(1),anchor(length-1),anchor(b+1)];
      for (const [s,sign,i] of [[a,-1,0],[b,1,3]]) {
        const [cx,cy] = at(s,0), edge = Math.min(cx-x0,cy-y0,x1-cx,y1-cy);
        if (edge < 1.5) continue;
        const z = read(cx,cy), reach = Math.min(5,edge-.3), approach = read(...at(s+sign*reach,0));
        if (!(Math.abs(z + ref - anchor(s)[2]) < 1.5 && Math.abs(approach-z) < .7)) continue;
        const slope = (approach-z)/reach;
        pts[i][2] = z + slope + ref;
        joints.push({x:cx,y:cy,dx:dx*sign,dy:dy*sign,z:z+ref,slope,left:sign>0?half:right,right:sign>0?right:half});
      }
      // The neighbour has the same sample at the clipped node but
      // follows a different tangent. Hold it across the skew cut.
      if (Math.min(x-x0,y-y0,x1-x,y1-y)<.1) {
        const tip = height(x,y)+ref;
        if (Number.isFinite(tip)) {
          pts[0][2] = pts[1][2] = tip;
          pts[1] = [...at(1.3,0),tip];
        }
      }
      (deck.ramps ??= []).push({w:2*right+1, pts});
      strips.push([[at(a, -right), at(b, -right), at(b, half), at(a, half)]]);
    }
    if (!strips.length) continue;
    caps.push(...deck.ramps!.slice(offset));
    const clip: Point2[][] = [[[x0,y0],[x1,y0],[x1,y1],[x0,y1]]];
    const polys = union(deck.polys, intersection(strips, clip)) as Polygons;
    deck.polys = polys.map(poly => poly.map(r => r.slice(0, -1)));
  }
  return joints;
}

export interface Joint {
  x: number; y: number; dx: number; dy: number; left: number; right: number; z: number; slope: number; stub?: number;
}
const ease = (v: number) => v <= 0 ? 0 : v >= 1 ? 1 : v*v*(3-2*v);

export function jointHeight(joints: Joint[], box: Bounds, x: number, y: number, h: number, ref: number) {
  for (const j of joints) {
    const d = (x-j.x)*j.dx+(y-j.y)*j.dy, t = (y-j.y)*j.dx-(x-j.x)*j.dy;
    const outside = Math.max(t-j.left,-t-j.right);
    if (outside >= 2 || d <= -16 || d >= 10) continue;
    // Keep the hill from protruding through the deck. Never raise
    // the lower crossing street to repair an upper verge.
    const target = j.z-ref+j.slope*d;
    const edge = Math.min(x-box[0],y-box[1],box[2]-x,box[3]-y);
    if (d < -1 && h > target && h < target+2)
      return h+(target-h)*ease(edge/2)*ease((2-outside)/2)*ease((d+16)/7);
    if (d < -3) continue;
    const w = ease(edge/2)*ease((2-outside)/2)*ease((10-d)/7)*ease((d+3)/1.5);
    return h + w*(j.z-ref+j.slope*d-h);
  }
  return h;
}

export function jointAprons(joints: Joint[], [x0,y0,x1,y1]: Bounds, ways: Way[] = []): Polygons {
  if (!joints.length) return [];
  const aprons = joints.map(j => {
    const at = (s: number, t: number): Point2 =>
      [j.x + j.dx*s - j.dy*t, j.y + j.dy*s + j.dx*t];
    return [[at(-2,-j.right), at(6,-j.right), at(6,j.left), at(-2,j.left)]];
  });
  // A clipped span can leave a triangular bite in the opposite
  // approach one tile before its own abutment. Restore just that lane.
  for (const j of joints) if (j.stub) for (const w of ways) {
    if (!w.oneway || w.level || w.bridge || w.tunnel || !w.width || w.width<7 ||
        (w.hw !== 'trunk' && w.hw !== 'motorway')) continue;
    for (let i=1;i<w.pts.length;i++) {
      const [x,y] = w.pts[i-1], [u,v] = w.pts[i];
      const len = Math.hypot(u-x,v-y);
      if (len < .1) continue;
      const dx = (u-x)/len, dy = (v-y)/len;
      const cross = (j.y-y)*dx-(j.x-x)*dy;
      if (dx*j.dx+dy*j.dy < .96 || cross < w.width*.8 || cross > w.width*2) continue;
      const s = (j.x-x)*dx+(j.y-y)*dy;
      const a = Math.max(0,s-20), b = Math.min(len,s);
      if (a>=b) continue;
      const at = (d:number,t:number): Point2 => [x+d*dx-t*dy,y+d*dy+t*dx];
      const half = Math.min(5,w.width/2);
      aprons.push([[at(a,-half),at(b,-half),at(b,half),at(a,half)]]);
    }
  }
  return intersection(aprons, [[[x0,y0],[x1,y0],[x1,y1],[x0,y1]]]).map(p => p.map(r => r.slice(0,-1))) as Polygons;
}

// A clipped tram track on a surveyed deck ends at the edge of the
// street. Use its approach and the inner deck to check for a sag at
// that edge. Keep the stream below and the shared tile edge unchanged.
export interface TramJoint { x: number; y: number; z: number }
export function tramJoints(tracks: {level: number; pts: Point2[]; cut?: boolean}[], decks: Deck[],
  box: Bounds, levels: Float32Array[], ref: number, read: (x: number,y: number) => number) {
  const tips: TramJoint[] = [];
  const byDeck = new Map<number, TramJoint[]>();
  const edge = (x: number,y: number) => Math.min(x-box[0],y-box[1],box[2]-x,box[3]-y);
  for (const track of tracks) {
    if (!track.cut || track.pts.length < 3) continue;
    const k = decks.findIndex(d => d.level === track.level && d.deckSurface);
    if (!levels[k]) continue;
    const n = Math.sqrt(levels[k].length), step = (box[2]-box[0])/(n-1);
    const height = heightSampler(levels[k],box,n,step);
    for (const reverse of [false,true]) {
      const [[x,y],[a,b]] = reverse ? [...track.pts].reverse() : track.pts;
      const len = Math.hypot(x-a,y-b);
      if (edge(x,y) < 5 || len < .1) continue;
      const dx = (x-a)/len, dy = (y-b)/len;
      const at = (d: number) => read(x+dx*d,y+dy*d);
      const inner = height(x-dx*6,y-dy*6), outer = at(5);
      if (!(Math.abs(inner-outer) < .4 && Math.abs(outer-at(8)) < .35 && Math.abs(read(x,y)-outer) < 1.2 &&
        outer-height(x,y) > .22 && outer-height(x,y) < 1)) continue;
      const tip = {x,y,z:(inner+outer)/2+ref};
      tips.push(tip);
      if (!byDeck.has(k)) byDeck.set(k,[]);
      byDeck.get(k)!.push(tip);
    }
  }
  // Measure every end on the original survey. Overlapping repairs use
  // a weighted height so the order of the tracks cannot change the deck.
  for (const [k, ends] of byDeck) {
    const n = Math.sqrt(levels[k].length), step = (box[2]-box[0])/(n-1);
    for (let i=0; i<levels[k].length; i++) {
      const x = box[0]+(i%n)*step, y = box[1]+Math.floor(i/n)*step;
      let total = 0, sum = 0, peak = 0;
      for (const p of ends) {
        const d = Math.hypot(x-p.x,y-p.y), delta = p.z-ref-levels[k][i];
        if (d >= 10 || !(Math.abs(delta)<1)) continue;
        const w = ease((10-d)/6);
        total += w;
        sum += w*delta;
        peak = Math.max(peak,w);
      }
      if (total) levels[k][i] += peak*sum/total*ease(edge(x,y)/4);
    }
  }
  return tips;
}
export function tramJointHeight(tips: TramJoint[], box: Bounds, x: number, y: number, h: number, ref: number) {
  let total = 0, sum = 0, peak = 0;
  for (const p of tips) {
    const d = Math.hypot(p.x-x,p.y-y), delta = p.z-ref-h;
    if (d >= 13 || Math.abs(delta) >= 1.6) continue;
    const w = ease((13-d)/7)*ease((1.6-Math.abs(delta))/.75);
    total += w;
    sum += w*delta;
    peak = Math.max(peak,w);
  }
  return total ? h + peak*sum/total*ease(Math.min(x-box[0],y-box[1],box[2]-x,box[3]-y)/4) : h;
}
