import * as THREE from 'three';
import { box, finish, join, rod, type Swatch } from './furnitureParts.ts';

const timber = '#aa8358', steel = '#9babae', dark = '#364443', teal = '#398d85';
const grain: Swatch = [2, 4, 508, 28];

// Timber A-frames, galvanized hangers and a black rubber belt seat.
export function swing(detail: boolean) {
  const parts: THREE.BufferGeometry[] = [];
  for (const x of [-1.28, 1.28]) {
    for (const z of [-.85, .85]) {
      parts.push(rod([x, .015, z], [x, 2.26, 0], .088, detail ? 8 : 4, timber));
      if (detail) parts.push(rod([x, .02, z], [x, .28, z * .89], .094, 8, steel));
    }
    parts.push(rod([x - .10, 2.23, 0], [x + .10, 2.23, 0], .137, detail ? 10 : 4, teal));
  }
  parts.push(box(2.93, .165, .16, 0, 2.27, 0, '#ac865b', grain));
  for (const side of [-1, 1]) {
    const x = side * .32;
    parts.push(rod([x, .48, 0], [side * .42, 2.21, 0], detail ? .014 : .025, detail ? 7 : 4, steel));
    if (detail) {
      parts.push(rod([side * .42, 2.16, 0], [side * .42, 2.35, 0], .045, 8, dark),
        rod([x, .47, -.065], [x, .62, 0], .011, 6, steel),
        rod([x, .47, .065], [x, .62, 0], .011, 6, steel));
    }
    parts.push(box(.14, .044, .20, side * .253, .459, 0, dark));
  }
  parts.push(box(.42, .047, .20, 0, .447, 0, '#263331'));
  return join(parts);
}

// Plywood animal sides cut from one outline, on a coiled steel spring. +X is the nose.
export function springRider(detail: boolean) {
  const outline = [[-.54, .59], [-.64, .72], [-.62, .83], [-.48, .76], [-.37, .79], [-.24, .75], [.08, .75],
    [.19, .89], [.24, 1.08], [.31, 1.13], [.35, 1.04], [.43, 1.08], [.45, 1.0], [.59, .94],
    [.58, .84], [.50, .81], [.37, .85], [.31, .69], [.36, .51], [.27, .49], [.15, .59], [-.26, .59], [-.39, .49], [-.47, .5]];
  const profile = detail ? outline : [0, 1, 3, 6, 9, 14, 16, 17, 20, 22, 23].map(i => outline[i]);
  // The paint is the instance colour so adjacent ponies can differ within one draw.
  const parts = rockerSides(profile, detail, .125, '#ffefdf');
  parts.push(box(.46, .052, .295, -.095, .755, 0, '#386d70'),
    rod([.28, .94, -.22], [.28, .94, .22], .023, detail ? 8 : 4, dark),
    rod([.18, .54, -.22], [.18, .54, .22], .027, detail ? 8 : 4, teal));
  if (detail) {
    for (const z of [-.131, .131]) {
      const dz = Math.sign(z) * .008;
      parts.push(rod([.417, .96, z], [.417, .96, z + dz], .023, 10, '#322f2c'),
        rod([-.32, .66, z], [-.32, .66, z + dz], .019, 8, steel));
    }
  }
  springBase(parts, detail);
  return join(parts);
}

function rockerSides(profile: number[][], detail: boolean, half: number, colour: string) {
  const shape = new THREE.Shape(profile.map(([x, y]) => new THREE.Vector2(x, y)));
  const thickness = detail ? .035 : half * 2;
  return (detail ? [-half, half - thickness] : [-half]).map(z =>
    finish(new THREE.ExtrudeGeometry(shape, { depth: thickness, bevelEnabled: false }).translate(0, 0, z), colour));
}

function springBase(parts: THREE.BufferGeometry[], detail: boolean) {
  if (detail) {
    const helix = new THREE.CurvePath<THREE.Vector3>();
    const point = (i: number) => {
      const a = i * 2 * Math.PI / 10;
      return new THREE.Vector3(-.07 + .085 * Math.cos(a), .116 + .36 * i / 40, .085 * Math.sin(a));
    };
    for (let i = 0; i < 40; i++) helix.add(new THREE.LineCurve3(point(i), point(i + 1)));
    parts.push(finish(new THREE.TubeGeometry(helix, 40, .023, 6, false), '#446e79'),
      box(.27, .125, .22, -.07, .055, 0, dark), box(.29, .084, .24, -.07, .50, 0, dark));
  } else parts.push(rod([-.07, .015, 0], [-.07, .56, 0], .089, 5, '#446e79'));
}

// Boat-themed rocker with an open hull, gunwales, a transverse bench and helm.
export function boatRider(detail: boolean) {
  const hull = [[-.64, .78], [-.52, .48], [-.28, .42], [.28, .43], [.49, .56], [.69, .88],
    [.45, .80], [.24, .76], [-.39, .73]];
  const parts = rockerSides(hull, detail, .235, '#427f9c');
  parts.push(box(.86, .055, .43, -.02, .50, 0, '#557b82'),
    box(.39, .055, .445, -.16, .715, 0, '#c99860', grain),
    box(.095, .16, .43, -.405, .77, 0, '#ba8759'),
    rod([.25, .51, 0], [.19, .94, 0], .033, 8, steel),
    rod([.19, .94, -.17], [.19, .94, .17], .029, 8, dark));
  for (const z of [-.235, .235]) {
    const sides = detail ? 8 : 4;
    parts.push(rod([-.64, .78, z], [-.39, .73, z], .023, sides, '#ead39c'),
      rod([-.39, .73, z], [.24, .76, z], .023, sides, '#ead39c'),
      rod([.24, .76, z], [.69, .88, z], .023, sides, '#ead39c'));
    if (detail) for (const x of [-.18, .07, .32]) {
      const out = Math.sign(z);
      parts.push(rod([x, .625, z], [x, .625, z + .009 * out], .055, 12, '#f4e3ba'),
        rod([x, .625, z + .009 * out], [x, .625, z + .013 * out], .033, 12, '#25435a'));
    }
  }
  springBase(parts, detail);
  return join(parts);
}

