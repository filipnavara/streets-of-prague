import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

// Both 512-pixel atlases keep this swatch white for vertex-coloured hardware.
export type Swatch = readonly [number, number, number, number];
export type Point = [number, number, number];
const plain: Swatch = [470, 445, 471, 446];

export function finish(g: THREE.BufferGeometry, color: string, patch: Swatch = plain) {
  const part = g.index ? g.toNonIndexed() : g, uv = part.attributes.uv;
  const c = new THREE.Color(color), rgb = new Float32Array(uv.count * 3);
  const [left, top, right, bottom] = patch;
  for (let i = 0; i < uv.count; i++) {
    c.toArray(rgb, i * 3);
    uv.setXY(i, (left + (right - left) * uv.getX(i)) / 512, 1 - (bottom + (top - bottom) * uv.getY(i)) / 512);
  }
  part.setAttribute('color', new THREE.BufferAttribute(rgb, 3)); return part;
}
export const box = (w: number, h: number, d: number, x: number, y: number, z: number, color: string, patch?: Swatch) =>
  finish(new THREE.BoxGeometry(w, h, d).translate(x, y, z), color, patch);
export function join(parts: THREE.BufferGeometry[]) {
  const merged = mergeGeometries(parts)!; parts.forEach(p => p.dispose()); return merged;
}
export function rod(a: Point, b: Point, r: number, sides: number, color: string, end = r) {
  const start = new THREE.Vector3(...a), delta = new THREE.Vector3(...b).sub(start);
  const g = new THREE.CylinderGeometry(end, r, delta.length(), sides);
  start.addScaledVector(delta, 0.5);
  g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), delta.normalize()));
  return finish(g.translate(start.x, start.y, start.z), color);
}
