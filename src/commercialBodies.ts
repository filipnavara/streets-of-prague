// Body generators used both in traffic and when exporting the assembled vehicles.
import * as THREE from 'three';
import type { CarSpec } from './car.ts';
import { boxBuilder, HEADLAMP, TAIL_LAMP } from './commercialGeometry.ts';
import { GLYPHS, letteringGeometry, fleetPlate } from './vehicleLettering.ts';
import { buildBus } from './busBody.ts';
import { lorryCab } from './lorryCab.ts';
import { cargoFittings, haulageAxle, sideStrip } from './lorryRunningGear.ts';
import { refuseLoader } from './refuseLoader.ts';
import { dustcartCab } from './commercialCab.ts';
import { ambulanceStreet } from './ambulanceStreet.ts';
import { fireEngineStreet } from './fireEngineStreet.ts';

export const commercialSizes = {
  truck: { L: 8, W: 2.5, H: 3.6 },
  artic: { L: 16.5, W: 2.55, H: 4 },
  bus: { L: 12, W: 2.55, H: 3.1, color: '#c8102e' },
  minibus: { L: 7.5, W: 2.2, H: 2.8, color: '#c8102e' },
  fire: { L: 8.5, W: 2.5, H: 3.2, color: '#c4161c' },
  ambulance: { L: 6, W: 2.1, H: 2.7, color: '#e6dc24' },
  garbage: { L: 9.6, W: 2.5, H: 3.3, color: '#e8701e', wheelbase: 4.6 },
};

export function fireStreetGeometry(colour: string | undefined) {
  const builder = boxBuilder(colour, 'fire');
  fireEngineStreet(builder);
  return builder.done();
}

export function busGeometry(spec: CarSpec, street = false) {
  const red = spec.color!;
  return buildBus(boxBuilder(red, undefined, true), spec.L, spec.W, red, street);
}

// A fire engine from boxes, after the Prague brigade's water tenders: a red crew cab with
// a white band round it and a white bumper, aluminium roller shutters along the body, and
// on the roof what shows from above: a tread-plate deck inside a rail, the ladder, the
// suction hoses, a locker and the light bars. HASIČI on the front and chevrons at the back.
export function fireGeometry(S: CarSpec): THREE.BufferGeometry {
  const { box, rounded, wheel, done } = boxBuilder(S.color || '#c4161c');
  const L = S.L / 2, W = S.W, red = S.color || '#c4161c', glass = '#1b242c', white = '#e9e9e4', alu = '#b4b9bd', dark = '#2a2c2f';
  const cab = 3.1, cx = L - cab, floor = 0.55, top = 2.95, cabTop = 3.05, axle = -L + 2.55, nose = 0.22;
  box(dark, -L + 0.05, L - 0.05, 0.3, floor, W - 0.3); // chassis
  rounded(red, -L, cx, floor, top, W, [0.005, 0.08], 0.04); // body
  rounded(red, cx, L, floor, cabTop, W, [nose, 0.005], 0.08); // cab, its front corners and roof edges rounded
  box(dark, cx - 0.03, cx + 0.03, floor + 0.1, top - 0.05, W + 0.01); // the gap between them
  box(glass, L - 0.05, L + 0.02, 1.75, cabTop - 0.2, W - 2 * nose - 0.04); // windscreen
  box(glass, L - 1.25, L - 0.3, 1.75, cabTop - 0.3, W + 0.02); // the front doors' windows
  box(glass, cx + 0.3, L - 1.55, 1.75, cabTop - 0.3, W + 0.02); // and the crew's
  box(dark, L - 0.05, L + 0.06, 0.9, 1.2, W - 0.7); // grille
  box(white, L - 0.05, L + 0.03, 1.2, 1.7, W - 2 * nose); // the band HASIČI is on
  rounded(white, L - 0.15, L + 0.2, 0.32, 0.88, W, nose); // bumper
  for (const side of [-1, 1]) {
    const z = side * W / 2;
    box(white, cx, L - nose, 1.25, 1.6, 0.03, z); // the band along the cab
    box('#e8d21a', -L, cx, 0.6, 0.7, 0.03, z); // reflective strip under the lockers
    // Three roller shutters, the one over the back wheels shorter.
    for (let i = 0; i < 3; i++) {
      const a = -L + 0.3 + i * 1.65, b = a + 1.55, low = a < axle && axle < b ? 1.3 : 0.78;
      box(alu, a, b, low, 2.6, 0.05, z);
      for (let y = low + 0.26; y < 2.5; y += 0.26) box('#8d9296', a, b, y, y + 0.025, 0.06, z); // slats
    }
    box(HEADLAMP, L + 0.15, L + 0.21, 0.5, 0.76, 0.36, side * (W / 2 - nose - 0.2));
    box(TAIL_LAMP, -L - 0.03, -L + 0.05, 0.7, 1.0, 0.22, side * (W / 2 - 0.2));
    // Mirrors on arms out past the cab's corners.
    box(dark, L - 0.25, L - 0.1, 2.5, 2.58, 0.3, side * (W / 2 + 0.1));
    box(dark, L - 0.22, L - 0.08, 1.9, 2.58, 0.12, side * (W / 2 + 0.2));
    // The roof's rail, and a post at the back for a blue lamp (beacons.ts).
    box('#c9cdd0', -L + 0.05, cx - 0.05, top, top + 0.22, 0.06, side * (W / 2 - 0.06));
    box(dark, -3.9, -3.7, top, 3.28, 0.3, side * 1.0);
    box('#285891', -3.95, -3.65, 3.28, 3.395, .31, side);
    box('#1d4fa3', L - 0.72, L - 0.38, cabTop + 0.1, cabTop + 0.27, 0.75, side * 0.62); // the bar's blue lenses
  }
  // On the roof: the deck, the ladder on the right, two suction hoses on the left, a
  // locker, a hatch and the folded light mast between them.
  box('#a3a8ac', -L + 0.1, cx - 0.1, top, top + 0.03, W - 0.2);
  for (const x of [-L + 0.05, cx - 0.11]) box('#c9cdd0', x, x + 0.06, top, top + 0.22, W - 0.12);
  for (const z of [0.55, 0.95]) box('#d9dcde', -L + 0.7, cx - 0.4, top + 0.1, top + 0.2, 0.07, z);
  for (let x = -L + 0.85; x < cx - 0.45; x += 0.33) box('#c2c6c9', x - 0.025, x + 0.025, top + 0.12, top + 0.17, 0.4, 0.75);
  for (const z of [-0.6, -0.92]) {
    box('#33363a', -L + 0.5, cx - 0.9, top + 0.03, top + 0.18, 0.15, z);
    for (const x of [-L + 0.5, cx - 1.02]) box('#c4c8cb', x, x + 0.12, top + 0.03, top + 0.2, 0.17, z); // couplings
  }
  box('#8f9499', -L + 0.6, -L + 1.9, top + 0.03, top + 0.3, 0.6, -0.02);
  box('#d8d8d4', -1.2, -0.5, top + 0.03, top + 0.08, 0.6, -0.02);
  box('#55595d', 0, 0.85, top + 0.03, top + 0.2, 0.25, -0.02);
  // The cab's roof: a hatch, and the light bar across the front of it.
  box('#a8adb1', cx + 0.5, cx + 1.3, cabTop, cabTop + 0.05, 0.8);
  box('#1b1f2a', L - 0.75, L - 0.35, cabTop, cabTop + 0.1, W - 0.5);
  box('#dfe3e6', L - 0.7, L - 0.4, cabTop + 0.1, cabTop + 0.24, 0.45);
  // At the back the pump's shutter, and red and yellow chevrons under it.
  box(alu, -L - 0.02, -L + 0.03, 1.6, 2.6, W - 0.5);
  for (let i = 0; i < 6; i++) box(i % 2 ? '#e8d21a' : '#c4161c', -L - 0.04, -L + 0.04, 1.1, 1.5, (W - 0.3) / 6, -W / 2 + 0.15 + (i + 0.5) * ((W - 0.3) / 6));
  box('#e3e5e0', L + 0.17, L + 0.21, 0.36, 0.48, 0.52); // number plate
  // HASIČI on the band, read from the front: the right-hand side of someone facing the
  // engine is -z, so the letters run from +z to -z.
  const px = 0.05, word = [...'HASIČI'], pitch = 6 * px, z0 = (word.length * pitch - px) / 2;
  word.forEach((ch, i) => {
    const rows = GLYPHS[ch];
    rows.forEach((row, r) => {
      const y1 = 1.68 - r * px - (rows.length === 8 ? 0 : px);
      for (let c = 0; c < 5;) {
        if (row[c] !== '1') { c++; continue; }
        let e = c;
        while (e < 5 && row[e] === '1') e++;
        box('#b3121a', L + 0.03, L + 0.05, y1 - px, y1, (e - c) * px, z0 - i * pitch - ((c + e) / 2) * px + 0.0);
        c = e;
      }
    });
  });
  wheel(L - 1.45, W);
  wheel(axle, W, true);
  return done();
}

