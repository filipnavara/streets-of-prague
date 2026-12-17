import * as T from 'three';
import { project } from './assist.ts';
import { Polyline } from './network.ts';
import { decodeHeights, flatTerraces, heightSampler, pointLabels, terraceAt } from './terrain.ts';
import { Surfaces } from './surface.ts';
import { buildingMesh, type TileWorld } from './tiles.ts';
import { treePageFactory } from './map/vegetation.ts';
import type { HeightGrid, TileJSON } from './contracts.ts';
import type { FilmPlace } from './portraits.ts';

// Keep the actors in metres in the reel's frame. The vehicle travels along
// +X at Z=-1.5, with the pavement on its right. Find that line on the map.
function street(at:FilmPlace, tiles:TileJSON[], tram:boolean) {
  if (at.heading!==undefined) return { x:at.x, y:at.y, ang:at.heading, name:at.name };
  let best = Infinity, place = { x:at.x, y:at.y, ang:0, name:at.name };
  for (const tile of tiles) {
    const lines = tram ? tile.rails.filter(r=>r.kind==='tram' && !r.tunnel)
      : (tile.drive ?? []).filter(e=>!e.bridge && !e.tunnel && !e.level);
    for (const line of lines) {
      if (line.pts.length<2) continue;
      const path = new Polyline(line.pts);
      const near = project(path,at.x,at.y);
      const width = 'width' in line ? line.width : 6;
      const score = near.d + Math.max(0,6-width)*3 + Math.max(0,18-path.length);
      if (score>=best) continue;
      best=score;
      const p=path.at(near.s);
      // Look across the street from the side with the pickup.
      const flip = (at.x-p.x)*Math.sin(p.ang)-(at.y-p.y)*Math.cos(p.ang)<0;
      const ang = p.ang+(flip && !('oneway' in line && line.oneway) ? Math.PI : 0);
      const side = tram ? 0 : Math.max(0,width/2-1.65);
      place = {x:p.x+side*Math.sin(ang),y:p.y-side*Math.cos(ang),ang,
        name:'name' in line && line.name || at.name};
    }
  }
  return place;
}

// Request only the panorama's source data. Loading a playable tile here would
// change traffic, the collision grid and the set of streets around the player.
async function scenery(world:TileWorld, key:string, t:TileJSON, signal:AbortSignal) {
  const {terrain,bbox_wgs84:bbox} = world.index;
  const [height,ipr] = await Promise.all([
    terrain ? world.binary(key,'height') : null, t.ipr && !world.osmBuildings ? world.binary(key,'ipr') : null,
  ]);
  signal.throwIfAborted();
  const box=t.box, ref=world.ref;
  const ground:HeightGrid|null = height && terrain ? {
    box,ref,n:terrain.n,step:terrain.step,terraces:t.terraces,labels:pointLabels(height,terrain.n),
    hm:decodeHeights(height,terrain.n,ref,terrain.unit),
  } : null;
  const sample = ground ? heightSampler(ground.hm,box,ground.n,ground.step,ground.labels,
    terraceAt(t.terraces),flatTerraces(t.terraces,ref)) : () => 0;
  const buildings = t.buildings.filter(b=>b.own && (!ipr || b.noIpr)).map(b=>({
    ...b, base:Math.min(...b.rings[0].map(([x,y])=>sample(x,y))),
  }));
  const [surface,city,roofs] = await Promise.all([
    world.workers.run('ground',{
      d:{areas:t.areas,roads:t.roads,rails:t.rails,platforms:t.platforms,crossings:t.crossings,marks:t.marks,ref},
      edges:(t.drive ?? []).map(e=>({...e,name:e.name ?? undefined})),ground,box,levels:null,buildings:t.buildings,parkingZones:[],paint:true,
    }),
    ipr ? world.workers.run('ipr',{buffer:ipr,box,absolute:world.index.iprRef!=null,bbox,ground,
      hide:[],clutter:true,passages:t.passages,footprints:t.buildings.filter(b=>!b.part)},[ipr]) : null,
    buildings.length ? world.workers.run('roofs',{buildings,ground,bbox,water:t.areas.water ?? [],
      passages:t.passages,size:[box[2]-box[0],box[3]-box[1]],origin:[-box[0],-box[1]]}) : null,
  ]);
  return {surface,city,roofs,sample,box,trees:t.trees};
}

export async function filmLocation(world:TileWorld, at:FilmPlace, tram:boolean, signal:AbortSignal, snow=false) {
  const keys=world.around(at.x,at.y,snow ? 145 : 90).filter(k=>world.available.has(k));
  if (!keys.length) return;
  const tiles=await Promise.all(keys.map(k=>world.fetchJSON(k)));
  signal.throwIfAborted();
  const place=street(at,tiles,tram);
  const parts=await Promise.all(tiles.map((t,i)=>scenery(world,keys[i],t,signal)));
  signal.throwIfAborted();
  const root=new T.Group(), facades:T.Mesh[]=[], paving:Surfaces[]=[];
  const c=Math.cos(place.ang),s=Math.sin(place.ang);
  const x=place.x+1.5*s, y=place.y-1.5*c;
  function ground(x:number,y:number) {
    return (parts.find(({box:b})=>x>=b[0]&&x<=b[2]&&y>=b[1]&&y<=b[3]) ?? parts[0]).sample(x,y);
  }
  const base=ground(place.x,place.y);
  root.rotation.y=-place.ang;
  root.position.set(-x,-base,y).applyQuaternion(root.quaternion);
  const height=(u:number,z:number)=>ground(x+u*c+z*s,y+u*s-z*c)-base;
  for (const {surface,city,roofs} of parts) {
    // The film renderer is WebGL even when the game uses WebGPU node materials.
    const streets = new Surfaces(surface.layers.filter(l=>!l.tunnel && !l.deck && !l.shade),{
      material: layer => {
        const color = new T.Color(layer.color ?? '#888888');
        if (snow && !layer.solid && !layer.wall) color.lerp(new T.Color(0xe4edfa),layer.base ? .86 : .43);
        return new T.MeshLambertMaterial({color,side:T.DoubleSide,depthWrite:!!layer.solid});
      },
    });
    paving.push(streets);
    root.add(streets.group);
    for (const data of [city,roofs]) if (data) {
      const mesh=buildingMesh(data,null);
      facades.push(mesh);
      root.add(mesh);
    }
  }
  const trees=parts.flatMap(p=>p.trees).filter(([a,b])=>{
    const distance=Math.hypot(a-x,b-y);
    return distance>8 && distance<88;
  });
  const forest=treePageFactory();
  const leaves=forest.create(0,trees.length);
  const m=new T.Matrix4(), tint=new T.Color();
  for (const [a,b,,top=9,r=3] of trees) {
    const radius=Math.max(1,Math.min(r,6)), h=Math.min(Math.max(3,top),24);
    m.makeScale(radius,h*.4,radius).setPosition(a,ground(a,b)+h*.7,-b);
    leaves.setMatrixAt(leaves.count,m);
    leaves.setColorAt(leaves.count++,tint.setHex(0x739448));
  }
  leaves.visible=!!leaves.count;
  root.add(leaves);
  return {root,height,name:place.name,dispose() {
    root.removeFromParent();
    for (const streets of paving) streets.dispose();
    for (const mesh of facades) {
      mesh.geometry.dispose();
      (mesh.material as T.Material).dispose();
    }
    leaves.dispose();
    leaves.geometry.dispose();
    forest.dispose();
  }};
}
