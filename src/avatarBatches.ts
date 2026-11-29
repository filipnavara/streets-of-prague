import * as THREE from 'three';
import { CAST_LAYER, LAMP_CAST_LAYER } from './figures.ts';
import { MOST_AVATARS } from './streetQuality.ts';
import { send } from './gpu.ts';

export interface AvatarBatchGPU { matrices: THREE.BufferAttribute; material: THREE.Material; bindMaterial?: (material: THREE.Material) => void }
let makeGPU: ((matrices: number) => AvatarBatchGPU) | null = null;
export function setAvatarBatchGPU(make: typeof makeGPU) { makeGPU = make; }
export const AVATAR_BATCHING = { value: new URLSearchParams(globalThis.location?.search ?? '').get('avatarBatches') !== 'off' };
const CAPACITY = MOST_AVATARS + 16, BONES = 128;
type Skin = THREE.SkinnedMesh<THREE.BufferGeometry, THREE.Material>;
type Batch = { mesh: THREE.Mesh<THREE.InstancedBufferGeometry>; base: THREE.InstancedBufferAttribute; count: number; changed: boolean; sources: { geometry: THREE.BufferGeometry; bind: THREE.Matrix4 }[] };
type MainBatch = { mesh: THREE.Mesh<THREE.InstancedBufferGeometry>; data: THREE.InstancedInterleavedBuffer; count: number; changed: boolean };
type Binding = { root: THREE.Object3D; original: { mesh: Skin; material: THREE.Material; skeleton: THREE.Skeleton; cast: boolean; merged: boolean; main?: MainBatch }[]; skeleton: THREE.Skeleton; originalUpdate: () => void; applied?: boolean; version: number; updated: number; activeEpoch: number; batches: Batch[]; base: number };

const sameSkeleton = (a: THREE.Skeleton, b: THREE.Skeleton) => a.bones.length === b.bones.length
  && a.bones.every((bone, i) => bone === b.bones[i] && a.boneInverses[i].equals(b.boneInverses[i]));
const sideOf = (mesh: Skin) => mesh.material.shadowSide ?? (mesh.material.side === THREE.FrontSide ? THREE.BackSide : mesh.material.side === THREE.BackSide ? THREE.FrontSide : THREE.DoubleSide);
const eligible = (mesh: Skin) => {
  const m = mesh.material as THREE.Material & { alphaMap?: THREE.Texture; displacementMap?: THREE.Texture; maskNode?: unknown; maskShadowNode?: unknown; castShadowNode?: unknown };
  return mesh.visible && mesh.castShadow && mesh.bindMode === THREE.AttachedBindMode
    && !Array.isArray(m) && !m.transparent && !m.alphaMap && !m.displacementMap && !m.maskNode && !m.maskShadowNode && !m.castShadowNode
    && /^cut-rocketbox/.test(m.customProgramCacheKey()) && !Object.keys(mesh.geometry.morphAttributes).length;
};

// Bake only the constant bind transform. The GPU still skins every original
// triangle with the current bones; textures and visible geometry are untouched.
export function mergeAvatarShadowGeometry(parts: Skin[]) {
  const positions: number[] = [], indices: number[] = [], joints: number[] = [], weights: number[] = [];
  const point = new THREE.Vector3();
  for (const mesh of parts) {
    const g = mesh.geometry, position = g.getAttribute('position'), skin = g.getAttribute('skinIndex'), weight = g.getAttribute('skinWeight');
    if (!position || !skin || !weight) throw new Error('Avatar shadow requires skin attributes');
    const remap = new Map<number, number>(), source = g.index;
    const start = g.drawRange.start, end = Math.min(source?.count ?? position.count, start + g.drawRange.count);
    for (let i = start; i < end; i++) {
      const vertex = source ? source.getX(i) : i;
      let at = remap.get(vertex);
      if (at === undefined) {
        at = positions.length / 3; remap.set(vertex, at);
        point.fromBufferAttribute(position, vertex).applyMatrix4(mesh.bindMatrix);
        positions.push(point.x, point.y, point.z);
        for (let j = 0; j < 4; j++) { joints.push(skin.getComponent(vertex, j)); weights.push(weight.getComponent(vertex, j)); }
      }
      indices.push(at);
    }
  }
  const g = new THREE.InstancedBufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3));
  g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(joints, 4));
  g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(weights, 4));
  g.setIndex(indices); g.instanceCount = 0;
  return g;
}