// Prague's yellow box ambulance. The short bonnet and inclined screen distinguish
// the van cab from its full-height patient compartment in both camera views.
export function ambulanceGeometry(S: CarSpec, street = false): THREE.BufferGeometry {
  const { add, box, panel, rounded, roadWheel, done } = boxBuilder(undefined, street ? 'ambulance' : undefined, street);
  const L = S.L / 2, W = S.W, cab = 0.77, roof = S.H;
  const yellow = '#e6dc24', red = '#df3829', blue = '#15569b', trim = '#303438', glass = '#273841';
  const frontAxle = 1.82, rearAxle = -1.78;
  box(trim, -L + 0.04, L - (street ? 0.34 : 0.06), 0.36, 0.73, W - 0.50);
  if (street) ambulanceStreet(add);
  else {
    // The skirt is cut around the wheel; only the belt above it spans the axle.
    panel(yellow, [[-L, 0.56], [rearAxle - 0.60, 0.56], [rearAxle - 0.49, 0.91],
      [rearAxle - 0.30, 1.05], [rearAxle + 0.30, 1.05], [rearAxle + 0.49, 0.91],
      [rearAxle + 0.60, 0.56], [cab, 0.56], [cab, 1.19], [-L, 1.19]], W - 0.03);
    rounded(yellow, -L, cab, 1.17, roof, W, 0.09, 0.055);
    panel(yellow, [[cab, 0.55], [frontAxle - 0.57, 0.55], [frontAxle - 0.46, 0.92],
      [frontAxle - 0.27, 1.05], [frontAxle + 0.28, 1.05], [frontAxle + 0.50, 0.88],
      [frontAxle + 0.60, 0.56], [L - 0.02, 0.56], [L, 1.02], [L - 0.13, 1.23],
      [L - 0.75, 1.45], [cab, 1.45]], W - 0.12);
    panel(glass, [[cab + 0.04, 1.44], [L - 0.74, 1.44], [L - 1.35, 2.39], [cab + 0.04, 2.39]], W - 0.21);
    rounded(yellow, cab - 0.05, L - 1.30, 2.32, 2.51, W - 0.12, 0.12, 0.08);
    panel(yellow, [[cab - 0.03, 2.36], [1.66, 2.37], [1.50, 2.56], [cab, roof - 0.02]], W - 0.22);
    rounded(trim, L - 0.22, L + 0.04, 0.40, 0.75, W - 0.13, 0.10);
    box(trim, L - 0.04, L + 0.018, 0.77, 1.01, 1.10);
    box('#bac0bd', L + 0.018, L + 0.026, 0.91, 0.94, 1.02);
    box('#eeeada', L + 0.035, L + 0.048, 0.53, 0.65, 0.49);
  }
  const number = street ? null : letteringGeometry(['155'], 0.048);
  // Outline the six arms of the Star of Life in a single plane.
  const star = new THREE.Shape();
  const corners = [[0.10, 0.32], [-0.10, 0.32], [-0.10, 0.174]];
  for (let i = 0; i < 6; i++) {
    const a = i * Math.PI / 3;
    corners.forEach(([x, y], j) => {
      const u = x * Math.cos(a) - y * Math.sin(a), v = x * Math.sin(a) + y * Math.cos(a);
      if (!i && !j) star.moveTo(u, v); else star.lineTo(u, v);
    });
  }
  const emblem = new THREE.ShapeGeometry(star);
  const staff = new THREE.Shape();
  staff.moveTo(0.009, 0.18);
  staff.lineTo(-0.013, 0.18);
  staff.lineTo(-0.009, -0.18);
  staff.lineTo(0.008, -0.18);
  const serpent = new THREE.Shape();
  serpent.moveTo(0.060, 0.15);
  serpent.bezierCurveTo(-0.12, 0.19, -0.09, 0.04, 0.016, 0.015);
  serpent.bezierCurveTo(0.10, -0.014, 0.045, -0.065, -0.031, -0.086);
  serpent.quadraticCurveTo(-0.078, -0.13, -0.009, -0.151);
  serpent.bezierCurveTo(-0.059, -0.095, 0.10, -0.092, 0.072, -0.002);
  serpent.bezierCurveTo(0.051, 0.071, -0.080, 0.043, -0.047, 0.113);
  serpent.quadraticCurveTo(-0.032, 0.145, 0.054, 0.121);
  const insignia = new THREE.ShapeGeometry([staff, serpent], 5);
  add(emblem.clone().scale(2, 2, 1).rotateX(-Math.PI / 2), blue, -0.24, roof + 0.006, 0);
  add(insignia.clone().scale(2, 2, 1).rotateX(-Math.PI / 2), '#f5f5e8', -0.24, roof + 0.010, 0);
  rounded('#c7c9bd', -2.38, -1.57, roof - 0.02, roof + 0.13, 0.90, 0.11, 0.04);
  for (let i = 0; i < 5; i++) box(trim, -2.25 + i * 0.12, -2.21 + i * 0.12, roof + 0.126, roof + 0.136, 0.63);
  // The coloured lenses are visible with the beacons switched off as well.
  if (!street) {
    box(trim, 1.12, 1.43, 2.47, 2.63, 1.78);
    box('#cdd7de', 1.13, 1.42, 2.62, 2.74, 0.52);
  }
  for (const side of [-1, 1]) {
    const z = side * W / 2, facing = side < 0 ? Math.PI : 0;
    if (!street) {
      panel(yellow, [[cab, 1.43], [cab + 0.19, 1.43], [cab + 0.19, 2.36], [cab, 2.36]], 0.07, z - side * 0.10);
      panel(yellow, [[2.10, 1.44], [2.26, 1.44], [1.64, 2.40], [1.53, 2.40]], 0.07, z - side * 0.10);
      box(trim, 1.93, 2.01, 1.66, 1.74, 0.30, z);
      box(trim, 1.91, 2.04, 1.59, 1.88, 0.10, z + side * 0.15);
      box(trim, cab + 0.22, cab + 0.39, 1.34, 1.39, 0.04, z - side * 0.06);
      box(red, -L + 0.08, cab - 0.06, 2.40, 2.49, 0.015, z);
      for (let i = 0; i < 8; i++) {
        const x = -L + 0.09 + i * 0.45, y = i % 2 === 0 ? 1.08 : 1.29;
        box(red, x, x + 0.45, y, y + 0.21, 0.026, z);
      }
      add(emblem.clone().rotateY(facing), blue, -2.39, 1.94, z + side * 0.008);
      add(insignia.clone().rotateY(facing), '#f5f5e8', -2.39, 1.94, z + side * 0.012);
      box(red, cab + 0.06, 1.84, 1.12, 1.24, 0.025, z - side * 0.056);
      box('#90914b', cab + 0.10, cab + 0.12, 0.65, 1.42, 0.02, z - side * 0.057);
      box(trim, cab + 0.10, frontAxle - 0.53, 0.47, 0.54, 0.15, z - side * 0.09);
    }
    if (number) add(number.clone().rotateY(facing), '#253544', -1.23, 1.75, z + side * 0.008);
    // Access to the treatment compartment is on the kerb side.
    if (!street && side > 0) {
      for (const x of [-0.39, 0.62]) box('#8f8d47', x, x + 0.018, 0.64, 2.35, 0.035, z);
      box(glass, -0.30, 0.52, 1.75, 2.25, 0.03, z);
      box(trim, -0.32, -0.22, 1.53, 1.67, 0.05, z);
      box(trim, -0.36, 0.65, 0.41, 0.49, 0.20, z - 0.01);
    }
    if (!street) {
      box(side < 0 ? red : blue, 1.13, 1.42, 2.62, 2.74, 0.57, side * 0.60);
      box(side < 0 ? red : blue, -2.96, -2.65, 2.64, 2.77, 0.30, side * 0.84);
      // Wrap the headlamp round the shoulder of the bonnet.
      panel(HEADLAMP, [[L - 0.34, 1.16], [L - 0.13, 1.20], [L, 1.02],
        [L - 0.02, 0.94], [L - 0.22, 1.00]], 0.27, side * 0.84);
      box(HEADLAMP, L - 0.04, L + 0.014, 0.91, 1.04, 0.34, side * 0.75);
      box(glass, -L - 0.026, -L + 0.015, 1.65, 2.22, 0.67, side * 0.41);
    }
    if (!street) box(red, -L - 0.035, -L + 0.01, 1.14, 1.39, 0.85, side * 0.46);
    if (!street) box(TAIL_LAMP, -L - 0.045, -L + 0.02, 0.86, 1.52, 0.13, side * 0.95);
  }
  box(trim, -L - 0.031, -L, 0.61, 2.51, 0.022);
  box(trim, -L - 0.057, -L, 1.43, 1.49, 0.17, 0.12);
  if (!street) {
    box(trim, -L - 0.13, -L + 0.04, 0.38, 0.49, W - 0.19);
    roadWheel(frontAxle, W);
    roadWheel(rearAxle, W);
  }
  return done();
}

