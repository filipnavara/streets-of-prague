// The city's Christmas trees, up with the garlands from Advent to Epiphany (Season.festive):
// a tall spruce on the Old Town Square and a smaller one before St Ludmila's on náměstí
// Míru, as they are put up there every year, with strings of
// warm lights from the top down, red and gold baubles, a star, and a board fence round its
// foot. The tree's boughs are cards with the needle picture of the street trees' atlas
// (public/street-trees.webp); a dark core keeps the sky from showing through.
//
// Where exactly a tree stands and how tall it is are estimates: the city moves it a little
// from year to year. Built with the tile it stands in; shown or hidden every frame
// (showChristmasTrees), and solid while it stands (stampChristmasTree).
import * as THREE from 'three';
import proj4 from 'proj4';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { rng, type Grid } from './map/geo.ts';
import type { TreeTrunk } from './contracts.ts';
import { marketStalls, painted, stampStalls, starShape, timber, type Stall } from './christmasMarket.ts';
import { lampLit } from './lamps.ts';

// [longitude, latitude] and height in metres.
// `stalls`: the market's stalls by it (christmasMarket.ts), in rows set clear of the
// square's footpaths, so that passers-by and tour groups keep their ways (on the Old Town
// Square and Václavské náměstí a path runs between the two rows).
// A row of `count` stalls 3.6 m apart from (east, north) along a compass bearing, facing `facing`.
const row = (east: number, north: number, along: number, count: number, facing: number): Stall[] => Array.from({ length: count }, (_, i) =>
  [east + Math.sin(along * Math.PI / 180) * 3.6 * i, north + Math.cos(along * Math.PI / 180) * 3.6 * i, facing] as Stall);
// `lit`: the street trees within so many metres carry lights in their crowns too.
const TREES: { name: string; at: [number, number]; height: number; stalls?: Stall[]; lit?: number }[] = [
  { name: 'Staroměstské náměstí', at: [14.42154, 50.08739], height: 22, stalls: [...row(5.7, 5.6, 165, 5, 75), ...row(13.4, 7.7, 165, 5, 255)] },
  { name: 'náměstí Míru', at: [14.43626, 50.07542], height: 14, stalls: [...row(-7.8, 0.2, 45, 4, 135), ...row(4.2, -8.1, 30, 3, 300)] },
  // (In the middle of the pedestrian lower half; the rows run up the square from it.)
  { name: 'Václavské náměstí', at: [14.42530, 50.08290], height: 15, lit: 70, stalls: [...row(-7.8, 16.3, 135, 6, 45), ...row(0.7, 24.7, 135, 6, 225)] },
  // (Before the church, a row on either side.)
  { name: 'náměstí Jiřího z Poděbrad', at: [14.44998, 50.07790], height: 12, stalls: [...row(-8, -5.4, 0, 4, 90), ...row(8, -5.4, 0, 4, 270)] },
];
// (`flues`: where its market's stove pipes steam, in three's axes, once its meshes are made.)
export interface ChristmasTree { name: string; x: number; y: number; height: number; stalls: Stall[]; lit: number; flues?: Float32Array }

const LOWEST = 2.3;           // where the boughs begin, above the stand
const SPREAD = .19;           // the lowest boughs' reach, of the tree's height
const FENCE_H = 1.05;         // the fence round the foot: its height…
// …and its radius: just inside the tips of the lowest boughs.
const fenceOf = (H: number) => SPREAD * H - .3;
const DAY = new THREE.Color('#b8b09c'), NIGHT = new THREE.Color('#ffd28a').multiplyScalar(2.4);
// After dark the bulbs light what they hang on: this much of a surface's own colour, warmed,
// is added to it (0 by day). The street lamps light the tree and the stalls as well.
export const FESTIVE_GLOW = { value: 0 };
export const GOODS_GLOW = 6;
// (`boost`: how much more of the bulbs' warmth it takes; the stalls' lit back walls.)
function festiveLit<M extends THREE.Material>(material: M, key = 'christmas-tree', boost = 1) {
  material.customProgramCacheKey = () => key; // (its WebGPU port: webgpu/buildings.ts)
  material.onBeforeCompile = (sh) => {
    sh.uniforms.uFestive = FESTIVE_GLOW;
    sh.fragmentShader = sh.fragmentShader.replace('#include <common>', '#include <common>\nuniform float uFestive;')
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\n  totalEmissiveRadiance += diffuseColor.rgb * vec3(1., .75, .45) * uFestive * ${boost.toFixed(2)};');
    lampLit(sh);
  };
  return material;
}
const POOL = .7;              // how far the lights' glow reaches over the paving, of the tree's height

