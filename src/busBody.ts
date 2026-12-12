// Low-floor Prague city buses. +x is the front, +z the boarding side.
import * as THREE from 'three';
import { miniCab, minibusCab, minibusTail } from './minibusCab.ts';
import { drivingPosition } from './commercialCab.ts';
import { pane, strut, type Point3, type VehicleBuilder } from './commercialGeometry.ts';
import { letteringGeometry } from './vehicleLettering.ts';

const ivory = '#e9e7dd', seal = '#252a2d', glass = '#283a41', bumper = '#555d60';
const rail = '#e4b13e', head = '#fff6d8', tail = '#b3161b';

export function busDoors(length: number) {
  const L = length / 2;
  return length < 10 ? [L - 2.75, -L + 2.6] : [L - 1.35, .6, -3.8];
}

export function busDimensions(length: number, street = false) {
  const small = length < 10, bonnet = small && street;
  return { small, top: small ? 2.30 : 2.55, roof: small ? 2.65 : 2.95,
    boardX: bonnet ? miniCab.boardX : length / 2 - .112,
    roofBoardX: bonnet ? 1.461 : length / 2 - (small ? 1.2 : 1.95),
    sideBoardY: bonnet ? 2.469 : small ? 2.13 : 2.38,
    sideBoardX: bonnet ? 1 : length / 2 - (small ? 1.25 : 3.4) };
}

