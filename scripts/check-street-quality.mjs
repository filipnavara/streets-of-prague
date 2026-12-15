// Street budgets, deterministic sliced grass, tree LOD and headset frame targets.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import './offline-city.mjs';
import * as THREE from 'three';
const { STREET_QUALITY, STREET_TIERS } = await import('../src/streetQuality.ts');
const { lawnElements, grassLimit, LAWN_CELL } = await import('../src/map/lawn.ts');
const { footSurfaces } = await import('../src/map/footing.ts');
const { onPolygons } = await import('../src/map/geo.ts');
const { StreetGrass, setGrassMaterial } = await import('../src/streetGrass.ts');
const { streetTreeGeometry } = await import('../src/map/streetTree.ts');
const { AutoTier, customFrom } = await import('../src/graphics.ts');
const { LifeSize } = await import('../src/rocketbox.ts');
const { VR } = await import('../src/vr.ts');
const { inStreetCone } = await import('../src/streetView.ts');
const { firstPersonOptions, setFirstPersonOptions } = await import('../src/streetView.ts');
assert.equal(firstPersonOptions.vrShortView,false,'VR keeps the long view by default');
setFirstPersonOptions({vrShortView:true},false);
assert.equal(firstPersonOptions.vrShortView,true,'short VR view can be selected independently');
setFirstPersonOptions({vrShortView:false},false);
const { retainTilePrograms, Surfaces, tunnelEarthView } = await import('../src/surface.ts');
const geometry = { position: new Float32Array(9), normal: new Float32Array(9), index: new Uint32Array([0,1,2]) };
const pavement = new Surfaces([
  { geometry, base: true, order: -1000, color: '#888888' },
  { geometry, order: -910, pattern: 'paint', color: '#ffffff' },
]);
const [early, cover] = pavement.group.children.filter(m => !m.material.colorWrite).sort((a,b) => a.renderOrder - b.renderOrder);
assert(!cover.visible, 'no extra ground pass overhead');
tunnelEarthView(false, true);
assert(cover.visible && cover.renderOrder > 0 && cover.position.y > early.position.y, 'tighten depth after solid street details');
for (const layer of pavement.group.children.filter(m => m.material.colorWrite))
  assert(early.renderOrder < layer.renderOrder && layer.renderOrder < cover.renderOrder, 'paint keeps the original ground clearance');
tunnelEarthView(true);
assert(!cover.visible, 'do not paint earth over the tunnel');
tunnelEarthView(false, false);
pavement.dispose();
const props = new WeakMap(), programA={}, programB={}; let rendererDisposed=0, materialDisposed=0;
const fakeRenderer={properties:{get:m=>props.get(m)??{}},dispose:()=>rendererDisposed++};
const retained=retainTilePrograms(fakeRenderer), owners=[new THREE.MeshBasicMaterial(),new THREE.MeshBasicMaterial(),new THREE.MeshBasicMaterial()];
owners.forEach(m=>m.addEventListener('dispose',()=>materialDisposed++));
props.set(owners[0],{programs:new Map([['a',programA]])});props.set(owners[1],{programs:new Map([['a',programA]])});props.set(owners[2],{programs:new Map([['b',programB]])});
assert(retained.keep(owners[0]) && retained.keep(owners[0]),'the retained owner survives repeated retirement');
assert(!retained.keep(owners[1]),'a duplicate program does not retain another material');
owners[1].dispose();assert(retained.keep(owners[2]));assert.equal(retained.size,2);
fakeRenderer.dispose();assert.equal(materialDisposed,3,'renderer disposal releases retained owners');assert.equal(rendererDisposed,1);
retained.release();assert.equal(materialDisposed,3,'release is idempotent');
const headRig = new THREE.Object3D();
headRig.rotation.y = -Math.PI / 2; headRig.updateMatrixWorld(true);
const eyePose = { quaternion: new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0), Math.PI/2) };
const tracked = Object.assign(Object.create(VR.prototype), { active:true, renderer:{xr:{getCamera:()=>({cameras:[eyePose]})},getRenderTarget:()=>null},rig:headRig,
  frames:0,since:0,queue:[],daydream:{touched:false,click:false,app:false,plus:false,minus:false},lastInput:500,headH:Math.PI,headPitch:0 });