const shown = new Set<THREE.Mesh>();
const lit = new Set<THREE.MeshBasicMaterial>();
const pools = new Set<THREE.Mesh<THREE.BufferGeometry, THREE.MeshBasicMaterial>>();
// (The strings in the street trees: unlit they are wire among the twigs, so only drawn after dark.)
const strings = new Set<THREE.Mesh>();
let atlas: THREE.Texture | null = null;

export function placeChristmasTrees([w0, s0, e0, n0]: [number, number, number, number]): ChristmasTree[] {
  const local = `+proj=tmerc +lat_0=${(s0 + n0) / 2} +lon_0=${(w0 + e0) / 2} +k=1 +x_0=0 +y_0=0 +ellps=WGS84 +units=m`;
  return TREES.filter(({ at: [lon, lat] }) => lon > w0 && lon < e0 && lat > s0 && lat < n0).map(({ name, at, height, stalls = [], lit = 0 }) => {
    const [x, y] = proj4('EPSG:4326', local, at) as [number, number];
    return { name, x, y, height, stalls, lit };
  });
}

// How far the boughs reach at a height.
const reachAt = (y: number, H: number) => SPREAD * H * Math.max(0, (H - y) / (H - LOWEST)) ** .85;

function boughs(H: number, r: () => number) {
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], col: number[] = [], idx: number[] = [];
  const green = new THREE.Color();
  // A card from `a` along `dir`, `width` across `side`, lit as if it faced `n`: both faces.
  const card = (a: THREE.Vector3, dir: THREE.Vector3, side: THREE.Vector3, length: number, width: number, n: THREE.Vector3, shade: number) => {
    const first = pos.length / 3, flip = r() < .5 ? 1 : -1;
    green.setRGB(.27 + .05 * r(), .45 + .07 * r(), .28 + .04 * r(), THREE.SRGBColorSpace).multiplyScalar(shade);
    for (const v of [0, 1]) for (const u of [-1, 1]) {
      const p = a.clone().addScaledVector(dir, v * length).addScaledVector(side, u * width * .5);
      pos.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z);
      uv.push(5 / 6 + flip * u * (1 / 6 - .004), v);
      // (Lighter towards the tip, where this year's growth is.)
      col.push(green.r * (.8 + .3 * v), green.g * (.8 + .3 * v), green.b * (.8 + .3 * v));
    }
    idx.push(first, first + 1, first + 3, first, first + 3, first + 2, first, first + 3, first + 1, first, first + 2, first + 3);
  };
  const up = new THREE.Vector3(0, 1, 0);
  for (let y = LOWEST; y < H - .5; y += .5) {
    const t = (y - LOWEST) / (H - LOWEST), R = reachAt(y, H);
    const count = Math.max(5, Math.round(R * 4.8)), turn = r() * Math.PI * 2;
    // The lower boughs hang, the upper ones reach up; every tip turns up a little.
    const droop = .32 - .65 * t;
    for (let j = 0; j < count; j++) {
      const angle = turn + (j + (r() - .5) * .5) / count * Math.PI * 2, y0 = y + (r() - .5) * .3, reach = R * (.9 + .2 * r());
      const out = new THREE.Vector3(Math.cos(angle), 0, Math.sin(angle)), across = new THREE.Vector3(-out.z, 0, out.x);
      const at = (d: number) => out.clone().multiplyScalar(d).setY(y0 - droop * d + .14 * reach * (d / reach) ** 2.4);
      const n = Math.max(1, Math.ceil(reach / .95)), seg = reach / n;
      for (let k = 0; k < n; k++) {
        const d0 = Math.max(0, k * seg - .3), d1 = Math.min(reach, (k + 1) * seg + .3);
        const a = at(d0), dir = at(d1).sub(a), length = dir.length();
        dir.normalize();
        const side = across.clone().applyAxisAngle(dir, (r() - .5) * .5);
        card(a, dir, side, length, Math.min(1.15, length * .95), up.clone().multiplyScalar(.8).addScaledVector(out, .6), .5 + .5 * (d1 / reach) ** 1.5);
      }
      // The sprays that hang from the bough: they are what is seen from the side.
      for (let d = reach; d > .5; d -= .6 + .25 * r()) {
        const a = at(d).addScaledVector(out, -.15), dir = out.clone().multiplyScalar(.3 + .25 * r()).setY(-1).normalize();
        const side = across.clone().applyAxisAngle(up, (r() - .5) * .7), length = Math.min(1.05, .55 + .4 * r() + .08 * R);
        card(a, dir, side, length, length * (.95 + .2 * r()), out.clone().multiplyScalar(.85).addScaledVector(up, .5), (.42 + .58 * (d / reach) ** 1.5) * (.9 + .2 * r()));
      }
    }
  }
  // The leader.
  card(new THREE.Vector3(0, H - 1.5, 0), up, new THREE.Vector3(1, 0, 0), 1.5, .9, new THREE.Vector3(0, .5, .86), 1);
  card(new THREE.Vector3(0, H - 1.5, 0), up, new THREE.Vector3(0, 0, 1), 1.5, .9, new THREE.Vector3(.86, .5, 0), 1);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  return g;
}

