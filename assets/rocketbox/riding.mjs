// Fit the authored riding motion to the two adult skeletons offline. Hands
// hold the grips and the balls of the feet follow the cranks or rest on pegs.
import * as T from 'three';
import { glbSkeleton } from './format.mjs';
import { PEDAL, PEG, pedalPitch } from '../../src/ridingFeet.ts';

const point = bone => bone.getWorldPosition(new T.Vector3());
const rotation = bone => bone.getWorldQuaternion(new T.Quaternion());
function turn(bone, orientation) {
  bone.quaternion.copy(rotation(bone.parent).invert().multiply(orientation)).normalize();
}
function aim(bone, tip, direction) {
  const from = point(tip).sub(point(bone)).normalize();
  const swing = new T.Quaternion().setFromUnitVectors(from, direction.clone().normalize());
  turn(bone, swing.multiply(rotation(bone)));
}
function basis(forward, across) {
  const x = forward.clone().normalize(), z = new T.Vector3().crossVectors(x, across).normalize();
  return new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(x, z.clone().cross(x), z));
}
function bendJoint(start, middle, end, goal, bend) {
  const a = start.distanceTo(middle), b = middle.distanceTo(end);
  const axis = goal.clone().sub(start), distance = axis.length();
  axis.normalize();
  const length = T.MathUtils.clamp(distance, Math.abs(a-b)+.00001, a+b-.00001);
  bend.addScaledVector(axis,-bend.dot(axis)).normalize();
  const along = (a*a-b*b+length*length)/(2*length);
  return start.clone().addScaledVector(axis,along).addScaledVector(bend,Math.sqrt(Math.max(0,a*a-along*along)));
}
function leg(upper, lower, foot, goal) {
  const hip = point(upper), knee = point(lower);
  const joint = bendJoint(hip, knee, point(foot), goal, knee.clone().sub(hip));
  aim(upper,lower,joint.sub(hip));
  aim(lower,foot,goal.clone().sub(point(lower)));
}
function arm(upper, lower, hand, goal, side) {
  // The source elbows can be almost straight. Give them a consistent
  // bend direction, back and a little out from the ribs.
  const shoulder = point(upper), pole = new T.Vector3(-1,-1,-side*.55);
  const elbow = bendJoint(shoulder, point(lower), point(hand), goal, pole);
  const upperArm = elbow.clone().sub(shoulder), forearm = goal.clone().sub(elbow);
  // Bip01 arms run along local X and flex about -Z. Set the roll from
  // the elbow plane so the sleeves and forearms follow the bend.
  turn(upper, basis(upperArm, forearm.clone().negate()));
  turn(lower, basis(forearm, upperArm));
  // Share pronation with the forearm to avoid twisting the skin
  // through a quarter turn at the wrist.
  lower.rotateX(side*.91);
}

// Directions in the cross section of the grip, from knuckle to tip.
// The thumb comes underneath from behind, the shorter little finger
// starts further back on top of the bar.
const curl = [
  [-37, -71, -32],
  [-39, -101, -144],
  [-45, -109, -160],
  [-40, -95, -139],
  [-23, -64, -110],
];