// Prague rear loader. +x is the cab, +z the kerb. The steps and bin slots at
// the tail line up with the two members of the crew in refuse.ts.
export function garbageGeometry(S: CarSpec, street = false): THREE.BufferGeometry {
  const orange = S.color || '#e8701e';
  const builder = boxBuilder(orange, undefined, street);
  const { add, box, rounded, panel, wheel, done } = builder;
  const L = S.L / 2, W = S.W, cab = L - 2.2, back = -L + 0.45;
  const green = '#43803c', steel = '#a6a7a0', rubber = '#292a29', iron = '#555650';
  const glass = '#27343c', lift = '#c36727', pale = '#e7e6db';

  const pipe = (colour: string, radius: number, points: [number, number, number][]) => {
    const path = new THREE.CatmullRomCurve3(points.map(([x, y, z]) => new THREE.Vector3(x, y, z)));
    add(new THREE.TubeGeometry(path, points.length === 2 ? 1 : 16, radius, 6, false), colour, 0, 0, 0);
  };

  const lettering = letteringGeometry(['PRAŽSKÉ', 'SLUŽBY'], 0.019);
  const plastics = letteringGeometry(['PLASTY'], 0.022);

  // Four lobes of the municipal clover, repeated in lighter orange on the bin.
  const clover = new THREE.Shape();
  const outline = (path: THREE.Path, scale: number) => {
    const segments = street ? 20 : 40;
    // ShapeGeometry closes the outline. Repeating the start vertex on
    // the small emblems produces zero-area triangles after positioning.
    for (let i = 0; i < (street ? segments : segments + 1); i++) {
      const angle = i * Math.PI / (segments / 2);
      const radius = scale * (0.72 + 0.28 * Math.cos(angle * 4));
      const x = radius * Math.cos(angle), y = radius * Math.sin(angle);
      if (i === 0) path.moveTo(x, y); else path.lineTo(x, y);
    }
  };
  outline(clover, 1);
  const hole = new THREE.Path();
  outline(hole, 0.82);
  clover.holes.push(hole);
  const flower = new THREE.ShapeGeometry(clover);
  box(iron, back, L - 0.05, 0.36, 0.74, W - 0.68);
  const frontAxle = L - 1.25, rearAxle = frontAxle - S.wheelbase!;
  if (street) {
    dustcartCab(builder, cab, L, W, frontAxle, orange);
    haulageAxle(builder, frontAxle, W, 'steer');
    haulageAxle(builder, rearAxle, W, 'drive');
  } else {
    wheel(frontAxle, W);
    wheel(rearAxle, W - 0.24, true);
    // A cab-over with a raked windscreen. The roof ends short of the nose,
    // leaving a strip of glass visible from the normal overhead camera.
    panel(orange, [[cab, 0.67], [frontAxle - 0.60, 0.67], [frontAxle - 0.46, 1.00],
      [frontAxle - 0.24, 1.11], [frontAxle + 0.30, 1.11], [frontAxle + 0.54, 0.91],
      [frontAxle + 0.63, 0.62], [L - 0.05, 0.62], [L, 1.56], [cab, 1.56]], W - 0.09);
    panel(glass, [[cab + 0.05, 1.55], [L, 1.55], [L - 0.30, 2.72], [cab + 0.05, 2.72]], W - 0.15);
    rounded(orange, cab, L - 0.24, 2.65, 2.86, W - 0.04, [0.24, 0.10], 0.08);
    rounded(rubber, cab + 0.62, cab + 1.25, 2.854, 2.89, 0.86, 0.10);
    rounded(iron, L - 0.15, L + 0.11, 0.37, 0.68, W - 0.08, 0.10);
    box(rubber, L - 0.02, L + 0.015, 0.85, 1.31, 1.32);
    for (const y of [0.96, 1.13]) box(iron, L + 0.015, L + 0.025, y, y + 0.035, 1.26);
    box(pale, L + 0.10, L + 0.12, 0.46, 0.58, 0.49);
  }

  const join = -1.08, front = cab - 0.24, deckEnd = -3.98;
  // The main bin has a shallow crowned lid between two orange crossmembers.
  // Its lower rear corner follows the diagonal hinge of the green tailgate.
  panel(orange, [[join - 0.48, 1.16], [front, 1.16], [front, 3.17], [join, 3.17]], W - 0.09);
  rounded(orange, join, front, 3.04, 3.27, W - 0.07, 0.12, 0.11);
  for (const x of [join, front - 0.14]) box(orange, x, x + 0.14, 3.12, 3.35, W);
  box(iron, join + 0.14, front - 0.14, 3.26, 3.28, 0.31, 0.74);
  for (const z of [0.65, 0.74, 0.83]) {
    pipe(steel, 0.027, [[join + 0.09, 3.30, z], [front - 0.08, 3.30, z]]);
  }

  panel(green, [[join - 0.50, 1.12], [join - 0.04, 3.17], [deckEnd, 3.10],
    [deckEnd + 0.16, 2.65], [-3.34, 1.40], [-2.78, 0.90]], W - 0.04);
  box('#969993', deckEnd, join - 0.06, 3.095, 3.19, W - 0.14);
  box(green, join - 0.14, join - 0.06, 3.16, 3.22, W - 0.02);
  box('#797d78', -2.96, -2.94, 3.185, 3.194, W - 0.15);
  // The slack hydraulic line loops across the bare steel cover to the loader.
  pipe(rubber, 0.052, [[join + 0.04, 3.32, 0.74], [-1.60, 3.27, 0.55],
    [-2.36, 3.25, -0.16], [-2.94, 3.25, -0.34], [-3.60, 3.25, 0.07],
    [deckEnd, 3.26, 0.47], [deckEnd - 0.12, 3.04, 0.48]]);

  pipe(steel, 0.062, [[-3.48, 3.25, -0.018], [-3.61, 3.25, 0.075]]);

  // A recessed loading trough with a sloping steel floor and two hanging
  // rubber curtains. The lifting arms and comb sit below the open mouth.
  if (street) refuseLoader(builder, L, W);
  else {
    panel(iron, [[-3.54, 1.52], [-3.33, 1.54], [-3.81, 0.96], [back - 0.07, 0.92],
      [back - 0.07, 1.10], [-3.88, 1.15]], 1.87);
    box(lift, back - 0.12, back + 0.04, 1.04, 1.16, 1.94);
  }
  box(iron, deckEnd - 0.05, deckEnd + 0.15, 2.85, 3.14, W - 0.10);
  box(pale, deckEnd - 0.07, deckEnd - 0.05, 2.93, 3.06, 0.52);
  if (street) {
    box('#24467b',deckEnd-.081,deckEnd-.069,2.934,3.056,.046,-.233);
    add(fleetPlate('6A42871',-1),rubber,deckEnd-.079,2.958,.022);
  }
  box(lift, -4.14, -3.88, 2.72, 2.84, 1.93);
  const beacon = (x: number, roof: number, z: number) => {
    add(new THREE.CylinderGeometry(0.15, 0.16, 0.055, 10), iron, x, roof + 0.027, z);
    add(new THREE.CylinderGeometry(0.09, 0.12, 0.14, 10), '#de861c', x, roof + 0.125, z);
  };
  for (const side of [-1, 1]) {
    const z = side * (W / 2 - 0.04);
    box(green, deckEnd, join - 0.06, 3.09, 3.22, 0.085, z);
    if (!street) for (const axle of [frontAxle, rearAxle]) {
      const disc = (radius: number, depth: number, x: number, y: number, offset: number, colour: string) =>
        add(new THREE.CylinderGeometry(radius, radius, depth, 12).rotateX(Math.PI / 2), colour, x, y, side * offset);
      disc(0.29, 0.045, axle, 0.5, 1.22, '#858480');
      disc(0.15, 0.05, axle, 0.5, 1.25, iron);
      for (let i = 0; i < 6; i++) {
        const a = i * Math.PI / 3;
        disc(0.035, 0.012, axle + Math.cos(a) * 0.21, 0.5 + Math.sin(a) * 0.21, 1.25, rubber);
      }
      panel(iron, [[axle - 0.64, 0.62], [axle - 0.54, 0.97], [axle - 0.32, 1.12],
        [axle + 0.34, 1.12], [axle + 0.58, 0.94], [axle + 0.65, 0.62], [axle + 0.55, 0.62],
        [axle + 0.46, 0.89], [axle + 0.26, 1.02], [axle - 0.27, 1.02],
        [axle - 0.46, 0.89], [axle - 0.55, 0.62]], 0.23, side * 1.15);
    }
    const mark = (x: number, y: number, size: number, across: number, colour: string) =>
      add(flower.clone().scale(size, size, 1).rotateY(side < 0 ? Math.PI : 0), colour, x, y, side * across);
    mark(street ? -3.078 : -2.66, 2.63, 0.21, (W - 0.04) / 2 + 0.003, pale);
    const facing = side < 0 ? Math.PI : 0;
    add(lettering.clone().scale(0.56, 0.56, 1).rotateY(facing), pale, street ? -3.078 : -2.66, 2.32, side * ((W - 0.04) / 2 + 0.003));
    if (!street) mark(cab + 0.45, 1.22, 0.11, (W - 0.09) / 2 + 0.003, pale);
    for (let row = 0; row < 3; row++) {
      for (let i = 0; i < 7; i++) {
        mark(join + 0.22 + i * 0.46 + 0.15 * (row % 2), 1.58 + row * 0.53 + 0.08 * (i % 2),
          i % 3 === 0 ? 0.12 : 0.075, (W - 0.09) / 2 + 0.003, '#ef9c52');
      }
    }
    box(pale, -0.16, 1.10, 1.15, 1.52, 0.045, z);
    box('#ebbd37', -0.01, 0.95, 1.23, 1.44, 0.05, z);
    add(plastics.clone().rotateY(facing), rubber, 0.47, 1.26, z + side * 0.027);
    box(steel, -0.10, 0.99, 0.52, 1.12, 0.41, side * 0.76);
    for (const x of [0.06, 0.79]) box(iron, x, x + 0.08, 0.51, 1.13, 0.43, side * 0.76);
    if (!street) {
      // Cab pillars, door handle, steps and mirror on its arm.
      box(orange, cab + 0.02, cab + 0.30, 1.48, 2.67, 0.09, z - side * 0.05);
      panel(orange, [[L - 0.18, 1.54], [L - 0.02, 1.54], [L - 0.30, 2.69],
        [L - 0.41, 2.69]], 0.07, z - side * 0.04);
      box(rubber, cab + 0.38, cab + 0.62, 1.37, 1.43, 0.035, z);
      box(steel, frontAxle + 0.60, L - 0.15, 0.54, 0.63, 0.26, side * 1.05);
      box(rubber, L - 0.43, L - 0.36, 2.30, 2.37, 0.32, side * 1.31);
      box(rubber, L - 0.46, L - 0.30, 1.97, 2.43, 0.13, side * 1.47);
      box(HEADLAMP, L - 0.01, L + 0.04, 0.84, 1.07, 0.31, side * 0.92);
    }
    beacon(2.99, 2.86, side * 0.75);

    for (const y of [0.45, 0.76]) box(steel, rearAxle + 0.68, cab + 0.09, y, y + 0.07, 0.09, z);
    for (const x of [-0.18, 2.12]) box(iron, x, x + 0.08, 0.48, 1.17, 0.08, z - side * 0.06);
    pipe(steel, 0.054, [[join - 0.48, 1.16, z], [join, 3.17, z]]);
    pipe(iron, 0.085, [[-3.49, 1.46, z], [-2.27, 2.47, z]]);
    pipe(steel, 0.043, [[-2.27, 2.47, z], [-1.52, 3.07, z]]);
    // The cheek plates project past the curtains, framing the mouth from behind.
    panel(lift, [[-3.62, 1.24], [-3.88, 2.80], [-4.15, 2.80], [back - 0.05, 2.49],
      [back - 0.10, 1.02], [back + 0.21, 0.87]], 0.11, side * 0.91);
    const hem = street ? (side > 0 ? 1.719 : 1.662) : 1.62;
    panel(rubber, [[-4.04, 2.76], [-3.94, 2.76], [-3.75, hem],
      [-3.90, street ? hem - .061 : 1.57]], street ? .826 : .85, side * .44);
    add(lettering.clone().rotateX(0.117).rotateY(-Math.PI / 2), '#c6c3af', -3.976, 2.16, side * 0.44);
    if (!street) {
      const arm = side * 0.52;
      pipe(iron, 0.070, [[-3.99, 1.04, arm], [back - 0.22, 0.50, arm]]);
      box(lift, back - 0.32, back - 0.12, 0.46, 0.62, 0.84, arm);
      for (const offset of [-0.26, 0, 0.26]) {
        box(iron, back - 0.31, back - 0.22, 0.62, 0.72, 0.07, arm + offset);
      }
      box(TAIL_LAMP, deckEnd - 0.08, deckEnd, 2.90, 3.08, 0.18, side * 1.04);
    }
    beacon(deckEnd, 3.14, side * 0.8);
    // Rear corner markers, grab rails and the two low riding steps.
    box(green, -4.13, -3.91, 0.79, 2.86, 0.28, side * 1.08);
    box(pale, -4.14, -4.12, 1.70, 2.67, 0.22, side * 1.08);
    for (const y of [1.75, 2.10, 2.45]) {
      const stripe = new THREE.Shape([new THREE.Vector2(-0.11, 0), new THREE.Vector2(0.11, 0.11),
        new THREE.Vector2(0.11, 0.26), new THREE.Vector2(-0.11, 0.15)]);
      add(new THREE.ShapeGeometry(stripe).rotateY(-Math.PI / 2), '#c63829', -4.145, y, side * 1.08);
    }
    const step = side * (W / 2 - 0.32);
    box(iron, -L, back, 0.37, street ? .445 : .45, 0.61, step);
    pipe(steel, 0.034, [[-4.10, 1.38, z], [-4.28, 1.42, z], [-4.28, 2.12, z], [-4.10, 2.18, z]]);
  }
  return done();
}