// Successive horizontal sections of the moulded front and rear caps. The ends of
// every section meet the straight side panels. The waist dips under the windscreen.
function endCap(b: VehicleBuilder, L: number, W: number, end: number, top: number, roof: number, red: string, street: boolean) {
  const { add, box } = b, front = end > 0, turn = front ? .47 : .29;
  const section = (u: number, y: number, inset: number, dip = 0): Point3 => {
    const bend = Math.max(0, (Math.abs(u) - .77) / .23);
    const setback = bend * bend;
    return [end * (L - inset - (turn - inset) * setback), y - dip * (1 - u * u), u * (W / 2 - .012)];
  };
  type Level = [number, number, number?]; // height, setback, drop at the centre
  const strip = (colour: string, bottom: Level, upper: Level, glazed = false) => {
    const stations = [-1, -.985, -.94, -.86, -.77, -.5, 0, .5, .77, .86, .94, .985, 1];
    const points: number[] = [], indices: number[] = [];
    for (const [i, u] of stations.entries()) {
      points.push(...section(u, ...bottom), ...section(u, ...upper));
      if (i) {
        const a = (i - 1) * 2;
        indices.push(...(front ? [a, a + 1, a + 3, a, a + 3, a + 2] : [a, a + 3, a + 1, a, a + 2, a + 3]));
      }
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(points, 3));
    g.setIndex(indices);
    g.computeVertexNormals();
    g.userData.cabWindow = glazed && street;
    add(g, colour, 0, 0, 0);
  };
  const belt: Level = [1.36, .032, front ? .32 : 0];
  const glassBase: Level = front ? [1.43, .04, .31] : [1.72, .055];
  strip(bumper, [.31, .15], [.41, .048]);
  const waist: Level = [1.10, .008, .33];
  strip(red, [.41, .048], waist);
  strip(ivory, waist, belt);
  strip(front ? seal : ivory, belt, glassBase);
  strip(glass, glassBase, [top, .135], true);
  strip(seal, [top, .135], [roof - .11, .136]);
  strip(red, [roof - .11, .136], [roof - .045, .18]);
  strip(ivory, [roof - .045, .18], [roof, turn]);
  for (const side of [-1, 1]) {
    const z = side * (W / 2 - .39);
    if (front) {
      // Two optical chambers in a swept black bezel, with the amber repeater outboard.
      const lens = (colour: string, x: number, y: number, w: number, h: number, offset: number) =>
        add(new THREE.CylinderGeometry(1, 1, .018, street ? 16 : 8).rotateZ(-Math.PI / 2).scale(1, h, w),
          colour, L + x, y, z + side * offset);
      lens(seal, -.001, .73, .265, .12, 0);
      lens(head, .012, .725, .092, .072, -.075);
      if (street) lens('#cbd4d4', .013, .748, .056, .052, .077);
      lens('#e8a541', .011, .76, .033, .049, .164);
      if (street) {
        // Arms and blades follow the rake and rest at the foot of the screen.
        add(strut([L - .015, 1.06, side * .44], [L - .029, 1.32, side * .15], .016), seal, 0, 0, 0);
        add(strut([L - .017, 1.23, side * .02], [L - .033, 1.45, side * .73], .018), seal, 0, 0, 0);
      }
    } else {
      box(seal, -L - .002, -L + .07, .55, 1.39, .185, z + side * .08);
      box(tail, -L - .015, -L, .71, 1.14, .135, z + side * .08);
      box('#e1a050', -L - .015, -L, 1.16, 1.31, .135, z + side * .08);
      box('#d8d7c9', -L - .015, -L, .60, .69, .135, z + side * .08);
    }
    if (street) {
      // Bonded black edges close the wraparound glass against the side windows.
      const edge = side * (W / 2 - .026);
      box(seal, end * (L - turn) - .047, end * (L - turn) + .047, 1.36, top, .064, edge);
    }
  }
  const x = end * L, facing = end * Math.PI / 2;
  box(seal, x - .019, x + .019, .46, .65, .56);
  box('#e5e3d8', x - .023, x + .023, .483, .622, .51);
  if (street) {
    box('#304c83', x - .025, x + .025, .483, .622, .045, end * .236);
    const fleet = L < 5 ? '1515' : '5115';
    const ink = (word: string, px: number, y: number, across: number, tint: string, offset: number) =>
      add(letteringGeometry([word], px).rotateY(facing), tint, x + end * offset, y, end * across);
    ink('1A5', .012, .51, .096, seal, .026);
    ink(fleet, .012, .51, -.076, seal, .026);
    if (front) {
      ink('PID', .023, .827, 0, '#ad2837', -.007);
      ink(fleet, .014, .873, .61, seal, -.005);
      for (let i = 0; i < 3; i++) box(seal, L - .015, L + .004, .675 + i * .025, .688 + i * .025, .71 - i * .08);
    } else {
      ink(fleet, .017, 1.535, -.65, seal, -.018);
      box('#34383a', -L - .015, -L + .015, .94, 1.47, W - 1.04);
      for (let i = 0; i < 7; i++) box('#9a9c96', -L - .025, -L, .98 + i * .071, 1.004 + i * .071, W - 1.11);
      box('#5c6161', -L - .012, -L + .01, 1.52, 1.54, .18);
    }
  }
}

function roofPlant(b: VehicleBuilder, L: number, W: number, roof: number, small: boolean, street: boolean) {
  const { rounded, box, add } = b, scale = small ? .67 : 1;
  const a = -2.92 * scale, f = .92 * scale, w = small ? 1.42 : 1.72;
  rounded('#656e71', a, f, roof - .018, roof + .115, w, .17, .035);
  rounded('#cdcfc9', a + .025, f - .025, roof + .08, roof + .205, w - .025, .19, .055);
  for (const x of (small ? [-1.6 * scale] : [-2.02, -.79])) {
    const r = small ? .43 : .50;
    add(new THREE.CylinderGeometry(r, r, .018, street ? 28 : 12), seal, x, roof + .209, 0);
    if (street) {
      for (let i = 0; i < 7; i++) {
        const blade = new THREE.Shape([new THREE.Vector2(.055, -.04), new THREE.Vector2(r * .65, -.13),
          new THREE.Vector2(r * .86, -.08), new THREE.Vector2(r * .80, .025), new THREE.Vector2(.10, .055)]);
        add(new THREE.ShapeGeometry(blade).rotateX(-Math.PI / 2).rotateY(i * 2 * Math.PI / 7), '#687073', x, roof + .220, 0);
      }
      for (const ratio of [.55, .88]) add(new THREE.RingGeometry(r * ratio - .012, r * ratio, 28).rotateX(-Math.PI / 2),
        '#a6aaa5', x, roof + .227, 0);
    }
    add(new THREE.CylinderGeometry(.087, .09, .016, 10), '#999f9c', x, roof + .224, 0);
  }
  for (let x = .06 * scale; x < f - .2; x += .105) box('#787f7f', x, x + .042, roof + .202, roof + .209, w - .41);
  const hatch = small ? -L + .70 : 2.30;
  rounded('#747d7d', hatch - .43, hatch + .43, roof, roof + .042, .68, .08);
  rounded('#b6c1be', hatch - .39, hatch + .39, roof + .037, roof + .072, .60, .07, .012);
  if (!small) {
    rounded('#a5aaa6', -L + .32, -L + 1.62, roof, roof + .145, W - .68, .13, .045);
    for (let x = -L + .51; x < -L + 1.5; x += .14) box('#535d60', x, x + .064, roof + .142, roof + .15, W - 1.06);
  }
}