// Compact referenced vertices and interleave static attributes. The two instance
// colours share one buffer, keeping the layout below WebGPU's eight-buffer limit.
export function avatarBatchGeometry(mesh: Skin) {
  const source = mesh.geometry, names = Object.keys(source.attributes);
  if (names.some(n => source.attributes[n].itemSize > 4)) return null;
  const offsets = new Map<string, number>(); let stride = 0;
  for (const name of names) { offsets.set(name, stride); stride += source.attributes[name].itemSize; }
  const data: number[] = [], indices: number[] = [], remap = new Map<number, number>();
  const point = new THREE.Vector3(), linear = new THREE.Matrix3().setFromMatrix4(mesh.bindMatrix);
  const start = source.drawRange.start, end = Math.min(source.index?.count ?? source.attributes.position.count, start + source.drawRange.count);
  for (let i = start; i < end; i++) {
    const vertex = source.index ? source.index.getX(i) : i;
    let at = remap.get(vertex);
    if (at === undefined) {
      at = data.length / stride; remap.set(vertex, at);
      for (const name of names) {
        const attr = source.attributes[name];
        if (name === 'position' || name === 'normal' || name === 'tangent') {
          point.fromBufferAttribute(attr, vertex);
          if (name === 'position') point.applyMatrix4(mesh.bindMatrix); else point.applyMatrix3(linear);
          data.push(point.x, point.y, point.z);
          if (attr.itemSize === 4) data.push(attr.getComponent(vertex, 3));
        } else for (let k = 0; k < attr.itemSize; k++) data.push(attr.getComponent(vertex, k));
      }
    }
    indices.push(at);
  }
  const geometry = new THREE.InstancedBufferGeometry(), buffer = new THREE.InterleavedBuffer(new Float32Array(data), stride);
  for (const name of names) geometry.setAttribute(name, new THREE.InterleavedBufferAttribute(buffer, source.attributes[name].itemSize, offsets.get(name)!));
  geometry.setIndex(indices); geometry.instanceCount = 0;
  return geometry;
}

export class AvatarBatches {
  readonly group = new THREE.Group();
  enabled: boolean;
  private gpu: AvatarBatchGPU | null;
  private roots = new WeakMap<THREE.Object3D, Binding>();
  private bindings = new Set<Binding>();
  private templates = new WeakMap<THREE.Object3D, Map<THREE.Side, Batch>>();
  private batches = new Set<Batch>();
  private materials = new Map<THREE.Side, THREE.Material>();
  private hiddenMaterials = new Map<THREE.Side, THREE.Material>();
  private mainPlans = new WeakMap<object, Map<string, MainBatch>>();
  private mainBatches = new Set<MainBatch>();
  private active: Binding[] = [];
  private epoch = 0;
  private uploaded = -1;
  private normal = new THREE.Matrix3();
  private fix = new THREE.Matrix4();

  constructor(parent: THREE.Object3D, enabled = true, supported = true) {
    this.enabled = enabled;
    this.gpu = supported ? makeGPU?.(CAPACITY * BONES) ?? null : null;
    this.group.name = 'Batched avatars'; parent.add(this.group);
  }

  get available() { return this.gpu !== null; }

