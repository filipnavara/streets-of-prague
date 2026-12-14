#!/usr/bin/env node
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { registerHooks } from 'node:module';
// Import the game's modules with the same empty Vite configuration as the local game.
registerHooks({ load(url, context, next) {
  const r = next(url, context);
  return url.includes('/src/') && r.source ? { ...r, source: String(r.source).replaceAll('import.meta.env', '({})') } : r;
} });
globalThis.location = { search: '' };
const written = [];
globalThis.document = { createElement: () => ({ getContext: () => ({ scale(){}, fillRect(){}, fillText(word){ written.push(word); } }) }) };
const { buildStreetWall, packStreetWalls } = await import('../src/map/streetFacade.ts');
const { StreetFacades } = await import('../src/streetFacades.ts');
const { FLOWER_BUCKETS, PRODUCE_CRATES, DISPLAY_HALF_WIDTH, DISPLAY_DEPTH, SIGN_WORDS } = await import('../src/facadeFinishes.ts');
const { shopDisplay } = await import('../src/shopDisplays.ts');
const { FACADE_ON } = await import('../src/facades.ts');
const face = [[0, 0], [20, 0], [20, 12], [0, 0], [20, 12], [0, 12]];
const wall = { position: Float32Array.from(face.flatMap(([x,y])=>[x,y,0])), color:new Float32Array(18).fill(.5),
  facade: Float32Array.from(face.flatMap(([x,y])=>[x,y,20,1.5/32768])) };
const sky = new Float32Array(6).fill(.8), tris = Uint32Array.of(0,1);
const build = word => buildStreetWall({ ...wall, shops: Float32Array.of(3,2,word,0) }, sky, tris);
const florist = build(FLOWER_BUCKETS);
assert.equal(build(SIGN_WORDS.indexOf('POTRAVINY')).shopMounts.length, 0, 'ordinary grocery');
assert.equal(buildStreetWall(wall, sky, tris).shopMounts.length, 0, 'inferred shops');
for (const kind of [FLOWER_BUCKETS, PRODUCE_CRATES]) {
  const { shopMounts, steps } = build(kind);
  assert.equal(shopMounts.length,4,'one mapped shop alongside a clear stretch of wall');
  const [x,y,z,trade] = shopMounts;
  assert.equal(trade,kind); assert.equal(y,0); assert.equal(z,0);
  for(let i=0;i<steps.length;i+=8) assert.ok(x+DISPLAY_HALF_WIDTH < Math.min(steps[i],steps[i+2]) || x-DISPLAY_HALF_WIDTH > Math.max(steps[i],steps[i+2]),'clear of doorway steps');
  for (const variant of [0,1]) {
    const {geometry} = shopDisplay(kind,variant);
    geometry.computeBoundingBox(); const {min,max}=geometry.boundingBox;
    assert.ok(min.x >= -DISPLAY_HALF_WIDTH && max.x <= DISPLAY_HALF_WIDTH && min.z >= -DISPLAY_DEPTH/2 && max.z <= DISPLAY_DEPTH/2,'entire prop fits its checked footprint');
    assert.equal(shopDisplay(kind,variant).geometry,geometry,'shared geometry');
  }
}
assert.deepEqual(written, ['Hrušky','49 Kč/kg','Jablka','35 Kč/kg'], 'the two cards share one texture for both crate arrangements');
const groups = packStreetWalls(wall.facade,[{tris:[0,1]}]);
async function show(sidewalkWidth) {
  const scene = new THREE.Scene(), geom = new THREE.BufferGeometry();
  for (const [k,v] of Object.entries({...wall,sky})) geom.setAttribute(k,new THREE.BufferAttribute(v,k==='facade'?4:k==='sky'?1:3));
  geom.computeVertexNormals(); const base = new THREE.Mesh(geom); scene.add(base);
  const workers = { submit:()=>({promise:Promise.resolve(florist),cancel(){}}) };
  const manager = new StreetFacades(scene,workers,undefined,()=>0,(_x,y)=>-y<=sidewalkWidth);
  FACADE_ON.value = 1; manager.register(base,groups,[0,-2,20,2]);
  manager.update(true,8,1,3,true,true); await new Promise(resolve=>setTimeout(resolve,0));
  return {manager,scene,base};
}
assert.equal((await show(1.75)).scene.getObjectByName('Florist flower buckets'), undefined,'a narrow sidewalk stays clear');
const {manager,scene,base} = await show(2.5), display = scene.getObjectByName('Florist flower buckets');
assert.ok(display?.visible,'daytime stock is visible on the wider sidewalk');
manager.update(true,8,1,3,true,false); assert.equal(display.visible,false,'stock comes indoors while camera stays put');
manager.update(true,8,1,3,true,true); assert.equal(display.visible,true,'stock returns when shop opens');
manager.drop(base); assert.equal(display.parent,null,'tile unload removes the display');
console.log('Verified mapped trades, door and sidewalk clearance, model footprints, trading hours, and tile unload.');

// Both consumers use the same request and JSON result for the citywide furniture file.
{
  const { readStreetFurniture, furniturePoints } = await import('../src/mappedFurniture.ts');
  const { MappedFrontages } = await import('../src/mappedFrontages.ts');
  const original = globalThis.fetch, requests = [];
  globalThis.fetch = async url => {
    requests.push(url);
    return Response.json(url === 'furniture' ? { kinds: ['Z-BOX'], points: [[10, 5, 0, 0]], plaques: [[0, 0, 0, 2]] } : { shops: [], trades: [] });
  };
  try {
    const file = readStreetFurniture('furniture'), frontages = new MappedFrontages('shops', file);
    const points = furniturePoints(await file);
    await frontages.ready;
    assert.equal(points.length, 4);
    assert.deepEqual(requests, ['furniture', 'shops']);
    assert.equal(await readStreetFurniture('slow', 15, () => new Promise(() => {})), null);
  } finally { globalThis.fetch = original; }
}
