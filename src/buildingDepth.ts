import * as THREE from 'three';

// A colourless building draw lets hidden ground fail its depth test before shading.
// Layer 9 belongs only to the main camera while this draw is in progress.
export const BUILDING_DEPTH_LAYER = 9;
export const BUILDING_DEPTH = { value: new URLSearchParams(globalThis.location?.search ?? '').get('buildingDepth') !== 'off' };
type Materials = { depth: THREE.Material };
let makeGPU: ((renderer: THREE.WebGLRenderer, material: THREE.Material) => Materials | null) | null = null;
export function setBuildingDepthGPU(make: typeof makeGPU) { makeGPU = make; }
type Tile = { drawn: { own: THREE.Mesh[]; group?: THREE.Group } | null };
type Pair = { source: THREE.Mesh; material: THREE.Material; version: number; mesh: THREE.Mesh<THREE.BufferGeometry, THREE.Material>; seen: number; release: () => void };

export class BuildingDepth {
  readonly group = new THREE.Group();
  private pairs = new Map<THREE.Mesh, Pair>();
  private epoch = 0;
  private candidates = new WeakMap<object, THREE.Mesh[]>();
  constructor(private scene: THREE.Scene, private renderer: THREE.WebGLRenderer, readonly supported: boolean) {
    this.group.name = 'Building depth'; this.group.visible = false;
    scene.add(this.group);
  }

  private release(pair: Pair) {
    pair.source.removeEventListener('dispose', pair.release);
    pair.mesh.removeFromParent(); pair.mesh.dispose();
    pair.mesh.material.dispose();
    this.pairs.delete(pair.source);
    // Geometry and textures belong to the source tile.
  }

  clear() { for (const pair of this.pairs.values()) this.release(pair); }
  dispose() { this.clear(); this.group.removeFromParent(); }

  render<T>(tiles: Iterable<Tile>, camera: THREE.Camera, active: boolean, cutRadius: number, draw: () => T): T {
    if (!this.supported || !BUILDING_DEPTH.value || !active || cutRadius > 0) { this.clear(); return draw(); }
    // This depth shader has no discard instruction. Let the original colour path
    // handle every passage, bridge or tunnel that needs a hole in a building.
    this.epoch++;
    const sources: THREE.Mesh[] = [];
    for (const tile of tiles) {
      const drawn = tile.drawn; if (!drawn) continue;
      let list = this.candidates.get(drawn);
      if (!list) {
        list = [];
        if (drawn.group) drawn.group.traverse(o => { if ((o as THREE.Mesh).isMesh) list!.push(o as THREE.Mesh); });
        else list.push(...drawn.own);
        list = list.filter(mesh => !Array.isArray(mesh.material) && ['buildings-procedural', 'landmark-roof', 'cut-landmark-plain', 'cut-landmark-finish'].includes(mesh.material.customProgramCacheKey()));
        this.candidates.set(drawn, list);
      }
      sources.push(...list);
    }
    for (const source of sources) {
      const material = source.material as THREE.MeshStandardMaterial;
      if (Array.isArray(material) || (source as THREE.InstancedMesh).isInstancedMesh || (source as THREE.SkinnedMesh).isSkinnedMesh
        || Object.keys(source.geometry.morphAttributes).length || !['buildings-procedural', 'landmark-roof', 'cut-landmark-plain', 'cut-landmark-finish'].includes(material.customProgramCacheKey())
        || material.transparent || material.opacity !== 1 || material.alphaMap || material.alphaTest > 0 || material.alphaHash || material.alphaToCoverage || material.displacementMap
        || !material.colorWrite || !material.depthWrite || !material.depthTest || material.depthFunc !== THREE.LessEqualDepth) continue;
      let pair = this.pairs.get(source);
      if (pair && (pair.material !== material || pair.version !== material.version)) { this.release(pair); pair = undefined; }
      if (!pair) {
        const gpu = makeGPU?.(this.renderer, material);
        if (!gpu) continue;
        const mesh = new THREE.Mesh(source.geometry, gpu.depth);
        mesh.renderOrder = -4000; mesh.castShadow = mesh.receiveShadow = false;
        mesh.matrixAutoUpdate = mesh.matrixWorldAutoUpdate = false; mesh.layers.set(BUILDING_DEPTH_LAYER);
        pair = { source, material, version: material.version, mesh, seen: 0, release: () => this.release(pair!) };
        source.addEventListener('dispose', pair.release); this.pairs.set(source, pair); this.group.add(mesh);
      }
      pair.seen = this.epoch;
      let visible = source.layers.isEnabled(0), attached = false;
      for (let o: THREE.Object3D | null = source; o; o = o.parent) { visible &&= o.visible; attached ||= o === this.scene; }
      pair.mesh.visible = visible && attached; pair.mesh.frustumCulled = source.frustumCulled;
      pair.mesh.geometry = source.geometry;
      source.updateWorldMatrix(true, false); pair.mesh.matrixWorld.copy(source.matrixWorld);
    }
    for (const pair of this.pairs.values()) if (pair.seen !== this.epoch) this.release(pair);
    const mask = camera.layers.mask;
    camera.layers.enable(BUILDING_DEPTH_LAYER); this.group.visible = true;
    try { return draw(); }
    finally {
      this.group.visible = false; camera.layers.mask = mask;
    }
  }
}
