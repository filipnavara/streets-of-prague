import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { sendInstances } from './gpu.ts';
import { mirrored } from './mirror.ts';
import { cutAway } from './shading.ts';

export { passengerCabin } from './cabinGeometry.ts';

// The real driver meshes are a single baked seated pose of the same Rocketbox
// people used on foot. Only occupied close cars draw one. Cars of the same
// driver kind share their instance pages, including across different body types.
let seatedSource: Promise<THREE.Object3D> | undefined;
export function seatedPeople() {
  return seatedSource ??= new GLTFLoader().loadAsync('car-drivers.glb').then(gltf => gltf.scene).catch(error => {
    seatedSource = undefined; throw error;
  });
}
// Takes a seat (its world matrix, at the pelvis) if it can draw someone there.
export type SeatRig = (seat: THREE.Matrix4) => boolean;
type DriverKind = { geometry: THREE.BufferGeometry; height: number; pages: THREE.InstancedMesh[]; count: number };
export class SeatedDrivers {
  private kinds: DriverKind[] = [];
  private scene: THREE.Scene;
  private material = cutAway(new THREE.MeshLambertMaterial({ vertexColors: true, color: new THREE.Color().setScalar(0.78) }), 'rocketbox');
  private local = new THREE.Matrix4();
  private world = new THREE.Matrix4();
  private scale = new THREE.Vector3();
  private loading = false;
  private retryAt = 0;
  constructor(scene: THREE.Scene) { this.scene = scene; }
  private async load() {
    this.loading = true;
    try {
      const source = await seatedPeople();
      if (!this.prepare(source)) throw new Error('Car driver meshes missing');
    } catch (e) {
      this.retryAt = performance.now() + 60000;
      console.warn('Seated drivers could not load', e);
    } finally { this.loading = false; }
  }
  private prepare(source: THREE.Object3D) {
    const meshes = ['seated_driver_0', 'seated_driver_1', 'seated_driver_police'].map(
      name => source.getObjectByName(name) as THREE.Mesh | undefined);
    if (meshes.some(node => !node?.isMesh || !node.geometry.hasAttribute('color'))) return false;
    for (const node of meshes as THREE.Mesh[]) {
      const geometry = node.geometry;
      geometry.computeBoundingBox();
      const kind = { geometry, height: geometry.boundingBox!.max.y, pages: [], count: 0 };
      this.kinds.push(kind);
      this.page(kind);
    }
    return this.kinds.length > 0;
  }
  private page(kind: DriverKind) {
    const mesh = mirrored(new THREE.InstancedMesh(kind.geometry, this.material, 64));
    mesh.count = 0; mesh.visible = false; mesh.frustumCulled = false;
    mesh.castShadow = mesh.receiveShadow = true;
    mesh.userData.sharedMatrices = true;
    this.scene.add(mesh);
    kind.pages.push(mesh);
  }
  *meshes() { for (const k of this.kinds) yield* k.pages; }
  begin() { for (const k of this.kinds) k.count = 0; }
  put(layout: readonly number[], plate: number, officer: boolean, matrix: THREE.Matrix4, dent?: [number, number], rig?: SeatRig) {
    return this.putAt(layout[9] - .14, layout[3] + .205, -layout[10], layout[5], plate, officer, matrix, dent, rig);
  }
  // `dent`: how far in a crumpled door has pushed the driver and the share of the
  // height the car keeps over them (seatDent in car.ts).
  // `rig` may draw a full avatar in the seat instead of the baked mesh.
  putAt(x: number, pelvis: number, z: number, roof: number, variant: number, officer: boolean, matrix: THREE.Matrix4, dent?: [number, number], rig?: SeatRig) {
    if (!this.kinds.length) {
      if (!this.loading && performance.now() >= this.retryAt) void this.load();
      return;
    }
    const k = this.kinds[officer && this.kinds[2] ? 2 : variant % 2];
    if (!k) return;
    const [inward, keep] = dent ?? [0, 1];
    const size = Math.min(1.01, (roof - 0.115 - pelvis) / k.height) * keep;
    this.local.makeTranslation(x, pelvis * keep, z - Math.sign(z) * Math.min(inward, Math.abs(z))).scale(this.scale.setScalar(size));
    this.world.multiplyMatrices(matrix, this.local);
    if (rig?.(this.world)) return this.world;
    const i = k.count++, batch = Math.floor(i / 64);
    if (!k.pages[batch]) this.page(k);
    k.pages[batch].setMatrixAt(i % 64, this.world);
    return this.world;
  }
  end() {
    for (const k of this.kinds) for (let i = 0; i < k.pages.length; i++) {
      const mesh = k.pages[i];
      mesh.count = Math.max(0, Math.min(64, k.count - i * 64));
      mesh.visible = mesh.count > 0;
      if (mesh.count) sendInstances(mesh);
    }
  }
}
