import * as T from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { KTX2Loader } from 'three/examples/jsm/loaders/KTX2Loader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import { clone } from 'three/examples/jsm/utils/SkeletonUtils.js';
import { AVATARS, CLIPS, inPlace, readClips } from './rocketboxClips.ts';
import { dyeMaterial } from './avatarDyes.ts';
import { bagMaterial, bagOn, courierBag } from './courierBag.ts';
import { costume, type Role } from './missionCast.ts';

const models: Record<Role,string> = {
  publican:'female-adult-14', director:'female-adult-05', mechanic:'male-adult-07',
  witness:'male-adult-13', regular:'male-adult-04', conductor:'male-adult-17',
  driver:'male-adult-10', courier:'female-adult-08', tourist:'male-adult-01',
  inspector:'business-female-02', bride:'female-adult-11', tycoon:'business-male-03',
};

function bridalVeil(model: T.Object3D) {
  const head = model.getObjectByName('Bip01_Head')!;
  const fabric = new T.PlaneGeometry(1,1,32,12);
  const pos = fabric.attributes.position;
  for (let i=0;i<pos.count;i++) {
    const u = pos.getX(i)*2, v = .5-pos.getY(i);
    const fold = .016*Math.cos(u*22)*v;
    pos.setXYZ(i, u*(.075+.28*Math.sqrt(v)), .16-.76*v,
      -.09-.22*Math.sqrt(v)+.10*u*u+fold);
  }
  fabric.computeVertexNormals();
  const veil = new T.Mesh(fabric,new T.MeshPhongMaterial({
    color:0xfff9f1,side:T.DoubleSide,transparent:true,opacity:.66,depthWrite:false,
  }));
  head.getWorldPosition(veil.position);
  head.attach(veil);
}

let clips: Promise<ReturnType<typeof readClips>> | undefined;
let loader: GLTFLoader | undefined;

