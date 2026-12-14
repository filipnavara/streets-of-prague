// Verify the shipped contact points, including between the 24 Hz baked keys.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import * as THREE from 'three';
import { glbSkeleton } from '../assets/rocketbox/format.mjs';
import { AVATARS, readClips } from '../src/rocketboxClips.ts';
import { PEDAL, PEG, pedalPitch } from '../src/ridingFeet.ts';

const bytes=fs.readFileSync(new URL('../public/rocketbox/actions.bin',import.meta.url));
const library=readClips(bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength));
let maxHand=0, maxBlend=0, maxFoot=0, maxFlex=0;
for (const [name,sex] of AVATARS) {
  const {root}=glbSkeleton(new URL('../public/rocketbox/'+name+'.glb',import.meta.url));
  root.rotation.y=Math.PI/2;
  const height=root.getObjectByName('Bip01').position.y;
  const position=n=>root.getObjectByName(n).getWorldPosition(new THREE.Vector3());
  const neutral=new Map(['L','R'].map(s=>[s,root.getObjectByName('Bip01_'+s+'_Foot').quaternion.clone()]));
  for (const vehicle of ['bike','moto']) {
    const bike=vehicle==='bike', mixer=new THREE.AnimationMixer(root);
    const [ride,stand]=['','Stand'].map(suffix=>{
      const clip=library[vehicle+suffix+(sex==='m'?'Male':'')].clone();
      const pelvis=clip.tracks[0];
      pelvis.values=pelvis.values.map(x=>x*height);
      return mixer.clipAction(clip).play();
    });
    for (const down of [0,.5,1]) for (let i=0;i<96;i++) {
      const phase=i/96;
      ride.setEffectiveWeight(1-down).time=phase*ride.getClip().duration;
      stand.setEffectiveWeight(down).time=phase*stand.getClip().duration;
      mixer.update(0);
      for (const [side,sign] of [['L',1],['R',-1]]) {
        const n='Bip01_'+side+'_', where=`${name} ${vehicle} ${side} phase ${phase} foot down ${down}`;
        const grip=bike?new THREE.Vector3(.37,1.03,-sign*.245):new THREE.Vector3(.33,1.02,-sign*.32);
        const wrist=position(n+'Hand'), elbow=position(n+'Forearm'), knuckle=position(n+'Finger2');
        const error=knuckle.distanceTo(grip.clone().add(new THREE.Vector3(.009,bike ? .033 : .035,0)));
        assert(elbow.x<wrist.x && -sign*elbow.z>.18,'Elbow folded inward: '+where);
        assert(wrist.clone().sub(elbow).angleTo(knuckle.clone().sub(wrist))<.55,'Bent wrist: '+where);
        // A palm at the correct height can still leave the fingers dangling.
        // The last knuckles straddle the bar and the fingertips point back
        // under it, opposite the thumb. Bip01's terminal bones run along X.
        for (let f=0;f<5;f++) {
          const tip=root.getObjectByName(n+'Finger'+f+'2');
          const offset=tip.getWorldPosition(new THREE.Vector3()).sub(grip);
          const axis=new THREE.Vector3(1,0,0).transformDirection(tip.matrixWorld);
          assert(Math.hypot(offset.x,offset.y)<.05 && (f===0
            ? offset.x<-.01 && axis.x>.5 : offset.x>.015 && axis.x<-.25),`Digit ${f}: ${where}`);
        }
        // A contact point can stay put even as the instep folds onto the
        // shin. Limit the ankle's total rotation relative to the calf.
        const foot=root.getObjectByName(n+'Foot');
        const flex=foot.quaternion.angleTo(neutral.get(side));
        maxFlex=Math.max(maxFlex,flex);
        assert(flex<.56,'Bent ankle: '+where);
        // The left shoe is between the pedal or peg and the ground during the blend.
        if (down===.5) {
          maxBlend=Math.max(maxBlend,error);
          assert(error<.012,'Grip during transition: '+where);
          continue;
        }
        const angle=Math.PI/2-2*Math.PI*phase+(sign<0?Math.PI:0);
        const planted=down && sign===1;
        const pitch=planted ? 0 : bike ? pedalPitch(angle,down) : PEG.pitch;
        const target=bike?new THREE.Vector3(PEDAL.x+PEDAL.crank*Math.cos(angle),PEDAL.y+PEDAL.crank*Math.sin(angle),-sign*PEDAL.z)
                         :new THREE.Vector3(PEG.x,PEG.y,-sign*PEG.z);
        const normal=new THREE.Vector3(-Math.sin(pitch),Math.cos(pitch),0);
        if (planted) target.set(bike?-.055:-.19,0,bike?-.255:-.30);
        else target.addScaledVector(normal,bike ? PEDAL.halfHeight : PEG.radius);
        // In the shoe's local centimetres X points down and Y forward.
        const sole=foot.localToWorld(new THREE.Vector3(10,planted ? 0 : bike ? (down ? 6.5 : 10.5) : 7.5,0));
        const up=new THREE.Vector3(-1,0,0).transformDirection(foot.matrixWorld);
        assert(up.angleTo(normal)<.05,'Shoe tilted off support: '+where);
        maxHand=Math.max(maxHand,error); maxFoot=Math.max(maxFoot,sole.distanceTo(target));
        assert(error<.008 && sole.distanceTo(target)<.009,where);
      }
    }
    mixer.stopAllAction();
  }
}
const mm=v=>(v*1000).toFixed(1)+' mm';
console.log(`All ${AVATARS.length} riding rigs: worst knuckle error ${mm(maxHand)}, mid-transition ${mm(maxBlend)}, sole error ${mm(maxFoot)}, max ankle rotation ${THREE.MathUtils.radToDeg(maxFlex).toFixed(1)} degrees.`);
