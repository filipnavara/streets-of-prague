import * as THREE from 'three';
import { sendInstances } from './gpu.ts';
import { LAMP_POLE_WEAR, worn } from './wear.ts';
import { galvanised } from './zinc.ts';

// Twenty nearby fixtures share their source models, with one instanced draw
// per shape and light colour. Only gas lanterns need a second, clear-glass pass.
const LIMIT = 20;
const GAS = new THREE.Color(0xffd79b);
type Model = () => THREE.BufferGeometry;

export class CloseLanterns {
  street = false;
  private count = 0;
  private level = 0;
  private batches = new Map<number, THREE.InstancedMesh>();
  private geometries = new Map<Model, THREE.BufferGeometry>();
  private bodies = new Map<THREE.Color, THREE.MeshStandardMaterial>();
  private mask?: THREE.DataTexture;
  private panes?: THREE.MeshPhongMaterial;

  begin() {
    this.count = 0;
    for (const mesh of this.batches.values()) mesh.count = 0;
  }

  private metal(colour: THREE.Color) {
    let material = this.bodies.get(colour);
    if (!material) {
      // The luminous faces sample the white texel. The same geometry shows
      // their unlit colours during the day, without lighting the metalwork.
      if (!this.mask) {
        this.mask = new THREE.DataTexture(new Uint8Array([0,0,0,255,255,255,255,255]), 2, 1);
        this.mask.minFilter = this.mask.magFilter = THREE.NearestFilter;
        this.mask.needsUpdate = true;
      }
      material = new THREE.MeshStandardMaterial({ vertexColors:true, roughness:.52, metalness:.18,
        emissive:colour, emissiveMap:this.mask, emissiveIntensity:this.level });
      // Weathered as the far poles are: the zinc mottled, rain streaks down the shaft and
      // grime kicked up round the foot, in world space so no two poles match.
      material.customProgramCacheKey = () => 'close-lamp-worn';
      worn(galvanised(material), LAMP_POLE_WEAR);
      this.bodies.set(colour, material);
    }
    return material;
  }

  add(kind: number, build: Model | undefined, matrix: THREE.Matrix4, original: THREE.InstancedMesh, distance2: number, colour = GAS) {
    if (!this.street || !build || !original.parent || distance2 > 40**2 || this.count >= LIMIT) return false;
    const key = kind * 0x1000000 + colour.getHex();
    let mesh = this.batches.get(key);
    if (!mesh) {
      let geometry = this.geometries.get(build);
      if (!geometry) {
        geometry = build();
        this.geometries.set(build, geometry);
      }
      const body = this.metal(colour);
      if (geometry.groups.length) {
        this.panes ??= new THREE.MeshPhongMaterial({ vertexColors:true, transparent:true, opacity:.18, depthWrite:false,
          shininess:72, specular:0xadb9b6, side:THREE.FrontSide });
        mesh = new THREE.InstancedMesh(geometry, [body,this.panes], LIMIT);
        mesh.name = 'Close gas lantern '+kind;
      } else {
        mesh = new THREE.InstancedMesh(geometry, body, LIMIT);
        mesh.name = 'Close electric lamp '+kind+' '+colour.getHexString();
      }
      mesh.frustumCulled = false;
      mesh.count = 0;
      mesh.layers.mask = original.layers.mask;
      this.batches.set(key, mesh);
      original.parent.add(mesh);
    }
    mesh.setMatrixAt(mesh.count++, matrix);
    this.count++;
    return true;
  }

  lit(amount: number) {
    if (this.level === amount * 2.8) return;
    this.level = amount * 2.8;
    for (const body of this.bodies.values()) body.emissiveIntensity = this.level;
  }

  finish() {
    for (const mesh of this.batches.values()) {
      mesh.visible = mesh.count > 0;
      if (mesh.visible) sendInstances(mesh);
    }
  }
}