// The trunk, the dark core inside the boughs and the baubles.
function solids(H: number, r: () => number) {
  const parts: THREE.BufferGeometry[] = [], FENCE = fenceOf(H);
  parts.push(painted(new THREE.CylinderGeometry(.05, .3, H - 1, 8, 1, true).translate(0, (H - 1) / 2, 0), '#4b3b2e'));
  // The core: a cone a little over half as wide as the boughs reach.
  const profile: THREE.Vector2[] = [];
  for (let k = 0; k <= 8; k++) { const y = LOWEST + .4 + (H - LOWEST - 1.6) * k / 8; profile.push(new THREE.Vector2(Math.max(.05, reachAt(y, H) * .56), y)); }
  parts.push(painted(new THREE.LatheGeometry(profile, 10), '#15261a'));
  // Baubles hang under the tips of the boughs.
  for (let i = 0; i < Math.round(H * 7.7); i++) {
    const y = LOWEST - .2 + (H - LOWEST - 2.4) * r() ** 1.25, a = r() * Math.PI * 2, d = reachAt(y + .5, H) * (.86 + .1 * r()) + .12;
    parts.push(painted(new THREE.SphereGeometry(.105 + .03 * r(), 12, 8).translate(Math.cos(a) * d, y, Math.sin(a) * d), i % 3 ? '#b0171c' : '#c99a2a'));
  }
  const g = mergeGeometries(parts);
  parts.forEach(p => p.dispose());
  return g;
}

// The fence round it: eight panels of upright boards between posts, with a rail on top, in
// the stalls' timber (christmasMarket.ts).
function fence(H: number, r: () => number) {
  const parts: THREE.BufferGeometry[] = [], FENCE = fenceOf(H), sides = 8, half = FENCE * Math.tan(Math.PI / sides);
  const tint = (k: number) => new THREE.Color(1, 1, 1).multiplyScalar(k);
  for (let i = 0; i < sides; i++) {
    const a = (i + .5) / sides * Math.PI * 2;
    const place = (g: THREE.BufferGeometry, along: number, y: number, outwards = 0) => g.translate(along, y, FENCE + outwards).rotateY(a);
    const boards = Math.round(half * 2 / .14);
    for (let b = 0; b < boards; b++) {
      const w = half * 2 / boards;
      parts.push(place(timber(new THREE.BoxGeometry(w - .012, FENCE_H - .08, .03), 'y', tint(1.05 + .3 * r()), [r(), r()]), -half + (b + .5) * w, (FENCE_H - .08) / 2 + .04));
    }
    parts.push(place(timber(new THREE.BoxGeometry(half * 2 + .08, .06, .09), 'x', tint(.8), [r(), r()]), 0, FENCE_H));
    parts.push(place(timber(new THREE.BoxGeometry(.1, FENCE_H + .08, .1), 'y', tint(.7), [r(), r()]), half, (FENCE_H + .08) / 2));
  }
  return parts;
}

