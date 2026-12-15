// The wooden stalls of the Christmas market round a square's tree (christmasTree.ts): a
// plank hut 3 m wide with its gable to the customers, an open counter under a painted
// board, shelves of wares, a red board roof with a string of bulbs along its front edges
// and a star in the gable. After dark the inside is lit and throws its light over the
// counter onto the paving. There is a market on these squares every Advent; how many stalls
// there are and where each stands is made up, in rows as they are usually set out.
import * as THREE from 'three';
import type { Grid } from './map/geo.ts';

// Metres east and north of the tree, and the compass direction the counter faces.
export type Stall = [east: number, north: number, facing: number];
export const STALL_DEPTH = 2.2;
const W = 3, D = STALL_DEPTH, WALL = 2.25, RIDGE = 3.05, SILL = .95, HEAD = 2, OVER = .22, PORCH = .6;
const WARES = ['#b3251e', '#e9e2d0', '#c99a2a', '#7a4a22', '#2f6b3a', '#d9d2c0', '#8c1d2a'];

// A geometry in one flat colour, as the tree's solid parts are (position, normal, colour).
export const painted = (g: THREE.BufferGeometry, colour: string, shade = 1) => {
  const c = new THREE.Color(colour).multiplyScalar(shade), flat = g.index ? g.toNonIndexed() : g, n = flat.getAttribute('position').count;
  if (flat !== g) g.dispose();
  flat.deleteAttribute('uv');
  const col = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) col.set([c.r, c.g, c.b], i * 3);
  flat.setAttribute('color', new THREE.BufferAttribute(col, 3));
  return flat;
};
// A five-pointed star standing in the xy plane.
export function starShape(outer: number, inner: number) {
  const star = new THREE.Shape();
  for (let i = 0; i < 10; i++) {
    const a = Math.PI / 2 + i * Math.PI / 5, d = i % 2 ? inner : outer;
    star[i ? 'lineTo' : 'moveTo'](Math.cos(a) * d, Math.sin(a) * d);
  }
  return star;
}

const board = (w: number, h: number, d: number, x: number, y: number, z: number, colour: string, shade = 1) =>
  painted(new THREE.BoxGeometry(w, h, d).translate(x, y, z), colour, shade);

