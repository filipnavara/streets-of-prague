import * as THREE from 'three';
import { registerClockHands } from './streetClockHands.ts';
import { printOn, printRect, BOOK_SIGN, BAG_SIGN } from './streetPrints.ts';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';

// Atlas coordinates are pixels, measured down from the top of furniture-surfaces.webp.
type Swatch = readonly [number, number, number, number];
type Point = [number, number, number];
const plain: Swatch = [470, 445, 471, 446], stone: Swatch = [5, 135, 506, 244], leaf: Swatch = [1, 257, 254, 510];
let atlas: THREE.Texture | undefined;
export function furnitureAtlas() {
  if (!atlas) {
    atlas = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'furniture-surfaces.webp');
    atlas.colorSpace = THREE.SRGBColorSpace;
    atlas.anisotropy = 4;
  }
  return atlas;
}
function finish(g: THREE.BufferGeometry, color: string, patch: Swatch = plain) {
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
// A turned casting; the profile may return down the inside of an open rim.
export function spun(profile: [number, number][], sides: number, color: string, patch?: Swatch, flat = false) {
  const g = new THREE.LatheGeometry(profile.map(([r, h]) => new THREE.Vector2(r, h)), sides).toNonIndexed();
  if (flat) g.computeVertexNormals();
  return finish(g, color, patch);
}
export function rod(a: Point, b: Point, r: number, sides: number, color: string, end = r) {
  const start = new THREE.Vector3(...a), delta = new THREE.Vector3(...b).sub(start);
  const g = new THREE.CylinderGeometry(end, r, delta.length(), sides);
  start.addScaledVector(delta, 0.5);
  g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), delta.normalize()));
  return finish(g.translate(start.x, start.y, start.z), color);
}