  // compileAsync collects both the original and proxy draws synchronously. Keep
  // the pooled rig's original shaders available for later fallback as well.
  compileOriginal(root: THREE.Object3D, compile: () => Promise<unknown>) {
    const b = this.roots.get(root);
    if (!b) return compile();
    const saved = b.original.map(o => o.mesh.material);
    for (const o of b.original) o.mesh.material = o.material;
    try { return compile(); }
    finally { b.original.forEach((o, i) => { o.mesh.material = saved[i]; }); }
  }

  register(root: THREE.Object3D, template: THREE.Object3D) {
    if (!this.gpu || this.roots.has(root)) return;
    const skins: Skin[] = [];
    root.traverse(o => { if ((o as Skin).isSkinnedMesh) skins.push(o as Skin); });
    const skeleton = skins[0]?.skeleton;
    if (!skeleton || skeleton.bones.length > BONES || !skins.every(m => sameSkeleton(skeleton, m.skeleton))) return;
    const parts = skins.filter(eligible);
    if (!parts.length) return;
    let plan = this.templates.get(template);
    if (!plan) this.templates.set(template, plan = new Map());
    const groups = new Map<THREE.Side, Skin[]>();
    for (const mesh of parts) { const side = sideOf(mesh); let list = groups.get(side); if (!list) groups.set(side, list = []); list.push(mesh); }
    const batches: Batch[] = [];
    for (const [side, meshes] of groups) {
      let batch = plan.get(side);
      if (!batch) {
        const geometry = mergeAvatarShadowGeometry(meshes), base = new THREE.InstancedBufferAttribute(new Float32Array(CAPACITY), 1);
        geometry.setAttribute('shadowBase', base);
        let material = this.materials.get(side);
        if (!material) { material = this.gpu.material.clone(); material.side = material.shadowSide = side; this.materials.set(side, material); }
        const mesh = new THREE.Mesh(geometry, material);
        mesh.name = 'Avatar shadow batch'; mesh.castShadow = true; mesh.frustumCulled = false;
        // Bone palettes already contain world transforms.
        mesh.matrixAutoUpdate = mesh.matrixWorldAutoUpdate = false;
        mesh.layers.set(CAST_LAYER); mesh.layers.enable(LAMP_CAST_LAYER); mesh.visible = false;
        mesh.onBeforeRender = () => this.prepare();
        this.group.add(mesh);
        batch = { mesh, base, count: 0, changed: false, sources: meshes.map(m => ({ geometry: m.geometry, bind: m.bindMatrix.clone() })) };
        plan.set(side, batch); this.batches.add(batch);
      }
      if (batch.sources.length !== meshes.length || !batch.sources.every((s, i) => s.geometry === meshes[i].geometry && s.bind.equals(meshes[i].bindMatrix))) return;
      batches.push(batch);
    }
    const update = skeleton.update;
    const first = skins[0];
    const commonTransform = skins.every(m => m.parent === first.parent && m.matrix.equals(first.matrix));
    const binding: Binding = { root, original: skins.map(mesh => ({ mesh, material: mesh.material, skeleton: mesh.skeleton, cast: mesh.castShadow, merged: parts.includes(mesh),
      main: commonTransform ? this.mainBatch(mesh, template) : undefined })), skeleton, originalUpdate: update, version: 0, updated: -1, activeEpoch: -1, batches, base: 0 };
    skeleton.update = () => {
      if (!binding.applied || root.parent !== this.group.parent || binding.updated !== binding.version) {
        update.call(skeleton); binding.updated = binding.version;
      }
    };
    this.roots.set(root, binding); this.bindings.add(binding);
    this.apply(binding);
  }

