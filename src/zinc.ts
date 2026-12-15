// Galvanised steel on the street lamps' shafts, arms and heads (lamps.ts, closeLanterns.ts):
// a photographic texture of weathered zinc (assets/lamps/galvanised.webp, packed by
// assets/lamps/build.py) projected from the world's three axes and blended by the face's
// slope, so it needs no texture coordinates and no two poles match. It multiplies the
// paint's colour: its mean is a grey of 0.5, so the colour is kept on average.
import * as THREE from 'three';

// Metres of surface one tile of the texture covers.
export const ZINC_TILE = 0.7;
let map: THREE.Texture | undefined;
export const ZINC_MAP = { value: null as THREE.Texture | null };
export function zincMap() {
  if (!map) {
    map = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'galvanised.webp');
    map.colorSpace = THREE.NoColorSpace;
    map.wrapS = map.wrapT = THREE.RepeatWrapping;
    map.anisotropy = 4;
    ZINC_MAP.value = map;
  }
  return map;
}

type Shader = THREE.WebGLProgramParametersWithUniforms;
// The legacy renderer's version: wraps the material's onBeforeCompile.
export function galvanised<M extends THREE.Material>(material: M): M {
  zincMap();
  const previous = material.onBeforeCompile;
  material.onBeforeCompile = (sh: Shader, renderer) => {
    previous.call(material, sh, renderer);
    sh.uniforms.uZinc = ZINC_MAP;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nvarying vec3 vZincW;')
      .replace('#include <project_vertex>', '#include <project_vertex>\n  vZincW = transpose(mat3(viewMatrix)) * (mvPosition.xyz - viewMatrix[3].xyz);');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', `#include <common>
varying vec3 vZincW;
uniform sampler2D uZinc;
vec3 zincOf(vec3 w) {
  vec3 n = abs(normalize(cross(dFdx(w), dFdy(w))));
  n = n * n * n * n; n /= n.x + n.y + n.z;
  vec3 p = w / ${ZINC_TILE.toFixed(2)};
  return 2. * (texture2D(uZinc, p.zy).rgb * n.x + texture2D(uZinc, p.xz).rgb * n.y + texture2D(uZinc, p.xy).rgb * n.z);
}`)
      .replace('#include <color_fragment>', '#include <color_fragment>\n  diffuseColor.rgb *= zincOf(vZincW);');
  };
  return material;
}