// A refrigerated delivery lorry and a long-haul tractor with a curtain-sided
// trailer. Both keep their cab paint from the traffic palette.
export function truckGeometry(type: string, S: CarSpec, street = false): THREE.BufferGeometry {
  const paint = '#ffffff', glass = '#24333c', dark = '#2d3336', alloy = '#a8afaf';
  const builder = boxBuilder(paint, undefined, street);
  const { box, rounded, panel, add, roadWheel, done } = builder;
  const L = S.L / 2, W = S.W, artic = type === 'artic';
  const cab = L - (artic ? 2.65 : 1.96), top = artic ? 3.15 : 2.76;
  const frontAxle = L - 1.1, bodyFront = cab - (artic ? 0.92 : 0.40);
  const cargoFloor = 1.13, roof = S.H, bodyWidth = W - 0.04;
  const recovery = type === 'recovery';
  const coldChain = artic || recovery ? null : letteringGeometry(['POLÁR'], 0.048);
  box(dark, -L + 0.07, artic ? bodyFront : cab, 0.66, cargoFloor, W - 0.85);
  box(dark, artic ? cab - 2.5 : cab - 0.5, L - 0.04, 0.43, 0.92, W - 0.64);
  if (street) lorryCab(builder, L, cab, W, artic);
  else {
    // Raked cab-over windscreen, recessed wheel arch and a separate roof fairing.
    panel(paint, [[cab, 0.64], [frontAxle - 0.59, 0.64], [frontAxle - 0.49, 0.93],
      [frontAxle - 0.29, 1.07], [frontAxle + 0.29, 1.07], [frontAxle + 0.49, 0.93],
      [frontAxle + 0.59, 0.64], [L, 0.64], [L, 1.63], [cab, 1.63]], W - 0.09);
    panel(glass, [[cab + 0.04, 1.62], [L, 1.62], [L - 0.32, top - 0.11],
      [cab + 0.04, top - 0.11]], W - 0.13);
    rounded(paint, cab, L - 0.25, top - 0.19, top + 0.02, W - 0.07, 0.13, 0.08);
    const fairing = artic ? 0.69 : 0.37;
    panel(paint, [[cab + 0.06, top], [L - 0.48, top], [L - 0.80, top + 0.16],
      [cab + 0.49, top + fairing], [cab + 0.06, top + fairing]], W - 0.29);
    rounded('#515a5d', cab + 0.12, cab + 0.47, top + fairing - 0.005, top + fairing + 0.035, 0.76, 0.055);
    rounded(dark, L - 0.20, L + 0.07, 0.37, 0.76, W - 0.07, 0.13);
    box(dark, L - 0.02, L + 0.018, 0.81, 1.51, W - 0.66);
    for (const y of [0.93, 1.11, 1.32]) box('#737d80', L + 0.018, L + 0.029, y, y + 0.037, W - 0.80);
    box('#e8e7db', L + 0.064, L + 0.078, 0.46, 0.60, 0.53);
  }

  if (recovery) {
    for(const side of [-1,1]) {
      const z=side*1.04;
      box(paint,-1.82,1.73,.42,1.06,.34,z);
      for(const x of [-1.76,-.62,.52]) {
        box('#dfaa12',x,x+1.1,.48,1.02,.04,side*1.22);
        box(dark,x+.46,x+.64,.87,.94,.045,side*1.25);
      }
      box(alloy,-3.96,-3.28,.53,1.05,.48,z*.93);
      box(TAIL_LAMP,-L-.07,-L+.04,.80,1.01,.30,side*.95);
      box('#ffa000',L-1.11,L-.69,2.95,3.16,.33,side*.86);
    }
    box(dark,L-1.16,L-.65,2.88,2.97,2.16);
  } else {
    // The reefer has smooth insulated panels; the semitrailer has a flexible
    // curtain with shallow vertical folds between the tension buckles.
    box('#dedfd9', -L, bodyFront, cargoFloor, roof, bodyWidth - (artic ? 0.13 : 0));
    if (artic) {
      const folds = 14, pitch = (bodyFront + L - 0.22) / folds;
      for (const side of [-1, 1]) {
        const edge = side * (bodyWidth / 2 - 0.048);
        // Each strap pulls the hem in; the fabric bellies out between straps.
        // The folds die away where the curtain hangs from the straight top rail.
        const fabric: number[] = [], indices: number[] = [];
        for (let column = 0; column <= folds * 4; column++) {
          const u = column / 4, x = -L + 0.10 + u * pitch;
          const swell = Math.sin((u % 1) * Math.PI);
          for (const [y, bulge] of [[cargoFloor + 0.13 - 0.055 * swell, 0.042],
            [cargoFloor + 0.55, 0.097], [roof - 0.49, 0.035], [roof - 0.08, 0.012]]) {
            const tension = street ? .57 + .16 * Math.sin(u * 3.2) + .21 * Math.sin(u * .97 + y) : 1;
            const skew = street ? Math.sin(u * 2.8 + y * .92) * .064 * Math.min(1, roof - y) * swell : 0;
            fabric.push(x + skew, y, edge + side * bulge * swell * tension);
          }
          if (column === 0) continue;
          for (let row = 0; row < 3; row++) {
            const a = (column - 1) * 4 + row;
            if (side > 0) indices.push(a, a + 4, a + 5, a, a + 5, a + 1);
            else indices.push(a, a + 5, a + 4, a, a + 1, a + 5);
          }
        }
        const cloth = new THREE.BufferGeometry();
        cloth.setAttribute('position', new THREE.Float32BufferAttribute(fabric, 3));
        cloth.setIndex(indices);
        cloth.computeVertexNormals();
        add(cloth, '#416883', 0, 0, 0);
        for (let i = 0; i < folds; i++) {
          const x = -L + 0.10 + i * pitch;
          if (street) {
            const z = side * bodyWidth / 2;
            sideStrip(add, dark, x - .033, x + .033, 1.22, 1.57, z);
            sideStrip(add, alloy, x - .049, x + .049, 1.28, 1.36, z + side * .019);
            sideStrip(add, '#44484a', x - .021, x + .021, 1.149, 1.335, z + side * .037);
            box('#bac0c1', x - .041, x + .041, 1.133, 1.178, .052, z + side * .035);
          } else {
            box(dark, x - 0.033, x + 0.033, 1.22, 1.57, 0.032, side * bodyWidth / 2);
            box(alloy, x - 0.049, x + 0.049, 1.28, 1.36, 0.041, side * bodyWidth / 2);
          }
        }
      }
      for (let x = -L + 1.20; x < bodyFront - 0.28; x += 1.38) {
        box('#cbcdc7', x, x + 0.052, roof - 0.004, roof + 0.012, bodyWidth - 0.17);
      }
      // Tractor catwalk and turntable, visible through the gap ahead of the curtain.
      box('#7d8384', bodyFront - 0.15, cab, 0.94, 1.01, W - 0.58);
      add(new THREE.CylinderGeometry(0.50, 0.50, 0.09, 12), dark, bodyFront - 0.26, 1.06, 0);
    } else {
      rounded('#e8e9df', bodyFront - 0.18, bodyFront + 0.39, roof - 0.71, roof - 0.03, W - 0.44, 0.12, 0.07);
      if (street) {
        box('#33393a', bodyFront + .391, bodyFront + .408, roof - .588, roof - .138, W - .71);
        for (let i = 0; i < 6; i++) add(new THREE.BoxGeometry(.061, .031, W-.77).rotateZ(-.354), '#bbc1bc',
          bodyFront + .41, roof - .55 + i * .074, 0);
      } else for (let i = 0; i < 5; i++) box(dark, bodyFront + 0.38, bodyFront + 0.40, roof - 0.54 + i * 0.075,
        roof - 0.50 + i * 0.075, W - 0.76);
      // Paired condenser fans inside the shallow roof housing.
      rounded('#d4d8d4', bodyFront - 0.99, bodyFront - 0.01, roof, roof + 0.12, 1.65, 0.09, 0.04);
      for (const z of [-0.40, 0.40]) {
        add(new THREE.CylinderGeometry(0.29, 0.29, 0.024, 16), dark, bodyFront - 0.52, roof + 0.12, z);
        for (let i = 0; i < 3; i++) {
          add(new THREE.BoxGeometry(0.54, 0.025, 0.033).rotateY(i * Math.PI / 3), alloy, bodyFront - 0.52, roof + 0.14, z);
        }
      }
    }
  }
  for (const side of [-1, 1]) {
    const z = side * W / 2, boxEdge = side * bodyWidth / 2;
    if (!street) {
      const pillar = artic ? 0.81 : 0.25;
      box(paint, cab, cab + pillar, 1.59, top - 0.12, 0.08, z - side * 0.075);
      panel(paint, [[L - 0.13, 1.63], [L, 1.63], [L - 0.32, top - 0.11],
        [L - 0.44, top - 0.11]], 0.075, z - side * 0.075);
      box(dark, cab + pillar + 0.10, cab + pillar + 0.36, 1.45, 1.51, 0.05, z - side * 0.04);
      box(dark, L - 0.44, L - 0.36, top - 0.46, top - 0.40, 0.34, z + side * 0.07);
      box(dark, L - 0.46, L - 0.32, top - 0.69, top - 0.31, 0.13, z + side * 0.22);
      for (const y of [0.49, 0.71]) box(alloy, L - 0.52, L - 0.11, y, y + 0.04, 0.14, z - side * 0.025);
      box(dark, cab + pillar + 0.01, cab + pillar + 0.035, 0.82, 1.60, 0.025, z - side * 0.04);
      box(HEADLAMP, L - 0.02, L + 0.074, 0.62, 0.82, 0.35, side * 0.97);
    }
    if (recovery) continue;
    box(alloy, -L, bodyFront, roof - 0.10, roof + 0.025, 0.065, boxEdge);
    box(alloy, -L, bodyFront, cargoFloor - 0.05, cargoFloor + 0.09, 0.065, boxEdge);
    if (coldChain) {
      add(coldChain.clone().rotateY(side < 0 ? Math.PI : 0), '#315060', bodyFront - 1.60, 2.39, boxEdge + side * 0.005);
      // A snowflake beside the carrier name on the insulated box.
      const flakeX = bodyFront - 1.60 - side * 0.99;
      for (let i = 0; i < 3; i++) {
        add(new THREE.BoxGeometry(0.055, 0.59, 0.015).rotateZ(i * Math.PI / 3), '#568da2', flakeX, 2.56, boxEdge);
      }
      box(paint, -L + 0.06, bodyFront - 0.06, 1.54, 1.72, 0.023, boxEdge);
      box('#9eaaae', -L + 0.06, bodyFront - 0.06, 1.46, 1.49, 0.023, boxEdge);
    }
    for (const x of [-L + 0.04, bodyFront - 0.09]) {
      box(alloy, x, x + 0.055, cargoFloor, roof, 0.05, boxEdge);
      box('#e39c44', x - 0.04, x + 0.10, 1.16, 1.22, 0.078, boxEdge);
    }
    const guardStart = -L + (artic ? 4.80 : 2.02), guardEnd = artic ? cab - 2.5 : cab - 0.09;
    for (const y of [0.53, 0.79]) box(alloy, guardStart, guardEnd, y, y + 0.075, 0.09, z - side * 0.12);
    for (const x of [guardStart + 0.13, guardEnd - 0.16]) box(dark, x, x + 0.08, 0.55, 1.12, 0.10, z - side * 0.19);
    if (!street || artic) box(artic ? alloy : dark, guardEnd - 1.26, guardEnd - 0.10, 0.48, 1.01, 0.52, side * 0.76);
    // Rear door leaves, separate locking rods, handles and hinge straps.
    box('#cfd3cf', -L - 0.018, -L + 0.008, cargoFloor + 0.09, roof - 0.09, W / 2 - 0.10, side * W / 4);
    if (!street) box(alloy, -L - 0.055, -L - 0.018, cargoFloor + 0.13, roof - 0.14, 0.055, side * 0.39);
    if (!street) box(dark, -L - 0.076, -L - 0.047, 1.60, 1.66, 0.26, side * 0.48);
    for (const y of [1.48, 2.28, roof - 0.34]) box(alloy, -L - 0.048, -L - 0.018, y, y + 0.065, 0.27, side * 1.05);
    if (!street) box(TAIL_LAMP, -L - 0.07, -L + 0.04, 0.80, 1.01, 0.30, side * 0.95);
  }
  box(dark, -L - 0.08, -L + 0.07, 0.44, 0.59, W - 0.18);
  // The twin tyres sit inside the cargo width with their steel rims outboard.
  const axles = artic ? [frontAxle, cab - 1.63, -L + 1.55, -L + 2.76, -L + 3.97] : [frontAxle, -L + 1.43];
  if (street) {
    if(!recovery) cargoFittings(builder, L, W, roof, bodyFront, artic);
    axles.forEach((x, i) => haulageAxle(builder, x, W, i === 0 ? 'steer' : i === 1 ? 'drive' : 'trailer'));
  } else for (const axle of axles) roadWheel(axle, W, axle !== frontAxle);
  return done();
}