// The film uses a separate WebGL context, even when the city uses WebGPU.
// Decode just the cast for this shot. Runners share meshes but have independent rigs.
export async function filmCast(renderer: T.WebGLRenderer, roles: Role[]) {
  if (!loader) {
    const textures = new KTX2Loader().setTranscoderPath('rocketbox/').detectSupport(renderer);
    loader = new GLTFLoader().setKTX2Loader(textures).setMeshoptDecoder(MeshoptDecoder);
  }
  clips ??= fetch('rocketbox/clips.bin').then(r => r.arrayBuffer()).then(readClips)
    .catch(error => { clips = undefined; throw error; });
  const animations = clips;
  const cast = new Map<Role, T.Group>();
  await Promise.all([...new Set(roles)].map(async role => {
    try {
      const [model] = await Promise.all([loader!.loadAsync('rocketbox/'+models[role]+'.glb'), animations]);
      model.scene.traverse(o => {
        if (!(o instanceof T.SkinnedMesh)) return;
        o.geometry.morphAttributes = {};
        o.morphTargetInfluences = o.morphTargetDictionary = undefined;
        o.castShadow = o.receiveShadow = true;
        o.frustumCulled = false;
      });
      cast.set(role,model.scene);
    } catch (error) { console.warn('Film actor unavailable',role,error); }
  }));
  const moves = cast.size ? await animations : {};
  let runner = 0;
  const colours = ['#d72d21','#07707b','#1c5287','#edb334','#8e3950'];
  return {
    actor(role: Role, cue: string, prop: T.Object3D) {
      const template = cast.get(role);
      if (!template) return;
      const model = clone(template);
      const shirt = new T.Color(cue==='run' ? colours[runner++ % colours.length] : costume(role).shirt);
      model.traverse(o => {
        if (o instanceof T.SkinnedMesh && o.material.name.endsWith('_body')) {
          o.material = dyeMaterial(o.material,models[role],o);
          o.userData.dye.top.set(shirt.r,shirt.g,shirt.b,1);
        }
      });
      const sex = AVATARS.find(([name]) => name === models[role])![1];
      const hips = model.getObjectByName('Bip01')!.position.y;
      const mixer = new T.AnimationMixer(model);
      const action = (name:string) => mixer.clipAction(inPlace(moves[sex+'_'+name],hips)[0]).play();
      const idle = action('idle_neutral_01'), gait = action(cue==='run' ? CLIPS.run : CLIPS.walk);
      const root = new T.Group();
      root.add(model,prop);
      if (role==='bride') bridalVeil(model);
      if (role==='courier' && cue!=='run') {
        const spine = model.getObjectByName('Bip01_Spine2')!;
        const torso = { back:-.13, top:.12 }, at = bagOn(torso);
        const bag = new T.Mesh(courierBag(costume(role).shirt,torso),bagMaterial.clone());
        bag.scale.setScalar(1/spine.getWorldScale(new T.Vector3()).x);
        bag.position.set(at.up,at.forward,0).multiplyScalar(bag.scale.x);
        bag.rotation.set(Math.PI,0,-Math.PI/2);
        bag.castShadow = true;
        spine.add(bag);
      }
      const arm = (side:string) => ['UpperArm','Forearm','Hand'].map(part =>
        model.getObjectByName('Bip01_'+side+'_'+part)!);
      const left = arm('L'), right = arm('R');
      const from = new T.Vector3(), to = new T.Vector3(), q = new T.Quaternion(), turn = new T.Quaternion();
      // Aim in the actor's frame, preserving the captured twist and arm lengths.
      function aim(joint:T.Object3D, child:T.Object3D, x:number,y:number,z:number,weight=1) {
        joint.getWorldQuaternion(q).invert();
        from.copy(child.position).normalize();
        to.set(x,y,z).normalize().applyQuaternion(root.quaternion).applyQuaternion(q);
        turn.setFromUnitVectors(from,to);
        joint.quaternion.multiply(turn.slerp(identity,1-weight));
      }
      const identity = new T.Quaternion();
      const lifted = ['slate','toast','deal','reveal'].includes(cue);
      const wave = cue==='hail'||cue==='miss';
      if (cue==='toast') prop.scale.setScalar(.72);
      if (cue==='slate') prop.scale.setScalar(.7);
      if (cue==='deal' || cue==='reveal') prop.scale.setScalar(.8);
      function pose(t:number,walk:number,gesture:number) {
        gait.weight = Math.min(1,walk);
        idle.weight = 1-gait.weight;
        mixer.setTime(t);
        if (lifted) {
          const toast = cue==='toast';
          aim(left[0],left[1],toast ? .42 : .12,-1+.32*gesture,.32+.43*gesture);
          aim(left[1],left[2],toast ? .04 : -.3,.08+(toast ? .93 : .23)*gesture,1);
        }
        if (cue==='slate') {
          aim(right[0],right[1],-.28,-.85,.7);
          aim(right[1],right[2],.54,.9,1);
        } else if (gesture && cue!=='toast') {
          aim(right[0],right[1],-.48,wave ? .32 : -.72,.69,gesture);
          aim(right[1],right[2],.22*Math.sin(t*9),wave ? 1 : .42,wave ? .22 : 1,gesture);
        }
        if (prop.visible) {
          left[2].getWorldPosition(prop.position);
          root.worldToLocal(prop.position);
          prop.position.y -= lifted ? 0 : .065;
          prop.position.z += cue==='toast' ? .02 : lifted ? .075 : 0;
        }
      }
      return { root, pose };
    },
    dispose() {
      for (const template of cast.values()) template.traverse(o => {
        if (!(o instanceof T.SkinnedMesh)) return;
        for (const value of Object.values(o.material)) if (value instanceof T.Texture) value.dispose();
        o.material.dispose();
        o.geometry.dispose();
      });
      cast.clear();
    },
  };
}