// One stall about its own middle, the counter towards +z. `glow`: triangles of light to add
// after dark, each corner x, y, z and how strong.
const BALLS = ['#b3251e', '#c9a227', '#c8ccd2', '#2d5f9a', '#2f6b3f', '#8d1f4f'];
function hut(r: () => number) {
  const solid: THREE.BufferGeometry[] = [], bulbs: THREE.BufferGeometry[] = [], glow: number[] = [];
  let flue: [number, number, number] | null = null;
  const wood = '#9b7347', dark = '#5d4429';
  // Most roofs are red, some dark green or bare boards; and each stall sells its own thing.
  const roofed = r(), roof = roofed < .6 ? '#7a2e24' : roofed < .85 ? '#2f4a35' : '#6b5238', trade = Math.floor(r() * 3);
  // Walls of upright boards: along x at a depth z, then the two sides along z.
  const wall = (x0: number, x1: number, y0: number, y1: number, z: number) => {
    const n = Math.max(1, Math.round((x1 - x0) / .17)), w = (x1 - x0) / n;
    for (let i = 0; i < n; i++) solid.push(board(w + .002, y1 - y0, .03, x0 + (i + .5) * w, (y0 + y1) / 2, z, wood, .85 + .25 * r()));
  };
  wall(-W / 2, W / 2, 0, WALL, -D / 2);
  wall(-W / 2, W / 2, 0, SILL, D / 2);
  wall(-W / 2, -W / 2 + .3, SILL, WALL, D / 2);
  wall(W / 2 - .3, W / 2, SILL, WALL, D / 2);
  wall(-W / 2 + .3, W / 2 - .3, HEAD, WALL, D / 2);
  for (const s of [-1, 1]) {
    const n = Math.round(D / .17), w = D / n;
    for (let i = 0; i < n; i++) solid.push(board(.03, WALL, w + .002, s * W / 2, WALL / 2, -D / 2 + (i + .5) * w, wood, .85 + .25 * r()));
    for (const z of [-D / 2, D / 2]) solid.push(board(.09, WALL, .09, s * W / 2, WALL / 2, z, dark));
  }
  // The gables.
  for (const out of [-1, 1]) {
    const g = new THREE.BufferGeometry(), z = out * (D / 2 + .016);
    g.setAttribute('position', new THREE.Float32BufferAttribute(out > 0 ? [-W / 2, WALL, z, W / 2, WALL, z, 0, RIDGE, z] : [W / 2, WALL, z, -W / 2, WALL, z, 0, RIDGE, z], 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, out, 0, 0, out, 0, 0, out], 3));
    solid.push(painted(g, wood, .92));
  }
  // The roof: two slabs of boards out over the counter, and a ridge board.
  const slope = Math.atan2(RIDGE - WALL, W / 2), half = W / 2 + OVER, depth = D + PORCH + .16, forward = (PORCH - .16) / 2;
  for (const s of [-1, 1]) {
    solid.push(painted(new THREE.BoxGeometry(half / Math.cos(slope), .05, depth).rotateZ(-s * slope)
      .translate(s * half / 2, RIDGE + .03 - Math.tan(slope) * half / 2, forward), roof, .88 + .2 * r()));
  }
  solid.push(board(.12, .05, depth + .02, 0, RIDGE + .06, forward, dark));
  // The counter, two shelves at the back, and wares on all three.
  solid.push(board(W - .5, .05, .42, 0, SILL + .02, D / 2 + .12, '#b58a58'));
  for (const y of [1.25, 1.75]) solid.push(board(W - .3, .04, .3, 0, y, -D / 2 + .2, dark));
  for (let i = 0; i < 18; i++) {
    const level = i % 3, s = .08 + .07 * r(), x = (r() - .5) * (W - 1);
    const y = [SILL + .045, 1.27, 1.77][level], z = level ? -D / 2 + .2 : D / 2 + .1;
    // (The third trade is tree ornaments: glass balls on its shelves.)
    if (trade === 2 && level) solid.push(painted(new THREE.IcosahedronGeometry(s * .55, 1).translate(x, y + s * .55, z + (r() - .5) * .12), BALLS[Math.floor(r() * BALLS.length)]));
    else solid.push(board(s, s * (1 + r()), s, x, y + s * .5, z + (r() - .5) * .12, WARES[Math.floor(r() * WARES.length)]));
  }
  if (trade === 0) {
    // Gingerbread hearts on ribbons, hung in a row from the beam over the counter.
    for (let x = -W / 2 + .5; x < W / 2 - .45; x += .2 + .12 * r()) {
      const drop = .1 + .16 * r(), s = .1 + .05 * r();
      solid.push(board(.012, drop, .012, x, HEAD - drop / 2, D / 2 - .04, '#b3251e'),
        painted(new THREE.BoxGeometry(s, s, .03).rotateZ(Math.PI / 4).translate(x, HEAD - drop - s * .6, D / 2 - .04), r() < .7 ? '#8a5a2b' : '#b3251e'));
    }
  } else if (trade === 1) {
    // Hot drinks: a steel urn on the counter and a stack of cups beside it.
    const x = (r() - .5) * (W - 1.4);
    solid.push(painted(new THREE.CylinderGeometry(.17, .17, .42, 10).translate(x, SILL + .045 + .21, D / 2 + .08), '#9a9c9f'),
      painted(new THREE.CylinderGeometry(.19, .19, .03, 10).translate(x, SILL + .045 + .435, D / 2 + .08), '#5f6164'),
      board(.03, .05, .09, x, SILL + .16, D / 2 + .08 + .2, '#2a2a2c'));
    for (let i = 0; i < 3; i++) solid.push(board(.075, .1 + .09 * i, .075, x + .32 + .1 * i, SILL + .045 + (.1 + .09 * i) / 2, D / 2 + .16, '#e9e2d0'));
    // Its stove's pipe comes out through the roof at the back, under a tin hat, and steams.
    const px = (r() < .5 ? -1 : 1) * W / 4, pz = -D / 4, from = (WALL + RIDGE) / 2 - .1, top = RIDGE + .42;
    solid.push(painted(new THREE.CylinderGeometry(.055, .055, top - from, 8).translate(px, (top + from) / 2, pz), '#3d3e41'),
      painted(new THREE.ConeGeometry(.13, .07, 8).translate(px, top + .09, pz), '#3d3e41'));
    flue = [px, top + .1, pz];
  }
  if (trade === 2) {
    // More of them on threads from the beam over the counter.
    for (let x = -W / 2 + .45; x < W / 2 - .4; x += .16 + .1 * r()) {
      const drop = .06 + .2 * r(), s = .04 + .035 * r();
      solid.push(board(.006, drop, .006, x, HEAD - drop / 2, D / 2 - .04, '#d9d4c6'),
        painted(new THREE.IcosahedronGeometry(s, 1).translate(x, HEAD - drop - s, D / 2 - .04), BALLS[Math.floor(r() * BALLS.length)]));
    }
  }
  // A lamp on its flex under the roof, behind whoever serves.
  const lamp = (r() - .5) * 1.2;
  solid.push(board(.012, RIDGE - 2.12, .012, lamp, (RIDGE + 2.04) / 2, -.25, '#2a2a2c'));
  bulbs.push(new THREE.OctahedronGeometry(.065).translate(lamp, 2.02, -.25));
  // A swag of fir along the front of the counter, with a red bow at each end.
  for (let x = -W / 2 + .32; x <= W / 2 - .3; x += .16) {
    const sag = .07 * Math.sin(Math.PI * (x + W / 2 - .3) / (W - .6));
    solid.push(board(.17, .09 + .03 * r(), .07, x, SILL - .06 - sag, D / 2 + .345, '#27452f', .8 + .4 * r()));
  }
  for (const x of [-W / 2 + .3, W / 2 - .3]) solid.push(board(.14, .1, .05, x, SILL - .04, D / 2 + .36, '#b3251e'));
  // The painted board in the gable: two lines of lettering, no words.
  solid.push(board(1.3, .26, .03, 0, WALL + .2, D / 2 + .035, '#e6dcc0'),
    board(.9, .04, .01, 0, WALL + .245, D / 2 + .055, '#5b2a1e'), board(.6, .03, .01, 0, WALL + .15, D / 2 + .055, '#5b2a1e'));
  // Bulbs along the roof's front edges and a star over the board.
  const front = D / 2 + PORCH - .03;
  for (const s of [-1, 1]) for (let d = .1; d < half; d += .2) {
    bulbs.push(new THREE.OctahedronGeometry(.03).translate(s * d, RIDGE - .05 - Math.tan(slope) * d, front));
  }
  bulbs.push(new THREE.ExtrudeGeometry(starShape(.17, .07), { depth: .03, bevelEnabled: false }).translate(0, WALL + .56, D / 2 + .03));
  // The light inside: on the back wall, on the counter, and out over the paving.
  const quad = (a: number[], b: number[], c: number[], d: number[]) => glow.push(...a, ...b, ...c, ...a, ...c, ...d);
  quad([-W / 2 + .05, .9, -D / 2 + .03, .5], [W / 2 - .05, .9, -D / 2 + .03, .5], [W / 2 - .05, WALL, -D / 2 + .03, 1], [-W / 2 + .05, WALL, -D / 2 + .03, 1]);
  quad([-W / 2 + .25, SILL + .05, D / 2 - .1, .8], [W / 2 - .25, SILL + .05, D / 2 - .1, .8], [W / 2 - .25, SILL + .05, D / 2 + .33, .8], [-W / 2 + .25, SILL + .05, D / 2 + .33, .8]);
  // (On the paving a soft fan: brightest under the counter's middle, nothing at its edges.)
  const z0 = D / 2 + .05, a = [-W / 2 - .5, .05, z0, 0], b = [0, .05, z0, 1], c = [W / 2 + .5, .05, z0, 0], mid = [0, .05, z0 + 1.5, .5];
  const d = [W / 2 + 1.4, .05, z0 + 4, 0], e = [0, .05, z0 + 4.4, 0], f = [-W / 2 - 1.4, .05, z0 + 4, 0];
  for (const [p, q, s] of [[a, b, mid], [b, c, mid], [a, mid, f], [mid, c, d], [mid, d, e], [mid, e, f]]) glow.push(...p, ...q, ...s);
  return { solid, bulbs, glow, flue };
}