export function fittedRidingClips(mode, fps, positions, names, rotations, asset) {
  const clips=[], data=[], frames=positions.length/3, bike=mode==='bike';
  for (const [sex,model] of [['f','female-adult-01'],['m','male-adult-01']]) for (const stopped of [false,true]) {
    const {root}=glbSkeleton(asset('rocketbox/'+model+'.glb'));
    root.rotation.y=Math.PI/2;
    const bone=name=>root.getObjectByName(name), hips=bone('Bip01'), height=hips.position.y;
    const rig=names.map(bone), joints=[...rig], restOffset=new T.Vector3();
    const sides=['L','R'].map((s,i)=>{
      const get=name=>bone('Bip01_'+s+'_'+name);
      const wrist=get('Hand'), middle=get('Finger2'), index=get('Finger1'), little=get('Finger4');
      const local=b=>wrist.worldToLocal(point(b));
      const sign=i===0?1:-1;
      const frame=basis(local(middle),local(little).sub(local(index)));
      const orient=basis(new T.Vector3(1,stopped?-.16:-.36,0),new T.Vector3(0,0,-sign)).multiply(frame.invert());
      // Support the knuckles on the rubber, leaving room for the palm pad.
      const grip=bike?new T.Vector3(.37,1.03,-sign*.245):new T.Vector3(.33,1.02,-sign*.32);
      const knuckle=local(middle).multiply(wrist.getWorldScale(new T.Vector3())).applyQuaternion(orient);
      const wristAt=grip.add(new T.Vector3(.009,bike ? .033 : .035,0)).sub(knuckle);
      const fingers=[];
      for (const [f,angles] of curl.entries()) for (const [part,degrees] of angles.entries()) {
        const digit=get('Finger'+f+(part||''));
        const angle=degrees*Math.PI/180;
        const direction=new T.Vector3(Math.cos(angle),Math.sin(angle),f===0?sign*[.17,.08,-.32][part]:0).normalize();
        joints.push(digit);
        fingers.push({digit,direction});
      }
      joints.push(wrist);
      // The toe joint is near the floor, about 10 cm below the ankle.
      // Preserve the flat shoe in the bind pose and undo its outward yaw.
      const ankle=get('Foot'), toe=point(get('Toe0')).sub(point(ankle));
      const flat=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,1,0),Math.atan2(toe.z,toe.x))
        .multiply(rotation(ankle));
      const depth=point(ankle).y;
      return {get,sign,wristAt,wrist,orient,fingers,ankle,flat,depth};
    });
    const rests=joints.map(b=>b.quaternion.clone()), keys=joints.map(()=>[]), pos=[];
    for (let frame=0;frame<frames;frame++) {
      joints.forEach((b,i)=>b.quaternion.copy(rests[i]));
      hips.position.fromArray(positions,frame*3).multiplyScalar(height);
      rig.forEach((b,i)=>b.quaternion.fromArray(rotations[i],frame*4));
      // Seat height is a property of the vehicle. Preserve the small weight
      // shift in the source clip while placing each skeleton on its saddle.
      const at=point(hips);
      if (frame===0) {
        const seat=bike?new T.Vector3(-.23,.975,0):new T.Vector3(-.17,.93,0);
        // A cyclist moves forward off the saddle when stopping. On the
        // motorbike the rider shifts to the left edge of the wider seat.
        if (stopped) seat.set(bike ? -.085 : -.20, bike ? .874 : .835, bike ? -.035 : -.08);
        restOffset.copy(seat).sub(at);
      }
      hips.position.copy(hips.parent.worldToLocal(at.add(restOffset)));
      // Lean at the chest rather than overextending the elbows to reach the
      // handlebars. Keep the captured sightline as the chest pitches forward.
      const spine=bone('Bip01_Spine1'), neck=bone('Bip01_Neck');
      const chestTurn=rotation(spine), neckTurn=rotation(neck);
      const lean=angle=>turn(spine,new T.Quaternion().setFromAxisAngle(new T.Vector3(0,0,1),-angle).multiply(chestTurn));
      const reaches=()=>sides.every(({get,wristAt})=>{
        const shoulder=point(get('UpperArm')), elbow=point(get('Forearm')), wrist=point(get('Hand'));
        return shoulder.distanceTo(wristAt)<.955*(shoulder.distanceTo(elbow)+elbow.distanceTo(wrist));
      });
      // At a stop the taller cycling rig can sit further upright.
      const sitUp=bike && sex==='m' ? .20 : .06;
      const restLean=stopped ? -sitUp : 0;
      lean(restLean);
      if (!reaches()) {
        let lo=restLean, hi=.95;
        for (let n=0;n<12;n++) { const mid=(lo+hi)/2; lean(mid); if (reaches()) hi=mid; else lo=mid; }
        lean(hi);
      }
      turn(neck,neckTurn);
      for (const {get,sign,wristAt,wrist,orient,fingers,ankle,flat,depth} of sides) {
        arm(get('UpperArm'),get('Forearm'),wrist,wristAt,sign);
        turn(wrist,orient);
        for (const {digit,direction} of fingers) {
          // The last phalanx has no child bone. Its local X still points
          // to the fingertip, just as on the two preceding segments.
          const q=rotation(digit);
          const axis=new T.Vector3(1,0,0).applyQuaternion(q);
          turn(digit,new T.Quaternion().setFromUnitVectors(axis,direction).multiply(q));
        }
        const phase=Math.PI/2-2*Math.PI*frame/(frames-1)+(sign<0?Math.PI:0);
        const planted=stopped && sign===1;
        const support=planted ? new T.Vector3(bike ? -.055 : -.19,0,bike ? -.255 : -.30)
          : bike ? new T.Vector3(PEDAL.x+PEDAL.crank*Math.cos(phase),PEDAL.y+PEDAL.crank*Math.sin(phase),-sign*PEDAL.z)
          : new T.Vector3(PEG.x,PEG.y,-sign*PEG.z);
        const pitch=planted ? 0 : bike ? pedalPitch(phase,Number(stopped)) : PEG.pitch;
        const tilt=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,0,1),pitch);
        // Solve back from the load-bearing surface under the forefoot.
        // At rest place the heel under the hip and the entire sole flat.
        const lift=planted ? 0 : bike ? PEDAL.halfHeight : PEG.radius;
        // As the rider moves forward off the saddle, the right shoe
        // slides forward so the arch bears the weight on the pedal.
        const reach=bike ? (stopped ? .065 : .105) : .075;
        const offset=new T.Vector3(planted ? 0 : -reach,depth+lift,0);
        leg(get('Thigh'),get('Calf'),ankle,support.add(offset.applyQuaternion(tilt)));
        turn(ankle,tilt.multiply(flat));
      }
      pos.push(...hips.position.clone().divideScalar(height).toArray());
      joints.forEach((b,i)=>{
        const q=b.quaternion.clone().normalize(), values=keys[i];
        if (frame && q.dot(new T.Quaternion().fromArray(values,values.length-4))<0) q.set(-q.x,-q.y,-q.z,-q.w);
        values.push(...q.toArray());
      });
    }
    const motion=[],still=[],movingData=[],stillData=[];
    keys.forEach((values,i)=>{
      const packed=Int16Array.from(values,v=>Math.round(v*32767));
      if (packed.every((v,j)=>Math.abs(v-packed[j%4])<=1)) {still.push(joints[i].name);stillData.push(packed.slice(0,4));}
      else {motion.push(joints[i].name);movingData.push(packed);}
    });
    clips.push({name:mode+(stopped?'Stand':'')+(sex==='m'?'Male':''),fps,frames,joints:motion,still});
    data.push(Int16Array.from(pos,v=>Math.round(v*1000)),...movingData,...stillData);
  }
  return {clips,data};
}
