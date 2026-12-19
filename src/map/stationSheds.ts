import { HEAD, PLATFORM } from './railway.ts';
// The twin vaults at Hlavní nádraží and the narrower island canopies.
// One opaque batch and, where needed, a separate glazed roof per tile.
import * as THREE from 'three';
import type { TileBuilding } from '../contracts.ts';
import type { Point2, Polygons } from './geo.ts';
import data from './railPlatforms.json' with { type: 'json' };
import type { Platforms } from './railway.ts';

type Bay = [Point2, Point2, (number | null)[]];
const sheds = data.roofs as unknown as Record<string, { hall: boolean; bays: Bay[] }>;
export const isShed = (id?: string) => !!id && Object.hasOwn(sheds, id);
export const STATION_ROOF = 'Station canopy';
interface StationPlatform extends Platforms {
  sheds?: {at: Point2; count: number; keep: Polygons}[];
  masks?: Polygons;
}

// Match the surveyed fragment by its first corner and vertex count.
// Keep the part of a compound footprint outside the train hall.
export function openPlatforms(solid: Polygons, platforms: StationPlatform) {
  return solid.flatMap(rings => {
    const [x,y] = rings[0][0];
    const shed = platforms.sheds?.find(s => s.count === rings[0].length && s.at[0] === x && s.at[1] === y);
    if (!shed) return [rings];
    return shed.keep;
  });
}

export function stationAt(area: string, origin: Point2, tile: number, key: string) {
  if (area !== 'praha' || tile !== data.tile || !origin.every((v,i) => v === data.origin[i])) return {};
  return {
    platforms: (data.tiles as unknown as Record<string, StationPlatform>)[key],
    turntables: data.transfers.filter(([a,b,c,d]) => Math.abs(c-a-(d-b)) < 1 &&
      Math.floor(((a+c)/2+origin[0])/tile)+'_'+Math.floor(((b+d)/2+origin[1])/tile) === key),
    stops: (data.stops as Record<string, number[][]>)[key],
  };
}

const V = THREE.Vector3;
type Vec = THREE.Vector3;
function batch() {
  const pos: number[] = [], colors: number[] = [];
  const palette = new Map<string, THREE.Color>();
  function quad(a: Vec, b: Vec, c: Vec, d: Vec, color: string) {
    let rgb = palette.get(color);
    if (!rgb) palette.set(color, rgb = new THREE.Color(color));
    for (const p of [a,b,c,a,c,d]) {
      pos.push(p.x,p.y,p.z);
      colors.push(rgb.r,rgb.g,rgb.b);
    }
  }
  function beam(a: Vec, b: Vec, w: number, h: number, color: string) {
    const axis = b.clone().sub(a).normalize();
    const across = axis.clone().cross(Math.abs(axis.y) > .99 ? new V(1,0,0) : new V(0,1,0)).normalize();
    const up = across.clone().cross(axis);
    const corners = (v: Vec) => [[1,1],[-1,1],[-1,-1],[1,-1]].map(([x,y]) =>
      v.clone().addScaledVector(across,x*w/2).addScaledVector(up,y*h/2));
    const s = corners(a), t = corners(b);
    for (let i=0; i<4; i++) {
      const j = (i+1)%4;
      quad(s[i],s[j],t[j],t[i],color);
    }
    quad(s[0],s[3],s[2],s[1],color);
    quad(t[0],t[1],t[2],t[3],color);
  }
  function mesh(glass = false) {
    if (!pos.length) return [];
    const g = new THREE.BufferGeometry();
    g.setAttribute('position',new THREE.Float32BufferAttribute(pos,3));
    g.setAttribute('color',new THREE.Float32BufferAttribute(colors,3));
    g.computeVertexNormals();
    const m = new THREE.Mesh(g,new THREE.MeshLambertMaterial({
      vertexColors: true, side: THREE.DoubleSide, transparent: glass,
      opacity: glass ? .36 : 1, depthWrite: !glass, forceSinglePass: true,
    }));
    m.castShadow = !glass;
    m.receiveShadow = true;
    m.name = STATION_ROOF;
    return [m];
  }
  return { mesh, quad, beam };
}

