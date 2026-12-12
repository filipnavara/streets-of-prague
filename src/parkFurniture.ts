// Street-level castings and timber work. All hardware uses the plain
// swatch of the same atlas as the oiled wood.
import * as THREE from 'three';
import { box, finish, join, type Point, type Swatch } from './furnitureParts.ts';

// A turned casting; the profile may return down the inside of an open rim.
export function spun(profile: [number, number][], sides: number, color: string, patch?: Swatch, flat = false) {
  const g = new THREE.LatheGeometry(profile.map(([r, h]) => new THREE.Vector2(r, h)), sides).toNonIndexed();
  if (flat) g.computeVertexNormals();
  return finish(g, color, patch);
}
// Board length runs along X. The bevel catches the light along the slat. Each
// board uses a different strip of grain, with tight sampling across its cut ends.
export function slat(w: number, h: number, d: number, tone: string, row: number, coveredEnds = false) {
  const y = h / 2, z = d / 2, b = 0.008, x = w / 2;
  const section = [[y - b, z], [y, z - b], [y, -z + b], [y - b, -z], [-y + b, -z], [-y, -z + b], [-y, z - b], [-y + b, z]];
  const pos: number[] = [], uv: number[] = [];
  const ring = (side: number, i: number) => [side * x, ...section[i % 8]];
  for (let i = 0; i < 8; i++) {
    pos.push(...ring(-1, i), ...ring(1, i + 1), ...ring(-1, i + 1), ...ring(-1, i), ...ring(1, i), ...ring(1, i + 1));
    uv.push(0, 0, 1, 1, 0, 1, 0, 0, 1, 0, 1, 1);
  }
  if (!coveredEnds) for (const side of [-1, 1]) for (let i = 1; i < 7; i++) {
    const a = side > 0 ? i + 1 : i, b = side > 0 ? i : i + 1;
    pos.push(...ring(side, 0), ...ring(side, a), ...ring(side, b));
    uv.push(.85, .2, .86, .7, .86, .1);
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); g.computeVertexNormals();
  return finish(g, tone, [2, 2 + row * 14, 510, 28 + row * 14]);
}

const charcoal = '#394140', edge = '#595e5b', head = '#90928a';
type Station = [number, number, number];

// A tapered aluminium casting follows its centreline in the side elevation.
// The six-sided section flattens under the seat and broadens at the knees.
function casting(x: number, width: number, path: Station[]) {
  const pos: number[] = [], idx: number[] = [];
  for (let j = 0; j < path.length; j++) {
    const [z, y, r] = path[j], a = path[Math.max(0, j-1)], b = path[Math.min(path.length-1, j+1)];
    const dz = b[0]-a[0], dy = b[1]-a[1], k = r / Math.hypot(dz, dy);
    for (const [s, t] of [[-.74, -1], [.74, -1], [1, -.60], [1, .68], [.73, 1], [-.73, 1], [-1, .68], [-1, -.60]]) {
      pos.push(x+s * width/2, y+t * dz * k, z-t * dy * k);
    }
    if (!j) continue;
    for (let i = 0; i < 8; i++) {
      const m = (j-1) * 8+i, n = (j-1) * 8+(i+1)%8;
      idx.push(m, n, n+8, m, n+8, m+8);
    }
  }
  const last = 8 * (path.length-1);
  for (let i = 1; i < 7; i++) idx.push(0, i+1, i, last, last+i, last+i+1);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(pos.length/3 * 2), 2));
  g.setIndex(idx);
  // Retain a small highlight at the shoulder without rounding the whole bar.
  const part = g.toNonIndexed(); part.computeVertexNormals();
  return finish(part, charcoal);
}
const bolt = (x: number, y: number, z: number, tilt = 0) =>
  finish(new THREE.CircleGeometry(.0105, 6).rotateX(-Math.PI/2 + tilt).translate(x, y, z), head);

export function bench() {
  const parts: THREE.BufferGeometry[] = [];
  const wood = ['#ad8255', '#bd956a', '#a67b54', '#ae8962', '#a6835e', '#b68f65', '#b28a5b'];
  const feet = [-.701, .701];
  // From the rounded front edge to the shallow hollow against the back.
  const boards = [[-.191, .471, .131], [-.069, .454, .083], [.053, .445, -.022], [.175, .454, -.126]];
  boards.forEach(([z, y, angle], i) => {
    parts.push(slat(1.9, .042, .113, wood[i], i).rotateX(angle).translate(0, y, z));
    for (const x of feet) parts.push(bolt(x, y + .022, z, angle));
  });
  const back = [[.205, .578, .163], [.231, .707, .236], [.272, .834, .315]];
  back.forEach(([z, y, angle], i) => {
    parts.push(slat(1.9, .114, .036, wood[i+4], i+4).rotateX(angle).translate(0, y, z));
    for (const x of feet) parts.push(bolt(x, y + .005, z - .019, angle-Math.PI/2));
  });
  for (const x of feet) {
    for (const k of [-1, 1]) {
      const foot = new THREE.CylinderGeometry(.065, .07, .014, 6, 1, false, Math.PI/6);
      parts.push(finish(foot.scale(1.17, 1, .876).translate(x, .046, k * .232), charcoal));
      for (const dx of [-.049, .049]) parts.push(finish(
        new THREE.CircleGeometry(.008, 4).rotateX(-Math.PI/2).translate(x+dx, .0536, k * .232), head));
      parts.push(casting(x, .064, [[k * .232, .046, .023], [k * .186, .314, .025], [k * .132, .404, .048]]));
    }
    parts.push(casting(x, .072, [[-.229, .418, .023], [-.111, .406, .027], [.083, .4, .027], [.186, .415, .027],
      [.227, .481, .024], [.269, .699, .023], [.317, .872, .021]]));
    parts.push(casting(x, .041, [[-.175, .418, .017], [-.187, .56, .016], [-.175, .607, .016], [-.148, .636, .016],
      [-.092, .646, .017], [.11, .646, .017], [.156, .638, .016], [.192, .607, .016]]));
    parts.push(box(.068, .063, .021, x, .604, .19, charcoal));
  }
  parts.push(box(1.432, .042, .047, 0, .389, .038, charcoal));
  return join(parts);
}

