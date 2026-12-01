import assert from 'node:assert/strict';
import * as THREE from 'three';
import { FarmersMarkets, marketOpen } from '../src/farmersMarkets.ts';

// Exercise the real geometry and tile registration without starting a GPU.
globalThis.document = { createElement: () => ({ getContext: () => ({ fillRect() {}, fillText() {} }) }) };
const project = (lon, lat) => [(lon-14.4)*71500, (lat-50.08)*111200];
function grid(x,y) {
  const size=400, cells = new Uint8Array(size*size);
  return { cells, indexAt(px,py) {
    const i=Math.floor((px-x)*2+size/2), j=Math.floor((py-y)*2+size/2);
    return i<0 || j<0 || i>=size || j>=size ? -1 : j*size+i;
  }, at(px,py) { return cells[this.indexAt(px,py)] ?? 255; } };
}
const [x,y] = project(14.4142363,50.0693626);
let tile = { grid: grid(x,y) }, available = true;
const world = { tileAt: (px,py) => available && tile.grid.indexAt(px,py)>=0 ? tile : undefined,
  terrainAt: () => 8, waterAt: () => false, onRoad: () => false };
const scene=new THREE.Scene(), markets=new FarmersMarkets(scene,project,world);
markets.update(1,4,10,160,false);
assert.equal(scene.children.length,0);
assert(!tile.grid.cells.some(Boolean));
assert(!marketOpen(31,5,7,160) && marketOpen(31,5,8,160) && !marketOpen(31,5,14,160));
assert(!marketOpen(31,5,8,30) && marketOpen(31,5,8,31));
assert(!marketOpen(66,5,8,65) && marketOpen(66,5,8,66));
assert(marketOpen(66,5,8,353) && !marketOpen(66,5,8,354));

const existing=tile.grid.indexAt(x+7,y);
tile.grid.cells[existing]=255;
markets.update(0,5,10,160,false);
assert.equal(scene.children.length,4,'four batches for the four types of stalls');
assert(scene.children.every(mesh => mesh.visible && mesh.count>0 && mesh.geometry.attributes.position.count>200));
const first=scene.children[0], matrix=new THREE.Matrix4();
first.getMatrixAt(0,matrix);
const hit = (lx,lz) => {
  const p = new THREE.Vector3(lx,0,lz).applyMatrix4(matrix);
  return tile.grid.at(p.x,-p.z);
};
assert.equal(hit(0,.63),255,'counter is solid');
assert.equal(hit(0,-.55),0,'vendor has room behind table');
assert.equal(hit(0,2.1),0,'space for shoppers in front');
const before=tile.grid.cells.slice();
const meshes=[...scene.children], overhead=meshes.map(m=>m.geometry);
const versions=meshes.map(m=>m.instanceMatrix.version);
const triangles=g=>(g.index?.count ?? g.attributes.position.count)/3;
markets.update(0,5,10,160,true);
const detailed=meshes.map(m=>m.geometry);
assert.deepEqual(scene.children,meshes,'camera change reuses the four mesh batches');
assert.deepEqual(meshes.map(m=>m.instanceMatrix.version),versions,'camera change uploads no instance matrices');
assert.deepEqual(tile.grid.cells,before,'camera change leaves collisions in place');
for (let i=0;i<4;i++) {
  assert(triangles(overhead[i]) < triangles(detailed[i])*.2,'omit hidden goods overhead');
  assert(overhead[i].boundingSphere.equals(detailed[i].boundingSphere),'both forms use the same culling sphere');
  const p=new THREE.Vector3();
  for (const g of [overhead[i],detailed[i]]) for (let v=0;v<g.attributes.position.count;v++)
    assert(g.boundingSphere.containsPoint(p.fromBufferAttribute(g.attributes.position,v)),'sphere contains all vertices');
}
console.log('Triangles per stall (vegetables, bread, flowers, fruit):',
  'overhead',overhead.map(triangles), 'street',detailed.map(triangles));
markets.update(0,5,10,160,false);
assert(meshes.every((m,i)=>m.geometry===overhead[i]),'overhead forms are reused');
markets.update(0,5,10,160,true);
assert(meshes.every((m,i)=>m.geometry===detailed[i]),'street forms are reused');
markets.update(1,5,12,160,false);
assert.deepEqual(tile.grid.cells,before,'steady visibility must preserve collision ownership');

available=false;
markets.update(1,5,12,160,false);
assert(scene.children.every(m=>!m.visible));
assert.equal(tile.grid.cells.reduce((n,value)=>n+Number(value!==0),0),1,'tile eviction clears only owned cells');
assert.equal(tile.grid.cells[existing],255);
available=true;
tile={grid:grid(x,y)};
world.waterAt=()=>true;
markets.update(1,5,12,160,false);
assert(scene.children.every(m=>!m.visible),'keep market out of water');
available=false; markets.update(1,5,12,160,false);
world.waterAt=()=>false;
available=true; markets.update(1,5,12,160,false);
assert(scene.children.every(m=>m.visible));
markets.update(0,5,14,160,false);
assert(scene.children.every(m=>!m.visible) && !tile.grid.cells.some(Boolean),'closing removes models and collisions immediately');
console.log('Market hours, seasonal dates, all four models, tile replacement, counter collision and clear aisles passed.');