  private mainBatch(source: Skin, template: object) {
    const m = source.material as THREE.MeshStandardMaterial & { alphaHash?: boolean };
    if (!this.gpu?.bindMaterial || m.transparent || m.alphaHash || !m.depthWrite || (m as THREE.MeshPhysicalMaterial).transmission > 0 || !eligible(source)
      || !source.geometry.getAttribute('normal') || Object.keys(source.geometry.attributes).length + 3 > 16) return undefined;
    let plans = this.mainPlans.get(template); if (!plans) this.mainPlans.set(template, plans = new Map());
    const key = `${source.geometry.uuid}/${m.customProgramCacheKey()}/${m.map?.id}/${m.normalMap?.id}/${m.side}`;
    const existing = plans.get(key); if (existing) return existing;
    const geometry = avatarBatchGeometry(source); if (!geometry) return undefined;
    const material = m.clone(), originalKey = m.customProgramCacheKey();
    material.customProgramCacheKey = () => originalKey + '-avatar-batch';
    material.userData.avatarBatchOwned = true;
    this.gpu.bindMaterial(material);
    const data = new THREE.InstancedInterleavedBuffer(new Float32Array(CAPACITY * 9), 9);
    geometry.setAttribute('avatarBase', new THREE.InterleavedBufferAttribute(data, 1, 0));
    geometry.setAttribute('avatarTop', new THREE.InterleavedBufferAttribute(data, 4, 1));
    geometry.setAttribute('avatarBottom', new THREE.InterleavedBufferAttribute(data, 4, 5));
    const mesh = new THREE.Mesh(geometry, material);
    mesh.name = 'Batched avatar ' + m.name; mesh.frustumCulled = false; mesh.castShadow = false;
    mesh.matrixAutoUpdate = mesh.matrixWorldAutoUpdate = false; mesh.visible = false;
    mesh.userData.dye = source.userData.dye;
    mesh.onBeforeRender = () => this.prepare();
    this.group.add(mesh);
    const batch = { mesh, data, count: 0, changed: false };
    plans.set(key, batch); this.mainBatches.add(batch); return batch;
  }

  // Called after the normal occlusion culler has updated the original parts.
  updateVisible() {
    if (!this.enabled || !this.gpu) return;
    for (const batch of this.mainBatches) { batch.count = 0; batch.changed = false; }
    for (const b of this.active) for (const original of b.original) {
      const batch = original.main;
      if (!batch || !original.mesh.visible || !original.mesh.layers.isEnabled(0)) continue;
      const at = batch.count++ * 9, array = batch.data.array;
      const dye = original.mesh.userData.dye as { top: THREE.Vector4; bottom: THREE.Vector4 } | undefined;
      for (let i = 0; i < 9; i++) {
        const value = Math.fround(i === 0 ? b.base : dye ? (i < 5 ? dye.top.getComponent(i - 1) : dye.bottom.getComponent(i - 5)) : 0);
        if (array[at + i] !== value) { array[at + i] = value; batch.changed = true; }
      }
    }
    for (const batch of this.mainBatches) {
      batch.mesh.geometry.instanceCount = batch.count; batch.mesh.visible = this.enabled && batch.count > 0;
      if (batch.changed) { batch.data.clearUpdateRanges(); batch.data.addUpdateRange(0, batch.count * 9); batch.data.needsUpdate = true; }
    }
  }

  // Poses and parent transforms can change between preparation draws, too.
  invalidate(root: THREE.Object3D) { const b = this.roots.get(root); if (b) b.version++; }

  setEnabled(enabled: boolean) {
    if (this.enabled === enabled) return;
    this.enabled = enabled;
    for (const b of this.bindings) this.apply(b);
    this.group.visible = enabled;
    this.uploaded = -1;
  }

  private apply(b: Binding, enabled = this.enabled) {
    if (b.applied === enabled) return;
    for (const { mesh, material, skeleton, cast, merged, main } of b.original) {
      mesh.skeleton = enabled ? b.skeleton : skeleton;
      mesh.castShadow = enabled && merged ? false : cast;
      if (enabled && main) {
        let hidden = this.hiddenMaterials.get(material.side);
        if (!hidden) { hidden = new THREE.MeshBasicMaterial({ visible: false, side: material.side }); this.hiddenMaterials.set(material.side, hidden); }
        mesh.material = hidden;
        mesh.userData.avatarBatchMaterial = material;
      } else { mesh.material = material; delete mesh.userData.avatarBatchMaterial; }
    }
    b.applied = enabled;
  }