// The strings of lights from the top down, and the star.
function lights(H: number, r: () => number, more: THREE.BufferGeometry[]) {
  const parts: THREE.BufferGeometry[] = [];
  const strings = Math.round(H * 1.4);
  for (let s = 0; s < strings; s++) {
    const a0 = (s + r() * .4) / strings * Math.PI * 2, wander = (r() - .5) * .5;
    for (let y = H - 1.1 - r() * .3; y > LOWEST - .5; y -= .34) {
      const a = a0 + wander * (H - y) / H + .05 * Math.sin(y * 2.1 + s), d = reachAt(y + .45, H) * .97 + .1;
      parts.push(new THREE.OctahedronGeometry(.042).translate(Math.cos(a) * d, y, Math.sin(a) * d));
    }
  }
  // The star: five points, a hand thick, on a spike above the leader; two of them crossed,
  // so that it shows from every side of the square.
  const star = starShape(.58, .24);
  for (const turn of [0, Math.PI / 2]) {
    const body = new THREE.ExtrudeGeometry(star, { depth: .1, bevelEnabled: false }).translate(0, H + .5, -.05).rotateY(turn);
    parts.push(body.index ? body.toNonIndexed() : body);
  }
  parts.push(new THREE.CylinderGeometry(.02, .03, .5, 5).translate(0, H + .05, 0).toNonIndexed());
  for (const g of more) parts.push(g.index ? g.toNonIndexed() : g);
  for (const p of parts) { p.deleteAttribute('uv'); p.deleteAttribute('normal'); }
  const g = mergeGeometries(parts);
  parts.forEach(p => p.dispose());
  g.computeVertexNormals();
  return g;
}

// The glow of the lights on the paving round the tree: a sheet on the ground, brightest by
// the fence and gone 0.7 of the tree's height out, added to what is under it.
function pool(tree: ChristmasTree, ground: (x: number, y: number) => number, more: number[]) {
  const pos: number[] = [], col: number[] = [], idx: number[] = [], FENCE = fenceOf(tree.height), far = POOL * tree.height;
  const rings = 7, around = 40;
  for (let i = 0; i <= rings; i++) {
    const d = FENCE - .6 + (far - FENCE + .6) * i / rings, fall = (1 - i / rings) ** 2 * (i ? 1 : .5);
    for (let j = 0; j < around; j++) {
      const a = j / around * Math.PI * 2, x = tree.x + Math.cos(a) * d, y = tree.y + Math.sin(a) * d;
      pos.push(x, ground(x, y) + .05, -y); col.push(fall, fall * .66, fall * .3);
      if (i) {
        const b = i * around + j, c = i * around + (j + 1) % around;
        idx.push(b - around, c - around, b, b, c - around, c);
      }
    }
  }
  // The stalls' light (x, y, z about the tree's foot, and how strong).
  const foot = ground(tree.x, tree.y);
  for (let i = 0; i < more.length; i += 4) {
    idx.push(pos.length / 3);
    pos.push(tree.x + more[i], foot + more[i + 1], -tree.y + more[i + 2]); col.push(more[i + 3], more[i + 3] * .66, more[i + 3] * .3);
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(col, 3));
  g.setIndex(idx);
  const mesh = new THREE.Mesh(g, new THREE.MeshBasicMaterial({ vertexColors: true, color: 0, blending: THREE.AdditiveBlending, transparent: true, depthWrite: false,
    side: THREE.DoubleSide, fog: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 }));
  mesh.renderOrder = 3;
  return mesh;
}