// The stalls of one market, about the tree's foot in three's axes (x east, y up, z south).
// `height`: the ground at a stall, above the tree's foot. `flues`: the tops of the stove
// pipes that steam (x, y, z each).
export function marketStalls(stalls: Stall[], r: () => number, height: (east: number, north: number) => number) {
  const solid: THREE.BufferGeometry[] = [], bulbs: THREE.BufferGeometry[] = [], glow: number[] = [], flues: number[] = [];
  for (const [east, north, facing] of stalls) {
    const one = hut(r), turn = Math.PI - facing * Math.PI / 180, c = Math.cos(turn), s = Math.sin(turn), up = height(east, north);
    for (const g of [...one.solid, ...one.bulbs]) g.rotateY(turn).translate(east, up, -north);
    solid.push(...one.solid); bulbs.push(...one.bulbs);
    for (let i = 0; i < one.glow.length; i += 4) {
      const x = one.glow[i], z = one.glow[i + 2];
      glow.push(east + x * c + z * s, up + one.glow[i + 1], -north - x * s + z * c, one.glow[i + 3]);
    }
    if (one.flue) flues.push(east + one.flue[0] * c + one.flue[2] * s, up + one.flue[1], -north - one.flue[0] * s + one.flue[2] * c);
  }
  return { solid, bulbs, glow, flues };
}

// The stalls are solid, as a shed is: the tile's cells under each.
export function stampStalls(x: number, y: number, stalls: Stall[], grid: Grid) {
  const step = .5 / grid.res;
  for (const [east, north, facing] of stalls) {
    const a = facing * Math.PI / 180, nx = Math.sin(a), ny = Math.cos(a);
    for (let u = -W / 2 - .1; u <= W / 2 + .1; u += step) for (let v = -D / 2 - .1; v <= D / 2 + .1; v += step) {
      const cell = grid.indexAt(x + east + ny * u + nx * v, y + north - nx * u + ny * v);
      if (cell >= 0) grid.cells[cell] = 255;
    }
  }
}