  frame(people: Iterable<{ root: THREE.Object3D; kind: number }>, templates: (kind: number) => THREE.Object3D) {
    if (!this.gpu) return;
    this.active.length = 0; this.epoch++;
    for (const batch of this.batches) { batch.count = 0; batch.changed = false; }
    let cursor = 0;
    for (const p of people) {
      this.register(p.root, templates(p.kind));
      const b = this.roots.get(p.root);
      if (!b || !p.root.visible) continue;
      b.version++;
      if (this.active.length >= CAPACITY || cursor + b.skeleton.bones.length + 1 > this.gpu.matrices.count) {
        this.apply(b, false);
        continue;
      }
      this.apply(b); b.activeEpoch = this.epoch; b.base = cursor; cursor += b.skeleton.bones.length + 1; this.active.push(b);
      for (const batch of b.batches) {
        const index = batch.count++;
        if (batch.base.getX(index) !== b.base) { batch.base.setX(index, b.base); batch.changed = true; }
      }
    }
    for (const b of this.bindings) if (b.activeEpoch !== this.epoch) this.apply(b, false);
    for (const batch of this.batches) {
      batch.mesh.geometry.instanceCount = batch.count;
      batch.mesh.visible = this.enabled && batch.count > 0;
      if (batch.changed) send(batch.base, batch.count);
    }
    this.group.visible = this.enabled;
  }

  private prepare() {
    if (!this.gpu || this.uploaded === this.epoch) return;
    this.uploaded = this.epoch;
    let count = 0;
    const { normal, fix } = this;
    for (const b of this.active) {
      // A preparation pass can have read the skeleton before the current pose's
      // world matrices were ready. Build the upload from the finished rig rather
      // than accepting that earlier read from the per-frame skeleton cache.
      b.originalUpdate.call(b.skeleton);
      b.updated = b.version;
      const matrices = b.skeleton.boneMatrices;
      if (!matrices) throw new Error('Avatar shadow palette is not initialized');
      const first = b.original[0].mesh;
      fix.setFromMatrix3(normal.getNormalMatrix(first.matrixWorld)).multiply(first.bindMatrixInverse);
      fix.toArray(this.gpu.matrices.array, b.base * 16);
      (this.gpu.matrices.array as Float32Array).set(matrices.subarray(0, b.skeleton.bones.length * 16), (b.base + 1) * 16);
      count = Math.max(count, b.base + b.skeleton.bones.length + 1);
    }
    send(this.gpu.matrices, count);
  }

  dispose() {
    for (const b of this.bindings) {
      b.skeleton.update = b.originalUpdate;
      for (const original of b.original) { original.mesh.skeleton = original.skeleton; original.mesh.castShadow = original.cast; original.mesh.material = original.material; delete original.mesh.userData.avatarBatchMaterial; }
    }
    this.group.removeFromParent();
    for (const b of this.batches) { b.mesh.dispose(); b.mesh.geometry.dispose(); }
    for (const b of this.mainBatches) { b.mesh.dispose(); b.mesh.geometry.dispose(); (b.mesh.material as THREE.Material).dispose(); }
    for (const material of this.materials.values()) material.dispose();
    for (const material of this.hiddenMaterials.values()) material.dispose();
    this.gpu?.material.dispose(); this.gpu?.matrices.dispose();
    this.bindings.clear(); this.batches.clear(); this.mainBatches.clear(); this.materials.clear(); this.hiddenMaterials.clear(); this.active.length = 0;
    this.roots = new WeakMap(); this.templates = new WeakMap(); this.mainPlans = new WeakMap(); this.group.clear(); this.gpu = null;
  }
}
