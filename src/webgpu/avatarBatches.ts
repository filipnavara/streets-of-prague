import * as THREE from 'three';
import { NodeMaterial, StorageBufferAttribute } from 'three/webgpu';
import { Fn, attribute, int, normalLocal, positionGeometry, storage, tangentLocal, uvec4, vec4 } from 'three/tsl';
import { AvatarBatches, setAvatarBatchGPU } from '../avatarBatches.ts';
export { AvatarBatches };
import { type N } from './common.ts';

setAvatarBatchGPU(count => {
  const matrices = new StorageBufferAttribute(count, 16);
  const palette: N = storage(matrices, 'mat4', count).toReadOnly();
  const blend = (base: N, indices: N, weights: N, p: N): N =>
    palette.element(base.add(indices.x)).mul(weights.x).mul(p)
      .add(palette.element(base.add(indices.y)).mul(weights.y).mul(p))
      .add(palette.element(base.add(indices.z)).mul(weights.z).mul(p))
      .add(palette.element(base.add(indices.w)).mul(weights.w).mul(p));
  const shadow: N = Fn(() => {
    const base: N = int(attribute('shadowBase', 'float')).add(1);
    return blend(base, attribute('skinIndex', 'uvec4'), attribute('skinWeight', 'vec4'), vec4(positionGeometry, 1)).xyz;
  })();
  const visible: N = Fn((_: N, builder: N) => {
    const slot: N = int(attribute('avatarBase', 'float')), base: N = slot.add(1);
    const indices: N = uvec4(attribute('skinIndex', 'vec4')), weights: N = attribute('skinWeight', 'vec4');
    const n: N = blend(base, indices, weights, vec4(attribute('normal', 'vec3'), 0));
    normalLocal.assign(palette.element(slot).mul(n).xyz);
    if (builder.hasGeometryAttribute('tangent')) tangentLocal.assign(blend(base, indices, weights, vec4(attribute('tangent', 'vec4').xyz, 0)).xyz);
    return blend(base, indices, weights, vec4(positionGeometry, 1)).xyz;
  })();
  const material = new NodeMaterial();
  material.positionNode = shadow; material.colorNode = vec4(0, 0, 0, 1); material.fog = false;
  material.name = 'Batched avatar shadow';
  return { matrices, material, bindMaterial: (legacy: THREE.Material) => {
    // The renderer observes the original material, before its node conversion.
    // Expose skinning there too so identity-transform batches refresh their
    // storage bindings even on frames when the sun's shadows aren't redrawn.
    (legacy as THREE.Material & { positionNode: N }).positionNode = visible;
  } };
});