tracked.frame(500,1/60,{move:0,turn:0});
assert(Math.abs(tracked.headH-Math.PI/2)<1e-6,'visibility uses the current eye pose in the world rig');
eyePose.quaternion.setFromAxisAngle(new THREE.Vector3(1,0,0),Math.PI/3);
tracked.frame(510,1/60,{move:0,turn:0});
assert(Math.abs(tracked.headPitch-Math.PI/3)<1e-6,'a new head tilt is available before rendering');
const half = Math.PI / 3;
const visible = (x,y,h=0) => inStreetCone(x,y,Math.cos(h),Math.sin(h),Math.sin(half),Math.cos(half),45);
assert(visible(200,0), 'distant cars ahead remain visible');
assert(visible(-40,0) && visible(0,40), 'nearby off-screen casters and headlights remain');
assert(!visible(-100,0) && !visible(0,200), 'distant cars behind and outside the expanded cone are skipped');
assert(visible(0,200,Math.PI/2) && !visible(0,-100,Math.PI/2), 'turning the head rotates the view cone');

// Cross-check the fast ground query against the original ray crossing,
// including negative band boundaries, holes and overlapping surface types.
const square = (x, y, d) => [[x,y], [x+d,y], [x+d,y+d], [x,y+d]];
const parks = [[square(-15,-12,28), square(-8,-4,9)], [square(-5,-2,3)]];
const roads = [[[[1,-8],[9,0],[1,8],[-1,0]]]], dirt = [[square(-8,-8,6)]];
const footing = footSurfaces({ park:parks },{ pavement:roads, dirt });
const onRoad = onPolygons(roads), onPark = onPolygons(parks), onDirt = onPolygons(dirt);
for (let x = -17; x <= 17; x += .25) for (let y = -17; y <= 17; y += .25) {
  assert.equal(footing(x,y), onRoad(x,y) ? 'hard' : onDirt(x,y) ? 'gravel' : onPark(x,y) ? 'grass' : 'hard');
}

const hash = createHash('sha256'), lawn = new StreetGrass();
lawn.ground = { grass: (x, y) => Math.sin(x * .7) + Math.cos(y * .4) > .2, height: (x, y) => Math.sin(x * .1) * .3 + y * .02 };
lawn.made = new THREE.MeshLambertMaterial();
for (const [i, j] of [[0, 0], [-2, 3], [4, -5]]) {
  const job = lawn.build(i, j);
  let step, slices = 0;
  do { step = job.next(); slices++; } while (!step.done);
  assert(slices > 40, 'grass placement yields throughout each cell');
  const mesh = step.value;
  if (mesh) {
    assert(mesh.renderOrder > cover.renderOrder, 'grass follows the close ground depth pass');
    for (const a of [mesh.geometry.index, ...Object.values(mesh.geometry.attributes)]) hash.update(new Uint8Array(a.array.buffer));
    const { blade, position, corner } = mesh.geometry.attributes;
    for (let k = 0; k < position.count; k += 4) {
      if (k) assert(blade.getY(k) >= blade.getY(k-4), 'tuft ranks increase');
      for (const root of [k, k+1]) {
        const x = position.getX(root) + corner.getX(root), y = -position.getZ(root) - corner.getZ(root);
        assert(lawn.ground.grass(x,y), 'grass roots stay on the lawn');
        assert(Math.abs(lawn.ground.height(x,y) - position.getY(root) - corner.getY(root) - .012) < .0001);
      }
    }
    const count = mesh.geometry.index.count;
    assert.equal(lawnElements(0, blade.array), count);
    assert.equal(lawnElements(32, blade.array), 0);
    for (let d=0; d<31; d+=.25) {
      const kept = lawnElements(d, blade.array);
      assert(kept % 6 === 0 && kept <= count);
      if (kept < count) assert(grassLimit(blade.getY(kept / 6 * 4)) < d - LAWN_CELL * Math.SQRT1_2,
        'only fully faded cards can be skipped');
    }
    mesh.geometry.dispose();
  } else hash.update('empty');
}
// Pin the interleaved layout across positive and negative cells, including all attributes.
assert.equal(hash.digest('hex'), '4097729973f8d88b5f4195a416f338b8bf7602d0235b689528fca7b0ba9389ef');
lawn.made.dispose();

