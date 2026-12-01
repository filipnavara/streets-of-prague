import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

export type Part = THREE.BufferGeometry;
export const part = (g: Part, colour: string, at: [number, number, number] = [0, 0, 0], scale?: [number, number, number], rotate?: [number, number, number]) => {
  if (scale) g.scale(...scale);
  if (rotate) { g.rotateX(rotate[0]); g.rotateY(rotate[1]); g.rotateZ(rotate[2]); }
  g.translate(...at);
  const c = new THREE.Color(colour), count = g.getAttribute('position').count;
  const colours = new THREE.BufferAttribute(new Float32Array(count * 3), 3);
  for (let i = 0; i < count; i++) colours.setXYZ(i, c.r, c.g, c.b);
  g.setAttribute('color', colours);
  return g.index ? g.toNonIndexed() : g;
};
export const merge = (parts: Part[]) => {
  const panes = parts.filter(p => p.userData.pane);
  const hasEmitter = parts.some(p => p.userData.emitter);
  const solid = panes.length ? parts.filter(p => !p.userData.pane) : parts;
  const ordered = panes.length ? [...solid, ...panes] : parts;
  for (const p of ordered) {
    p.deleteAttribute('uv');
    if (hasEmitter) {
      const sample = p.userData.emitter ? .75 : .25;
      const uv = new THREE.BufferAttribute(new Float32Array(p.getAttribute('position').count * 2), 2);
      for (let i = 0; i < uv.count; i++) uv.setXY(i, sample, .5);
      p.setAttribute('uv', uv);
    }
  }
  const g = mergeGeometries(ordered, false);
  if (panes.length) {
    const count = solid.reduce((sum, p) => sum + p.getAttribute('position').count, 0);
    g.addGroup(0, count, 0);
    g.addGroup(count, g.getAttribute('position').count - count, 1);
  }
  parts.forEach((p) => p.dispose());
  return g;
};
export const cyl = (rt: number, rb: number, h: number, seg = 8) => new THREE.CylinderGeometry(rt, rb, h, seg);
export const box = (x: number, y: number, z: number) => new THREE.BoxGeometry(x, y, z);
export const ball = (r: number) => new THREE.SphereGeometry(r, 8, 6);

// Turn a sequence of [height, radius] points around the upright axis; closed ends
// are included explicitly in the profile where they can be seen from the street.
export function turned(profile: [number, number][], sides = 12) {
  return new THREE.LatheGeometry(profile.map(([y, radius]) => new THREE.Vector2(radius, y)), sides);
}

export function emitting(shape: Part): Part {
  shape.userData.emitter = true;
  return shape;
}
