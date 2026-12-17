import * as T from 'three';
import { axlesOf, type CarPool } from './car.ts';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { Towing } from './towing.ts';

type Bay={x:number;y:number;h:number;length:number;width:number};
class Parts {
  private parts: T.BufferGeometry[] = [];
  private add(g: T.BufferGeometry, color: number, x: number, y: number, z: number, roll: number) {
    const c = new T.Color(color);
    const rgb = new Float32Array(g.attributes.position.count * 3);
    for (let i = 0; i < rgb.length; i += 3) c.toArray(rgb, i);
    g.setAttribute('color', new T.BufferAttribute(rgb, 3));
    this.parts.push(g.rotateZ(roll).translate(x, y, z));
  }
  box(c: number, x: number, y: number, z: number, l: number, h: number, w: number, roll = 0) {
    this.add(new T.BoxGeometry(l, h, w), c, x, y, z, roll);
  }
  drum(c: number, x: number, y: number, z: number, r: number, h: number, axis = 'y', top = r) {
    const g = new T.CylinderGeometry(top, r, h, 16);
    if (axis === 'z') g.rotateX(Math.PI / 2);
    this.add(g, c, x, y, z, axis === 'x' ? Math.PI / 2 : 0);
  }
  mesh() {
    const mesh = new T.Mesh(mergeGeometries(this.parts), new T.MeshLambertMaterial({ vertexColors: true }));
    mesh.castShadow = mesh.receiveShadow = true;
    return mesh;
  }
}

class BayMarker {
  private last?:Bay;
  private mesh?:T.Mesh<T.BufferGeometry,T.MeshBasicMaterial>;
  constructor(private scene:T.Scene, private ground:(x:number,y:number)=>number) {}

  update(bay?:Bay) {
    if(this.last===bay) return;
    this.last=bay;
    if(this.mesh) {
      this.mesh.removeFromParent();
      this.mesh.geometry.dispose();
      this.mesh.material.dispose();
      this.mesh=undefined;
    }
    if(!bay) return;
    const {x,y,h,length,width}=bay;
    const points:number[]=[], co=Math.cos(h), si=Math.sin(h);
    const vertex=(u:number,v:number)=>{
      const a=x+co*u-si*v, b=y+si*u+co*v;
      points.push(a,this.ground(a,b)+.09,-b);
    };
    const stripe=(u:number,v:number,l:number,d:number)=>{
      vertex(u,v);vertex(u+l,v);vertex(u+l,v+d);
      vertex(u,v);vertex(u+l,v+d);vertex(u,v+d);
    };
    const end=length/2-.35, side=width/2;
    for(const sign of [-1,1]) {
      for(let u=-end;u<end;u+=.5) stripe(u,sign*side-.07,Math.min(.5,end-u),.14);
      for(let v=-side;v<side;v+=.48) stripe(sign*end-.1,v,.2,.3);
    }
    const geometry=new T.BufferGeometry();
    geometry.setAttribute('position',new T.Float32BufferAttribute(points,3));
    this.mesh=new T.Mesh(geometry,new T.MeshBasicMaterial({color:0x5ee6a8,side:T.DoubleSide}));
    this.mesh.name='parking-bay';
    this.scene.add(this.mesh);
  }
}

const black=0x23282b, steel=0x949fa1, yellow=0xf9bc19, red=0xd33828;
function platform(winch:boolean) {
  const b=new Parts();
  b.box(black,-1.34,1.15,0,5.32,.1,2.44);
  b.box(steel,-1.34,1.22,0,5.3,.05,2.38);
  if(winch) {
    b.box(yellow,1.54,1.19,0,.63,.17,2.44);
    b.drum(steel,1.59,1.51,0,.21,.65,'z');
    for(const z of [-.38,.38]) b.drum(black,1.59,1.51,z,.25,.1,'z');
    for(const z of [-1.12,1.12]) {
      b.box(yellow,1.72,1.96,z,.18,1.54,.15);
      for(let j=0;j<4;j++) b.box(red,1.62,1.42+j*.34,z,.025,.17,.15);
    }
    b.box(yellow,1.72,2.69,0,.2,.17,2.38);
    for(const y of [1.92,2.22,2.52]) b.box(black,1.72,y,0,.07,.07,2.21);
  } else b.drum(black,1.63,1.39,0,.32,.6);
  for(const sign of [-1,1]) {
    const z=sign*1.22;
    b.box(yellow,-1.34,1.2,z,5.32,.22,.07);
    b.box(black,-1.34,1.252,sign*.77,5.2,.015,.42);
    for(let i=0;i<17;i++) b.box(steel,-3.82+i*.31,1.267,sign*.77,.045,.02,.4);
    for(let i=0;i<5;i++) {
      b.box(i%2 ? red : 0xffffff,-3.88+i*.15,1.2,z*1.035,.13,.21,.02,-.35);
      b.box(i%2 ? red : 0xffffff,-4.01,1.2,sign*(.58+i*.145),.025,.22,.145);
    }
    for(const x of [-3.1,-2,-.9,.2,1.2]) b.box(black,x,1.19,z*1.035,.105,.05,.025);
    if(winch) continue;
    b.box(black,1.63,1.26,sign*.68,.45,.34,1.14);
    b.box(yellow,1.63,1.31,sign*1.16,.41,.35,.2);
  }
  return b.mesh();
}
function ease(t:number) {
  const f=T.MathUtils.clamp(t,0,1);
  return f*f*(3-2*f);
}
const mix=T.MathUtils.lerp;
const up=new T.Vector3(0,1,0);
const vector=(x:number,y:number,z:number)=>new T.Vector3(x,y,z);