function entrance(b: VehicleBuilder, d: number, z: number, top: number, street: boolean) {
  const { box, add } = b;
  for (const dx of [-.62, .62]) box(seal, d + dx - .025, d + dx + .025, .39, top, .08, z);
  box('#626463', d - .60, d + .60, .40, .444, .18, z - .13);
  box(rail, d - .60, d + .60, .40, .45, .12, z - .045);
  for (const leaf of [-1, 1]) {
    const hx = d + leaf * .595, mid = (d + hx) / 2, height = top - .45;
    const hung = (g: THREE.BufferGeometry, colour: string, x: number, y: number, dz = 0) => {
      if (street) g.userData.hinge = [hx, z, leaf < 0 ? 4 : 3];
      add(g, colour, x, y, z + dz);
    };
    const window = new THREE.PlaneGeometry(.595, height);
    window.userData.cabWindow = street;
    hung(window, glass, mid, .45 + height / 2);
    for (const dx of [.025, .565]) hung(new THREE.BoxGeometry(.052, height, .045), seal, d + leaf * dx, .45 + height / 2);
    for (const [y, h] of [[.52, .14], [.96, .045], [top - .075, .15]]) {
      hung(new THREE.BoxGeometry(.595, h, .05), seal, mid, y);
    }
    if (street) {
      hung(new THREE.BoxGeometry(.039, .56, .042), rail, mid, 1.35, -.075);
      for (const y of [1.09, 1.61]) hung(new THREE.BoxGeometry(.037, .04, .075), seal, mid, y, -.05);
    }
  }
}

