import * as THREE from 'three';
import { registerClockHands } from './streetClockHands.ts';
import { printOn, printRect, BOOK_SIGN, BAG_SIGN } from './streetPrints.ts';
import { box, finish, join, rod, type Swatch, type Point } from './furnitureParts.ts';
import { bench, bin, spun, treeGrate } from './parkFurniture.ts';
export { slat, spun } from './parkFurniture.ts';
import { KIND } from './map/furniture.ts';
import { parcelLockerModel } from './parcelLockerModel.ts';
import { textileContainerModel } from './textileContainerModel.ts';
import { publicSeatingModel } from './publicSeatingModel.ts';
import { swing, springRider, slide, sandpit, boatRider } from './playgroundModels.ts';
import { newsstand } from './newsstandModel.ts';
export { box, join, rod } from './furnitureParts.ts';

// Atlas coordinates are pixels, measured down from the top of furniture-surfaces.webp.
const stone: Swatch = [5, 135, 506, 244], leaf: Swatch = [1, 257, 254, 510];
let atlas: THREE.Texture | undefined;
export function furnitureAtlas() {
  if (!atlas) {
    atlas = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'furniture-surfaces.webp');
    atlas.colorSpace = THREE.SRGBColorSpace;
    atlas.anisotropy = 4;
  }
  return atlas;
}
// The relief of the atlas's timber and aggregate (assets/furniture/build.py); flat elsewhere.
let relief: THREE.Texture | undefined;
export function furnitureRelief() {
  if (!relief) {
    relief = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'furniture-normal.webp');
    relief.anisotropy = 4;
  }
  return relief;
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

// Flat print on a face looking along +z (decals, as on the containers below): a rectangle,
// lines of small print, and a capital P whose foot is at (x, y), h tall.
type Flat = [number, number][];
const card = (x0: number, y0: number, x1: number, y1: number, z: number, color: string) =>
  decal([[x0, y0], [x1, y0], [x1, y1], [x0, y1]] as Flat, z, color);
function printLines(x: number, y: number, w: number, rows: number, pitch: number, z: number, color: string, tall = pitch * .38) {
  const parts: THREE.BufferGeometry[] = [];
  for (let i = 0; i < rows; i++) parts.push(card(x, y - i * pitch - tall, x + w * (i % 3 === 1 ? .7 : i % 3 === 2 ? .86 : 1), y - i * pitch, z, color));
  return parts;
}
function letterP(x: number, y: number, h: number, z: number, color: string) {
  const stem = h * .2, R = h * .29, r = R - stem * .92, cx = x + stem + h * .13, cy = y + h - R;
  const parts = [card(x, y, x + stem, y + h, z, color), card(x + stem, y + h - (R - r), cx, y + h, z, color), card(x + stem, cy - R, cx, cy - r, z, color)];
  for (let i = 0; i < 10; i++) {
    const a0 = -Math.PI / 2 + Math.PI * i / 10, a1 = a0 + Math.PI / 10;
    parts.push(decal([[cx + R * Math.cos(a0), cy + R * Math.sin(a0)], [cx + R * Math.cos(a1), cy + R * Math.sin(a1)],
      [cx + r * Math.cos(a1), cy + r * Math.sin(a1)], [cx + r * Math.cos(a0), cy + r * Math.sin(a0)]], z, color));
  }
  return parts;
}