setGrassMaterial(() => new THREE.MeshLambertMaterial(), { value: true });
const sliced = new StreetGrass(), realPerformance = globalThis.performance;
let now = 0, queries = 0;
Object.defineProperty(globalThis, 'performance', { configurable: true, value: { now: () => now } });
try {
  const ground = { grass: () => { now += .2; queries++; return false; }, height: () => 0 };
  sliced.street(true, 0, 0, ground, 1);
  assert(queries <= 32 && sliced.pending, 'a costly empty cell does not monopolise a frame');
  const old = sliced.pending;
  sliced.street(true, 0, 0, ground, 2);
  assert.notEqual(sliced.pending, old, 'new terrain cancels unfinished placement');
  sliced.street(false);
  assert.equal(sliced.pending, null, 'leaving street view cancels placement');
  sliced.made.dispose();
} finally { Object.defineProperty(globalThis, 'performance', { configurable: true, value: realPerformance }); }

function leaves(g) {
  const out = [], part = g.attributes.part;
  for (let i = 0; i < part.count; i++) if (part.getX(i) === 0) {
    for (const name of ['position', 'branchAnchor', 'normal', 'uv', 'part']) {
      const a = g.attributes[name];
      for (let c = 0; c < a.itemSize; c++) out.push(a.getComponent(i, c));
    }
  }
  return out;
}
function checkBark(g) {
  const { position, normal, part, uv } = g.attributes;
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), n = new THREE.Vector3();
  let branchFaces = 0;
  for (let i = 0; i < g.index.count; i += 3) {
    const ids = [g.index.getX(i), g.index.getX(i + 1), g.index.getX(i + 2)];
    if (part.getX(ids[0]) !== 1) continue;
    a.fromBufferAttribute(position, ids[0]);
    b.fromBufferAttribute(position, ids[1]).sub(a);
    c.fromBufferAttribute(position, ids[2]).sub(a);
    const face = b.cross(c);
    assert(ids.every(id => face.dot(n.fromBufferAttribute(normal, id)) > 0), 'the bark faces out around each bend');
    const along = ids.map(id => uv.getY(id));
    if (along[0] >= 0) {
      assert(Math.max(...along) > Math.min(...along), 'bark grain advances along each branch segment');
      branchFaces++;
    }
  }
  assert(branchFaces > 0, 'the wood includes textured side branches');
}
function checkAttachments(g) {
  const { position, branchAnchor, part } = g.attributes;
  assert.equal(position.data, branchAnchor.data, 'anchors share the position buffer');
  assert(position.data.shared, 'disposing a page preserves the shared attachment buffer');
  const point = i => new THREE.Vector3().fromBufferAttribute(position, i);
  const wood = [];
  // Tube rings duplicate their seam. Their unique vertices average to their
  // centre, where every bough, fork and spray attaches, at all wood detail levels.
  for (let i = 0; i < part.count && part.getX(i) === 1;) {
    const first = i++, centre = point(first);
    while (i < part.count && part.getX(i) === 1 && point(i).distanceToSquared(point(first)) > 1e-12) centre.add(point(i++));
    assert(i < part.count && point(i).distanceToSquared(point(first)) < 1e-12, 'each wooden ring closes');
    wood.push(centre.divideScalar(i - first));
    i++;
  }
  let cards = 0;
  for (let i = 0; i < part.count; i++) if (part.getX(i) === 0) {
    const root = new THREE.Vector3().fromBufferAttribute(branchAnchor, i);
    for (let j = 1; j < 4; j++) {
      assert(root.distanceTo(new THREE.Vector3().fromBufferAttribute(branchAnchor, i+j)) < 1e-7,
        'all corners fit and sway around the same attachment');
    }
    const base = point(i).add(point(i+1)).multiplyScalar(.5);
    const tip = point(i+2).add(point(i+3)).multiplyScalar(.5);
    assert(base.lerp(tip,.08).distanceTo(root) < 1e-6, 'the card stem lies on its attachment');
    assert(wood.some(at => at.distanceTo(root) < 1e-6), 'every spray joins a wooden ring');
    cards++; i+=3;
  }
  assert(cards > 0, 'attachment checks cover twig sprays');
}
for (const [seed, boughs, low, medium, high] of [[5, 9, 846, 954, 1350], [9, 13, 1152, 1292, 1828]]) {
  const full = streetTreeGeometry(seed, boughs, 3), originalLeaves = leaves(full);
  assert(full.index.count / 3 <= high, 'full tree fits the previous triangle budget');
  checkBark(full);
  checkAttachments(full);
  for (const detail of [.5, .75]) {
    const reduced = streetTreeGeometry(seed, boughs, 3, detail);
    assert(reduced.index.count / 3 <= (detail === .5 ? low : medium), 'reduced tree stays within its tier');
    checkBark(reduced);
    checkAttachments(reduced);
    assert(reduced.index.count < full.index.count, 'lower tiers reduce wood triangles');
    assert.deepEqual(leaves(reduced), originalLeaves, 'leaf placement and crown silhouette stay intact');
    reduced.dispose();
  }
  full.dispose();
}