export function buildBus(b: VehicleBuilder, length: number, W: number, red: string, street: boolean) {
  const { add, box, panel, rounded } = b, L = length / 2;
  const { small, top, roof, sideBoardX, sideBoardY } = busDimensions(length, street);
  const bonnet = street && small;
  const doors = busDoors(length), axles = [-L + (small ? 1.7 : 3.3), L - (small ? 1.3 : 2.7)];
  const rear = -L + .29, front = bonnet ? miniCab.join : L - .47, sill = 1.36, z = W / 2 - .012;
  const radius = bonnet ? miniCab.wheel : .5, archRadius = radius + (bonnet ? .045 : .065);
  box('#383c3d', -L + .15, L - (bonnet ? .291 : .15), .30, .435, W - .64);
  box('#626463', rear, front, .40, .444, W - .36);
  rounded(bonnet ? '#315398' : ivory, -L + .155, bonnet ? front + .108 : L - .18, top, roof, W, [.31, .18], .065);
  if (bonnet) minibusTail(b, L, W, red);
  else endCap(b, L, W, -1, top, roof, red, street);
  if (bonnet) minibusCab(b, L, W, red, axles[1]);
  else endCap(b, L, W, 1, top, roof, red, street);
  roofPlant(b, L, W, roof, small, street);

  for (const side of [-1, 1]) {
    const edge = side * z, face = edge + side * .014;
    let start = rear;
    const openings = side > 0 ? doors.slice().sort((a, b) => a - b) : [];
    for (const end of [...openings.map(d => d - .63), front]) {
      // Clip both paint colours to the same circular wheel opening, even when a
      // doorway ends close to the tyre. The floor stays inboard of the wheel face.
      const lowerAt = (x: number) => {
        const dx = Math.min(...axles.map(a => Math.abs(x - a)));
        return dx <= archRadius ? radius + Math.sqrt(Math.max(0, archRadius ** 2 - dx ** 2)) : .39;
      };
      const xs = [start, end];
      for (const axle of axles) {
        xs.push(axle - (archRadius + .003), axle + (archRadius + .003));
        for (let i = 0; i <= (street ? 20 : 10); i++) xs.push(axle - archRadius * Math.cos(Math.PI * i / (street ? 20 : 10)));
      }
      const skirt = xs.filter(x => x >= start && x <= end).sort((a, b) => a - b);
      panel(red, [...skirt.map((x): [number, number] => [x, lowerAt(x)]), [end, 1.10], [start, 1.10]], .056, edge - side * .016);
      box(ivory, start, end, 1.10, sill, .056, edge - side * .016);
      const window = new THREE.PlaneGeometry(end - start, top - sill).rotateY(side < 0 ? Math.PI : 0);
      window.userData.cabWindow = street;
      add(window, glass, (start + end) / 2, (top + sill) / 2, edge);
      box(seal, start, end, sill - .015, sill + .045, .067, edge - side * .017);
      box(seal, start, end, top - .085, top + .018, .067, edge - side * .017);
      const bays = Math.max(1, Math.round((end - start) / 1.56));
      for (let i = 0; i <= bays; i++) {
        const x = start + (end - start) * i / bays;
        box(seal, x - .039, x + .039, sill, top, .055, edge);
        if (street && i > 0 && i < bays && lowerAt(x) < .41) {
          box('#86373c', x - .007, x + .007, .40, 1.095, .012, face);
          box('#b1b2ac', x - .007, x + .007, 1.10, sill - .015, .012, face);
        }
        if (street && i < bays && (i % 2 === 0 || end - start < 2)) {
          box(seal, x, x + (end - start) / bays, top - .32, top - .285, .031, edge);
        }
      }
      start = end + 1.26;
    }
    if (!bonnet) box(red, rear, front, roof - .11, roof - .045, .04, edge);
    for (const axle of axles) {
      if (street && !(bonnet && axle > 0)) {
        const arch = new THREE.RingGeometry(archRadius - .025, archRadius, 24, 1, 0, Math.PI);
        if (side < 0) arch.rotateY(Math.PI);
        add(arch, bumper, axle, radius, face + side * .004);
      }
      const marker = axle + (axle > 0 ? -.74 : .74);
      if (side < 0 || doors.every(d => Math.abs(d - marker) > .7)) {
        box('#e9a340', marker - .05, marker + .05, .60, .655, .024, face);
      }
    }
    if (street && !small) {
      const arm: Point3 = [front - .19, top - .04, edge], tip: Point3 = [front + .31, top - .13, edge + side * .29];
      add(strut(arm, tip, .028), seal, 0, 0, 0);
      rounded(seal, tip[0] - .065, tip[0] + .075, tip[1] - .35, tip[1] + .018, .161, .04, .024, tip[2]);
      box('#9caeaf', tip[0] - .068, tip[0] - .061, tip[1] - .306, tip[1] - .046, .118, tip[2]);
    }
  }
  for (const d of doors) entrance(b, d, z, top, street);
  box(seal, sideBoardX - (small ? .69 : 1.02), sideBoardX + (small ? .69 : 1.02), sideBoardY - .15, sideBoardY + .152, .034, z + .016);
  if (street) {
    saloon(b, rear, bonnet ? miniCab.driverX + .66 : front, W, top, doors, axles);
    if (small) {
      for (const side of [-1, 1]) {
        const edge = side*(z+.014);
        box('#dcdcd7', rear+.087, rear+.914, .556, 1.024, .023, edge);
        box('#535656', rear+.341, rear+.513, .664, .702, .041, edge);
      }
    } else {
      // Engine air intake on the offside just behind the rear axle.
      box('#484e50', rear + .07, rear + .94, .65, 1.068, .034, -z - .008);
      for (let i = 0; i < 6; i++) box('#8c8280', rear + .09, rear + .92, .68 + i * .066, .706 + i * .066, .021, -z - .024);
    }
    add(letteringGeometry(['PID'], .020), '#ac2734', doors[0] - .87, 1.149, z + .022);
    const accessible = doors[1] + .85;
    // The boarding symbol sits on fixed bodywork beside the accessible entrance.
    box('#286192', accessible - .103, accessible + .103, 1.11, 1.316, .018, z + .018);
    const badgeZ = z + .030;
    add(new THREE.CircleGeometry(.021, 10), ivory, accessible - .007, 1.278, badgeZ);
    add(new THREE.RingGeometry(.041, .052, 16, 1, 1.6, 4.38), ivory, accessible - .016, 1.187, badgeZ);
    for (const [dx, dy, ex, ey] of [[-.008, .044, .002, -.006], [.002, -.006, .04, -.006], [.04, -.006, .068, -.055]]) {
      add(strut([accessible + dx, 1.21 + dy, badgeZ], [accessible + ex, 1.21 + ey, badgeZ], .008, 6), ivory, 0, 0, 0);
    }
    for (const d of doors) {
      box(seal, d - .707, d - .648, 1.072, 1.146, .021, z + .022);
      add(new THREE.CircleGeometry(.020, 10), '#b6ca58', d - .678, 1.111, z + .035);
    }
  }
  for (const axle of axles) {
    if (street) steelWheel(b, axle, W, axle < 0, radius);
    else b.wheel(axle, W);
  }
  return b.done();
}

