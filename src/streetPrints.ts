// The same six Czech campaigns are typeset separately for a citylight and a roadside board.
// Hardware on these models uses furnitureModels' plain UV, which is white on this atlas too.
import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { cutAway } from './shading.ts';

type Rect = readonly [number, number, number, number];
export const BOOK_SIGN: Rect = [4, 910, 320, 58], BAG_SIGN: Rect = [345, 905, 149, 105];
export function printRect(edition: number, landscape = false): Rect {
  const i = edition % 6;
  return landscape ? [4 + 440 * (i % 2), 256 + 211 * Math.floor(i / 2), 430, 201] : [4 + 168 * i, 4, 160, 240];
}
export function localEdition(x: number, y: number) {
  return ((Math.imul(Math.round(x), 73856093) ^ Math.imul(Math.round(y), 19349663)) >>> 0) % 6;
}

export function printOn(geometry: THREE.BufferGeometry, [x, y, w, h]: Rect, tint = '#ffffff') {
  const g = geometry.index ? geometry.toNonIndexed() : geometry, uv = g.attributes.uv;
  const color = new THREE.Color(tint), rgb = new Float32Array(uv.count * 3);
  for (let i = 0; i < uv.count; i++) {
    color.toArray(rgb, 3 * i);
    uv.setXY(i, (x + .5 + uv.getX(i) * (w - 1)) / 1024, 1 - (y + .5 + (1 - uv.getY(i)) * (h - 1)) / 1024);
  }
  g.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
  return g;
}

let ink: THREE.MeshStandardMaterial | undefined, lightbox: THREE.MeshStandardMaterial | undefined;
let intensity = 0;
export function lightPrints(night: number) {
  intensity = .85 * night;
  if (lightbox) lightbox.emissiveIntensity = intensity;
}
export function printMaterial(lit: boolean) {
  function texture(file: string) {
    const t = new THREE.TextureLoader().load(import.meta.env.BASE_URL + file);
    t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4;
    return t;
  }
  ink ??= cutAway(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .8, map: texture('street-prints.webp') }), 'street-print');
  if (!lit) return ink;
  if (lightbox) return lightbox;
  // The lens is evenly backlit, the floodlit sheet has two pools of light, and the
  // hardware samples black. One material follows dusk for every case and lit billboard.
  return lightbox = cutAway(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .48, map: ink.map,
    emissive: 0xffffff, emissiveMap: texture('street-print-light.webp'), emissiveIntensity: intensity }), 'street-citylight');
}

// Each panel is [x east, y north, base, axis east, axis north, width, thickness].
// Its frame is already in the shelter mesh. The four printed triangles need no shadow pass.
export function shelterPrintMesh(panels: Float32Array) {
  const pages: THREE.BufferGeometry[] = [];
  for (let i = 0; i < panels.length; i += 7) {
    const [x, y, base, c, s, w, d] = panels.subarray(i, i + 7);
    const width = w - .09, edition = localEdition(x, y), height = Math.min(1.95, width * 1.5);
    for (const sign of [-1, 1]) {
      const paper = printOn(new THREE.PlaneGeometry(width, height), printRect(edition + (sign > 0 ? 0 : 1)));
      const offset = sign * (d / 2 + .004);
      pages.push(paper.rotateY(Math.atan2(c, -s) + (sign > 0 ? 0 : Math.PI))
        .translate(x + c * offset, base + 1.40, -y - s * offset));
    }
  }
  const geometry = mergeGeometries(pages)!;
  pages.forEach(p => p.dispose());
  const mesh = new THREE.Mesh(geometry, printMaterial(true));
  mesh.name = 'shelter citylights'; mesh.receiveShadow = true;
  return mesh;
}
