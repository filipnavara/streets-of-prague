import * as THREE from 'three';
import type { MeshLambertNodeMaterial, WebGPURenderer } from 'three/webgpu';
import { vec4 } from 'three/tsl';
import { setBuildingDepthGPU } from '../buildingDepth.ts';

const colourless = vec4(0, 0, 0, 1);
setBuildingDepthGPU((renderer, material) => {
  const node = (renderer as unknown as WebGPURenderer).library.fromMaterial(material) as MeshLambertNodeMaterial;
  // Only static opaque buildings with their unmodified vertex positions. The three
  // accepted ports' only discard is the cutaway, which disables this pass entirely.
  if (!node?.isNodeMaterial || Object.hasOwn(node, 'setupPosition') || node.positionNode || node.fragmentNode || node.depthNode) return null;
  const depth = node.clone();
  depth.name = 'Building depth'; depth.userData.buildingDepthOwned = true;
  depth.colorNode = colourless; depth.maskNode = null;
  depth.emissiveNode = depth.aoNode = depth.lightsNode = null;
  depth.lights = depth.colorWrite = depth.vertexColors = depth.fog = false;
  depth.depthWrite = depth.depthTest = true;
  // The colour shader can calculate world/view positions in a different order.
  // Put this preliminary depth just behind it, avoiding coplanar precision holes
  // on transformed landmark meshes. The visible draw keeps its original depth.
  depth.polygonOffset = true;
  depth.polygonOffsetFactor = (node.polygonOffset ? node.polygonOffsetFactor : 0) + 1;
  depth.polygonOffsetUnits = (node.polygonOffset ? node.polygonOffsetUnits : 0) + 1;
  depth.transparent = depth.alphaToCoverage = depth.stencilWrite = false;
  depth.blending = THREE.NoBlending;
  return { depth };
});
