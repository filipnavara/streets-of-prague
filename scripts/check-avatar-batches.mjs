import assert from 'node:assert/strict';
import './offline-city.mjs';
import * as THREE from 'three';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
const { AvatarBatches, setAvatarBatchGPU } = await import('../src/avatarBatches.ts');
const { CompileQueue } = await import('../src/modelWarmup.ts');

const material = new THREE.MeshBasicMaterial({ side: THREE.DoubleSide });
material.customProgramCacheKey = () => 'cut-rocketbox-fixture';
function geometry(offset) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute([offset,0,0, offset+1,0,0, offset,2,0],3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute([1,0,0, 1,0,0, 1,0,0],3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute([0,0, 1,0, 0,1],2));
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute([0,1,0,0, 0,1,0,0, 0,1,0,0],4));
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute([1,0,0,0, .3,.7,0,0, 0,1,0,0],4));
  g.setIndex([0,1,2]); return g;
}
const template = new THREE.Group(), hip = new THREE.Bone(), hand = new THREE.Bone();
hip.add(hand); hand.position.y=1; template.add(hip); template.updateMatrixWorld(true);
const skeleton = new THREE.Skeleton([hip,hand]);
for (const [offset,angle] of [[0,.15],[.4,-.2]]) {
  const mesh = new THREE.SkinnedMesh(geometry(offset),material);
  mesh.bind(skeleton.clone(),new THREE.Matrix4().makeRotationZ(angle).setPosition(.2,0,0));
  mesh.castShadow=true;template.add(mesh);
}
const scene = new THREE.Scene(), root1=clone(template), root2=clone(template);
root1.position.set(10,2,-7);root2.position.set(-8,1,12);root2.rotation.y=.6;
scene.add(root1,root2);
const skins=root=>{const a=[];root.traverse(o=>{if(o.isSkinnedMesh)a.push(o)});return a};
const roots=[root1,root2], originals=roots.map(skins), originalSkeletons=originals.map(a=>a.map(m=>m.skeleton));
root2.scale.set(1.1,.8,1.25);
for(let p=0;p<2;p++)for(const mesh of originals[p])mesh.userData.dye={top:new THREE.Vector4(.25+p*.25,.5,.75,1),bottom:new THREE.Vector4(.5,.25,.125,1)};
let buffers=0, disposedMaterials=0;
setAvatarBatchGPU(count=>{
 const matrices=new THREE.Float32BufferAttribute(new Float32Array(count*16),16);
 matrices.addEventListener('dispose',()=>buffers++);
 const m=new THREE.MeshBasicMaterial();m.addEventListener('dispose',()=>disposedMaterials++);
 return {matrices,material:m,bindMaterial:()=>{}};
});
const shadows=new AvatarBatches(scene);
const people=roots.map(root=>({root,kind:0}));
const expected = roots.map(()=>[]);
function reference() {
 scene.updateMatrixWorld(true);
 for(let p=0;p<roots.length;p++) {
  expected[p]=[];
  for(const mesh of originals[p])for(let i=0;i<mesh.geometry.index.count;i++) {
   const n=mesh.geometry.index.getX(i),v=new THREE.Vector3().fromBufferAttribute(mesh.geometry.attributes.position,n);
   mesh.applyBoneTransform(n,v).applyMatrix4(mesh.matrixWorld);expected[p].push(v);
  }
 }
}
function checkPose(angle) {
 root1.children[0].children[0].rotation.z=angle;
 reference();shadows.frame(people,()=>template);scene.updateMatrixWorld(true);shadows.updateVisible();shadows.prepare();
 const batch=[...shadows.batches][0],g=batch.mesh.geometry,matrices=shadows.gpu.matrices.array;
 assert.equal(shadows.batches.size,1,'parts and identities share one shadow draw');
 assert.equal(g.instanceCount,2,'both avatars are drawn');
 assert(!batch.mesh.layers.isEnabled(0),'shadow proxy never enters the colour pass');
 for(let p=0;p<2;p++)for(let i=0;i<g.index.count;i++) {
  const n=g.index.getX(i),position=new THREE.Vector4().fromArray([...new THREE.Vector3().fromBufferAttribute(g.attributes.position,n).toArray(),1]);
  const actual=new THREE.Vector4(0,0,0,0),base=batch.base.getX(p);
  for(let j=0;j<4;j++) {
   const weight=g.attributes.skinWeight.getComponent(n,j),joint=g.attributes.skinIndex.getComponent(n,j);
   actual.add(position.clone().applyMatrix4(new THREE.Matrix4().fromArray(matrices,(base+1+joint)*16)).multiplyScalar(weight));
  }
  assert(actual.clone().sub(new THREE.Vector4(...expected[p][i].toArray(),1)).length()<2e-5,`batched vertex ${p}/${i}: ${actual.toArray()} vs ${expected[p][i].toArray()}`);
 }
 assert(originals.every(a=>a.every(m=>!m.castShadow)),'original opaque parts leave the shadow pass');
 assert(originals.every(a=>a.every(m=>m.skeleton===a[0].skeleton)),'visible parts share their identical palette');
 for(const binding of shadows.bindings) {
  const p=roots.indexOf(binding.root);
  for(let part=0;part<binding.original.length;part++) {
   const {mesh,main}=binding.original[part];assert(main,'opaque colour geometry is batched');
   const g=main.mesh.geometry,slot=Array.from({length:g.instanceCount},(_,i)=>i).find(i=>g.attributes.avatarBase.getX(i)===binding.base);
   assert.notEqual(slot,undefined,'each rig has its own colour instance');
   for(let c=0;c<4;c++)assert.equal(g.attributes.avatarTop.getComponent(slot,c),mesh.userData.dye.top.getComponent(c),'dye colours follow each rig');
   for(let i=0;i<g.index.count;i++) {
    const v=g.index.getX(i),source=mesh.geometry.index.getX(i),base=binding.base;
    const skin=(position)=>{const out=new THREE.Vector4(0,0,0,0);for(let j=0;j<4;j++)out.add(position.clone().applyMatrix4(new THREE.Matrix4().fromArray(matrices,(base+1+g.attributes.skinIndex.getComponent(v,j))*16)).multiplyScalar(g.attributes.skinWeight.getComponent(v,j)));return out;};
    const vertex=new THREE.Vector4(...new THREE.Vector3().fromBufferAttribute(g.attributes.position,v).toArray(),1);
    assert(skin(vertex).sub(new THREE.Vector4(...expected[p][part*3+i].toArray(),1)).length()<2e-5,'colour vertices match the original skin');
    const normal=new THREE.Vector4(...new THREE.Vector3().fromBufferAttribute(g.attributes.normal,v).toArray(),0);
    const actual=skin(normal).applyMatrix4(new THREE.Matrix4().fromArray(matrices,base*16));
    const reference=new THREE.Vector4(...new THREE.Vector3().fromBufferAttribute(mesh.geometry.attributes.normal,source).toArray(),0).applyMatrix4(mesh.bindMatrix);
    const sum=new THREE.Vector4(0,0,0,0);
    for(let j=0;j<4;j++) {
     const joint=mesh.geometry.attributes.skinIndex.getComponent(source,j),weight=mesh.geometry.attributes.skinWeight.getComponent(source,j);
     const bone=new THREE.Matrix4().multiplyMatrices(mesh.skeleton.bones[joint].matrixWorld,mesh.skeleton.boneInverses[joint]);
     sum.add(reference.clone().applyMatrix4(bone).multiplyScalar(weight));
    }
    sum.applyMatrix4(mesh.bindMatrixInverse);
    const expectedNormal=new THREE.Vector3(sum.x,sum.y,sum.z).applyMatrix3(new THREE.Matrix3().getNormalMatrix(mesh.matrixWorld));
    assert(new THREE.Vector3(actual.x,actual.y,actual.z).distanceTo(expectedNormal)<2e-5,'colour normals preserve bind transforms and nonuniform scale');
   }
  }
 }
}
checkPose(.2);checkPose(-.7);
shadows.setEnabled(false);
for(let p=0;p<2;p++)for(let i=0;i<2;i++)assert.equal(originals[p][i].skeleton,originalSkeletons[p][i]);
assert(originals.flat().every(m=>m.castShadow),'fallback restores original casters');
assert(originals.flat().every(m=>m.material===material),'fallback restores original materials');
const fallbackSkeleton=originals[0][0].skeleton;
fallbackSkeleton.update();const previousPalette=fallbackSkeleton.boneMatrices.slice();
root1.children[0].children[0].rotation.z=-1.1;scene.updateMatrixWorld(true);fallbackSkeleton.update();
assert(fallbackSkeleton.boneMatrices.some((v,i)=>Math.abs(v-previousPalette[i])>1e-5),'fallback palettes keep animating without a batch frame');
assert(originals.flat().every(m=>m.userData.avatarBatchMaterial===undefined),'fallback clears replacement material bookkeeping');
shadows.setEnabled(true);checkPose(.5);
const hiddenMaterials=originals[0].map(m=>m.material);
await shadows.compileOriginal(root1,async()=>assert(originals[0].every(m=>m.material===material),'fallback shaders compile on original materials'));
assert(originals[0].every((m,i)=>m.material===hiddenMaterials[i]),'compiling fallback restores batching immediately');
assert.throws(()=>shadows.compileOriginal(root1,()=>{throw new Error('compile failed');}),/compile failed/);
assert(originals[0].every((m,i)=>m.material===hiddenMaterials[i]),'failed compilation also restores batching');
const compilation = new CompileQueue(); let finishPrevious;
const previous = compilation.run(() => new Promise(resolve => finishPrevious = resolve));
const collected = compilation.run(() => shadows.compileOriginal(root1, async () => {
  assert(originals[0].every(m => m.material === material), 'queued preparation collects the real fallback materials');
}));
await Promise.resolve();
assert(originals[0].every((m,i) => m.material === hiddenMaterials[i]), 'waiting for another compiler keeps the visible batching materials');
finishPrevious(); await previous; await collected;
assert(originals[0].every((m,i) => m.material === hiddenMaterials[i]), 'queued collection restores the live material state');
shadows.frame([people[0]],()=>template);
assert(originals[1].every(m=>m.material===material&&m.castShadow),'a live rig excluded from batching retains its original rendering');
checkPose(.5);
const culled=originals[0][0],main=[...shadows.bindings].find(b=>b.root===root1).original[0].main;
culled.layers.disable(0);shadows.updateVisible();assert.equal(main.mesh.geometry.instanceCount,1,'hidden parts leave only their own colour batch');
culled.layers.enable(0);shadows.updateVisible();assert.equal(main.mesh.geometry.instanceCount,2,'visible parts return without rebuilding geometry');
culled.userData.dye.top.x=.123456789;shadows.updateVisible();const dyeVersion=main.data.version;
shadows.updateVisible();assert.equal(main.data.version,dyeVersion,'unchanged colours do not repeatedly upload because of float32 rounding');
// A preparatory draw can request the skeleton before the new world transforms
// have propagated. Its cached palette must not become this frame's upload.
shadows.frame(people,()=>template);
const movingBinding=[...shadows.bindings].find(b=>b.root===root1);
movingBinding.skeleton.update();
root1.position.x+=.4;
root1.children[0].children[0].rotation.z+=.25;
scene.updateMatrixWorld(true);
shadows.prepare();
for(let i=0;i<movingBinding.skeleton.bones.length;i++) {
 const expected=new THREE.Matrix4().multiplyMatrices(movingBinding.skeleton.bones[i].matrixWorld,movingBinding.skeleton.boneInverses[i]);
 const uploaded=new THREE.Matrix4().fromArray(shadows.gpu.matrices.array,(movingBinding.base+1+i)*16);
 assert(uploaded.elements.every((v,j)=>Math.abs(v-expected.elements[j])<2e-5),'an early skeleton read cannot freeze the uploaded pose');
}
let sourceDisposed=0;for(const m of originals[0])m.geometry.addEventListener('dispose',()=>sourceDisposed++);
shadows.dispose();
shadows.dispose();
assert.equal(sourceDisposed,0,'proxy retirement preserves visible geometry');
assert.equal(buffers,1,'shared palette GPU buffer is released once');
assert.equal(disposedMaterials,1,'factory material is released');
assert(originals.flat().every(m=>m.castShadow),'disposal restores original casters');
setAvatarBatchGPU(null);
const fallback=new AvatarBatches(scene);fallback.frame(people,()=>template);assert.equal(fallback.bindings.size,0,'legacy rendering keeps its original shadows');fallback.dispose();
// The renderer monitors the source material, not the converted node material.
// Without a visible node there, stationary batch meshes skip storage uploads
// between shadow refreshes even though the rigs inside them keep walking.
await import('../src/webgpu/avatarBatches.ts');
const { default: NodeMaterialObserver } = await import('../node_modules/three/src/materials/nodes/manager/NodeMaterialObserver.js');
const { default: NodeLibrary } = await import('../node_modules/three/src/renderers/common/nodes/NodeLibrary.js');
const { MeshBasicNodeMaterial } = await import('three/webgpu');
const { RenderObjectRefreshType } = await import('three');
const library = new NodeLibrary();
library.addMaterial(MeshBasicNodeMaterial, 'MeshBasicMaterial');
const gpuBatches = new AvatarBatches(scene);
gpuBatches.frame(people,()=>template);
for (const batch of gpuBatches.mainBatches) {
 const source = batch.mesh.material;
 const observer = new NodeMaterialObserver({ material: source, object: batch.mesh, context: {} });
 assert(observer.hasNode, 'source material exposes GPU skinning to the renderer observer');
 assert.equal(library.fromMaterial(source).positionNode, source.positionNode, 'conversion preserves the shared skinning graph');
 for (let frame = 0; frame < 4; frame++) {
  assert.equal(observer.needsRefresh({ object: batch.mesh }, { renderId: frame }), RenderObjectRefreshType.FULL,
   'every colour draw refreshes its palette without a shadow draw or object transform change');
 }
}
assert(gpuBatches.mainBatches.size > 0, 'GPU refresh check exercises visible colour batches');
gpuBatches.dispose();setAvatarBatchGPU(null);
console.log('Avatar batches: positions, normals, dyes, culling, independent rigs, animated fallback and disposal passed.');
