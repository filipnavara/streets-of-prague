// A continuous height function can be correct while the triangles built from
// it span a retaining wall. Ray-test the actual stone and base meshes. This
// includes the depth-only mask above tunnels. Street furniture and scenery
// are checked separately in the walking tests.
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { coarseGround } from '../src/terrain.ts';
import { stairBoxes } from '../src/map/stairFit.ts';
import { quayBoxes } from '../src/terrain-banks.ts';
import { gradeBoxes } from '../src/magistrala.ts';
import { groundLayers } from '../src/ground.ts';
import { terrainGround } from './terrain-access-ground.mjs';

const [overlay, base, ...only] = process.argv.slice(2);
if (!overlay) throw Error('Usage: node scripts/check-stair-mesh.mjs <overlay> [base map directory] [owner tiles...]');
const { dir, index, ref, readers } = terrainGround(overlay, base);
const { n, step } = index.terrain;

// Trace the original ray in the tile that actually renders it. Both meshes
// store their common edge in Float32, which can move it by a fraction of a
// millimetre compared with the map's double-precision tile bounds.
function meshCell(x, origin) {
  const i = Math.floor((x + origin) / index.tile);
  if (x < Math.fround(i * index.tile - origin)) return i - 1;
  if (x >= Math.fround((i + 1) * index.tile - origin)) return i + 1;
  return i;
}

// Bin the probe positions so the cost depends on triangles near a flight.
function intersect({ position:p, index }, points, field) {
  const size = 2, cells = new Map();
  const key = (i,j) => i*65536+j;
  for (const pt of points) {
    const k = key(Math.floor(pt.x/size),Math.floor(pt.y/size));
    if (!cells.has(k)) cells.set(k,[]);
    cells.get(k).push(pt);
  }
  for (let i=0; i<index.length; i+=3) {
    const a=index[i]*3, b=index[i+1]*3, c=index[i+2]*3;
    const x=p[a], y=-p[a+2], x2=p[b], y2=-p[b+2], x3=p[c], y3=-p[c+2];
    const bx=x2-x, by=y2-y, cx=x3-x, cy=y3-y;
    const det = bx*cy-cx*by;
    if (Math.abs(det)<1e-8) continue;
    const x0=Math.floor(Math.min(x,x2,x3)/size), x1=Math.floor(Math.max(x,x2,x3)/size);
    const y0=Math.floor(Math.min(y,y2,y3)/size), y1=Math.floor(Math.max(y,y2,y3)/size);
    for (let j=x0; j<=x1; j++) for (let k=y0; k<=y1; k++) {
      const samples = cells.get(key(j,k));
      if (!samples) continue;
      for (const pt of samples) {
        const u=((pt.x-x)*cy-(pt.y-y)*cx)/det, v=((pt.y-y)*bx-(pt.x-x)*by)/det;
        if (u<0 || v<0 || u+v>1) continue;
        const z = p[a+1]*(1-u-v)+p[b+1]*u+p[c+1]*v;
        pt[field] = Math.max(z,pt[field] ?? -Infinity);
      }
    }
  }
}

const points = [], tiles = new Map();
function tile(key) {
  if (!tiles.has(key)) tiles.set(key,{ ground:[], stone:[] });
  return tiles.get(key);
}
for (const name of readdirSync(join(dir,'tiles')).filter(f => f.endsWith('.json')).sort()) {
  const owner = name.slice(0,-5);
  if (only.length && !only.includes(owner)) continue;
  const data = JSON.parse(readFileSync(join(dir,'tiles',name)));
  for (const f of data.stairFits ?? []) {
    for (let i=0; i<f.count; i++) {
      const [a,z] = f.profile[i], [b,h] = f.profile[i+1];
      for (const t of [.12,.5,.94]) {
        const s = a+(b-a)*t;
        const [l,r] = f.edges[i].map((w,j) => w*(1-t)+f.edges[i+1][j]*t);
        for (let j=0; j<9; j++) {
          const w = l+(r-l)*(j+.5)/9;
          const x = f.x+f.dx*s-f.dy*w, y = f.y+f.dy*s+f.dx*w;
          const pt = { owner, index:f.index, tread:i, x, y, grade:z+t*(h-z)-ref, top:h-ref+.02 };
          // Stone is emitted once. The opposing tile may own the terrain.
          tile(owner).stone.push(pt);
          tile(meshCell(x,index.origin[0])+'_'+meshCell(y,index.origin[1])).ground.push(pt);
          points.push(pt);
        }
      }
    }
  }
}
let triangles = 0, depthProbes = 0;
for (const [key,probes] of tiles) {
  const data = JSON.parse(readFileSync(join(dir,'tiles',key+'.json')));
  const { ground:height, tin, hm } = readers(key,data);
  if (data.structures?.some(s => s.level < 0)) {
    const boxes = [...gradeBoxes(data.magistrala), ...gradeBoxes(data.roadGrades),
      ...stairBoxes(tin?.fit?.stairs), ...quayBoxes(tin?.fit)];
    const depth = coarseGround(hm,data.box,n,step,{ sample:height, boxes });
    depthProbes += probes.ground.length;
    intersect(depth,probes.ground,'depth');
  }
  const { layers } = groundLayers({
    roads:{}, areas:{water:data.areas.water ?? []}, rails:[], flights:data.flights, ref,
  }, { height, box:data.box, steps:data.terraces ?? [], tin, fine:2, flat:8 });
  const baseLayer = layers.find(l => l.base).geometry;
  triangles += baseLayer.index.length/3;
  intersect(baseLayer, probes.ground, 'mesh');
  if (probes.stone.length)
    intersect(layers.find(l => l.stair && l.pattern==='stairStone').geometry, probes.stone, 'stone');
}

let maxError = 0;
const missing = [], masked = [], lifted = [];
for (const p of points) {
  if (![p.mesh,p.stone].every(Number.isFinite)) {
    missing.push(p);
    continue;
  }
  maxError = Math.max(maxError,Math.abs(p.mesh-p.grade));
  // The game's close ground depth pass lies 15 mm below the base surface.
  if (p.mesh > p.stone+.015 || p.depth > p.stone) masked.push(p);
  if (p.stone > p.top+.01) lifted.push(p);
}
console.log(JSON.stringify({ tiles:tiles.size, triangles, probes:points.length, depthProbes, maxError, missing, masked, lifted }));
if (!points.length || missing.length || masked.length || lifted.length) process.exitCode = 1;