// The tree's meshes, standing on the ground (`ground`: its height in metres at a point).
// Lights in the bare crowns of the street trees round a Christmas tree: bulbs scattered
// through each crown's outer half, where its twigs are (the crown as vegetation.ts places
// it: the matrix's middle, as wide and deep as its scale). About the Christmas tree's foot.
function crownLights(tree: ChristmasTree, foot: number, trees: StreetTrees, r: () => number) {
  const out: THREE.BufferGeometry[] = [], e = trees.matrices;
  for (let i = 0; i < trees.count - trees.shrubs - trees.conifers; i++) {
    const o = i * 16, x = e[o + 12] - tree.x, z = e[o + 14] + tree.y, wide = Math.hypot(e[o], e[o + 1], e[o + 2]), deep = Math.hypot(e[o + 4], e[o + 5], e[o + 6]);
    if (wide < 2 || Math.hypot(x, z) > tree.lit || Math.hypot(x, z) < fenceOf(tree.height) + 2) continue;
    for (let n = Math.min(150, Math.round(50 + wide * 20)); n > 0; n--) {
      const a = r() * Math.PI * 2, up = r() * 1.5 - .75, at = (.5 + .45 * r()) * Math.sqrt(Math.max(0, 1 - (up / .8) ** 2));
      out.push(new THREE.TetrahedronGeometry(.055).translate(x + Math.cos(a) * at * wide, e[o + 13] - foot + up * deep * .7, z + Math.sin(a) * at * wide));
    }
  }
  return out;
}

// The stalls' timber, shingles and goods (assets/market/build.py), shared by every market.
let stallLook: THREE.Material[] | null = null;
function stallMaterials() {
  if (stallLook) return stallLook;
  const load = (name: string, colour: boolean) => {
    const t = new THREE.TextureLoader().load(import.meta.env.BASE_URL + name);
    if (colour) t.colorSpace = THREE.SRGBColorSpace;
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.anisotropy = 8;
    return t;
  };
  const surface = (map: string, normal: string | null, roughness: number) => new THREE.MeshStandardMaterial({
    map: load(map, true), normalMap: normal ? load(normal, false) : null, roughness, metalness: 0, vertexColors: true,
  });
  // (The goods are lit from inside the stall after dark, so they glow more than the timber.)
  const goods = festiveLit(surface('market-goods.webp', null, .8), 'market-goods', GOODS_GLOW);
  goods.map!.wrapS = goods.map!.wrapT = THREE.ClampToEdgeWrapping;
  return stallLook = [festiveLit(surface('market-planks.webp', 'market-planks-normal.webp', .86), 'market-stall'), festiveLit(surface('market-shingles.webp', 'market-shingles-normal.webp', .82), 'market-stall'), goods];
}