export function stationSheds(own: TileBuilding[], platforms: Platforms, ground: (x: number,y: number) => number) {
  const frame = batch(), glass = batch(), steel = '#31505b', light = '#e9e3cb';
  for (const b of own) {
    if (!isShed(b.id)) continue;
    const { hall, bays } = sheds[b.id];
    const count = hall ? 16 : 2;
    const [a,b1] = bays[Math.floor(bays.length/2)];
    const base = ground((a[0]+b1[0])/2,(a[1]+b1[1])/2);
    const spring = base + (hall ? 9 : Math.max(4.4,b.h-.45));
    const point = (bay: Bay, f: number, z: number) =>
      new V(bay[0][0]*(1-f)+bay[1][0]*f,z,-bay[0][1]*(1-f)-bay[1][1]*f);
    const rows = bays.map(bay => {
      const arch = Array.from({length: count+1},(_,i) => {
        const f = i/count;
        return point(bay,f,spring+(hall ? 10.5*4*f*(1-f) : .42*Math.abs(2*f-1)));
      });
      const below = (i: number, h: number) => arch[i].clone().add(new V(0,-h,0));
      for (let i=0; i<count; i++) {
        frame.beam(below(i,.13),below(i+1,.13),.19,.25,steel);
        if (hall) {
          frame.beam(below(i,1),below(i+1,1),.13,.14,steel);
          frame.beam(below(i,i%2 ? 1 : .13),below(i+1,i%2 ? .13 : 1),.09,.09,steel);
        }
      }
      bay[2].forEach((f,i) => {
        if (f === null) return;
        const joint = hall ? i : .5;
        if (f !== joint) frame.beam(point(bay,f,spring),point(bay,joint,spring),.23,.26,steel);
        frame.beam(point(bay,f,base-.5),point(bay,f,spring),.27,.27,steel);
        frame.beam(point(bay,f,base),point(bay,f,base+1.15),.46,.46,'#858782');
        for (const side of [-1,1]) {
          const to = f+side*(hall ? .075 : .32);
          if (to >= 0 && to <= 1) frame.beam(point(bay,f,spring-1.6),point(bay,to,spring-.1),.13,.16,steel);
        }
      });
      if (!hall) frame.beam(point(bay,.15,spring-.36),point(bay,.85,spring-.36),.17,.09,light);
      return arch;
    });
    // The survey cuts run through bay centres. Extend the cover half a bay
    // beyond the first and last ribs.
    const tip = (i: number,j: number) => rows[i].map((p,k) => p.clone().lerp(rows[j][k],-.5));
    const spans = [tip(0,1),...rows,tip(rows.length-1,rows.length-2)];
    for (let j=1; j<spans.length; j++) {
      const a = spans[j-1], b = spans[j];
      for (let i=0; i<=count; i++) {
        const fascia = i===0 || i===count;
        frame.beam(a[i],b[i],fascia ? .22 : .09,fascia ? .4 : .12,steel);
        if (i===count) break;
        const window = hall && i>=3 && i<13 && i!==7 && i!==8;
        (window ? glass : frame).quad(a[i],b[i],b[i+1],a[i+1],window ? '#a7cdd3' : '#899798');
      }
    }
  }
  const seats = batch();
  for (const [x,y,h] of platforms.seats) {
    const z = ground(x,y)+PLATFORM;
    const at = (u: number,v: number,w: number) =>
      new V(x+u*Math.cos(h)-v*Math.sin(h),z+w,-y-u*Math.sin(h)-v*Math.cos(h));
    for (const u of [-.7,.7]) {
      seats.beam(at(u,0,-.08),at(u,0,.42),.34,.12,steel);
      seats.beam(at(u,.2,.4),at(u,.27,.87),.06,.07,steel);
    }
    for (const v of [-.17,0,.17]) seats.beam(at(-1,v,.45),at(1,v,.45),.15,.06,'#ad693e');
    for (const w of [.65,.8]) seats.beam(at(-1,.22,w),at(1,.22,w),.06,.13,'#ad693e');
  }
  // Keep the short ends of the mapped openings open to the stairs.
  for (const rings of platforms.tops) for (const ring of rings.slice(1)) {
    if (ring.length !== 4) continue;
    const lengths = ring.map(([x,y],i) => Math.hypot(x-ring[(i+1)%4][0],y-ring[(i+1)%4][1]));
    if (Math.max(...lengths) < 2*Math.min(...lengths)) continue;
    for (let i=0; i<4; i++) {
      if (lengths[i] < Math.max(...lengths)*.8) continue;
      const [x,y] = ring[i], [u,v] = ring[(i+1)%4];
      const count = Math.ceil(lengths[i]/1.8);
      let prev: Vec | undefined;
      for (let j=0; j<=count; j++) {
        const a = x+(u-x)*j/count, b = y+(v-y)*j/count;
        const foot = new V(a,ground(a,b)+PLATFORM,-b);
        const top = foot.clone().add(new V(0,1.04,0));
        seats.beam(foot,top,.065,.065,steel);
        if (prev) {
          seats.beam(prev,top,.085,.075,steel);
          const drop = new V(0,.52,0);
          seats.beam(prev.clone().sub(drop),top.clone().sub(drop),.045,.04,steel);
        }
        prev = top;
      }
    }
  }
  const benches = seats.mesh();
  for (const m of benches) m.name = 'Platform benches and handrails';
  return [...frame.mesh(), ...glass.mesh(true), ...benches];
}