// Board length runs along X. The bevel catches the light along the slat. Each
// board uses a different strip of grain, with tight sampling across its cut ends.
export function slat(w: number, h: number, d: number, tone: string, row: number) {
  const y = h / 2, z = d / 2, b = 0.008, x = w / 2;
  const section = [[y - b, z], [y, z - b], [y, -z + b], [y - b, -z], [-y + b, -z], [-y, -z + b], [-y, z - b], [-y + b, z]];
  const pos: number[] = [], uv: number[] = [];
  const ring = (side: number, i: number) => [side * x, ...section[i % 8]];
  for (let i = 0; i < 8; i++) {
    pos.push(...ring(-1, i), ...ring(1, i + 1), ...ring(-1, i + 1), ...ring(-1, i), ...ring(1, i), ...ring(1, i + 1));
    uv.push(0, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1);
  }
  for (const side of [-1, 1]) for (let i = 1; i < 7; i++) {
    const a = side > 0 ? i + 1 : i, b = side > 0 ? i : i + 1;
    pos.push(...ring(side, 0), ...ring(side, a), ...ring(side, b));
    uv.push(.85, .2, .86, .7, .86, .1);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.computeVertexNormals();
  return finish(g, tone, [2, 2 + row * 14, 510, 28 + row * 14]);
}

function bench() {
  const parts = [], iron = '#394644', bolts = '#929591';
  const colours = ['#a88760', '#96805e', '#af9169', '#a7906b', '#b19470', '#a18460', '#9f8564'];
  for (let i = 0; i < 4; i++) {
    const z = -0.191 + i * 0.124, y = 0.465 - i * 0.006;
    parts.push(slat(1.90, 0.044, 0.112, colours[i], i).translate(0, y, z));
    for (const x of [-0.69, 0.69]) parts.push(rod([x, y + .020, z], [x, y + .025, z], .011, 6, bolts));
  }
  for (let i = 0; i < 3; i++) {
    const y = 0.592 + i * .131, z = 0.20 + i * .033;
    parts.push(slat(1.90, 0.108, 0.037, colours[i + 4], i + 4).rotateX(.245).translate(0, y, z));
    for (const x of [-.69, .69]) parts.push(rod([x, y, z - .015], [x, y + .001, z - .021], .011, 6, bolts));
  }
  for (const x of [-.69, .69]) {
    // Splayed cast legs and the curved arm/seat support, with a bolted shoe at each foot.
    for (const [foot, knee] of [[-.25, -.15], [.26, .15]]) {
      parts.push(box(.11, .035, .10, x, .024, foot, iron), rod([x, .035, foot], [x, .405, knee], .037, 7, iron, .028));
    }
    parts.push(box(.072, .055, .48, x, .401, 0, iron), rod([x, .38, .17], [x, .90, .305], .028, 7, iron, .022));
    const loop: Point[] = [[x, .40, -.17], [x, .53, -.18], [x, .609, -.16], [x, .64, -.11], [x, .65, .12], [x, .62, .21], [x, .58, .229]];
    for (let i = 1; i < loop.length; i++) parts.push(rod(loop[i - 1], loop[i], .018, 6, iron));
  }
  return join(parts);
}

function bin() {
  const parts = [], green = '#43554e', liner = '#565c59';
  parts.push(spun([[0, .035], [.21, .035], [.225, .06], [.225, .12], [.246, .14]], 20, green));
  // The rolled steel rim folds back down the liner; the opening has genuine depth.
  parts.push(spun([[.215, .11], [.251, .74], [.274, .76], [.274, .79], [.262, .805], [.236, .805], [.228, .787], [.225, .755]], 24, green));
  parts.push(spun([[.225, .758], [.202, .29], [.001, .29]], 24, '#353b38'));
  for (const y of [.19, .68]) parts.push(spun([[.241, y], [.256, y + .003], [.256, y + .036], [.24, y + .039]], 24, liner));
  for (let i = 0; i < 16; i++) {
    const a = i * Math.PI / 8;
    // Turn the timber grain to run up each stave.
    const board = slat(.53, .021, .071, i % 3 === 0 ? '#86765a' : '#968165', i % 7);
    board.rotateX(Math.PI / 2).rotateZ(Math.PI / 2).rotateX(.05).translate(0, .432, .246).rotateY(a);
    parts.push(board);
  }
  return join(parts);
}

function planter() {
  const pot = spun([[.001, .04], [.70, .04], [.74, .10], [.88, .48], [.90, .49], [.90, .545], [.84, .55], [.80, .535], [.77, .445]], 4, '#b5aaa0', stone, true).rotateY(Math.PI / 4);
  const parts = [pot, box(1.11, .035, 1.11, 0, .474, 0, '#514337', stone)];
  // Three low shrubs. Each radial spray has its stem in the soil and foliage on both
  // sides. The upper sprays lean out over the lower ones, so one can also look down in.
  for (const [x, z, h, a] of [[-.26, -.16, .55, .6], [.25, -.08, .64, 2.7], [-.04, .25, .49, 4.3]]) {
    parts.push(rod([x, .47, z], [x + .02, .47 + h * .72, z], .024, 6, '#685847', .008));
    for (let i = 0; i < 11; i++) {
      const theta = a + i * 2.4, t = i / 11, size = h * (1.04 - .44 * t);
      const card = new THREE.PlaneGeometry(size * .83, size, 1, 2);
      const v = card.attributes.position;
      for (let j = 0; j < v.count; j++) {
        const u = card.attributes.uv.getY(j);
        v.setXYZ(j, v.getX(j), u * size * .76, (.29 + .22 * (1 - t)) * size * u + .045 * Math.sin(u * Math.PI));
      }
      card.rotateY(theta).translate(x, .477 + t * h * .47, z);
      // Broadleaf cutouts retain soft canopy normals instead of dark, edge-on sheets.
      const normals = card.attributes.normal;
      for (let j = 0; j < normals.count; j++) normals.setXYZ(j, Math.sin(theta) * .51, .86, Math.cos(theta) * .51);
      parts.push(finish(card, i % 3 === 0 ? '#e4e6bc' : '#d5d9b0', leaf));
    }
  }
  return join(parts);
}

// The mapped street furniture (MAPPED in map/furniture.ts). Each model's local x runs
// along its street and its +z faces the street.

// Prague's galvanised inverted U, set across the kerb so a bike leans along it.
function bikeStand() {
  const steel = '#a7aca9', parts: THREE.BufferGeometry[] = [];
  const r = .024, half = .36, top = .74, bend = .12;
  for (const z of [-half, half]) parts.push(rod([0, 0, z], [0, top - bend, z], r, 8, steel), rod([0, -.01, z], [0, .01, z], .045, 8, '#7c807d'));
  const arc: Point[] = [];
  for (let i = 0; i <= 8; i++) {
    const a = Math.PI * i / 8;
    arc.push([0, top - bend + Math.sin(a) * bend, -Math.cos(a) * half]);
  }
  for (let i = 1; i < arc.length; i++) parts.push(rod(arc[i - 1], arc[i], r, 8, steel));
  // A low cross bar to lock a wheel to.
  parts.push(rod([0, .30, -half], [0, .30, half], .018, 6, steel));
  return join(parts);
}

// The city's pay-and-display machine: a grey cabinet on a plinth, its screen and slots on
// the pavement side, under a blue P sign.
function parkingMachine() {
  const grey = '#8b9194', dark = '#22272a', blue = '#1f4f9c', white = '#eef1f2';
  const parts = [box(.36, .09, .26, 0, .045, 0, '#5d6264'), box(.42, 1.12, .3, 0, .65, 0, grey), box(.44, .05, .32, 0, 1.235, 0, '#6f7578')];
  parts.push(box(.22, .16, .01, 0, .98, -.155, dark), box(.30, .05, .02, 0, .82, -.155, '#3a4043'), box(.08, .03, .02, .08, .70, -.155, dark),
    box(.14, .26, .02, 0, .40, -.155, '#7a8083'));
  // The sign: a white P on blue, on both faces.
  parts.push(rod([0, 1.26, 0], [0, 1.42, 0], .025, 6, '#6f7578'), box(.34, .34, .03, 0, 1.58, 0, blue));
  for (const z of [-.017, .017]) {
    parts.push(box(.045, .24, .004, -.05, 1.58, z, white), box(.12, .04, .004, .0, 1.68, z, white),
      box(.12, .04, .004, .0, 1.58, z, white), box(.04, .14, .004, .06, 1.63, z, white));
  }
  return join(parts);
}

// The cast-iron Prague bollard (pražský sloupek): a dark fluted post with a collar and a
// rounded cap.
function bollard() {
  const iron = '#2d3130';
  const g = spun([[.001, 0], [.105, 0], [.105, .05], [.088, .07], [.078, .12], [.07, .62], [.086, .64], [.09, .68], [.076, .70],
    [.072, .78], [.06, .84], [.036, .875], [.001, .885]], 12, iron, undefined, true);
  return join([g, spun([[.074, .30], [.082, .31], [.082, .34], [.072, .35]], 12, '#3a3f3d')]);
}

// The orange Česká pošta box on a grey post, its slot facing the pavement.
function postBox() {
  const orange = '#e7862a', post = '#6b6f6e', dark = '#2a2423';
  const parts = [rod([0, 0, 0], [0, .92, 0], .03, 8, post), box(.34, .44, .22, 0, 1.12, 0, orange)];
  // A roof sloping to the back sheds rain; the slot has a hood, the front the post's horn
  // and a white collection-times card.
  parts.push(box(.37, .03, .26, 0, 0, 0, orange).rotateX(.18).translate(0, 1.36, .01),
    box(.2, .022, .01, 0, 1.24, -.115, dark), box(.24, .018, .04, 0, 1.262, -.128, orange),
    box(.10, .07, .006, 0, 1.06, -.113, '#24459a'), box(.16, .05, .006, 0, .96, -.113, '#f2ede4'));
  return join(parts);
}

// The same box hung on a house wall at local -z, its slot facing out (+z).
function wallPostBox() {
  const orange = '#e7862a', dark = '#2a2423';
  return join([box(.30, .08, .04, 0, 1.12, -.11, '#5a5e5d'), box(.34, .44, .22, 0, 1.12, 0, orange),
    box(.37, .03, .26, 0, 0, 0, orange).rotateX(-.18).translate(0, 1.36, -.01),
    box(.2, .022, .01, 0, 1.24, .115, dark), box(.24, .018, .04, 0, 1.262, .128, orange),
    box(.10, .07, .006, 0, 1.06, .113, '#24459a'), box(.16, .05, .006, 0, .96, .113, '#f2ede4')]);
}

// A Stolperstein: a 10 cm brass plate on its cobble, its top level with the paving (the
// furniture stands 4 cm down: furnitureMatrices).
function stolperstein() {
  return join([box(.096, .03, .096, 0, .03, 0, '#c19a45'), box(.1, .006, .1, 0, .0455, 0, '#d8b25a')]);
}

// A street cabinet of the power or signal people: grey steel, two doors, on a concrete foot.
function cabinet() {
  const steel = '#9a9b94', seam = '#5f625d';
  const parts = [box(.84, .12, .38, 0, .06, 0, '#8e8b84'), box(.8, 1.1, .34, 0, .67, 0, steel), box(.86, .04, .4, 0, 1.24, 0, '#86877f')];
  for (const s of [-1, 1]) parts.push(box(.01, 1.0, .012, 0, .67, s * .171, seam), box(.03, .09, .02, s * .06, .78, s * .175, '#3b3d3a'));
  for (let i = 0; i < 4; i++) parts.push(box(.3, .012, .01, -.2, 1.0 + i * .04, -.172, seam), box(.3, .012, .01, -.2, 1.0 + i * .04, .172, seam));
  return join(parts);
}

// The drum is papered in two courses. Slightly crooked edges and narrow strips of old
// paper survive between the sheets; the lower row has faded in the street grime.
function advertisingColumn() {
  const green = '#304e43', radius = .575;
  const parts = [spun([[.001, 0], [.66, 0], [.66, .1], [.60, .16], [.58, .38], [.62, .43], [.62, .48], [.57, .51]], 24, green),
    spun([[radius, .48], [radius, 2.64]], 32, '#ccbb99'),
    spun([[.57, 2.58], [.65, 2.61], [.67, 2.67], [.64, 2.71], [.70, 2.75], [.65, 2.80], [.50, 2.97], [.26, 3.11], [.08, 3.2], [.045, 3.36], [.08, 3.41], [.001, 3.49]], 24, green)];
  for (let row = 0; row < 2; row++) for (let i = 0; i < 5; i++) {
    const start = (i + row * .42) * 2 * Math.PI / 5;
    const g = new THREE.CylinderGeometry(.583, .583, 1.03, 7, 1, true, start, 2 * Math.PI / 5 - .018);
    g.translate(0, 1.02 + row * 1.056 + Math.sin(i * 2) * .014, 0);
    parts.push(printOn(g, printRect((i * 5 + row * 3) % 6), row ? '#f5edde' : '#dbd0b9'));
  }
  return join(parts);
}

// Faces are wound separately: lettering reads from either pavement.
function printedFace(width: number, height: number, y: number, z: number, edition: number, wide = false) {
  return printOn(new THREE.PlaneGeometry(width, height), printRect(edition, wide))
    .rotateY(z > 0 ? 0 : Math.PI).translate(0, y, z);
}
function posterCase(edition: number) {
  const metal = '#626d70', parts = [box(1.25, 1.88, .16, 0, 1.30, 0, metal),
    box(1.27, .036, .18, 0, 2.25, 0, '#9ba6a4')];
  for (const sign of [-1, 1]) {
    parts.push(box(1.19, 1.80, .018, 0, 1.30, sign * .083, '#242c30'),
      printedFace(1.145, 1.72, 1.30, sign * .095, edition + (sign > 0 ? 0 : 3)));
    parts.push(box(.075, .38, .08, sign * .47, .2, 0, metal), box(.17, .06, .17, sign * .47, .035, 0, '#515856'));
  }
  return join(parts);
}

function billboard(edition: number, twoFaces: boolean, detail = true, lit = false) {
  const steel = '#8b9490', back = '#727d7b', y = 4.07;
  const parts = [box(.92, .30, .80, 0, .15, 0, '#a7a395'), box(.33, 2.55, .31, 0, 1.56, 0, back),
    box(5.18, 2.47, .24, 0, y, 0, '#a5aba7'), printedFace(5.06, 2.36, y, .125, edition, true)];
  if (twoFaces) parts.push(printedFace(5.06, 2.36, y, -.125, edition + 3, true));
  if (lit) for (const side of twoFaces ? [1, -1] : [1]) for (const x of [-1.32, 1.32]) {
    parts.push(box(.045, .05, .61, x, 5.32, .27 * side, back),
      box(.38, .11, .16, x, 5.34, .58 * side, '#515953'),
      printOn(new THREE.PlaneGeometry(.31, .115), [896, 840, 8, 8]).rotateX(Math.PI / 2).translate(x, 5.28, .58 * side));
  }
  if (detail) {
    parts.push(box(.52, .055, .54, 0, .328, 0, '#545e5d'), box(4.44, .12, .17, 0, 2.82, 0, back));
    for (const sign of [-1, 1]) {
      parts.push(rod([0, 2.25, 0], [1.32 * sign, 2.83, 0], .046, 6, steel));
      if (!twoFaces) parts.push(box(4.98, .075, .07, 0, y + sign * .69, -.149, back));
    }
    if (!twoFaces) for (const x of [-2.26, -1.12, 0, 1.12, 2.26]) parts.push(box(.055, 2.31, .035, x, y, -.143, steel));
  }
  return join(parts);
}

function dogBags() {
  const green = '#35624f';
  return join([box(.08, 1.14, .07, 0, .57, -.03, '#63756b'), box(.17, .045, .16, 0, .032, -.03, '#757c74'),
    box(.32, .53, .15, 0, 1.17, 0, green), box(.35, .038, .19, 0, 1.452, .012, '#496f58'),
    printOn(new THREE.PlaneGeometry(.275, .196), BAG_SIGN).translate(0, 1.30, .078),
    box(.245, .10, .016, 0, 1.07, .078, '#242d28'), box(.191, .128, .009, .004, 1.012, .094, '#bea276'),
    box(.185, .091, .009, -.008, 1.038, .103, '#dfc594'), box(.25, .026, .035, 0, 1.125, .087, '#658270')]);
}

// Prague book exchanges in former phone booths. The door opening and the gaps between
// the shelves are real openings, so they need neither transparent panes nor sorting.
function bookBooth() {
  const uprights = '#899da4', blue = '#345c86', wood = '#997953', parts = [
    box(.94, .08, .88, 0, .06, 0, '#a39f94'), box(.93, .17, .87, 0, 2.12, 0, blue),
    box(.96, .05, .90, 0, 2.23, 0, '#b8c2c1'), box(.82, 1.86, .045, 0, 1.06, -.382, '#c2c5bd'),
    printOn(new THREE.PlaneGeometry(.79, .146), BOOK_SIGN).translate(0, 2.12, .438)];
  for (const x of [-.435, .435]) for (const z of [-.397, .397]) parts.push(box(.05, 2.02, .055, x, 1.06, z, uprights));
  for (const x of [-.435, .435]) {
    parts.push(box(.035, .12, .77, x, 1.02, 0, blue), box(.04, .34, .77, x, .28, 0, '#9baeb3'));
  }
  const spines = ['#7b3731', '#cdab6b', '#485763', '#e1d6b7', '#557263', '#b46542', '#77576a'];
  for (let shelf = 0; shelf < 4; shelf++) {
    const at = .47 + shelf * .36;
    parts.push(box(.81, .033, .36, 0, at, -.178, wood));
    let x = -.373;
    for (let j = 0; j < 11; j++) {
      if ((j + shelf * 3) % 9 === 1) { x += .061; continue; }
      const w = .032 + ((j * 3 + shelf) % 5) * .007, h = .18 + ((j * 7 + shelf) % 6) * .017;
      const spine = (j * 3 + shelf) % spines.length, depth = .16 + .011 * (j % 4), cx = x + w / 2, cy = at + .017 + h / 2;
      parts.push(box(w, h, depth, cx, cy, -.09, spines[spine]),
        printOn(new THREE.PlaneGeometry(w, h), [520 + spine * 24, 910, 18, 90]).translate(cx, cy, -.089 + depth / 2),
        finish(new THREE.PlaneGeometry(w * .85, depth * .95).rotateX(-Math.PI / 2).translate(cx, cy + h / 2 + .001, -.093), '#cebf9e'));
      x += w + .005;
    }
    // A few paperbacks laid flat in the unused end of the shelf, covers a little askew.
    for (let j = 0; j < (shelf % 3) + 1; j++) {
      const cy = at + .035 + .032 * j, a = .10 - j * .09;
      parts.push(box(.14, .028, .20, 0, 0, 0, '#d7c8aa').rotateY(a).translate(.304, cy, -.10),
        box(.145, .004, .204, 0, 0, 0, spines[(j + shelf * 2) % 7]).rotateY(a).translate(.304, cy + .016, -.10));
    }
  }
  return join(parts);
}

// The cast-iron grate round a street tree: a square frame, two rings of bars round the
// trunk's hole, over the dark of the tree pit, 1 cm proud of the paving (the furniture
// stands 4 cm down). All of it is above the paving: the ground hides nothing until 30 cm
// down (surface.ts), so the sides of anything sunk into it show, and it seems to float.
function treeGrate() {
  const iron = '#2b2d2b', y = .047;
  const parts: THREE.BufferGeometry[] = [box(1.18, .002, 1.18, 0, .043, 0, '#17140f')];
  for (const s of [-1, 1]) parts.push(box(1.2, .006, .06, 0, y, s * .57, iron), box(.06, .006, 1.2, s * .57, y, 0, iron));
  for (const r of [.3, .45]) for (const s of [-1, 1]) parts.push(box(r * 2, .006, .03, 0, y, s * r, iron), box(.03, .006, r * 2, s * r, y, 0, iron));
  for (let i = 0; i < 16; i++) {
    const a = i * Math.PI / 8, c = Math.cos(a), sn = Math.sin(a), lo = .22 / Math.max(Math.abs(c), Math.abs(sn)), hi = .56 / Math.max(Math.abs(c), Math.abs(sn));
    parts.push(rod([c * lo, .046, sn * lo], [c * hi, .046, sn * hi], .004, 4, iron));
  }
  return join(parts);
}

// A drinking fountain (pítko): a dark steel post with a basin and a push tap.
function drinkingFountain() {
  const dark = '#3a3f3f';
  return join([spun([[.001, 0], [.2, 0], [.2, .04], [.13, .06], [.12, .86], [.001, .86]], 16, dark, undefined, true),
    spun([[.001, .82], [.2, .82], [.24, .9], [.22, .93], [.17, .88], [.001, .88]], 18, '#6e7372'),
    rod([0, .86, 0], [0, 1.02, 0], .03, 8, dark), rod([0, 1.02, 0], [.08, 1.02, 0], .016, 6, '#8d9291'),
    box(.05, .03, .05, 0, 1.05, 0, '#b9bdbc')]);
}

// A box with rounded edges, its middle at the origin: `r` the radius along the bottom
// edges, `top` along the top edges (the bells' big shoulders), `plan` the upright edges'
// (r unless given), rounding off more going up to meet shoulders bigger than it. The
// normals are the rounding's own, so it shades smooth.
function roundedBox(w: number, h: number, d: number, r: number, top = r, steps = 8, plan = r) {
  r = Math.min(r, h / 2); top = Math.min(top, h / 2); plan = Math.min(plan, w / 2, d / 2);
  const g = new THREE.BoxGeometry(w, h, d, steps, steps, steps), p = g.attributes.position, n = g.attributes.normal;
  const v = new THREE.Vector3(), c = new THREE.Vector3(), k = new THREE.Vector3(), o = new THREE.Vector3();
  // Rows in each face bunched towards its edges, where the rounding is.
  const bunch = (x: number, half: number) => Math.sign(x) * half * Math.pow(Math.abs(x) / half, 0.6);
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    v.set(bunch(v.x, w / 2), bunch(v.y, h / 2), bunch(v.z, d / 2));
    const side = Math.min(plan + Math.max(0, top - plan) * THREE.MathUtils.smoothstep(v.y, -h / 2, h / 2 - top), w / 2, d / 2);
    k.set(side, v.y > 0 ? top : r, side);
    c.set(THREE.MathUtils.clamp(v.x, -w / 2 + k.x, w / 2 - k.x), THREE.MathUtils.clamp(v.y, -h / 2 + r, h / 2 - top), THREE.MathUtils.clamp(v.z, -d / 2 + k.z, d / 2 - k.z));
    o.copy(v).sub(c).divide(k);
    if (o.lengthSq() < 1e-12) continue;
    o.normalize();
    p.setXYZ(i, c.x + o.x * k.x, c.y + o.y * k.y, c.z + o.z * k.z);
    o.divide(k).normalize();
    n.setXYZ(i, o.x, o.y, o.z);
  }
  return g;
}