export function bin() {
  const parts: THREE.BufferGeometry[] = [];
  const stave = ['#936c45', '#ab8458', '#997653', '#aa8050', '#866343', '#9e7750', '#af895b'];
  // Slightly tapered timber basket on a recessed steel foot. The throat of
  // the removable lid turns down into the separate inner liner.
  parts.push(spun([[.001, .028], [.193, .028], [.202, .042], [.202, .083], [.232, .101]], 18, charcoal));
  parts.push(spun([[.219, .095], [.244, .735]], 20, '#252b2a'));
  parts.push(spun([[.213, .727], [.191, .349], [.001, .341]], 20, '#252828'));
  for (let i = 0; i < 19; i++) {
    const a = i * 2 * Math.PI/19;
    // Both ends are hidden under the continuous metal bands.
    const board = slat(.604, .026, .072, stave[i%7], i%7, true);
    board.rotateX(Math.PI/2).rotateZ(Math.PI/2).rotateX(.031).translate(0, .416, .247).rotateY(a);
    parts.push(board);
  }
  parts.push(spun([[.219, .077], [.255, .104], [.255, .133], [.246, .143]], 20, charcoal));
  // Concentric rings have identical angular samples. The satin edge
  // occupies its own strip rather than intersecting the dark rolled rim.
  parts.push(spun([[.242, .683], [.278, .706], [.278, .749]], 24, charcoal));
  parts.push(spun([[.278, .749], [.279, .761]], 24, '#767b76'));
  parts.push(spun([[.279, .761], [.271, .785], [.252, .796], [.205, .804], [.195, .799], [.19, .779]], 24, charcoal));
  parts.push(spun([[.19, .779], [.19, .749], [.213, .722]], 24, edge));
  parts.push(box(.076, .036, .014, 0, .722, -.28, edge));
  parts.push(box(.032, .009, .007, 0, .723, -.289, '#252a27'));
  return join(parts);
}

// The furniture origin is 4 cm below the paving. Two iron castings fit
// inside the original square and leave soil around the trunk.
export function treeGrate() {
  const parts: THREE.BufferGeometry[] = [];
  const y = .049, iron = '#60635f', bevel = '#85877f';
  function face(points: Point[], colour: string) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(points.flat(), 3));
    g.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(points.length * 2), 2));
    g.setIndex([0, 1, 2, 0, 2, 3]); g.computeVertexNormals();
    parts.push(finish(g, colour));
  }
  // The mesh is always viewed from the paved side. Let the blackened
  // substrate show through the slots instead of building their buried faces.
  parts.push(finish(new THREE.PlaneGeometry(1.2, 1.2).rotateX(-Math.PI/2).translate(0, .041, 0), '#171615'));
  const soil = new THREE.CircleGeometry(.352, 32).rotateX(-Math.PI/2);
  const p = soil.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const k = i === p.count - 1 ? 1 : i;
    p.setY(i, .043 + .0013 * Math.sin(k * 2.7));
  }
  soil.computeVertexNormals();
  parts.push(finish(soil, '#584838', [5, 135, 506, 244]));
  const ray = (a: number, r: number, h: number, square=false): Point => {
    const c=Math.cos(a), s=Math.sin(a), d=square?r/Math.max(Math.abs(c), Math.abs(s)):r;
    return [c * d, h, s * d];
  };
  function ring(a: number, b: number, r: number, q: number, colour: string, square=false, h=y, top=y) {
    face([ray(a, r, h, square), ray(b, r, h, square), ray(b, q, top, square), ray(a, q, top, square)], colour);
  }
  for (let k = 0; k < 8; k++) {
    const a=k * Math.PI/4, b=(k+1) * Math.PI/4;
    ring(a, b, .537, .585, iron, true, y + .001, y + .001);
    ring(a, b, .585, .6, bevel, true, y + .001, .043);
    ring(a, b, .442, .455, '#666960', true, y + .001, y + .001);
  }
  for (let i = 0; i < 32; i++) {
    const a=i * Math.PI/16, b=(i+1) * Math.PI/16;
    ring(a, b, .321, .333, '#35352f', false, .041, y + .002);
    ring(a, b, .333, .374, iron, false, y + .002, y + .002);
    const p=a + .019, q=b - .019;
    face([ray(p, .366, y), ray(q, .366, y), ray(q, .543, y, true), ray(p, .543, y, true)], i%2?'#555956':'#5d605b');
    face([ray(p, .369, y), ray(p, .542, y, true), ray(p - .013, .542, .041, true), ray(p - .013, .369, .041)], '#2b2926');
  }
  for (const side of [-1, 1]) {
    const centre = .457 * side;
    parts.push(finish(new THREE.PlaneGeometry(.276, .009).rotateX(-Math.PI/2).translate(centre, .052, 0), '#2d2b28'));
    for (const dz of [-.016, .016]) {
      parts.push(finish(new THREE.PlaneGeometry(.261, .015).rotateX(-Math.PI/2).translate(centre, .0516, dz), bevel));
    }
  }
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) {
    parts.push(bolt(sx * .56, y + .002, sz * .56));
  }
  return join(parts);
}
