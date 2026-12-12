// Fitted street trams share the opaque and glazed vertex formats.
import { BufferGeometry, Float32BufferAttribute } from 'three';

export type Point = [number, number, number];
export type Parts = {
  add: (g: BufferGeometry, colour?: string, glow?: number, pane?: boolean) => void;
  box: (x: number, y: number, z: number, a: number, b: number, c: number, colour: string, glow?: number) => void;
  rod: (a: Point, b: Point, r: number, colour: string, glow?: number, end?: number, sides?: number) => void;
};

export function panelGrid(add: Parts['add']) {
  // Share vertices along each curve before computing its normals.
  return function patch(at: (u: number, v: number) => Point, cols: number, rows: number, colour?: string, light = 0) {
    const pos: number[] = [], indices: number[] = [];
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
      const k = pos.length / 3;
      pos.push(...at(i, j));
      if (i && j) indices.push(k - cols - 2, k - cols - 1, k, k - cols - 2, k, k - 1);
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new Float32BufferAttribute(pos, 3));
    g.setIndex(indices); g.computeVertexNormals();
    add(g, colour, light, !colour);
  };
}