// A flat polygon (x, y) on a face looking along +z, `z` out from the origin: a sticker.
function decal(pts: [number, number][], z: number, color: string) {
  const pos: number[] = [], uv: number[] = [];
  for (let i = 1; i < pts.length - 1; i++) for (const q of [pts[0], pts[i], pts[i + 1]]) { pos.push(q[0], q[1], z); uv.push(0, 0); }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.computeVertexNormals();
  return finish(g, color);
}
// The polygon cut to the rectangle (Sutherland–Hodgman, one side at a time).
function clipTo(pts: [number, number][], x0: number, y0: number, x1: number, y1: number) {
  const sides: [number, number, number][] = [[1, 0, -x0], [-1, 0, x1], [0, 1, -y0], [0, -1, y1]];
  for (const [a, b, c] of sides) {
    const out: [number, number][] = [], f = (q: [number, number]) => a * q[0] + b * q[1] + c;
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i], q = pts[(i + 1) % pts.length], fp = f(p), fq = f(q);
      if (fp >= 0) out.push(p);
      if (fp * fq < 0) { const t = fp / (fp - fq); out.push([p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t]); }
    }
    pts = out;
  }
  return pts;
}
// The red and white diagonal stripes at a container's corners (so a driver sees it at
// night), w by h with its lower left at (x, y), on the face at z (facing +z).
function hazard(x: number, y: number, w: number, h: number, z: number, flip = false) {
  const parts = [decal([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], z, '#eeeae0')], band = .055;
  for (let s = -h; s < w; s += band * 2) {
    const a = flip ? x + w - s : x + s, d = flip ? -1 : 1;
    const pts = clipTo([[a, y], [a + d * band, y], [a + d * (band + h), y + h], [a + d * h, y + h]], x, y, x + w, y + h);
    if (pts.length > 2) parts.push(decal(flip ? pts.reverse() : pts, z + .001, '#c42d26'));
  }
  return parts;
}
// The sorting label: a white card with a coloured head and lines of print, the pictogram
// a block of the head's colour.
function label(x: number, y: number, w: number, h: number, z: number, head: string) {
  const parts = [decal([[x, y], [x + w, y], [x + w, y + h], [x, y + h]], z, '#ece9df'),
    decal([[x, y + h * .78], [x + w, y + h * .78], [x + w, y + h], [x, y + h]], z + .001, head),
    decal([[x + w * .1, y + h * .45], [x + w * .45, y + h * .45], [x + w * .45, y + h * .7], [x + w * .1, y + h * .7]], z + .001, head)];
  for (let i = 0; i < 5; i++) {
    const ly = y + h * (.08 + i * .07), lw = w * (i % 2 ? .62 : .8);
    parts.push(decal([[x + w * .1, ly], [x + w * .1 + lw, ly], [x + w * .1 + lw, ly + h * .025], [x + w * .1, ly + h * .025]], z + .001, '#5a5c5a'));
  }
  parts.push(decal([[x + w * .52, y + h * .5], [x + w * .9, y + h * .5], [x + w * .9, y + h * .53], [x + w * .52, y + h * .53]], z + .001, '#5a5c5a'));
  return parts;
}
// Each face's stickers turned to face `a` round y (0: +z).
const onFace = (parts: THREE.BufferGeometry[], a: number) => parts.map(p => p.rotateY(a));