let previous = { avatars: 0, avatarReach: 0, carReach: 0, treeWood: 0, vrScale: 0 };
for (const tier of ['lowest', 'low', 'medium', 'high', 'ultra']) {
  const budget = STREET_TIERS[tier];
  for (const key of ['avatars', 'avatarReach', 'carReach', 'treeWood', 'vrScale']) assert(budget[key] >= previous[key], `${tier}: ${key} scales in order`);
  previous = budget;
}
assert.deepEqual(STREET_QUALITY, STREET_TIERS.high, 'startup budget retains High detail');
const presets = ['lowest', 'low', 'medium', 'high', 'ultra'].map(customFrom);
for (const key of ['maxRatio', 'samples', 'shadowSize', 'crowd', 'traffic', 'view', 'aniso']) {
  for (let i = 1; i < presets.length; i++) assert(presets[i][key] >= presets[i - 1][key], `${key}: higher tiers never reduce the budget`);
}
assert.equal(presets[0].maxRatio, .75, 'Lowest can reduce shading below Low, even on a 1x screen');
assert.equal(presets[0].shadowSize, 512, 'Lowest has a smaller sun shadow budget than Low');
assert.equal(presets[1].samples, 0, 'Low prioritises throughput over MSAA');
assert.deepEqual(presets.map(p => p.crowd), [.25, .5, .75, 1, 1], 'background crowds scale with CPU budgets');
assert.equal(presets[2].samples, 0, 'Medium keeps MSAA in the higher tiers');
assert.equal(presets[3].samples, 4, 'High retains smooth edges');
const custom = customFrom('low');
custom.crowd = 2;
assert.equal(customFrom('low').crowd, .5, 'custom changes do not mutate the preset');
for (const tier of ['lowest', 'medium', 'ultra']) {
  Object.assign(STREET_QUALITY, STREET_TIERS[tier]);
  const avatars = new LifeSize(new THREE.Scene(), null);
  avatars.on = true; avatars.reach = STREET_QUALITY.avatarReach;
  avatars.baseKinds = Array(14).fill(0);
  avatars.kinds = [{ standing: ['idle'], clips: { idle: { duration: 1 }, umbrella: { duration: 1 } } }];
  avatars.pose = () => {};
  avatars.take = kind => ({ kind, pos: new THREE.Vector3(), last: new THREE.Vector3(), turn: new THREE.Quaternion(), t: {}, w: {}, want: {} });
  const group = { self: false, lifeSize: true };
  for (let id = 0; id < 40; id++) avatars.claim(group, id, new THREE.Matrix4().makeTranslation(3 + id / 100, 0, 0), { name: 'idle', phase: 0 }, -1);
  assert.equal(avatars.live.size, STREET_QUALITY.avatars, `${tier}: actual avatar claims obey the cap`);
  assert(avatars.claim({ ...group, self: true }, 0, new THREE.Matrix4(), { name: 'idle', phase: 0 }, -1), 'the player keeps a detailed avatar even at the cap');
}
Object.assign(STREET_QUALITY, STREET_TIERS.high);