// Telescoping members, wheel cradles and four slings, all in truck coordinates.
function crane() {
  const root=new T.Group();
  const bar=new T.BoxGeometry(), materials=new Map<number,T.MeshLambertMaterial>();
  function member(color:number,width:number,depth=width) {
    if(!materials.has(color)) materials.set(color,new T.MeshLambertMaterial({color}));
    const m=new T.Mesh(bar,materials.get(color));
    m.castShadow=true;
    root.add(m);
    const dir=new T.Vector3();
    return (a:T.Vector3,b:T.Vector3,on=true)=>{
      m.visible=on;
      if(!on) return;
      m.position.lerpVectors(a,b,.5);
      m.scale.set(width,dir.subVectors(b,a).length(),depth);
      m.quaternion.setFromUnitVectors(up,dir.normalize());
    };
  }
  const main=member(black,.38), outer=member(black,.32), slide=member(steel,.21);
  const ram=member(yellow,.13), piston=member(steel,.085), hook=member(black,.07);
  const legs=[-1,1].map(sign=>({sign,beam:member(black,.23),leg:member(steel,.14),foot:member(black,.36)}));
  const frame=member(yellow,.14);
  const corners=Array.from({length:4},()=>({cross:member(black,.09),strap:member(0xf57721,.055),shoe:member(yellow,.11,.21)}));
  const pose=new T.Matrix4(),local=new T.Matrix4();
  function update(pool:CarPool,tow:Towing) {
    const {truck,load,phase,from,progress}=tow, w=load?.car;
    root.visible=!!truck && !tow.winch(truck) && !!w && pool.matrixOf(truck,root.matrix);
    if(!root.visible || !w) return;
    root.matrixWorldNeedsUpdate=true;
    // Play the cycle in reverse for a yard return. Clear the deck before slewing.
    const t=phase==='deploy' ? progress : phase==='ready' ? 1 : phase==='lift' ? 1+progress*2 :
      phase==='unload' ? 3*(1-progress) : 3;
    const spread=ease(t*4)*ease((3-t)*4), swing=ease((t-1.54)/.64);
    const rise=ease((t-1)/.54), settle=ease((t-2.18)/.35);
    const x=mix(from.x,-1.35,swing), z=from.z*(1-swing), y=1.84*rise-.57*settle;
    const h=mix(from.h,Math.cos(from.h)<0 ? Math.sign(from.h)*Math.PI : 0,swing);
    local.makeRotationY(h).setPosition(x,y,z);
    pool.carry(w,pose.multiplyMatrices(root.matrix,local));
    const at=(a:number,b:number,c:number)=>vector(a,b,c).applyMatrix4(local);
    const extended=ease((t-.18)/.8)*ease((3-t)/.47);
    const base=vector(1.63,1.45,0);
    const joint=vector(1.63,2.98+extended*2.35,-.67*(1-extended));
    const tip=vector(1.63,2.85,1.08).lerp(vector(x,4.36+y,z),extended);
    main(base,joint);
    outer(joint,joint.clone().lerp(tip,.63));
    slide(joint.clone().lerp(tip,.6),tip);
    const a=base.clone().lerp(joint,.57), b=joint.clone().lerp(tip,.31);
    ram(a,a.clone().lerp(b,.62)); piston(a.clone().lerp(b,.6),b);
    for(const {sign,beam,leg,foot} of legs) {
      const out=sign*(1.12+spread*.82), bottom=.85*(1-spread)+.06;
      beam(vector(1.63,1.25,sign*.75),vector(1.63,1.25,out));
      leg(vector(1.63,1.25,out),vector(1.63,bottom,out));
      foot(vector(1.63,bottom,out),vector(1.63,bottom+.1,out));
    }
    const attached=t>=.97 && t<=2.54;
    const {front,rear}=axlesOf(w), half=w.spec.W/2+.1;
    hook(tip,at(0,2.12,0),attached);
    frame(at(front,2.12,0),at(rear,2.12,0),attached);
    corners.forEach(({cross,strap,shoe},i)=>{
      const u=i<2 ? front : rear, v=i%2 ? half : -half;
      cross(at(u,2.12,0),at(u,2.12,v),attached);
      strap(at(u,2.12,v),at(u,.16,v),attached);
      shoe(at(u-.38,.16,v),at(u+.38,.16,v),attached);
    });
  }
  root.matrixAutoUpdate=false;
  root.name='recovery-crane';
  return {root,update};
}