// A glass bell (zvon): a squat fibreglass box with big rounded shoulders, a round mouth
// with a black rubber collar on either long side, the crane's lifting mushroom on top,
// hazard stripes at the corners and the sorting label. Its long sides face the pavement
// and the street (local ±z).
function glassBell(color: string) {
  const w = 1.24, h = 1.5, d = 1.12, grey = '#5c625f', rubber = '#141615';
  const shell = roundedBox(w, h, d, .05, .38, 10).translate(0, h / 2 + .03, 0);
  const parts = [finish(shell, color),
    // A dark foot rim where the fibreglass meets the base frame.
    finish(roundedBox(w - .02, .05, d - .02, .02, .02, 2, .06).translate(0, .025, 0), '#3d403e'),
    // The lifting mushroom: a post through the lid, a cap.
    rod([0, h, 0], [0, h + .17, 0], .035, 8, grey), spun([[.001, h + .15], [.1, h + .15], [.11, h + .18], [.06, h + .22], [.001, h + .23]], 10, grey, undefined, true)];
  for (const a of [0, Math.PI]) {
    const z = d / 2;
    const mouth: THREE.BufferGeometry[] = [];
    const collar = new THREE.RingGeometry(.1, .145, 18).translate(0, .95, z + .004);
    const hole = new THREE.CircleGeometry(.1, 18).translate(0, .95, z + .002);
    mouth.push(finish(collar, rubber), finish(hole, '#060606'));
    // A raised moulded rim round the mouth, in the bell's colour.
    mouth.push(finish(new THREE.TorusGeometry(.16, .018, 5, 20).translate(0, .95, z), color));
    if (a === 0) {
      mouth.push(...label(-.14, .28, .28, .4, z + .001, color === CONTAINER_COLOURS[1] ? '#8f9590' : color));
      mouth.push(...hazard(-w / 2 + .07, .12, .17, .22, z + .002), ...hazard(w / 2 - .24, .12, .17, .22, z + .002, true));
    }
    parts.push(...onFace(mouth, a));
  }
  return join(parts);
}

