import * as THREE from 'three';
import { sendInstances } from './gpu.ts';
import { mirrored } from './mirror.ts';
import { PEDAL, pedalPitch } from './ridingFeet.ts';

// The contact points in assets/figures/build.py, expressed in the bicycle's
// metre frame (+X forward, Y up). The same phase drives the fitted rider.
const PAGE = 128;
const metal = new THREE.Color('#88979a'), rubber = new THREE.Color('#343735');
export class CycleCranks {
  private pages: THREE.InstancedMesh[] = [];
  private used = 0;
  private geometry = new THREE.BoxGeometry(1,1,1);
  private material = new THREE.MeshLambertMaterial();
  private local = new THREE.Matrix4();
  private world = new THREE.Matrix4();
  private size = new THREE.Vector3();
  private up = new THREE.Vector3(0,1,0);
  private direction = new THREE.Vector3();
  private turn = new THREE.Quaternion();
  constructor(private scene: THREE.Scene) {}

  begin() { this.used = 0; }

  // Pairs of metal and rubber parts, including the stand and its foot.
  private pair() {
    const page = Math.floor(this.used / PAGE);
    let mesh = this.pages[page];
    if (!mesh) {
      mesh = mirrored(new THREE.InstancedMesh(this.geometry, this.material, PAGE));
      mesh.name = 'Bicycle cranks and pedals'; mesh.frustumCulled = false;
      mesh.castShadow = mesh.receiveShadow = true; mesh.userData.sharedMatrices = true;
      for (let i=0;i<PAGE;i++) mesh.setColorAt(i,i%2 ? rubber : metal);
      this.pages.push(mesh); this.scene.add(mesh);
    }
    return mesh;
  }

  add(frame: THREE.Matrix4, phase: number, scale: number, footDown: number) {
    const angle = Math.PI/2 - 2*Math.PI*phase, x = PEDAL.crank*Math.cos(angle), y = PEDAL.crank*Math.sin(angle);
    for (let side=1; side>=-1; side-=2) {
      const mesh = this.pair();
      this.local.makeRotationZ(angle).scale(this.size.set(PEDAL.crank*scale,.021*scale,.019*scale));
      this.local.setPosition((PEDAL.x+side*x*.5)*scale,(PEDAL.y+side*y*.5)*scale,-side*.075*scale);
      mesh.setMatrixAt(this.used++ % PAGE,this.world.multiplyMatrices(frame,this.local));
      const pitch = side<0 ? pedalPitch(angle+Math.PI,footDown) : pedalPitch(angle);
      this.local.makeRotationZ(pitch)
        .scale(this.size.set(.084*scale,2*PEDAL.halfHeight*scale,.108*scale));
      this.local.setPosition((PEDAL.x+side*x)*scale,(PEDAL.y+side*y)*scale,-side*PEDAL.z*scale);
      mesh.setMatrixAt(this.used++ % PAGE,this.world.multiplyMatrices(frame,this.local));
    }
  }

  // A parked two-wheeler leans onto its left stand. Put the rubber foot
  // on the ground plane even while the frame is settling into that lean.
  stand(frame: THREE.Matrix4, lean: number, scale: number, moto: boolean) {
    const mesh = this.pair();
    const x = moto ? -.22 : -.145, z = moto ? -.131 : -.047;
    const footZ = moto ? -.31 : -.215, footY = .009 - footZ*Math.tan(lean);
    const arm = this.direction.set(-.087, footY-.31, footZ-z);
    const length = arm.length(), width = moto ? .025 : .016;
    this.turn.setFromUnitVectors(this.up,arm.normalize());
    this.local.makeRotationFromQuaternion(this.turn).scale(this.size.set(width*scale,length*scale,width*scale));
    this.local.setPosition((x-.0435)*scale,(.31+footY)*.5*scale,(z+footZ)*.5*scale);
    mesh.setMatrixAt(this.used++ % PAGE,this.world.multiplyMatrices(frame,this.local));
    this.local.makeRotationX(lean).scale(this.size.set(.05*scale,.018*scale,.035*scale));
    this.local.setPosition((x-.087)*scale,footY*scale,footZ*scale);
    mesh.setMatrixAt(this.used++ % PAGE,this.world.multiplyMatrices(frame,this.local));
  }

  end() {
    for (let i=0;i<this.pages.length;i++) {
      const mesh = this.pages[i];
      mesh.count = Math.max(0,Math.min(PAGE,this.used-i*PAGE));
      mesh.visible = mesh.count>0;
      if (mesh.visible) sendInstances(mesh);
    }
  }
}
