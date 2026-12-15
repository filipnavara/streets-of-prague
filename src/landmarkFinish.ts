import * as THREE from 'three';

// One linear map for all models. Neutral until the first landmark's request completes.
const neutral = new THREE.DataTexture(new Uint8Array([128, 128, 128, 255]), 1, 1);
neutral.wrapS = neutral.wrapT = THREE.RepeatWrapping;
neutral.magFilter = THREE.LinearFilter;
neutral.minFilter = THREE.LinearMipmapLinearFilter;
neutral.generateMipmaps = true;
neutral.needsUpdate = true;
export const finishMap: { value: THREE.Texture } = { value: neutral };
let requested = false;

export function landmarkFinish(mesh: THREE.Mesh, data?: Uint8Array) {
  if (!requested) {
    requested = true;
    new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'landmark-detail.png', tex => {
      tex.wrapS = tex.wrapT = THREE.RepeatWrapping;
      tex.anisotropy = 4;
      finishMap.value = tex;
    }, undefined, () => { requested = false; });
  }
  const geo = mesh.geometry, p = geo.getAttribute('position'), n = geo.getAttribute('normal');
  // Tangent along each façade and height, in metres relative to the model.
  // Shared UV phase across adjacent faces keeps mortar aligned around reveals.
  const values = new Int16Array(4 * p.count);
  if (data && data.length === p.count) {
    const scale = mesh.scale.x * 64;
    for (let i = 0; i < p.count; i++) {
      const nx = n.getX(i), nz = n.getZ(i), horizontal = Math.abs(n.getY(i)) > .8;
      const x = p.getX(i), z = p.getZ(i);
      const u = horizontal ? x : (nz * x - nx * z) / Math.hypot(nx, nz);
      values[4*i] = Math.round(u * scale);
      values[4*i+1] = Math.round((horizontal ? -z : p.getY(i)) * scale);
      values[4*i+2] = (data[i] >> 5) * 4096;
      values[4*i+3] = (data[i] & 31) * 1024;
    }
  }
  geo.setAttribute('landmarkFinish', new THREE.BufferAttribute(values, 4, true));
}

// Keep in step with the WebGPU graph in webgpu/buildings.ts.
export function finishLandmark(material: THREE.MeshLambertMaterial, sun: { value: THREE.Vector3 }) {
  const previous = material.onBeforeCompile;
  material.onBeforeCompile = (sh, renderer) => {
    previous(sh, renderer);
    sh.uniforms.uFinishMap = finishMap;
    sh.uniforms.uFinishSun = sun;
    sh.vertexShader = sh.vertexShader
      .replace('#include <common>', '#include <common>\nattribute vec4 landmarkFinish; varying vec4 vFinish;')
      .replace('#include <begin_vertex>', '#include <begin_vertex>\nvFinish = landmarkFinish;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform sampler2D uFinishMap; uniform vec3 uFinishSun; varying vec4 vFinish;')
      .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
      float kind = floor(vFinish.z * 8. + .5);
      float ao = vFinish.w;
      vec2 metres = vFinish.xy * 512.;
      vec2 rate = kind == 3. ? vec2(.68, 1.22) : kind == 4. ? vec2(1., .42)
        : kind == 5. ? vec2(.5, 2.) : kind == 7. ? vec2(.86, .64) : vec2(.24);
      vec3 grain = texture2D(uFinishMap, metres * rate).rgb - .5;
      float wear = texture2D(uFinishMap, metres * vec2(.119, .073)).r - .5;
      float finish = 1.;
      if (kind == 1. || kind == 6.) finish += grain.r * (kind == 1. ? 1.28 : .95) + wear * .72;
      if (kind == 2. || kind == 3. || kind == 7.) finish += grain.g * 1.62 + wear * .55;
      if (kind == 4.) finish += grain.b * 1.72 + wear * .48;
      if (kind == 5.) {
        vec3 eye = isOrthographic ? vec3(0.,0.,1.) : normalize(vViewPosition);
        vec3 ray = (vec4(reflect(-eye,normal),0.) * viewMatrix).xyz;
        float grazing = 1. - clamp(abs(dot(eye,normal)),0.,1.);
        finish += grain.b * .64 + .48 * grazing * grazing + .31 * smoothstep(.05,.46,ray.y);
        finish += 1.15 * smoothstep(.89,1.,dot(ray,uFinishSun));
      }
      diffuseColor.rgb *= max(.28,finish) * (1. - ao * (kind == 0. ? .15 : .34));`);
  };
}