// A 1100 l plastic container (SULO's shape): a body narrowing to its foot with ribs round
// it, a thick rim with a lifting comb along the front, a flat lid with an overhang, a
// trunnion each side for the lorry's arms and four castors under it. `body` and `lid`
// differ on the metal one (a galvanised steel body). Its front, with the label, faces the
// pavement.
function container(body: string, lid = body, slot = '#0d0e0e') {
  const w = 1.34, d = 1.04, foot = .17, top = 1.12, dark = '#262928', parts: THREE.BufferGeometry[] = [];
  // The body, tapered: 86% of the rim's size at its foot.
  const shell = roundedBox(w, top - foot, d, .07, .03, 8, .07).translate(0, (top + foot) / 2, 0);
  const sp = shell.attributes.position;
  for (let i = 0; i < sp.count; i++) {
    const t = .86 + .14 * (sp.getY(i) - foot) / (top - foot);
    sp.setXYZ(i, sp.getX(i) * t, sp.getY(i), sp.getZ(i) * t);
  }
  parts.push(finish(shell, body));
  // Ribs round it, slightly proud.
  for (const y of [.42, .74]) {
    const t = .86 + .14 * (y - foot) / (top - foot);
    parts.push(finish(roundedBox(w * t + .025, .045, d * t + .025, .015, .015, 3, .07).translate(0, y, 0), body));
  }
  // The rim and its lifting comb along the front, then the lid with a slot for the
  // sorting (a dark rubber-lipped opening).
  parts.push(finish(roundedBox(w + .05, .09, d + .05, .03, .02, 3, .08).translate(0, top - .02, 0), body),
    finish(roundedBox(w * .9, .1, .1, .03, .03, 2).translate(0, top - .1, -d / 2 - .03), body),
    finish(roundedBox(w + .07, .055, d + .1, .01, .025, 3, .08).translate(0, top + .06, .02), lid),
    finish(roundedBox(w * .85, .04, d * .8, .005, .03, 3, .12).translate(0, top + .1, .03), lid),
    box(.42, .012, .1, 0, top + .121, -.18, slot), box(.46, .006, .13, 0, top + .117, -.18, '#2a2c2b'));
  // The lid's handles at the front.
  for (const x of [-.45, .45]) parts.push(box(.16, .03, .05, x, top + .06, -d / 2 - .055, lid));
  // Trunnions, the hinges at the back.
  for (const s of [-1, 1]) {
    parts.push(rod([s * w / 2, top - .1, 0], [s * (w / 2 + .055), top - .1, 0], .045, 10, dark),
      rod([s * (w / 2 + .055), top - .1, 0], [s * (w / 2 + .07), top - .1, 0], .06, 10, dark));
    parts.push(box(.1, .05, .06, s * .45, top + .03, d / 2 + .04, dark));
  }
  // Castors: a plate, a fork and a rubber wheel.
  for (const x of [-.48, .48]) for (const z of [-.34, .34]) {
    parts.push(box(.15, .03, .15, x, foot - .01, z, dark), box(.05, .08, .09, x, foot - .06, z, '#555a58'),
      rod([x - .028, .065, z], [x + .028, .065, z], .065, 12, '#111312'), rod([x - .032, .065, z], [x + .032, .065, z], .025, 8, '#8b908e'));
  }
  // The front: the label, and hazard stripes high on both front corners (they're angled
  // with the taper; the stickers sit on the sloping face).
  const lean = Math.atan2(.07 * d, top - foot), front: THREE.BufferGeometry[] = [
    ...label(-.17, -.2, .34, .44, 0, lid === body ? body : lid),
    ...hazard(-.55, .02, .16, .2, 0), ...hazard(.39, .02, .16, .2, 0, true)];
  const at = .78, face = d * (.86 + .14 * (at - foot) / (top - foot)) / 2 + .003;
  for (const f of front) parts.push(f.rotateX(lean).translate(0, at, face).rotateY(Math.PI));
  // (Built facing -z; the mapped containers stand with +z to the pavement, as the bells'
  // labels do.)
  return join(parts).rotateY(Math.PI);
}
export const CONTAINER_COLOURS = ['#2f6b3a', '#e6e6dc', '#2a5aa8', '#e8c22a', '#e27a24', '#7b8180'];

