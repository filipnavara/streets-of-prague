// The wooden stalls of the Christmas market round a square's tree (christmasTree.ts): a
// framed plank hut 3 m wide with its gable to the customers, an open counter under a
// lettered board, its goods on the back wall, a shingled roof with fir along its front
// edges and a string of bulbs, and a star in the gable. After dark the inside is lit and
// throws its light over the counter onto the paving. There is a market on these squares
// every Advent; how many stalls there are, where each stands and what it sells is made up,
// in rows as they are usually set out.
import * as THREE from 'three';
import type { Grid } from './map/geo.ts';

// Metres east and north of the tree, and the compass direction the counter faces.
export type Stall = [east: number, north: number, facing: number];
export const STALL_DEPTH = 2.2;
const W = 3, D = STALL_DEPTH, WALL = 2.25, RIDGE = 3.05, SILL = .95, HEAD = 2, OVER = .22, PORCH = .6;
// The textures' sizes in metres (assets/market/build.py): six boards to a tile, and the
// shingles' tile along the ridge and down the slope.
const BOARDS = .84, SHINGLES: [number, number] = [1.9, 1.4];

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

const AXES = ['x', 'y', 'z'] as const;
type Axis = typeof AXES[number];
// Timber: a geometry given coordinates on the boards' texture in metres, the grain (the
// texture's v) along `along` on every face but the ends, and a tint for its stain.
export function timber(g: THREE.BufferGeometry, along: Axis, tint: THREE.Color, shift = [0, 0]) {
  const flat = g.index ? g.toNonIndexed() : g;
  if (flat !== g) g.dispose();
  const p = flat.getAttribute('position'), n = flat.getAttribute('normal'), count = p.count;
  const uv = new Float32Array(count * 2), col = new Float32Array(count * 3);
  const a = AXES.indexOf(along);
  for (let i = 0; i < count; i++) {
    const v = [p.getX(i), p.getY(i), p.getZ(i)], m = [Math.abs(n.getX(i)), Math.abs(n.getY(i)), Math.abs(n.getZ(i))];
    const facing = m[0] > m[1] && m[0] > m[2] ? 0 : m[1] > m[2] ? 1 : 2;
    const [ua, va] = facing === a ? [(a + 1) % 3, (a + 2) % 3] : [3 - a - facing, a];
    uv[i * 2] = v[ua] / BOARDS + shift[0]; uv[i * 2 + 1] = v[va] / BOARDS + shift[1];
    col.set([tint.r, tint.g, tint.b], i * 3);
  }
  flat.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
  flat.setAttribute('color', new THREE.BufferAttribute(col, 3));
  return flat;
}
// A flat four-cornered face with its own texture coordinates, turned to face `n`.
function face(p: number[][], uv: number[][], n: number[], tint: THREE.Color) {
  const e1 = p[1].map((v, i) => v - p[0][i]), e2 = p[2].map((v, i) => v - p[0][i]);
  const out = (e1[1] * e2[2] - e1[2] * e2[1]) * n[0] + (e1[2] * e2[0] - e1[0] * e2[2]) * n[1] + (e1[0] * e2[1] - e1[1] * e2[0]) * n[2];
  const order = out >= 0 ? [0, 1, 2, 0, 2, 3] : [0, 2, 1, 0, 3, 2], g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(order.flatMap(i => p[i]), 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(order.flatMap(() => n), 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(order.flatMap(i => uv[i]), 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(order.flatMap(() => [tint.r, tint.g, tint.b]), 3));
  return g;
}

// Fir: crossed cards of the tree's spray (its atlas, christmasTree.ts) along a line, as
// the boughs are drawn (position, normal, uv, colour; indexed).
function fir(out: { pos: number[]; nor: number[]; uv: number[]; col: number[]; idx: number[] }, from: THREE.Vector3, to: THREE.Vector3, facing: THREE.Vector3, r: () => number, size = .42) {
  const line = to.clone().sub(from), length = line.length(), dir = line.normalize();
  for (let d = 0; d < length; d += size * .45) {
    const at = from.clone().addScaledVector(dir, d), shade = .55 + .3 * r();
    for (const k of [0, 1]) {
      // One card lies along the line facing out, the other across it, tilted.
      const spray = dir.clone().applyAxisAngle(facing, (r() - .5) * .9 + (k ? 0 : (r() < .5 ? .5 : -.5)));
      const side = k ? facing.clone().setY(facing.y + .4).normalize() : facing.clone().cross(spray).normalize();
      const base = at.clone().addScaledVector(spray, -size * .4), first = out.pos.length / 3, flip = r() < .5 ? 1 : -1;
      const g = [.27 + .05 * r(), .45 + .07 * r(), .28 + .04 * r()].map(c => (new THREE.Color().setRGB(c, c, c, THREE.SRGBColorSpace).r) * shade);
      for (const v of [0, 1]) for (const u of [-1, 1]) {
        const q = base.clone().addScaledVector(spray, v * size).addScaledVector(side, u * size * .35);
        out.pos.push(q.x, q.y, q.z); out.nor.push(facing.x, facing.y + .5, facing.z);
        out.uv.push(5 / 6 + flip * u * (1 / 6 - .004), v);
        out.col.push(g[0] * (.85 + .25 * v), g[1] * (.85 + .25 * v), g[2] * (.85 + .25 * v));
      }
      out.idx.push(first, first + 1, first + 3, first, first + 3, first + 2, first, first + 3, first + 1, first, first + 2, first + 3);
    }
  }
}

const BALLS = ['#b3251e', '#c9a227', '#c8ccd2', '#2d5f9a', '#2f6b3f', '#8d1f4f'];
const ROOFS = [new THREE.Color(1, 1, 1), new THREE.Color(1, 1, 1), new THREE.Color(.78, .66, .6), new THREE.Color(.62, .55, .52)];
// What a stall sells (the goods' atlas and its sign, assets/market/build.py): gingerbread,
// hot drinks, glass ornaments, wooden toys and candles.
const TRADES = 4;

// One stall about its own middle, the counter towards +z. `glow`: triangles of light to add
// after dark, each corner x, y, z and how strong.
function hut(r: () => number) {
  const solid: THREE.BufferGeometry[] = [], wood: THREE.BufferGeometry[] = [], roofing: THREE.BufferGeometry[] = [], goods: THREE.BufferGeometry[] = [];
  const bulbs: THREE.BufferGeometry[] = [], glow: number[] = [], firs = { pos: [] as number[], nor: [] as number[], uv: [] as number[], col: [] as number[], idx: [] as number[] };
  let flue: [number, number, number] | null = null;
  // Each stall's stain a little different; the frame darker, the counter scrubbed lighter.
  const stain = new THREE.Color(1, 1, 1).multiplyScalar(.95 + .3 * r()), frame = stain.clone().multiplyScalar(.62), top = stain.clone().multiplyScalar(1.3);
  const roofTint = ROOFS[Math.floor(r() * ROOFS.length)], trade = Math.floor(r() * TRADES);
  const shift = () => [r(), r()];
  const box = (w: number, h: number, d: number, x: number, y: number, z: number, along: Axis, tint = stain) =>
    wood.push(timber(new THREE.BoxGeometry(w, h, d).translate(x, y, z), along, tint, shift()));
  // Plank walls on a frame of corner posts and a sill.
  box(W, WALL, .035, 0, WALL / 2, -D / 2 + .02, 'y');
  for (const s of [-1, 1]) box(.035, WALL, D, s * (W / 2 - .02), WALL / 2, 0, 'y');
  box(W, SILL, .035, 0, SILL / 2, D / 2 - .02, 'y');
  for (const s of [-1, 1]) box(.32, WALL - SILL, .035, s * (W / 2 - .16), (WALL + SILL) / 2, D / 2 - .02, 'y');
  box(W - .62, WALL - HEAD, .035, 0, (WALL + HEAD) / 2, D / 2 - .02, 'y');
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) box(.1, WALL + .04, .1, sx * (W / 2 - .03), (WALL + .04) / 2, sz * (D / 2 - .03), 'y', frame);
  for (const sz of [-1, 1]) box(W + .04, .13, .05, 0, .065, sz * (D / 2 + .005), 'x', frame);
  for (const sx of [-1, 1]) box(.05, .13, D + .04, sx * (W / 2 + .005), .065, 0, 'z', frame);
  // The opening's frame: a beam over it, a plate along the top of the walls.
  box(W - .5, .1, .09, 0, HEAD + .05, D / 2 + .02, 'x', frame);
  for (const sz of [-1, 1]) box(W + .06, .09, .09, 0, WALL - .045, sz * (D / 2 - .01), 'x', frame);
  // The gables, boarded as the walls are, outside and in.
  for (const end of [-1, 1]) for (const out of [-1, 1]) {
    const g = new THREE.BufferGeometry(), z = end * (D / 2 - .002) - (out === end ? 0 : end * .03);
    g.setAttribute('position', new THREE.Float32BufferAttribute(out > 0 ? [-W / 2, WALL, z, W / 2, WALL, z, 0, RIDGE, z] : [W / 2, WALL, z, -W / 2, WALL, z, 0, RIDGE, z], 3));
    g.setAttribute('normal', new THREE.Float32BufferAttribute([0, 0, out, 0, 0, out, 0, 0, out], 3));
    wood.push(timber(g, 'y', stain, shift()));
  }
  // The roof: boards on rafters, shingled, out over the counter; barge boards along its
  // sloping edges and a ridge board.
  const slope = Math.atan2(RIDGE - WALL, W / 2), half = W / 2 + OVER, len = half / Math.cos(slope), depth = D + PORCH + .16, forward = (PORCH - .16) / 2;
  const z0 = forward - depth / 2, z1 = forward + depth / 2, sn = Math.sin(slope), cs = Math.cos(slope);
  for (const s of [-1, 1]) {
    const deck = timber(new THREE.BoxGeometry(len, .035, depth), 'z', frame, shift());
    wood.push(deck.rotateZ(-s * slope).translate(s * half / 2, RIDGE + .02 - Math.tan(slope) * half / 2, forward));
    for (const z of [z0 + .25, forward, z1 - .25]) {
      const rafter = timber(new THREE.BoxGeometry(len, .08, .05), 'x', frame, shift());
      wood.push(rafter.rotateZ(-s * slope).translate(s * half / 2, RIDGE - .04 - Math.tan(slope) * half / 2, z));
    }
    // (The shingles' face: v up the slope from the eave, so the courses lie along the ridge.)
    const y = (x: number) => RIDGE + .04 - Math.tan(slope) * x, up = len / SHINGLES[1], o = r();
    roofing.push(face([[0, y(0), z0], [s * half, y(half), z0], [s * half, y(half), z1], [0, y(0), z1]],
      [[z0 / SHINGLES[0] + o, up], [z0 / SHINGLES[0] + o, 0], [z1 / SHINGLES[0] + o, 0], [z1 / SHINGLES[0] + o, up]], [s * sn, cs, 0], roofTint));
    for (const z of [z0 - .015, z1 + .015]) {
      const barge = timber(new THREE.BoxGeometry(len + .06, .19, .03), 'x', frame, shift());
      wood.push(barge.rotateZ(-s * slope).translate(s * half / 2, RIDGE - .01 - Math.tan(slope) * half / 2, z));
    }
  }
  box(.16, .05, depth + .06, 0, RIDGE + .085, forward, 'z', frame);
  // The counter on brackets, with a lip along its front.
  box(W - .4, .05, .5, 0, SILL + .025, D / 2 + .12, 'x', top);
  box(W - .4, .07, .03, 0, SILL - .01, D / 2 + .37, 'x', frame);
  for (const x of [-1, 0, 1]) {
    const brace = timber(new THREE.BoxGeometry(.045, .4, .045), 'y', frame, shift());
    wood.push(brace.rotateX(.75).translate(x * (W / 2 - .45), SILL - .16, D / 2 + .13));
  }
  // The goods on the back wall: this stall's own and a neighbour trade's, a post between.
  const panel = (k: number, x0: number, x1: number) => {
    const u0 = (k % 2) * .5, v1 = 1 - Math.floor(k / 2) * .4, z = -D / 2 + .04, light = new THREE.Color(1, 1, 1);
    goods.push(face([[x0, .9, z], [x1, .9, z], [x1, 2.26, z], [x0, 2.26, z]], [[u0 + .004, v1 - .396], [u0 + .496, v1 - .396], [u0 + .496, v1 - .004], [u0 + .004, v1 - .004]], [0, 0, 1], light));
  };
  const other = (trade + 1 + Math.floor(r() * (TRADES - 1))) % TRADES, left = r() < .5;
  panel(left ? trade : other, -W / 2 + .1, -.03);
  panel(left ? other : trade, .03, W / 2 - .1);
  box(.08, WALL - .05, .04, 0, (WALL - .05) / 2, -D / 2 + .055, 'y', frame);
  // The sign in the gable: lettered boards (the goods' atlas), on a backing board.
  box(1.3, .36, .03, 0, WALL + .2, D / 2 + .03, 'x', frame);
  const sv = .2 - Math.floor(trade / 2) * .1, su = (trade % 2) * .5, sz = D / 2 + .047;
  goods.push(face([[-.6, WALL + .05, sz], [.6, WALL + .05, sz], [.6, WALL + .35, sz], [-.6, WALL + .35, sz]],
    [[su + .004, sv - .098], [su + .496, sv - .098], [su + .496, sv - .002], [su + .004, sv - .002]], [0, 0, 1], new THREE.Color(1, 1, 1)));
  // Fir along the roof's front edges, the beam over the opening and the counter's lip.
  const out = new THREE.Vector3(0, 0, 1), eave = (s: number) => new THREE.Vector3(s * half, RIDGE - .04 - Math.tan(slope) * half, z1 + .05);
  fir(firs, new THREE.Vector3(0, RIDGE + .02, z1 + .05), eave(-1), out, r, .36);
  fir(firs, new THREE.Vector3(0, RIDGE + .02, z1 + .05), eave(1), out, r, .36);
  fir(firs, new THREE.Vector3(-W / 2 + .3, SILL - .07, D / 2 + .41), new THREE.Vector3(W / 2 - .3, SILL - .07, D / 2 + .41), out, r, .34);
  fir(firs, new THREE.Vector3(-W / 2 + .3, HEAD + .1, D / 2 + .08), new THREE.Vector3(W / 2 - .3, HEAD + .1, D / 2 + .08), out, r, .28);
  for (const x of [-W / 2 + .3, W / 2 - .3]) solid.push(painted(new THREE.SphereGeometry(.05, 8, 6).scale(1.6, 1, .6).translate(x, SILL - .05, D / 2 + .45), '#a31f1a'));
  // What hangs over the counter and stands on it.
  const hang = (count: (x: number) => void) => { for (let x = -W / 2 + .45; x < W / 2 - .4; x += .17 + .12 * r()) count(x); };
  if (trade === 0) {
    // Gingerbread hearts on ribbons; a tray of them on the counter.
    hang(x => {
      const drop = .1 + .16 * r(), s = .06 + .03 * r();
      const heart = new THREE.Shape().moveTo(0, -s).bezierCurveTo(s * .6, -s * .4, s, 0, s * .5, s * .45).bezierCurveTo(s * .2, s * .7, 0, s * .4, 0, s * .25)
        .bezierCurveTo(0, s * .4, -s * .2, s * .7, -s * .5, s * .45).bezierCurveTo(-s, 0, -s * .6, -s * .4, 0, -s);
      solid.push(painted(new THREE.CylinderGeometry(.004, .004, drop, 3).translate(x, HEAD - drop / 2, D / 2 - .04), '#a31f1a'),
        painted(new THREE.ExtrudeGeometry(heart, { depth: .015, bevelEnabled: false, curveSegments: 4 }).translate(x, HEAD - drop - s * .5, D / 2 - .05), '#9a6233', .9 + .2 * r()));
    });
    solid.push(painted(new THREE.BoxGeometry(.6, .03, .35).translate(-.5 + r(), SILL + .065, D / 2 + .1), '#c9b48a'));
  } else if (trade === 1) {
    // Hot drinks: a steel urn on the counter and cups beside it.
    const x = (r() - .5) * (W - 1.4);
    solid.push(painted(new THREE.CylinderGeometry(.17, .17, .42, 16).translate(x, SILL + .26, D / 2 + .08), '#a6a8ab'),
      painted(new THREE.CylinderGeometry(.19, .19, .03, 16).translate(x, SILL + .48, D / 2 + .08), '#5f6164'),
      painted(new THREE.SphereGeometry(.035, 8, 4).translate(x, SILL + .51, D / 2 + .08), '#2a2a2c'),
      painted(new THREE.BoxGeometry(.03, .05, .09).translate(x, SILL + .16, D / 2 + .28), '#2a2a2c'));
    for (let i = 0; i < 5; i++) {
      solid.push(painted(new THREE.CylinderGeometry(.04, .035, .1, 10).translate(x + .3 + .1 * i, SILL + .1, D / 2 + .14 + .05 * (i % 2)), i % 2 ? '#e9e2d0' : '#a3241d'));
    }
    // Its stove's pipe comes out through the roof at the back, under a tin hat, and steams.
    const px = (r() < .5 ? -1 : 1) * W / 4, pz = -D / 4, from = (WALL + RIDGE) / 2 - .1, top2 = RIDGE + .42;
    solid.push(painted(new THREE.CylinderGeometry(.055, .055, top2 - from, 10).translate(px, (top2 + from) / 2, pz), '#3d3e41'),
      painted(new THREE.ConeGeometry(.13, .07, 10).translate(px, top2 + .09, pz), '#3d3e41'));
    flue = [px, top2 + .1, pz];
  } else if (trade === 2) {
    // Glass balls on threads from the beam; boxes of them on the counter.
    hang(x => {
      const drop = .06 + .2 * r(), s = .04 + .035 * r();
      solid.push(painted(new THREE.CylinderGeometry(.002, .002, drop, 3).translate(x, HEAD - drop / 2, D / 2 - .04), '#d9d4c6'),
        painted(new THREE.SphereGeometry(s, 10, 8).translate(x, HEAD - drop - s, D / 2 - .04), BALLS[Math.floor(r() * BALLS.length)]));
    });
    for (const x of [-.7, .5]) {
      solid.push(painted(new THREE.BoxGeometry(.42, .06, .28).translate(x, SILL + .08, D / 2 + .12), '#c7ab7a'));
      for (let i = 0; i < 6; i++) solid.push(painted(new THREE.SphereGeometry(.045, 8, 6).translate(x - .14 + (i % 3) * .14, SILL + .12, D / 2 + .06 + Math.floor(i / 3) * .12), BALLS[Math.floor(r() * BALLS.length)]));
    }
  } else {
    // Straw stars on threads; candles standing on the counter.
    hang(x => {
      const drop = .06 + .18 * r(), s = .06 + .04 * r();
      solid.push(painted(new THREE.CylinderGeometry(.002, .002, drop, 3).translate(x, HEAD - drop / 2, D / 2 - .04), '#d9d4c6'),
        painted(new THREE.ExtrudeGeometry(starShape(s, s * .35), { depth: .006, bevelEnabled: false }).translate(x, HEAD - drop - s, D / 2 - .04), '#d8b765'));
    });
    for (let i = 0; i < 7; i++) {
      const h = .12 + .16 * r();
      solid.push(painted(new THREE.CylinderGeometry(.03, .03, h, 10).translate(-1 + .12 * i + .5 * r(), SILL + .05 + h / 2, D / 2 + .05 + .15 * r()), '#d7a93c', .9 + .2 * r()));
    }
  }
  // A lamp on its flex under the roof, behind whoever serves.
  const lamp = (r() - .5) * 1.2;
  solid.push(painted(new THREE.CylinderGeometry(.005, .005, RIDGE - 2.12, 3).translate(lamp, (RIDGE + 2.04) / 2, -.25), '#2a2a2c'),
    painted(new THREE.ConeGeometry(.09, .08, 12, 1, true).translate(lamp, 2.08, -.25), '#2f3a30'));
  bulbs.push(new THREE.SphereGeometry(.04, 8, 6).translate(lamp, 2.03, -.25));
  // Bulbs along the roof's front edges and a star over the sign.
  const front = z1 + .07;
  for (const s of [-1, 1]) for (let d = .1; d < half; d += .2) {
    bulbs.push(new THREE.SphereGeometry(.022, 6, 4).translate(s * d, RIDGE - .14 - Math.tan(slope) * d, front));
  }
  bulbs.push(new THREE.ExtrudeGeometry(starShape(.15, .06), { depth: .03, bevelEnabled: false }).translate(0, WALL + .6, D / 2 + .03));
  // The light inside: on the counter and out over the paving. (The goods on the back wall
  // are lit by the bulbs' warmth, as everything round them is.)
  const quad = (a: number[], b: number[], c: number[], d: number[]) => glow.push(...a, ...b, ...c, ...a, ...c, ...d);
  quad([-W / 2 + .25, SILL + .055, D / 2 - .1, .8], [W / 2 - .25, SILL + .055, D / 2 - .1, .8], [W / 2 - .25, SILL + .055, D / 2 + .33, .8], [-W / 2 + .25, SILL + .055, D / 2 + .33, .8]);
  // (On the paving a soft fan: brightest under the counter's middle, nothing at its edges.)
  const zf = D / 2 + .05, a = [-W / 2 - .5, .05, zf, 0], b = [0, .05, zf, 1], c = [W / 2 + .5, .05, zf, 0], mid = [0, .05, zf + 1.5, .5];
  const d = [W / 2 + 1.4, .05, zf + 4, 0], e = [0, .05, zf + 4.4, 0], f = [-W / 2 - 1.4, .05, zf + 4, 0];
  for (const [p, q, s] of [[a, b, mid], [b, c, mid], [a, mid, f], [mid, c, d], [mid, d, e], [mid, e, f]]) glow.push(...p, ...q, ...s);
  const garland = new THREE.BufferGeometry();
  garland.setAttribute('position', new THREE.Float32BufferAttribute(firs.pos, 3));
  garland.setAttribute('normal', new THREE.Float32BufferAttribute(firs.nor.map((v, i, all) => v / Math.hypot(all[i - i % 3], all[i - i % 3 + 1], all[i - i % 3 + 2])), 3));
  garland.setAttribute('uv', new THREE.Float32BufferAttribute(firs.uv, 2));
  garland.setAttribute('color', new THREE.Float32BufferAttribute(firs.col, 3));
  garland.setIndex(firs.idx);
  return { solid, wood, roofing, goods, garland, bulbs, glow, flue };
}

// The stalls of one market, about the tree's foot in three's axes (x east, y up, z south).
// `height`: the ground at a stall, above the tree's foot. `flues`: the tops of the stove
// pipes that steam (x, y, z each). `wood`, `roofing`, `goods`: textured (timber, shingles,
// the goods' atlas); `garland`: fir cards for the tree's boughs.
export function marketStalls(stalls: Stall[], r: () => number, height: (east: number, north: number) => number) {
  const solid: THREE.BufferGeometry[] = [], wood: THREE.BufferGeometry[] = [], roofing: THREE.BufferGeometry[] = [], goods: THREE.BufferGeometry[] = [];
  const garland: THREE.BufferGeometry[] = [], bulbs: THREE.BufferGeometry[] = [], glow: number[] = [], flues: number[] = [];
  for (const [east, north, facing] of stalls) {
    const one = hut(r), turn = Math.PI - facing * Math.PI / 180, c = Math.cos(turn), s = Math.sin(turn), up = height(east, north);
    for (const g of [...one.solid, ...one.wood, ...one.roofing, ...one.goods, one.garland, ...one.bulbs]) g.rotateY(turn).translate(east, up, -north);
    solid.push(...one.solid); wood.push(...one.wood); roofing.push(...one.roofing); goods.push(...one.goods); garland.push(one.garland); bulbs.push(...one.bulbs);
    for (let i = 0; i < one.glow.length; i += 4) {
      const x = one.glow[i], z = one.glow[i + 2];
      glow.push(east + x * c + z * s, up + one.glow[i + 1], -north - x * s + z * c, one.glow[i + 3]);
    }
    if (one.flue) flues.push(east + one.flue[0] * c + one.flue[2] * s, up + one.flue[1], -north - one.flue[0] * s + one.flue[2] * c);
  }
  return { solid, wood, roofing, goods, garland, bulbs, glow, flues };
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
