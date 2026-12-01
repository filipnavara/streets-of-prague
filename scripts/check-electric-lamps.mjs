import assert from 'node:assert/strict';
import * as THREE from 'three';
import { streetArm, streetGlobe, streetPendant } from '../src/electricLampModels.ts';
import { armLamp, globeLamp, hungLamp } from '../src/lampmodels.ts';
import { CloseLanterns } from '../src/closeLanterns.ts';

const grey = new THREE.MeshBasicMaterial();
const fixtures = [
  { make: () => streetArm(7.5,false), origin:[1.68,1.6,0], target:[1.68,7.62,0] },
  { make: () => streetArm(7.5,true), origin:[1.68,1.6,0], target:[1.68,7.62,0] },
  { make: () => streetGlobe(5.5), origin:[3,1.6,0], target:[0,5.5,0] },
  { make: () => streetPendant(6.3), origin:[0,1.6,0], target:[0,6.25,0] },
];
for (const { make, origin, target } of fixtures) {
  const mesh = new THREE.Mesh(make(), grey);
  const a = new THREE.Vector3(...origin), b = new THREE.Vector3(...target);
  const ray = new THREE.Raycaster(a,b.clone().sub(a).normalize());
  const first = ray.intersectObject(mesh)[0];
  assert(first && Math.abs(first.uv.x - .75) < 1e-5, 'the lamp glass or optic is visible from below');
  assert(first.point.distanceTo(b) < .28, 'the flare anchor is inside or beside the luminous surface');
  assert.equal(mesh.geometry.groups.length, 0, 'all the electric fixture parts share one draw');
  mesh.geometry.dispose();
}
for (const [simple, triangles] of [[armLamp(7.5),256], [globeLamp(5.5),208], [hungLamp(6.3),76]]) {
  assert.equal(simple.getAttribute('position').count / 3, triangles);
  assert(!simple.getAttribute('uv'), 'the overhead model has no extra emissive attribute');
  simple.dispose();
}

const street = new THREE.Group();
const original = new THREE.InstancedMesh(armLamp(7.5),grey,50);
original.layers.enable(3);
street.add(original);
const lod = new CloseLanterns();
lod.street = true;
lod.lit(1);
const sodium = new THREE.Color('#ffa850'), warm = new THREE.Color('#ffcf8f'), neutral = new THREE.Color('#f1ece0');
for (const [index, colour] of [sodium,warm,neutral,warm].entries()) {
  const matrix = new THREE.Matrix4().makeTranslation(index,2,-3);
  assert(lod.add(0, fixtures[colour === sodium ? 1 : 0].make, matrix, original, 20**2,colour));
}
lod.finish();
const batches = street.children.filter(mesh => mesh !== original);
assert.equal(batches.length, 3, 'one batch per bulb colour');
const [older,led,cool] = batches;
assert.equal(led.count,2);
assert.equal(led.geometry,cool.geometry, 'both LED colours share one source geometry');
assert.notEqual(led.geometry,older.geometry, 'the amber lamp uses a sodium bowl');
assert(older.material.emissive.equals(sodium) && led.material.emissive.equals(warm) && cool.material.emissive.equals(neutral));
assert(batches.every(mesh => mesh.material.emissiveIntensity > 0 && mesh.layers.mask === original.layers.mask));
const transform = new THREE.Matrix4();
led.getMatrixAt(1,transform);
assert.deepEqual(transform.elements.slice(12,15),[3,2,-3]);
lod.lit(0);
assert(batches.every(mesh => mesh.material.emissiveIntensity === 0));
lod.street = false;
lod.begin();
lod.finish();
assert(batches.every(mesh => !mesh.visible && mesh.count === 0));
console.log('Close electric fixtures, visible optics, flare positions, night colours, shared geometry and overhead budgets passed.');