// The three-faced clock has the powder-blue Pulkrabka housing. Two dials sit back to
// back in a shallow case; four dials wrap a square head. The pole alone meets the ground.
function streetClock(faces: number, detail: boolean) {
  const h = 3.45, w = .84, depth = faces === 2 ? .11 : .5 * w / Math.tan(Math.PI / faces);
  const blue = faces === 3 ? '#80b9cd' : '#627e88', metal = '#788789';
  const housing = (width: number, thick: number, y: number, color: string) => {
    if (faces === 2) return box(width, thick, 2 * depth * width / w, 0, y, 0, color);
    const radius = width / (2 * Math.sin(Math.PI / faces));
    const g = new THREE.CylinderGeometry(radius, radius, thick, faces, 1, false, Math.PI / faces).toNonIndexed();
    g.computeVertexNormals();
    return finish(g.translate(0, y, 0), color);
  };
  const parts = [rod([0, .04, 0], [0, h - .39, 0], .087, detail ? 10 : 6, metal, .059),
    housing(w, .82, h, blue), housing(w + .024, .032, h + .42, blue)];
  if (detail) {
    parts.push(spun([[.14, 0], [.14, .065], [.094, .09], [.094, .35], [.087, .365]], 12, '#717b7b'),
      housing(w + .01, .023, h - .412, '#648a98'));
    for (let side = 0; side < faces; side++) {
      const a = side * 2 * Math.PI / faces;
      parts.push(box(.749, .749, .014, 0, h, depth, '#516b74').rotateY(a),
        printOn(new THREE.PlaneGeometry(.728, .728), [888, 263, 128, 128]).translate(0, h, depth + .009).rotateY(a),
        finish(new THREE.CircleGeometry(.032, 12).translate(0, h, depth + .018).rotateY(a), '#252827'));
    }
    // Keep these quads together at the end so a clock tick uploads only the hands.
    for (let side = 0; side < faces; side++) for (let hand = 0; hand < 2; hand++) {
      parts.push(finish(new THREE.PlaneGeometry(1, 1).rotateY(side * 2 * Math.PI / faces), '#202524'));
    }
  }
  const clock = join(parts);
  if (detail) registerClockHands(clock, faces, h, depth + .009);
  return clock;
}

