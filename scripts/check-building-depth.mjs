import assert from 'node:assert/strict';
import './offline-city.mjs';
import * as THREE from 'three';
const { BuildingDepth, BUILDING_DEPTH, BUILDING_DEPTH_LAYER, setBuildingDepthGPU } = await import('../src/buildingDepth.ts');

const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(), parent = new THREE.Group();
scene.add(parent); parent.position.set(4, 2, 9);
const geometry = new THREE.BoxGeometry(), material = new THREE.MeshStandardMaterial();
material.customProgramCacheKey = () => 'buildings-procedural';
const source = new THREE.Mesh(geometry, material); parent.add(source);
const tiles = [{ drawn: { own: [source] } }];
let made = 0, disposed = 0, originalDisposals = 0;
geometry.addEventListener('dispose', () => originalDisposals++);
material.addEventListener('dispose', () => originalDisposals++);
setBuildingDepthGPU(() => {
  made++; const depth = new THREE.MeshBasicMaterial({ colorWrite: false });
  depth.addEventListener('dispose', () => disposed++); return { depth };
});
const depth = new BuildingDepth(scene, {}, true), mask = camera.layers.mask;
const draw = () => {
  assert(depth.group.visible); assert(camera.layers.isEnabled(BUILDING_DEPTH_LAYER));
  assert.equal(source.material, material);
  const mesh = depth.group.children[0];
  assert.equal(mesh.geometry, geometry); assert(!mesh.castShadow && !mesh.receiveShadow);
  assert.equal(mesh.layers.mask, 1 << BUILDING_DEPTH_LAYER);
  assert(mesh.matrixWorld.equals(source.matrixWorld)); assert(mesh.visible);
  return 7;
};
assert.equal(depth.render(tiles, camera, true, 0, draw), 7);
assert.equal(camera.layers.mask, mask); assert(!depth.group.visible);
depth.render(tiles, camera, true, 0, draw); assert.equal(made, 1);
for (const hide of [() => { parent.visible = false; }, () => { source.layers.disable(0); }, () => { parent.remove(source); }]) {
  hide(); depth.render(tiles, camera, true, 0, () => assert(!depth.group.children[0].visible));
  parent.visible = true; source.layers.enable(0); parent.add(source);
}
assert.throws(() => depth.render(tiles, camera, true, 0, () => { throw Error('test draw failure'); }), /test draw failure/);
assert(!depth.group.visible); assert.equal(camera.layers.mask, mask); assert.equal(source.material, material);
material.needsUpdate = true; depth.render(tiles, camera, true, 0, draw);
assert.equal(made, 2); assert.equal(disposed, 1);
source.dispose(); assert.equal(depth.group.children.length, 0); assert.equal(disposed, 2);
depth.render(tiles, camera, true, 0, draw); tiles[0].drawn = null;
depth.render(tiles, camera, true, 0, () => assert.equal(depth.group.children.length, 0));
assert.equal(disposed, 3); assert.equal(originalDisposals, 0);
tiles[0].drawn = { own: [source] }; depth.render(tiles, camera, true, 0, draw);
BUILDING_DEPTH.value = false; depth.render(tiles, camera, true, 0, () => assert(!depth.group.visible));
assert.equal(disposed, 4); BUILDING_DEPTH.value = true;
depth.render(tiles, camera, true, 0, draw); depth.render(tiles, camera, false, 0, () => assert(!depth.group.visible));
assert.equal(disposed, 5);
depth.render(tiles, camera, true, 0, draw);
depth.render(tiles, camera, true, 40, () => assert(!depth.group.visible));
assert.equal(depth.group.children.length, 0); assert.equal(disposed, 6);
for (const property of ['transparent', 'alphaTest', 'alphaHash', 'alphaToCoverage', 'depthFunc', 'displacementMap']) {
  const old = material[property]; material[property] = property === 'displacementMap' ? new THREE.Texture() : 1;
  depth.render(tiles, camera, true, 0, () => assert.equal(depth.group.children.length, 0));
  material[property] = old;
}
const fallback = new BuildingDepth(scene, {}, false);
fallback.render(tiles, camera, true, 0, () => assert.equal(fallback.group.children.length, 0));
depth.dispose(); depth.dispose(); fallback.dispose(); assert.equal(originalDisposals, 0);
assert(!scene.children.includes(depth.group));
console.log('Building depth: visibility, cutaways, camera isolation, refresh, fallback and borrowed geometry passed');