// The tray slides on a pivot at the back of the chassis. Sample the ramp
// under each axle so the nose rises first and the back wheels follow.
function rollback() {
  const cable=new T.Mesh(new T.CylinderGeometry(.026,.026,1,7),new T.MeshBasicMaterial({color:0x282727}));
  const pivot=new T.Matrix4(), local=new T.Matrix4(), world=new T.Matrix4();
  const a=new T.Vector3(), b=new T.Vector3();
  function update(pool:CarPool,tow:Towing,rig:T.Object3D,truck:T.Matrix4) {
    const {load,phase,progress,from}=tow, w=load?.car;
    if(!w) return;
    const t=phase==='deploy' ? progress : phase==='ready' ? 1 : phase==='lift' ? 1+2*progress :
      phase==='unload' ? 3*(1-progress) : 3;
    const down=ease(t)*ease((3-t)/.8);
    const pull=ease((t-1)/1.2);
    const pitch=.305*down, slide=3.87*down;
    pivot.makeRotationZ(pitch).setPosition(-4,1.27,0);
    pivot.multiply(local.makeTranslation(4-slide,-1.27,0));
    rig.matrix.multiplyMatrices(truck,pivot);
    const centre=a.set(-1.35,1.27,0).applyMatrix4(pivot);
    const x=mix(from.x,centre.x,pull), z=from.z*(1-pull);
    const rearFirst=Math.cos(from.h)<0;
    const h=mix(from.h,rearFirst ? Math.sign(from.h)*Math.PI : 0,pull);
    const {front,rear}=axlesOf(w);
    const height=(u:number)=>Math.max(0,1.27+(x+u*Math.cos(pitch)+4)*Math.tan(pitch));
    const f=rearFirst ? -rear : front, r=rearFirst ? -front : rear;
    const y=(height(r)*f-height(f)*r)/(f-r);
    const angle=Math.asin((height(f)-height(r))/(f-r));
    local.makeRotationZ(angle).multiply(world.makeRotationY(h)).setPosition(x,y,z);
    pool.carry(w,world.multiplyMatrices(truck,local));
    cable.visible=t>.9 && t<2.8;
    a.set(1.61,1.54,0).applyMatrix4(rig.matrix);
    b.set((rearFirst ? -1 : 1)*w.spec.L/2,.37,0).applyMatrix4(world);
    cable.position.lerpVectors(a,b,.5);
    cable.scale.y=b.sub(a).length();
    cable.quaternion.setFromUnitVectors(up,b.normalize());
  }
  return {cable,update};
}

export class TowView {
  private ramp=rollback();
  private carrier=new T.Matrix4();
  private revision=-1;
  private bays:BayMarker[];
  private rigs:ReturnType<typeof platform>[]=[];
  private lift=crane();
  constructor(private scene:T.Scene,ground:(x:number,y:number)=>number,private tow:Towing) {
    this.bays=tow.yards.map(()=>new BayMarker(scene,ground));
    scene.add(this.lift.root,this.ramp.cable);
  }
  update(pool:CarPool,x:number,y:number,revision:number) {
    // A tile can finish loading after the first frame in range. Restamp
    // the lines against its actual street height, just as parked cars do.
    if(revision!==this.revision) {
      this.revision=revision;
      for(const bay of this.bays) bay.update();
    }
    const {yards,truck}=this.tow;
    this.ramp.cable.visible=false;
    yards.forEach((s,i)=>{
      const bay=this.bays[i];
      if(Math.hypot(s.x-x,s.y-y)<150) bay.update(s);
      else bay.update();
      if(s.car && !this.rigs[i]) {
        const rig=this.rigs[i]=platform(s.winch);
        rig.name='recovery-platform';
        if(!s.winch) {
          const folded=new Parts();
          folded.box(black,1.63,2.18,-.34,.4,1.72,.38);
          folded.box(black,1.63,2.85,.19,.38,.35,1.75);
          folded.box(steel,1.63,2.49,.38,.22,.21,1.36);
          folded.box(yellow,1.63,2.21,.1,.18,1.12,.18,.1);
          rig.add(folded.mesh());
        }
        rig.matrixAutoUpdate=false;
        this.scene.add(rig);
      }
      const rig=this.rigs[i];
      if(!rig) return;
      rig.visible=!!s.car && !s.car.burnt && pool.matrixOf(s.car,rig.matrix);
      if(!s.winch) rig.children[0].visible=truck!==s.car;
      else if(rig.visible && truck && truck===s.car) this.ramp.update(pool,this.tow,rig,this.carrier.copy(rig.matrix));
      rig.matrixWorldNeedsUpdate=true;
    });
    this.lift.update(pool,this.tow);
  }
}