export interface StreetTrees { matrices: Float32Array; count: number; shrubs: number; conifers: number }
// (`trees`: the tile's own, for the lights in their crowns.)
export function christmasTree(tree: ChristmasTree, ground: (x: number, y: number) => number, trees?: StreetTrees) {
  const r = rng(Math.round(tree.x * 7 + tree.y * 13) >>> 0 || 1), H = tree.height;
  if (!atlas) {
    atlas = new THREE.TextureLoader().load('street-trees.webp');
    atlas.colorSpace = THREE.SRGBColorSpace;
    atlas.anisotropy = 4;
  }
  const foot = ground(tree.x, tree.y), market = marketStalls(tree.stalls, r, (east, north) => ground(tree.x + east, tree.y + north) - foot);
  tree.flues = Float32Array.from(market.flues, (v, i) => v + [tree.x, foot, -tree.y][i % 3]);
  const needles = boughs(H, r), sprays = market.garland.length ? mergeGeometries([needles, ...market.garland]) : needles;
  if (sprays !== needles) for (const g of [needles, ...market.garland]) g.dispose();
  const foliage = new THREE.Mesh(sprays, festiveLit(new THREE.MeshLambertMaterial({ map: atlas, alphaTest: .32, vertexColors: true })));
  const body = solids(H, r), all = market.solid.length ? mergeGeometries([body, ...market.solid]) : body;
  if (all !== body) for (const g of [body, ...market.solid]) g.dispose();
  const solid = new THREE.Mesh(all, festiveLit(new THREE.MeshLambertMaterial({ vertexColors: true })));
  const bulbs = new THREE.Mesh(lights(H, r, market.bulbs), new THREE.MeshBasicMaterial({ color: DAY }));
  const crowns = trees && tree.lit ? crownLights(tree, foot, trees, r) : [];
  const strung = crowns.length ? new THREE.Mesh(mergeGeometries(crowns), new THREE.MeshBasicMaterial({ color: DAY })) : null;
  for (const g of crowns) g.dispose();
  // (Timber, shingles and goods, each with its material; a tree without a market has only its fence.)
  const parts = [[...fence(H, r), ...market.wood], market.roofing, market.goods], kept = [0, 1, 2].filter(i => parts[i].length);
  const stalls = new THREE.Mesh(mergeGeometries(kept.map(i => mergeGeometries(parts[i])), true), kept.map(i => stallMaterials()[i]));
  for (const p of parts) for (const g of p) g.dispose();
  const glow = pool(tree, ground, market.glow), meshes: THREE.Mesh[] = [foliage, solid, bulbs, glow, ...(strung ? [strung] : []), stalls];
  const on = () => {
    lit.add(bulbs.material); pools.add(glow);
    if (strung) { lit.add(strung.material as THREE.MeshBasicMaterial); strings.add(strung); }
    for (const m of meshes) shown.add(m);
  };
  const off = () => {
    lit.delete(bulbs.material); pools.delete(glow);
    if (strung) { lit.delete(strung.material as THREE.MeshBasicMaterial); strings.delete(strung); }
    for (const m of meshes) shown.delete(m);
  };
  for (const m of meshes) {
    m.name = 'Christmas tree'; m.visible = false;
    if (m !== glow) m.position.set(tree.x, foot, -tree.y);
    m.updateMatrixWorld();
    m.castShadow = m.receiveShadow = m === foliage || m === solid || m === stalls;
    // (A tile taken down and drawn again takes its tree out and puts it back.)
    m.addEventListener('removed', off);
    m.addEventListener('added', on);
  }
  on();
  return meshes;
}

// The fence and what is inside it are solid: the tile's cells under them, each with the
// tree as its trunk (as a street tree's cells have theirs). So are the market's stalls.
export function stampChristmasTree(tree: ChristmasTree, grid: Grid, trunks: Map<number, TreeTrunk>) {
  const FENCE = fenceOf(tree.height), trunk = { x: tree.x, y: tree.y, radius: FENCE + .1 };
  const step = .5 / grid.res;
  for (let dy = -FENCE; dy <= FENCE; dy += step) for (let dx = -FENCE; dx <= FENCE; dx += step) {
    if (Math.hypot(dx, dy) > FENCE) continue;
    const cell = grid.indexAt(tree.x + dx, tree.y + dy);
    if (cell < 0) continue;
    grid.cells[cell] = 255;
    trunks.set(cell, trunk);
  }
  stampStalls(tree.x, tree.y, tree.stalls, grid);
}

// Every frame: up in the festive season; after dark the lights glow and warm the needles
// and boards round them (`night`: 0 by day, 1 at night).
export function showChristmasTrees(festive: boolean, night: number) {
  const dark = Math.min(1, night * 3);
  for (const m of lit) m.color.copy(DAY).lerp(NIGHT, dark);
  FESTIVE_GLOW.value = .07 * dark;
  for (const m of pools) m.material.color.setScalar(.13 * dark);
  for (const m of shown) m.visible = festive && ((!pools.has(m as never) && !strings.has(m)) || dark > 0);
}
