// Fitted street trams share the opaque and glazed vertex formats.
import { BufferGeometry, Float32BufferAttribute } from 'three';
import type { TramLayout } from './tramStreetModel.ts';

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

export function lowFloorChassis(n: number, l: TramLayout, { add, box }: Parts) {
  const patch = panelGrid(add);
  // Keep the entire bogie below the saloon floor. Closed axle ends at
  // y=.365 leave clearance for the low boarding platform over the wheels.
  const raised = l.both && l.ends.some(e => e[0] === 'cab');
  if (raised) box(0, .495, 0, n * 2 - 1.84, .221, 1.493, '#292d30');
  else box(0, .279, 0, n * 2 - 1.28, .179, 2.084, '#292d30');
  for (const x of l.bogies) {
    if (raised) box(x, .316, 0, 1.948, .149, 1.341, '#393e3f');
    else box(x, .247, 0, 1.974, .217, 1.853, '#393e3f');
    for (const k of [-1, 1]) for (const dx of [-.79, .79]) {
      const axle = x + dx;
      const wheel = (i: number, r: number, out: number): Point => {
        const a = i * Math.PI / 10;
        return [axle + k * Math.cos(a) * r, .293 - Math.sin(a) * r, k * (.746 + out)];
      };
      patch((i, j) => wheel(10 - i, .29, j ? .069 : -.069), 10, 1, '#636868');
      patch((i, j) => wheel(10 - i, j ? .213 : .29, j ? .079 : .069), 10, 1, '#888981');
      patch((i, j) => wheel(10 - i, j ? .088 : .213, j ? .084 : .079), 10, 1, '#414548');
      box(axle, .256, k * .899, .293, .189, .162, '#545758');
      box(axle, .238, k * .988, .143, .106, .036, '#767971');
    }
  }
  if (l.joint) {
    const gap = l.joint, mid = -n - gap / 2;
    box(mid, 1.737, 0, gap + .25, 2.83, 2.05, '#292c2d');
    for (const side of [-1, 1]) {
      // Continuous concertina with alternating deep valleys and narrow ridges.
      patch((i, j) => [-n + .14 - (side > 0 ? 14 - i : i) * (gap + .28) / 14,
        j ? 3.202 : .337, side * (i % 2 ? 1.174 : 1.049)], 14, 1, '#575a5b');
      for (let i = 0; i < 7; i++) {
        const x = -n + .14 - (i + .5) * (gap + .28) / 7;
        box(x, 1.766, side * 1.172, .015, 2.871, .017, '#777a78');
      }
    }
    for (let i = 0; i < 7; i++) box(-n + .14 - (i + .5) * (gap + .28) / 7, 3.21, 0, .041, .063, 2.291, '#45484b');
  }
}

export function tramDesk(n: number, { add, box }: Parts, glazed: boolean) {
  const patch = panelGrid(add);
  // Curved driver's desk, control plinth and the divider from the saloon.
  const desk = [[n - 1.37, 1.341], [n - 1.32, 1.495], [n - 1.214, 1.55],
    [n - 1.039, 1.524], [n - .942, 1.449], [n - .79, 1.374]];
  patch((i, j) => {
    const t = i / 12 - 1, [x, y] = desk[j];
    return [x - t * t * .152, y - t * t * .08, .995 * t];
  }, 24, desk.length - 1, '#373f42', .11);
  box(n - 1.255, 1.265, -.34, .448, .372, .667, '#424749', .15);
  box(n - 1.448, 1.435, -.34, .131, .055, .721, '#252d30', .18);
  for (const x of [-.574, -.479, -.20, -.107]) box(n - 1.481, 1.47, x, .065, .018, .059, '#9ca7a3', .26);
  if (glazed) {
    const x = n - 2;
    box(x, .927, -.20, .068, 1.062, 1.88, '#41464b', .12);
    for (const z of [-1.091, -.379, .291, .706]) box(x, 2.12, z, .068, 1.346, .058, '#474f50');
    box(x, 1.465, -.2, .08, .066, 1.875, '#747878');
    patch((i, j) => [x, 1.479 + j * 1.285, -1.08 + i * 1.779], 1, 1);
    box(x + .041, 1.298, .178, .062, .034, .174, '#a7aeab');
    box(n - 1.308, 1.544, -.34, .192, .142, .492, '#2b3033');
    box(n - 1.409, 1.542, -.34, .015, .109, .43, '#344448', .31);
    box(n - 1.312, 1.623, -.34, .223, .031, .519, '#494e50');
  } else {
    box(n - 2, 1.608, -.20, .068, 2.385, 1.88, '#3c4246', .13);
    box(n - 1.96, 2.069, -.34, .03, 1.21, 1.226, '#293338', .09);
  }
  for (const z of [-1.052, .716]) box(n - 1.89, 1.848, z, .129, 2.249, .075, '#5e6564');
  box(n - 1.913, 2.79, -.161, .152, .149, 1.809, '#6d716f');
}
