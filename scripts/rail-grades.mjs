import platformData from '../src/map/railPlatforms.json' with { type: 'json' };
import { segDist } from '../src/network.ts';

// Fit the assembled railway before dividing the results back into tiles.
// Crossings in plan aren't connections. Only join ends, preferring exact
// matches where close parallel tracks cross a tile edge.
export function fitNetwork(rails, index, ref) {
  const tips = new Map(), cell = (x,y) => Math.floor(x/2)+','+Math.floor(y/2);
  const distance = (a,b) => Math.hypot(a[0]-b[0],a[1]-b[1]);
  const nodes = new Map(), seeds = new Set();
  for (const r of rails) {
    const {pts} = r;
    for (const i of [0,pts.length-1]) {
      const key = cell(...pts[i]);
      if (!tips.has(key)) tips.set(key,[]);
      tips.get(key).push({r,i,p:pts[i]});
    }
    for (let i=0;i<pts.length;i++) {
      const p=pts[i], q=pts[i-1];
      if (q && Math.abs(p[2]-q[2]) > .05*distance(p,q)+.45) {
        seeds.add(p);
        seeds.add(q);
      }
    }
  }
  for (const group of tips.values()) for (const end of group) {
    const {p} = end;
    const peers = [];
    for (let dx=-2;dx<=2;dx+=2) for (let dy=-2;dy<=2;dy+=2)
      for (const other of tips.get(cell(p[0]+dx,p[1]+dy)) ?? [])
        if (other !== end && distance(p,other.p) <= .6) peers.push(other);
    end.peers = peers;
    end.exact = peers.some(o=>distance(p,o.p)<=.05);
  }
  const adjacent = new Map();
  for (const group of tips.values()) for (const end of group) {
    const links = end.peers.filter(o=>!end.exact || !o.exact || distance(end.p,o.p)<=.05);
    adjacent.set(end.p,links.map(o=>o.p));
    if (links.some(o=>Math.abs(o.p[2]-end.p[2])>.45)) seeds.add(end.p);
  }
  // Restrict the solve to the vicinity of a step. Keep real surfaces
  // as lower bounds, but allow a synthetic carried span to come down
  // towards its terrain. Pin the far ends to the unmodified profile.
  const owner = new Map();
  for (const {pts} of rails) for (let i=0;i<pts.length;i++) owner.set(pts[i],{pts,i});
  const queue = [...seeds];
  for (let k=0;k<queue.length;k++) {
    const p = queue[k];
    if (nodes.has(p)) continue;
    const n = {points:[p], edges:[], floor:-Infinity, h:-Infinity, depth:seeds.has(p)?0:Infinity};
    for (const q of n.points) {
      nodes.set(q,n);
      n.h = Math.max(n.h,q[2]);
      n.floor = Math.max(n.floor,q[3] ?? q[2]);
      for (const other of adjacent.get(q) ?? []) if (!n.points.includes(other)) n.points.push(other);
      const {pts,i} = owner.get(q);
      for (const b of [pts[i-1],pts[i+1]]) if (b) {
        n.edges.push({p:b,d:Math.max(.05,distance(q,b))});
        const peer = nodes.get(b);
        if (peer) n.depth = Math.min(n.depth,peer.depth+1);
      }
    }
    if (n.depth<90) for (const e of n.edges) queue.push(e.p);
  }
  const active = [...new Set(nodes.values())];
  for (const n of active) for (const e of n.edges) e.to = nodes.get(e.p);
  // Relax to a common tangent on each side, weighted by sample spacing.
  // Never extrapolate an unconstrained slope past a dead end.
  for (let i=0;i<500;i++) for (const n of active) {
    if (n.depth>=90) continue;
    if (n.edges.length===1 && n.depth===0 && n.points[0][3]===undefined) {
      // The ground can fall into a pit immediately before a terminal.
      // Carry the adjacent rail only to the last sample, never past it.
      const {to,d} = n.edges[0];
      n.h = Math.max(n.floor, to.h - .05*d);
    }
    if (n.edges.length<2) continue;
    let sum=0, weight=0;
    for (const {to,d} of n.edges) {
      sum += to.h/d;
      weight += 1/d;
    }
    n.h = Math.max(n.floor,sum/weight);
  }
  const tiles = {};
  const height = p => nodes.get(p)?.h ?? p[2];
  const changed = p => Math.abs(height(p)-p[2])>.005;
  for (const {tile,pts,level} of rails) {
    for (let i=0;i<pts.length;i++) {
      if (!changed(pts[i])) continue;
      const start = Math.max(0,i-1);
      while (i<pts.length && changed(pts[i])) i++;
      const run = pts.slice(start,i+1).map(p=>[p[0],p[1],height(p)+ref].map(n=>+n.toFixed(3)));
      (tiles[tile] ??= []).push([level,simplify(run)]);
    }
  }
  // Check against the uncut axes too. A missing tile, a turnout on a
  // through way and a tunnel portal must never create a buffer stop.
  const ends = new Map(), key = p => p[0]+','+p[1];
  const axes = index.rails.filter(r=>r.kind==='rail');
  for (const {pts} of axes) {
    pts.forEach((p,i) => ends.set(key(p),(ends.get(key(p)) ?? 0)+(i>0)+(i<pts.length-1)));
  }
  const stops = {}, [ox,oy] = index.origin;
  const transfers = index.origin.every((v,i)=>v===platformData.origin[i]) ? platformData.transfers : [];
  for (const group of tips.values()) for (const {p,r,i,peers} of group) {
    if (peers.length || r.level<0 || ends.get(key(p))!==1) continue;
    const [x,y] = p, q = r.pts[i ? i-1 : 1];
    if (Math.min(x+ox,y+oy,index.size[0]-x-ox,index.size[1]-y-oy)<2 || distance(p,q)<.01) continue;
    if (transfers.some(([a,b,c,d])=>x>=a-2 && x<=c+2 && y>=b-2 && y<=d+2)) continue;
    const angle = Math.atan2(q[1]-y,q[0]-x);
    // A block projects 1.23 m either side of the axis. Keep the beam
    // out of neighbouring tracks and gaps in a through way.
    const u=x+.8*Math.cos(angle), v=y+.8*Math.sin(angle);
    const fouls = axes.some(({pts}) => {
      if (key(pts[0])===key(p) || key(pts.at(-1))===key(p)) return false;
      return pts.some((a,i)=>i && segDist(u,v,pts[i-1],a)<2.5);
    });
    if (fouls) continue;
    if (Number.isFinite(height(p))) (stops[r.tile] ??= []).push([x,y,+angle.toFixed(5),+(height(p)+ref).toFixed(3)]);
  }
  return {built:index.built,origin:index.origin,tile:index.tile,tiles,stops};
}

// Keep bends in plan and changes of grade to within a centimetre.
function simplify(points) {
  const a=points[0], b=points.at(-1), d=b.map((v,i)=>v-a[i]);
  const length2 = d.reduce((s,v)=>s+v*v,0);
  let split=0, worst=.01;
  for (let i=1;i<points.length-1;i++) {
    const v=points[i].map((x,j)=>x-a[j]);
    const f=Math.min(1,Math.max(0,v.reduce((s,x,j)=>s+x*d[j],0)/(length2||1)));
    const err=Math.hypot(...v.map((x,j)=>x-f*d[j]));
    if (err>worst) { worst=err; split=i; }
  }
  return split ? [...simplify(points.slice(0,split+1)).slice(0,-1),...simplify(points.slice(split))] : [a,b];
}