// DPP street ticket machines. The older case has a printed fare list and selector
// buttons; the card machine has a recessed display and an angled payment terminal.
function ticketMachine(touch: boolean, detail: boolean) {
  const w = touch ? .66 : .60, d = touch ? .44 : .40, z = d / 2;
  const yellow = touch ? '#e5a331' : '#edbe35', seam = '#3a4040', steel = '#9b9e96';
  const parts = [box(w - .10, .19, d - .045, 0, .12, 0, '#6d716e'),
    box(w, 1.53, d, 0, .96, 0, yellow), box(w + .025, .049, d + .025, 0, 1.745, 0, '#686d69')];
  if (!detail) return join(parts);
  const face = (width: number, height: number, x: number, y: number, out: number, rect: Parameters<typeof printOn>[1]) =>
    printOn(new THREE.PlaneGeometry(width, height), rect).translate(x, y, z + out);
  parts.push(box(w - .05, 1.39, .012, 0, .975, z, '#8e772f'),
    box(w - .06, 1.38, .014, 0, .975, z + .004, yellow),
    face(w - .085, .152, 0, 1.56, .014, [880, 404, 136, 40]),
    box(.32, .112, .02, -.018, .655, z + .015, seam), box(.286, .070, .025, -.018, .65, z + .016, '#1b211e'),
    box(.33, .021, .055, -.018, .599, z + .031, steel), box(.29, .017, .045, -.018, .706, z + .026, yellow),
    box(.025, .061, .016, w / 2 - .063, .84, z + .018, steel));
  if (touch) {
    parts.push(box(.49, .359, .035, 0, 1.278, z + .012, seam),
      face(.45, .304, 0, 1.28, .032, [881, 467, 134, 90]),
      box(.157, .163, .075, .125, .987, z + .041, '#45494a'),
      face(.121, .095, .125, 1.003, .082, [891, 725, 100, 76]),
      box(.152, .05, .02, -.129, .994, z + .021, steel), box(.112, .008, .015, -.129, .998, z + .035, seam));
  } else {
    parts.push(face(.415, .405, -.048, 1.23, .019, [880, 578, 126, 124]),
      box(.18, .076, .022, -.115, .95, z + .02, seam), box(.151, .048, .012, -.115, .953, z + .035, '#879880'),
      box(.082, .141, .018, .145, .93, z + .018, steel), box(.011, .075, .012, .145, .948, z + .032, seam));
    for (let i = 0; i < 5; i++) parts.push(box(.035, .031, .022, .203, 1.379 - i * .074, z + .023, '#65685f'));
  }
  for (let i = 0; i < 5; i++) parts.push(box(.006, .012, .155, w / 2 + .001, .448 + i * .026, -.036, '#8b762f'));
  return join(parts);
}

