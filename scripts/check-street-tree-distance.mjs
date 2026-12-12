// A mixed page must keep each surveyed tree exactly once through camera
// movement, an overhead switch, and reuse by another tile.
import assert from 'node:assert/strict';
import * as THREE from 'three';
import './offline-city.mjs';
const { TreePool, STREET_TREES, CANOPY_LEAVES, setStreetTreeMaterial } = await import('../src/trees.ts');

setStreetTreeMaterial(() => new THREE.MeshLambertMaterial(), { value: true });
const pool = new TreePool(new THREE.Scene(), 8);
function data(xs) {
  const n = xs.length, matrices = new Float32Array(n * 16);
  xs.forEach((x, i) => new THREE.Matrix4().makeTranslation(x, 3 + i, 0).toArray(matrices, i * 16));
  return { matrices, count: n, big: 0, shrubs: 0, conifers: 0,
    colours: Float32Array.from({ length: 3*n }, (_, i) => .02*i),
    yearly: Float32Array.from(xs, (_, i) => .1*i),
    outlines: Float32Array.from({ length: 8*n }, (_, i) => .75+i*.005) };
}
function rows(mesh) {
  const attrs = [mesh.instanceMatrix, mesh.instanceColor, ...['yearly','outlineA','outlineB'].map(n => mesh.geometry.getAttribute(n))];
  return Array.from({ length: mesh.count }, (_, i) => attrs.flatMap(a => Array.from(a.array.subarray(i*a.itemSize,(i+1)*a.itemSize))));
}
try {
  const [p] = pool.add('first', data([0,145,180,300]));
  const original = rows(p.mesh);
  const fullRim = { ...p.mesh.geometry.drawRange };
  pool.street(true,0,0);
  const street = p.street, matrices = street.instanceMatrix;
  const simpleRim = p.mesh.geometry.userData.simpleShadowRange;
  assert(simpleRim.count < fullRim.count);
  assert.deepEqual(p.mesh.geometry.drawRange, simpleRim, 'distant crowns use the simpler rim');
  const sunCamera = new THREE.PerspectiveCamera();
  p.mesh.onBeforeShadow(null, null, null, sunCamera);
  p.mesh.onAfterShadow();
  assert.deepEqual(p.mesh.geometry.drawRange, simpleRim, 'the shadow pass restores the distant main draw');
  assert.deepEqual(rows(street),original.slice(0,2));
  assert.deepEqual(rows(p.mesh),original.slice(2));
  assert.equal(pool.stats().trees[0],4);
  const version = matrices.version;
  pool.street(true,0,0); pool.street(true,8,0);
  assert.equal(matrices.version,version,'no upload while the selection is the same');
  pool.street(true,40,0);
  assert.deepEqual(rows(street),original.slice(0,3));
  assert.deepEqual(rows(p.mesh),original.slice(3));
  STREET_TREES.individual = false;
  pool.street(true,40,0);
  assert.deepEqual(rows(street),original);
  assert.equal(p.mesh.visible,false);
  STREET_TREES.individual = true;
  pool.street(false);
  assert.deepEqual(p.mesh.geometry.drawRange, fullRim, 'normal overhead zoom restores the original crown');
  assert.deepEqual(rows(p.mesh),original,'overhead restores every original attribute and its order');
  assert.equal(street.visible,false);
  pool.remove('first');
  const [reused] = pool.add('other',data([800,55]));
  assert.equal(reused,p);
  pool.street(true,0,0);
  assert.equal(p.street.instanceMatrix,matrices,'reuse keeps the GPU buffer');
  assert.deepEqual(rows(p.street).map(r=>r[12]),[55]);
  assert.deepEqual(rows(p.mesh).map(r=>r[12]),[800]);
  pool.remove('other');
  const [direction] = pool.add('direction', data([-114,-36,24,141]));
  const camera = new THREE.PerspectiveCamera(60,1.65,.1,800);
  camera.position.set(0,2,0); camera.lookAt(100,2,0);
  pool.street(true,0,0,camera);
  assert.deepEqual(rows(direction.street).map(r=>r[12]),[-36,24,141], 'nearby casters remain detailed behind the player');
  assert.deepEqual(rows(direction.mesh).map(r=>r[12]),[-114], 'the far off-screen tree retains a crown');
  const uploads = direction.street.instanceMatrix.version;
  camera.lookAt(100,2,4); pool.street(true,0,0,camera);
  assert.equal(direction.street.instanceMatrix.version,uploads,'small head turns reuse the packed instances');
  camera.lookAt(-100,2,0); pool.street(true,0,0,camera);
  assert.deepEqual(rows(direction.street).map(r=>r[12]),[-114,-36,24], 'turning makes the other distant tree detailed');
  camera.lookAt(0,100,0); pool.street(true,0,0,camera);
  assert.deepEqual(rows(direction.street).map(r=>r[12]),[-114,-36,24,141], 'looking into the canopy restores the full circle');
  pool.street(false); assert.deepEqual(rows(direction.mesh).map(r=>r[12]),[-114,-36,24,141]);
  const [pine] = pool.add('spruce', { ...data([12]), conifers: 1 });
  pool.canopy(false, true);
  assert(!pine.mesh.visible && pine.canopy.visible, 'no opaque cone under the street boughs');
  const geometry = pine.canopy.geometry;
  assert(geometry.drawRange.count <= 334 * 3 && pine.canopy.castShadow, 'spruce fits the combined budget and casts a shadow');
  CANOPY_LEAVES.value = true;
  pool.canopy(true, false);
  assert(pine.mesh.visible && pine.canopy.visible && !pine.canopy.castShadow, 'overhead core and its original shadow return');
  assert.equal(geometry.drawRange.count, 154 * 3, 'overhead uses the original spray budget');
  CANOPY_LEAVES.value = false;
  pool.canopy(false, false);
  assert(pine.mesh.visible && !pine.canopy.visible, 'plain overhead fallback');
  pool.remove('spruce');
  console.log('Individual ranges, view direction, stable uploads, overhead restoration and tile reuse passed');
} finally { STREET_TREES.individual=true; pool.dispose(); }
