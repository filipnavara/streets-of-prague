// A photographic surface (weathered zinc, scuffed plastic, chipped paint) laid over a
// material's flat paint without texture coordinates: the texture is projected from three
// axes and blended by the face's slope, and it multiplies the colour. Each texture is
// grey with a mean of 0.5 (packed by assets/*/build.py), so the paint keeps its colour on
// average. `world`: projected in the world, so no two lamp posts match; otherwise in the
// model's own space, so it moves with a knocked bin. `plain`: only where the material's
// map shows the furniture atlas's plain swatch (furnitureParts.ts), not on its timber or
// stone. `tile`: metres one tile covers.
//
// The legacy renderer's version is here (an onBeforeCompile wrapper); the WebGPU one is
// webgpu/triplanar.ts, put on any material with userData.detail (configureRenderer).
import * as THREE from 'three';

export interface Detail { file: string; tile: number; world?: boolean; plain?: boolean; strength?: number }
// The plain swatch's middle in the atlas's texture coordinates (furnitureParts.ts).
export const PLAIN_UV = [470.5 / 512, 1 - 445.5 / 512] as const;

const maps = new Map<string, { value: THREE.Texture }>();
export function detailMap(file: string) {
  let u = maps.get(file);
  if (!u) {
    const map = new THREE.TextureLoader().load(import.meta.env.BASE_URL + file);
    map.colorSpace = THREE.NoColorSpace;
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.anisotropy = 4;
    maps.set(file, (u = { value: map }));
  }
  return u.value;
}

type Shader = THREE.WebGLProgramParametersWithUniforms;
const f = (n: number) => n.toFixed(4);
export function triplanar<M extends THREE.Material>(material: M, d: Detail): M {
  const map = detailMap(d.file);
  material.userData.detail = d;
  const previous = material.onBeforeCompile;
  material.onBeforeCompile = (sh: Shader, renderer) => {
    previous.call(material, sh, renderer);
    sh.uniforms.uDetail = { value: map };
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vDetailP;')
      .replace('#include <project_vertex>', d.world
        ? '#include <project_vertex>\n  vDetailP = transpose(mat3(viewMatrix)) * (mvPosition.xyz - viewMatrix[3].xyz);'
        : '#include <project_vertex>\n  vDetailP = position;');
    const plain = d.plain ? `* step(abs(vMapUv.x - ${f(PLAIN_UV[0])}), .004) * step(abs(vMapUv.y - ${f(PLAIN_UV[1])}), .004)` : '';
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying vec3 vDetailP;
uniform sampler2D uDetail;
vec3 detailOf(vec3 w) {
  vec3 n = abs(normalize(cross(dFdx(w), dFdy(w))));
  n = n * n * n * n; n /= n.x + n.y + n.z;
  vec3 p = w / ${f(d.tile)};
  return texture2D(uDetail, p.zy).rgb * n.x + texture2D(uDetail, p.xz).rgb * n.y + texture2D(uDetail, p.xy).rgb * n.z;
}`)
      .replace('#include <color_fragment>', `#include <color_fragment>
  diffuseColor.rgb *= mix(vec3(1.), 2. * detailOf(vDetailP), ${f(d.strength ?? 1)} ${plain});`);
  };
  return material;
}