// Build only the shapes encountered on this map. The renderer and rigid-body bounds
// share the immutable models, including after a tile has unloaded and returns.
const makers: ((edition: number, detail: boolean) => THREE.BufferGeometry)[] = [
  bench, bin, planter, bikeStand, parkingMachine, bollard, postBox,
  () => glassBell(CONTAINER_COLOURS[0]), () => glassBell(CONTAINER_COLOURS[1]),
  ...CONTAINER_COLOURS.slice(2, 5).map(c => () => container(c)), () => container('#a2a7a5', CONTAINER_COLOURS[5]),
  wallPostBox, stolperstein, cabinet, advertisingColumn, posterCase, drinkingFountain, treeGrate,
  (edition, detail) => billboard(edition, false, detail), (edition, detail) => billboard(edition, true, detail), dogBags, bookBooth,
  (edition, detail) => billboard(edition, false, detail, true), (edition, detail) => billboard(edition, true, detail, true),
  ...[2, 3, 4].map(faces => (_edition: number, detail: boolean) => streetClock(faces, detail)),
  (_edition, detail) => ticketMachine(false, detail), (_edition, detail) => ticketMachine(true, detail),
];
const models = new Map<number, THREE.BufferGeometry>();
export function furnitureModel(kind: number, edition = 0, detail = true) {
  const key = (kind * 6 + edition) * 2 + Number(detail);
  let g = models.get(key);
  if (!g) { g = makers[kind](edition, detail); models.set(key, g); }
  return g;
}