// Revolved cross-sections give the tyre a shoulder and the pressed rim a
// recessed dish. The driven rear axle has twin tyres and a projecting hub.
function steelWheel({ add }: VehicleBuilder, axle: number, W: number, rear: boolean, radius: number) {
  const scale = 2 * radius;
  for (const side of [-1, 1]) {
    const face = side * (W / 2 - .046);
    const turn = (profile: [number, number][], colour: string, offset = 0) => {
      const g = new THREE.LatheGeometry(profile.map(([r, depth]) => new THREE.Vector2(r * scale, depth * scale)), radius < .5 ? 20 : 24);
      add(g.rotateX(side * Math.PI / 2), colour, axle, radius, face + side * offset * scale);
    };
    const tyre: [number, number][] = [[.295, -.26], [.443, -.26], [.487, -.237], [.50, -.195],
      [.50, -.071], [.492, -.038], [.466, -.010], [.412, .003], [.337, .007], [.295, -.002]];
    turn(tyre, '#26292a');
    if (rear) turn(tyre, '#26292a', -.285);
    turn([[.318, -.014], [.317, .010], [.299, .023], [.278, .020], [.262, -.014],
      [.225, -.056], [.17, -.066], [.119, -.039], [.11, -.018]], '#acafa9');
    turn([[.12, -.055], [.12, -.014], [.10, rear ? .081 : .013], [0, rear ? .09 : .02]], '#747b7b');
    for (let i = 0; i < 10; i++) {
      const a = i * Math.PI / 5;
      const disc = (radius: number, orbit: number, angle: number, depth: number, tint: string) => {
        const g = new THREE.CircleGeometry(radius * scale, 6);
        if (side < 0) g.rotateY(Math.PI);
        add(g, tint, axle + scale * orbit * Math.cos(angle), .5 * scale + scale * orbit * Math.sin(angle), face + side * depth * scale);
      };
      disc(.033, .214, a, -.042, '#353a3c');
      disc(.0155, .146, a + .31, -.034, '#d0cec3');
    }
  }
}