// The network fit includes the rail bed elevation at each terminal.
// Older mapped stops use the local terrain.
export function bufferStops(stops: number[][], ground: (x: number,y: number) => number, ref = 0) {
  const block = batch();
  for (const [x,y,h,bed] of stops) {
    const z = (bed == null ? ground(x,y) : bed-ref)+HEAD, dx = Math.cos(h), dy = Math.sin(h);
    const at = (u: number,v: number,w: number) => new V(x+u*dx-v*dy,z+w,-y-u*dy-v*dx);
    for (const v of [-.755,.755]) {
      block.beam(at(.12,v,0),at(.8,v,1.05),.13,.14,'#5f554d');
      block.beam(at(1.7,v,0),at(.8,v,1.05),.13,.14,'#5f554d');
      block.beam(at(.8,v,1.05),at(1.1,v,1.05),.35,.34,'#353435');
    }
    block.beam(at(.8,-1.23,1.05),at(.8,1.23,1.05),.22,.3,'#a7372e');
    block.beam(at(.8,-.4,1.05),at(.8,.4,1.05),.23,.31,'#ebe5d6');
  }
  const meshes = block.mesh();
  for (const mesh of meshes) mesh.name = 'Railway buffer stops';
  return meshes;
}

// Park the bridge on the best opposing pair of radial tracks. The
// terrain already contains the depression inside the retaining ring.
export function depotTurntables(tables: number[][], tracks: Point2[][], ground: (x:number,y:number)=>number) {
  const m = batch(), steel = '#37525a', rim = '#948c7e', trim = '#e4b54a';
  for (const [a,b,c,d] of tables) {
    const x=(a+c)/2, y=(b+d)/2, radius=(c-a+d-b)/4;
    const tips = tracks.flatMap(line=>[line[0],line[line.length-1]])
      .filter(([u,v])=>Math.abs(Math.hypot(u-x,v-y)-radius)<.75);
    let angle=0, best=Infinity;
    for (const [u,v] of tips) for (const [s,t] of tips) {
      const error = Math.hypot(u+s-2*x,v+t-2*y);
      if (error<best) { best=error; angle=Math.atan2(v-t,u-s); }
    }
    const dx=Math.cos(angle), dy=Math.sin(angle);
    const at = (u:number,v:number,z:number) => new V(x+u*dx-v*dy,z,-y-u*dy-v*dx);
    const polar = (i:number,r:number,z:number) => at(r*Math.cos(i*Math.PI/36),r*Math.sin(i*Math.PI/36),z);
    const lip = Math.max(...tips.map(([u,v])=>ground(u,v)),ground(x,y)+.9);
    const low = ground(x,y)+.05;
    const well = (i:number,r:number) => {
      const v = polar(i,r,low);
      v.y = Math.max(low,ground(v.x,-v.z)+.065);
      return v;
    };
    for (let i=0;i<72;i++) {
      const p = (r:number,z:number) => polar(i,r,z), q = (r:number,z:number) => polar(i+1,r,z);
      m.quad(p(radius,lip),q(radius,lip),q(radius-.36,lip),p(radius-.36,lip),i%2 ? rim : '#a69e8f');
      m.quad(p(radius-.36,lip),q(radius-.36,lip),q(radius-.36,low-.3),p(radius-.36,low-.3),'#514f49');
      for (let j=0;j<12;j++) {
        const inner=j*(radius-.36)/12, outer=(j+1)*(radius-.36)/12;
        m.quad(well(i,inner),well(i,outer),well(i+1,outer),well(i+1,inner),'#514c46');
      }
      m.beam(well(i,radius-1),well(i+1,radius-1),.12,.18,'#807870');
    }
    const r=radius-.22;
    const h = (u:number) => ground(x-r*dx,y-r*dy)*(r-u)/(2*r)+ground(x+r*dx,y+r*dy)*(r+u)/(2*r);
    const end = (u:number,v:number,z:number) => at(u,v,h(u)+z);
    const span = (v:number,z:number,w:number,t:number,color:string) =>
      m.beam(end(-r,v,z),end(r,v,z),w,t,color);
    m.beam(at(0,0,low),at(0,0,lip-.18),2.1,2.1,steel);
    span(0,-.045,3.8,.14,'#687779');
    for (const side of [-1,1]) {
      span(side*.755,-.36,.34,.65,steel);
      span(side*.755,.1,.085,.12,'#bec2bf');
      span(side*1.78,.09,.13,.19,steel);
      for (const z of [.61,1.1]) span(side*1.78,z,.055,.055,trim);
      for (let i=0;i<=12;i++) {
        const u=r*(i/6-1);
        m.beam(end(u,side*1.78,0),end(u,side*1.78,1.1),.065,.065,trim);
      }
    }
    for (let i=-14;i<=14;i++) m.beam(end(i*.85,-1.13,.043),end(i*.85,1.13,.043),.19,.06,'#705e4c');
    // Operator's cab on an outboard bracket.
    const cab = (z:number,w:number,l:number,t:number,color:string) =>
      m.beam(end(6-l/2,2.37,z),end(6+l/2,2.37,z),w,t,color);
    cab(-.05,1.75,2.55,.18,steel);
    cab(.56,1.47,2.28,1.1,'#b55f3a');
    cab(1.63,1.44,2.25,1,'#3b5055');
    cab(2.18,1.73,2.53,.14,'#dad0b6');
    for (const u of [4.9,6,7.1]) for (const v of [1.67,3.07])
      m.beam(end(u,v,1.1),end(u,v,2.16),.075,.075,'#e1d7bc');
  }
  const meshes = m.mesh();
  for (const mesh of meshes) mesh.name = 'Railway turntables';
  return meshes;
}