export function slide(detail: boolean) {
  const parts: THREE.BufferGeometry[] = [];
  // A folded stainless chute: rolled edges rise above the shallow trough, which
  // levels out before its lip. Draw the underside as well as the running surface.
  const stations = detail ? [[-.67, 1.40], [-.38, 1.34], [.79, .43], [1.13, .28], [1.52, .25]] : [[-.67, 1.4], [1.13, .28], [1.52, .25]];
  const section = detail ? [[-.31, .11], [-.285, .12], [-.22, .012], [0, 0], [.22, .012], [.285, .12], [.31, .11],
  [.23, -.015], [0, -.027], [-.23, -.015]] : [[-.31, .08], [0, 0], [.31, .08], [0, -.045]];
  const xyz: number[] = [];
  for (let i = 1; i < stations.length; i++) {
    const [xa, ya] = stations[i - 1], [xb, yb] = stations[i];
    for (let j = 0; j < section.length; j++) {
      const [z, h] = section[j], [zz, hh] = section[(j + 1) % section.length];
      xyz.push(xa, ya + h, z, xa, ya + hh, zz, xb, yb + hh, zz, xa, ya + h, z, xb, yb + hh, zz, xb, yb + h, z);
    }
  }
  const chute = new THREE.BufferGeometry();
  chute.setAttribute('position', new THREE.Float32BufferAttribute(xyz, 3));
  chute.setAttribute('uv', new THREE.Float32BufferAttribute(new Float32Array(xyz.length / 3 * 2), 2));
  chute.computeVertexNormals();
  parts.push(finish(chute, '#b7c8c8'), box(.58, .095, .73, -.935, 1.374, 0, timber, grain));
  for (const z of [-.326, .326]) {
    parts.push(rod([-1.62, .015, z], [-1.19, 1.64, z], .05, detail ? 8 : 4, teal),
      rod([-.71, .015, z], [-.71, 1.82, z], .055, detail ? 8 : 4, timber),
      box(.56, .28, .045, -.94, 1.63, z, '#d99542'));
    if (detail) {
      parts.push(rod([-1.30, 1.24, z], [-1.17, 1.85, z], .025, 8, teal),
        rod([-1.17, 1.85, z], [-.71, 1.82, z], .025, 8, teal));
    }
  }
  for (const y of [.27, .54, .81, 1.08]) {
    const x = -1.62 + .43 * y / 1.64;
    parts.push(rod([x, y, -.32], [x, y, .32], .028, detail ? 8 : 4, steel));
  }
  if (detail) parts.push(rod([1.13, 0, 0], [1.13, .25, 0], .046, 8, steel));
  return join(parts);
}

export function sandpit(detail: boolean) {
  const parts: THREE.BufferGeometry[] = [];
  for (const side of [-1, 1]) {
    parts.push(box(2.95, .19, .13, 0, .115, side * 1.14, timber, grain),
      box(.13, .19, 2.15, side * 1.41, .115, 0, '#997950', grain));
  }
  if (detail) {
    // Smooth displacement and darker hollows give the sand a continuous, walked-in surface.
    const sand = new THREE.PlaneGeometry(2.71, 2.15, 20, 15).rotateX(-Math.PI / 2);
    const pos = sand.attributes.position, uv = sand.attributes.uv;
    const colour = new THREE.Color(), low = new THREE.Color('#c0a57b'), high = new THREE.Color('#eed4a3');
    const rgb = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const x = pos.getX(i), z = pos.getZ(i);
      const mound = .075 * Math.exp(-7 * ((x + .63) ** 2 + (z + .34) ** 2))
        + .045 * Math.exp(-10 * ((x - .62) ** 2 + (z - .27) ** 2));
      const hollow = .054 * Math.exp(-10 * ((x + .18) ** 2 + (z - .12) ** 2));
      const ripples = .009 * Math.sin(17 * z + 3 * Math.sin(3 * x + z)) * Math.cos(3 * x);
      const h = mound - hollow + ripples;
      pos.setY(i, .137 + h);
      colour.lerpColors(low, high, THREE.MathUtils.clamp(.53 + h * 5, 0, 1)).toArray(rgb, i * 3);
      // Mirror the atlas's granular strip three times across the short side.
      const v = 1 - Math.abs(uv.getY(i) * 3 % 2 - 1);
      uv.setXY(i, (5 + uv.getX(i) * 502) / 512, 1 - (245 - v * 110) / 512);
    }
    sand.computeVertexNormals();
    sand.setAttribute('color', new THREE.BufferAttribute(rgb, 3));
    parts.push(sand.toNonIndexed());
    sand.dispose();
    for (const x of [-1.21, 1.21]) for (const z of [-1.02, 1.02]) {
      parts.push(box(.53, .04, .32, x, .218, z, '#bc965f', grain));
    }
  } else parts.push(box(2.71, .12, 2.15, 0, .085, 0, '#d5bb87'));
  return join(parts);
}
