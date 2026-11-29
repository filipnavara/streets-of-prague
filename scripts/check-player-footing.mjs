import assert from 'node:assert/strict';
import * as THREE from 'three';
import { readFileSync } from 'node:fs';
import { glbSkeleton } from '../assets/rocketbox/format.mjs';
import { AVATARS, readClips } from '../src/rocketboxClips.ts';
import { PlayerFooting } from '../src/playerFooting.ts';
import { DriverExit } from '../src/driverExit.ts';

const root=new THREE.Group(), feet=[];
for(const [side,offset] of [['L',.13],['R',-.13]]) {
  const leg=[];
  let parent=root;
  for(const [name,xyz] of [['Thigh',[offset,.91,0]],['Calf',[0,-.43,.08]],['Foot',[0,-.395,-.095]],['Toe0',[0,-.065,.15]]]) {
    const joint=new THREE.Bone(); joint.name='Bip01_'+side+'_'+name; joint.position.fromArray(xyz);
    parent.add(joint); leg.push(joint); parent=joint;
  }
  feet.push(leg);
}
const rig=new PlayerFooting(root), vector=()=>new THREE.Vector3();
const lengths = () => feet.map(([hip,knee,foot]) => [hip.getWorldPosition(vector()).distanceTo(knee.getWorldPosition(vector())),
  knee.getWorldPosition(vector()).distanceTo(foot.getWorldPosition(vector()))]);
const before=lengths();
const rotations=()=>feet.flatMap(leg=>leg.map(j=>j.quaternion.clone()));
const base=rotations();
rig.apply(1/30,()=>0,0,1);
assert(rotations().every((q,i)=>q.angleTo(base[i])<1e-7),'flat paving keeps the captured keys');
const slope=(x,z)=>.19*x+.23*z, normal=new THREE.Vector3(-.19,1,-.23).normalize();
for(let i=0;i<45;i++){rig.restore();rig.apply(1/30,slope,0,1);}
for(const [i,leg] of feet.entries()){
  const foot=leg[2],up=new THREE.Vector3(0,1,0).applyQuaternion(foot.getWorldQuaternion(new THREE.Quaternion()));
  assert(up.dot(normal)>.997,'a planted shoe follows a continuous uphill surface');
  assert(lengths()[i].every((v,k)=>Math.abs(v-before[i][k])<1e-7),'leg segments retain their length');
}
const held=rotations();
for(let i=0;i<15;i++){rig.restore();rig.apply(0,slope,0,1);}
assert(rotations().every((q,i)=>q.angleTo(held[i])<1e-6),'a paused stance does not gain rotation');
rig.restore();rig.apply(1/30,()=>NaN,0,1);
assert(rotations().every((q,i)=>q.angleTo(base[i])<1e-7),'a missing floor releases the adjustment');
rig.release();rig.apply(1/30,()=>-3,0,1);
assert(rotations().every((q,i)=>q.angleTo(base[i])<1e-7),'a foot does not reach down a high drop');
console.log('Grounded soles, unchanged bone lengths, frozen poses, missing floors and ledges passed');

rig.release();
const plantedToe=feet[0][3].getWorldPosition(vector());
rig.apply(1/60,()=>0,0,1,0,1);
rig.restore();
root.position.z+=.035;
rig.apply(1/60,()=>0,0,1,.025,1);
assert(feet[0][3].getWorldPosition(vector()).distanceTo(plantedToe)<.003,'contact holds the toe as the hips advance');
rig.release();
assert(rotations().every((q,i)=>q.angleTo(base[i])<1e-6),'a released plant leaves the next action its original pose');

const bytes=readFileSync('public/rocketbox/actions.bin');
const source=readClips(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)).getin;
for (const [name] of AVATARS) {
  const {root}=glbSkeleton('public/rocketbox/'+name+'.glb');
  const hips=root.getObjectByName('Bip01'), clip=source.clone();
  for (let i=0;i<clip.tracks[0].values.length;i++) clip.tracks[0].values[i]*=hips.position.y;
  const mixer=new THREE.AnimationMixer(root), action=mixer.clipAction(clip);
  action.setLoop(THREE.LoopOnce,1);action.clampWhenFinished=true;action.play();mixer.update(clip.duration);
  const seated=hips.getWorldPosition(vector()), footing=new PlayerFooting(root);
  const front=new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(0,1,0),Math.PI/2);
  const bones=['L','R'].flatMap(side=>['Thigh','Calf','Foot','Toe0'].map(b=>root.getObjectByName('Bip01_'+side+'_'+b)));
  const original=bones.map(b=>b.quaternion.clone());
  for (const roll of [0,Math.PI/2,Math.PI,-Math.PI/2]) {
    footing.release();root.position.set(0,0,0);root.quaternion.identity();root.scale.setScalar(1);
    const seat=new THREE.Matrix4().compose(new THREE.Vector3(3,2,-4),
      new THREE.Quaternion().setFromEuler(new THREE.Euler(.13,.7,roll)),new THREE.Vector3(.83,.83,.83));
    const exit=new DriverExit(seat,5,3,false);
    exit.place(root,seated,front);root.quaternion.multiply(front);
    const inverse=seat.clone().invert();
    const segments=()=>['L','R'].map(side=>{
      const at=b=>root.getObjectByName('Bip01_'+side+'_'+b).getWorldPosition(vector());
      return [at('Thigh').distanceTo(at('Calf')),at('Calf').distanceTo(at('Foot'))];
    }).flat();
    const before=segments();
    footing.sit(seat,1);
    for (const b of bones.filter(b=>/_(Foot|Toe0)$/.test(b.name))) {
      const y=b.getWorldPosition(vector()).applyMatrix4(inverse).y;
      assert(y>=-.12001,`${name} ${b.name} stays above the cabin floor at roll ${roll}: ${y}`);
    }
    const after=segments();
    assert(after.every((v,i)=>Math.abs(v-before[i])<1e-4),`${name}: seated knees retain leg lengths: ${before} -> ${after}`);
    footing.release();
    assert(bones.every((b,i)=>b.quaternion.equals(original[i])),'leaving the seat restores the animation');
  }
}
console.log('All 14 seated avatars: upright, side and roof rolls, unchanged leg lengths and restored poses passed');