// The city's pay-and-display machine: a grey steel cabinet on a plinth under a blue P
// sign that reads from both sides. On the pavement side, a blue head with the P and the
// zone's print, the display under its hood, the card reader, keys, the green and red
// buttons, the coin slot, the instructions and the tray the ticket drops into; the tariff
// on one side, the service door's seam and vents at the back.
function parkingMachine() {
  const grey = '#858b8e', dark = '#1e2326', blue = '#1f4f9c', white = '#eef1f2', steel = '#b9bdbb', print = '#4b5156';
  const parts = [box(.36, .09, .26, 0, .045, 0, '#5d6264'), box(.42, 1.12, .3, 0, .65, 0, grey), box(.44, .05, .32, 0, 1.235, 0, '#6f7578')];
  const z = .151, front: THREE.BufferGeometry[] = [];
  front.push(card(-.2, 1.065, .2, 1.2, z, blue), ...letterP(-.17, 1.085, .095, z + .001, white), ...printLines(-.07, 1.172, .24, 3, .034, z + .001, white));
  // The display, with a line or two on it, and the contactless reader beside it.
  front.push(card(-.165, .855, .045, 1.035, z, dark), card(-.15, .875, .03, 1.02, z + .001, '#8fa698'), ...printLines(-.135, 1.0, .13, 3, .038, z + .002, '#2c3a33'),
    card(.075, .88, .175, 1.03, z, '#2b3237'), card(.09, .935, .16, 1.015, z + .001, '#3d464c'), card(.095, .895, .155, .915, z + .001, '#12161a'), card(.148, .998, .158, 1.008, z + .002, '#7fc36d'));
  // Keys, the two buttons, the coin slot in its steel plate.
  front.push(card(-.165, .68, -.025, .83, z, '#30373b'));
  for (let i = 0; i < 12; i++) {
    const kx = -.155 + (i % 3) * .043, ky = .795 - Math.floor(i / 3) * .036;
    front.push(card(kx, ky, kx + .034, ky + .027, z + .001, '#c5c9c6'));
  }
  front.push(card(.0, .775, .07, .825, z, '#3c9a4c'), card(.0, .695, .07, .745, z, '#c0392f'),
    card(.1, .685, .175, .83, z, steel), card(.13, .715, .145, .8, z + .001, '#101315'));
  // The instructions: a white card with a blue head and small print.
  front.push(card(-.165, .47, .175, .655, z, white), card(-.165, .625, .175, .655, z + .001, blue),
    ...printLines(-.15, .607, .2, 5, .027, z + .001, print), card(.075, .49, .16, .6, z + .001, '#d9dee0'), ...letterP(.097, .505, .08, z + .002, blue));
  // The door's seam round all of it, and its lock.
  for (const [x0, y0, x1, y1] of [[-.204, .1, -.2, 1.2], [.2, .1, .204, 1.2], [-.204, .43, .204, .434]]) front.push(card(x0, y0, x1, y1, z, '#4d5356'));
  front.push(card(.165, .385, .19, .41, z, steel), card(.174, .39, .181, .405, z + .001, dark));
  parts.push(...onFace(front, Math.PI));
  // (In relief: the hood over the display, the reader's body, the ticket tray and its flap.)
  parts.push(box(.24, .014, .04, -.06, 1.045, -.165, '#6f7578'), box(.105, .16, .016, .125, .955, -.156, '#2b3237'),
    box(.26, .12, .02, 0, .325, -.152, dark), box(.24, .05, .03, 0, .29, -.16, '#6f7578'), box(.22, .07, .008, 0, .345, -.164, '#a9aeb0'));
  // One side carries the tariff; the back, towards the street, the service door and its vents.
  parts.push(...onFace([card(-.105, .72, .105, 1.0, .211, white), card(-.105, .955, .105, 1.0, .212, '#e8b923'),
    ...printLines(-.085, .93, .17, 6, .032, .212, print)], Math.PI / 2));
  const back = [card(-.17, .14, -.166, 1.16, z, '#4d5356'), card(.166, .14, .17, 1.16, z, '#4d5356'), card(-.17, 1.156, .17, 1.16, z, '#4d5356'),
    card(.12, .62, .15, .68, z, steel), card(-.13, .2, -.03, .26, z, white), ...printLines(-.12, .25, .08, 3, .016, z + .001, print)];
  for (let i = 0; i < 5; i++) back.push(card(-.11, .98 + i * .03, .11, .992 + i * .03, z, '#4d5356'));
  parts.push(...back);
  // The sign: a white P in a white border on blue, on both faces.
  parts.push(rod([0, 1.26, 0], [0, 1.44, 0], .025, 6, '#6f7578'), box(.36, .36, .026, 0, 1.61, 0, blue), box(.07, .05, .04, 0, 1.45, 0, '#6f7578'));
  for (const turn of [0, Math.PI]) {
    const face = [...letterP(-.085, 1.5, .22, .0142, white)];
    for (const [x0, y0, x1, y1] of [[-.165, 1.445, .165, 1.457], [-.165, 1.763, .165, 1.775], [-.165, 1.445, -.153, 1.775], [.153, 1.445, .165, 1.775]]) face.push(card(x0, y0, x1, y1, .0142, white));
    parts.push(...onFace(face, turn));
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

// What a post box shows the pavement, looking along +z at z: under the slot a blue plate
// with a post horn, the white card of collection times, and the seam and lock of the door
// the postman empties it through.
function postBoxFront(z: number) {
  const blue = '#1d3f8f', horn = '#f1c232', print = '#4b4f52', seam = '#a9591a';
  const parts = [card(-.105, 1.075, .105, 1.2, z, blue), card(-.105, .925, .105, 1.045, z, '#f4f0e6'), card(-.105, 1.02, .105, 1.045, z + .001, blue),
    ...printLines(-.09, 1.005, .12, 4, .021, z + .001, print), card(.045, .94, .09, 1.0, z + .001, '#d9d4c6')];
  // The horn: its coil, the bell opening to the right, the mouthpiece to the left.
  const cx = -.012, cy = 1.14, R = .034, r = .023;
  for (let i = 0; i < 14; i++) {
    const a0 = 2 * Math.PI * i / 14, a1 = a0 + 2 * Math.PI / 14;
    parts.push(decal([[cx + R * Math.cos(a0), cy + R * Math.sin(a0)], [cx + R * Math.cos(a1), cy + R * Math.sin(a1)],
      [cx + r * Math.cos(a1), cy + r * Math.sin(a1)], [cx + r * Math.cos(a0), cy + r * Math.sin(a0)]], z + .001, horn));
  }
  parts.push(decal([[cx + .012, cy - R], [.082, cy - R - .012], [.082, cy - R + .034], [cx + .018, cy - r]], z + .001, horn),
    card(-.085, cy + r, cx, cy + R, z + .001, horn), card(-.095, cy + r - .004, -.083, cy + R + .004, z + .001, horn));
  for (const [x0, y0, x1, y1] of [[-.155, .908, .155, .911], [-.155, 1.212, .155, 1.215], [-.155, .908, -.152, 1.215], [.152, .908, .155, 1.215]]) parts.push(card(x0, y0, x1, y1, z, seam));
  parts.push(card(.122, 1.05, .142, 1.075, z, '#c9c9c2'), card(.13, 1.055, .134, 1.07, z + .001, '#2a2423'));
  return parts;
}

// The orange Česká pošta box on a grey post, its slot facing the pavement.
function postBox() {
  const orange = '#e7862a', post = '#6b6f6e', dark = '#2a2423';
  const parts = [rod([0, 0, 0], [0, .92, 0], .03, 8, post), box(.34, .44, .22, 0, 1.12, 0, orange), box(.12, .03, .12, 0, .905, 0, post)];
  // A roof sloping to the back sheds rain; the slot has a hood.
  parts.push(box(.37, .03, .26, 0, 0, 0, orange).rotateX(.18).translate(0, 1.36, .01),
    box(.2, .022, .01, 0, 1.24, -.115, dark), box(.24, .018, .04, 0, 1.262, -.128, orange), ...onFace(postBoxFront(.1112), Math.PI));
  return join(parts);
}

// The same box hung on a house wall at local -z, its slot facing out (+z).
function wallPostBox() {
  const orange = '#e7862a', dark = '#2a2423';
  return join([box(.30, .08, .04, 0, 1.12, -.11, '#5a5e5d'), box(.34, .44, .22, 0, 1.12, 0, orange),
    box(.37, .03, .26, 0, 0, 0, orange).rotateX(-.18).translate(0, 1.36, -.01),
    box(.2, .022, .01, 0, 1.24, .115, dark), box(.24, .018, .04, 0, 1.262, .128, orange), ...postBoxFront(.1112)]);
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
  // On each side: the yellow warning triangle with its black flash, the owner's plate with
  // the cabinet's number, and what is left of a notice someone taped on.
  for (const [turn, flip] of [[0, 1], [Math.PI, -1]]) {
    const z = .1712, tx = .2, ty = .93, t = .075, face = [
      decal([[tx - t, ty - t * .62], [tx + t, ty - t * .62], [tx, ty + t * 1.1]], z, '#1c1c1a'),
      decal([[tx - t * .8, ty - t * .5], [tx + t * .8, ty - t * .5], [tx, ty + t * .88]], z + .001, '#f0c419'),
      decal([[tx + .012, ty + .045], [tx - .02, ty - .002], [tx - .002, ty - .002]], z + .002, '#1c1c1a'),
      decal([[tx + .002, ty + .006], [tx + .02, ty + .006], [tx - .012, ty - .04]], z + .002, '#1c1c1a'),
      card(-.3, .72, -.16, .79, z, '#e9e7dd'), ...printLines(-.29, .78, .12, 2, .028, z + .001, '#4b4f52'),
      decal([[.09 * flip, .42], [.09 * flip + .13, .435], [.09 * flip + .12, .56], [.09 * flip + .06, .575], [.09 * flip - .005, .55]], z, '#d8d4c4'),
      ...printLines(.09 * flip + .012, .54, .09, 3, .03, z + .001, '#8a8778')];
    parts.push(...onFace(face, turn));
  }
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
export const CONTAINER_COLOURS = ['#36683f', '#e2e2d8', '#30599c', '#dcbb35', '#d87a2e', '#7b8180'];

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
  (_edition, detail) => newsstand(detail),
  (_edition, detail) => parcelLockerModel(false, detail), (_edition, detail) => parcelLockerModel(true, detail),
  (_edition, detail) => textileContainerModel(detail),
  ...[KIND.publicTable, KIND.publicChair, KIND.occupiedPublicChair].map(kind => (_edition: number, detail: boolean) => publicSeatingModel(kind, detail)),
  ...[swing, springRider, slide, sandpit, boatRider].map(make => (_edition: number, detail: boolean) => make(detail)),
];
const models = new Map<number, THREE.BufferGeometry>();
export function furnitureModel(kind: number, edition = 0, detail = true) {
  const key = (kind * 6 + edition) * 2 + Number(detail);
  let g = models.get(key);
  if (!g) { g = makers[kind](edition, detail); models.set(key, g); }
  return g;
}