function saloon(b: VehicleBuilder, rear: number, front: number, W: number, top: number, doors: number[], axles: number[]) {
  const { box, add, panel } = b, railHeight = top - .13;
  // Raised engine compartment and wheel boxes under the seats. The aisle and
  // the standing space opposite the middle entrance stay at boarding height.
  box('#696963', rear, rear + .87, .44, 1.23, W - .15);
  for (const side of [-1, 1]) {
    const inside = side * (W / 2 - .43);
    for (const axle of axles) {
      const cover: [number, number][] = [[axle - .57, .44], [axle + .57, .44], [axle + .57, .85],
        [axle + .34, 1.11], [axle - .34, 1.11], [axle - .57, .85]];
      panel('#696963', cover, .44, side * (W / 2 - .39));
    }
    box(rail, rear + .36, front - 1.16, railHeight, railHeight + .035, .035, inside - side * .22);
    for (let x = rear + .46; x < front - 1.32; x += .88) {
      if (side > 0 && doors.some(d => Math.abs(x - d) < .91)) continue;
      if (side < 0 && Math.abs(x - doors[1]) < .80) continue;
      const overWheel = axles.some(a => Math.abs(a - x) < .78);
      const y = x < rear + 1 ? 1.24 : overWheel ? 1.13 : .91;
      const outer = side * (W / 2 - .315);
      const paired = W > 2.4 && (side < 0 || x < axles[0] + .7);
      for (const seatZ of paired ? [outer, outer - side * .47] : [outer]) {
        box('#757979', x - .10, x + .04, .44, y, .09, seatZ);
        // The plastic shell curves up behind the separate upholstered pad.
        panel('#b9b8ac', [[x + .235, y], [x + .24, y + .058], [x - .13, y + .07],
          [x - .21, y + .50], [x - .29, y + .53], [x - .26, y + .14], [x - .19, y]], .455, seatZ);
        box('#973f49', x - .16, x + .213, y + .053, y + .093, .40, seatZ);
        add(new THREE.BoxGeometry(.047, .36, .40).rotateZ(.15), '#973f49', x - .177, y + .275, seatZ);
      }
    }
    for (const x of [rear + 1.08, ...doors.map(d => d + .69)]) {
      const pole = inside - side * .22;
      add(strut([x, .44, pole], [x, railHeight, pole], .021), rail, 0, 0, 0);
    }
  }
  // A glazed partition behind the driver and a fare validator facing the entrance.
  const partition = front - 1.12;
  box('#696e6d', partition - .04, partition + .04, .44, 1.22, W * .41, -W * .252);
  const outer = -W * .455, aisle = -W * .049;
  add(pane([partition, 1.22, outer], [partition, 2.12, outer],
    [partition, 2.12, aisle], [partition, 1.22, aisle]), glass, 0, 0, 0);
  box(seal, partition - .026, partition + .026, 2.11, 2.15, aisle - outer, (aisle + outer) / 2);
  const readerX = doors[0] - .69, readerZ = W / 2 - .45;
  add(strut([readerX, .444, readerZ], [readerX, railHeight, readerZ], .023), rail, 0, 0, 0);
  b.rounded('#d9ad39', readerX - .086, readerX + .086, 1.14, 1.40, .126, .042, .025, readerZ);
  box('#384347', readerX - .064, readerX + .064, 1.21, 1.36, .012, readerZ + .064);
  box('#809c9a', readerX - .045, readerX + .045, 1.271, 1.335, .012, readerZ + .071);
  drivingPosition(b, front - .66, .99, -W * .25, front + .24, top);
  const consoleX = front - .25;
  box('#45494a', consoleX - .12, consoleX + .23, .46, 1.31, .30, -.13);
  add(new THREE.BoxGeometry(.16, .14, .23).rotateZ(-.23), '#5c6060', consoleX + .03, 1.36, -.13);
}