// Exercise session entry/re-entry without granting permissions or claiming to
// emulate stereo rendering. In-session canvas DPR is tested in check-graphics.
const savedGlobals = Object.fromEntries(['window', 'document', 'navigator'].map(k => [k, Object.getOwnPropertyDescriptor(globalThis, k)]));
try {
  const events = [], xr = { isPresenting: false,
    setFramebufferScaleFactor: scale => { assert(!xr.isPresenting, 'never resize an active XR framebuffer'); events.push(scale); },
    setSession: async () => { xr.isPresenting = true; },
  };
  const session = new EventTarget(); session.end = async () => { xr.isPresenting = false; session.dispatchEvent(new Event('end')); };
  Object.defineProperty(globalThis, 'window', { configurable: true, value: { requestAnimationFrame: () => 1 } });
  Object.defineProperty(globalThis, 'document', { configurable: true, value: { body: { classList: { add() {}, remove() {} } } } });
  Object.defineProperty(globalThis, 'navigator', { configurable: true, value: { xr: { requestSession: async () => session } } });
  const vr = Object.assign(Object.create(VR.prototype), { renderer: { xr }, active: false, scale: null, queue: [], nativeRAF: () => 1 });
  await vr.enter();
  assert.equal(events.at(-1), .75, 'High allocates the existing VR scale');
  Object.assign(STREET_QUALITY, STREET_TIERS.low);
  await session.end(); await vr.enter();
  assert.equal(events.at(-1), .55, 're-entry picks up the tier reached in the previous session');
  await session.end(); vr.scale = .6; await vr.enter();
  assert.equal(events.at(-1), .6, 'vrscale overrides the tier');
  await session.end();
} finally {
  Object.assign(STREET_QUALITY, STREET_TIERS.high);
  for (const [key, descriptor] of Object.entries(savedGlobals)) {
    if (descriptor) Object.defineProperty(globalThis, key, descriptor); else delete globalThis[key];
  }
}
const auto = new AutoTier('high', () => false);
for (let i = 0; i < 60; i++) assert.equal(auto.record(22, 1000 + i * 22), null, 'desktop holds 45 FPS');
auto.target(1000 / 60, 3000);
let next;
for (let i = 0; i < 60; i++) next = auto.record(22, 7000 + i * 22);
assert.equal(next, 'medium', 'a headset steps down below its refresh budget');
auto.target(25, 10000);
for (let i = 0; i < 60; i++) assert.equal(auto.record(22, 14000 + i * 22), null, 'leaving XR restores desktop target');
console.log('Street quality: exact grass geometry, frame slices/cancellation, tree leaves, avatar caps, XR re-entry/override and refresh target passed.');
