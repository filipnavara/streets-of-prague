import * as THREE from 'three';
import { HEADLAMP, strut, type Point3, type VehicleBuilder } from './commercialGeometry.ts';
import { fleetPlate } from './vehicleLettering.ts';

interface Builder {
  setSeat(x: number, pelvis: number, z: number, roof: number): void;
  add(g: THREE.BufferGeometry, colour: string, x: number, y: number, z: number): void;
  box(colour: string, x0: number, x1: number, y0: number, y1: number, width: number, z?: number): void;
}
const brightLens = '#e8e8dd';
const rubber = '#303232', upholstery = '#545962', glass = '#25343e', metal = '#929799';

export function drivingPosition({ add, box, setSeat }: Builder, x: number, y: number, z: number, front: number, roof: number) {
  setSeat(x, y + .10, z, roof);
  box('#343738', x - .25, x + .22, y - .23, y, .42, z);
  box(upholstery, x - .26, x + .22, y, y + .10, .47, z);
  add(new THREE.BoxGeometry(.11, .53, .46).rotateZ(.12), upholstery, x - .24, y + .30, z);
  box(upholstery, x - .32, x - .19, y + .54, y + .70, .29, z);
  const hub: Point3 = [x + .4, y + .37, z];
  add(strut([x + .62, y + .14, z], hub, .045), rubber, 0, 0, 0);
  const wheel = new THREE.TorusGeometry(.18, .018, 7, 28).rotateY(Math.PI / 2).rotateZ(-.60);
  add(wheel, rubber, ...hub);
  for (const side of [-1, 1]) add(strut(hub, [hub[0], hub[1], z + side * .17], .014), rubber, 0, 0, 0);
  box(rubber, x + .56, front, y + .14, y + .27, .77, z);
  add(new THREE.BoxGeometry(.075, .16, .39).rotateZ(-.27), '#464a4b', x + .57, y + .31, z);
  for (const side of [-1, 1]) {
    add(new THREE.CircleGeometry(.054, 16).rotateY(-Math.PI / 2), '#1a2023', x + .51, y + .31, z + side * .083);
  }
}

// Broad, low-entry municipal cab. The kerb door reaches down to the
// step ahead of the front wheel. The left door has a higher sill.
export function dustcartCab(b: VehicleBuilder, back: number, nose: number, width: number, axle: number, paint: string) {
  const { add, box, rounded } = b, w = width / 2 - .042;
  const black = '#202527', bead = '#656d70', silver = '#bbbfbf';
  const face = (z: number, y: number, d = 0): Point3 => {
    const t = Math.abs(z) / w;
    const curve = .06 * t * t + .255 * Math.max(0, (t - .778) / .222) ** 2;
    const setback = Math.max(0, y - 1.116) * .092 + Math.max(0, .66 - y) * .143;
    return [nose - setback - curve + d, y, z];
  };
  function sheet(colour: string, rows: number[], xz: (i: number, y: number) => Point3, n: number) {
    const pos: number[] = [], idx: number[] = [];
    for (let j = 0; j < rows.length; j++) for (let i = 0; i <= n; i++) {
      const k = pos.length / 3;
      pos.push(...xz(i, rows[j]));
      if (j && i) idx.push(k-n-2, k-n-1, k, k-n-2, k, k-1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
    g.setIndex(idx); g.computeVertexNormals();
    g.userData.cabWindow = colour === glass;
    add(g, colour, 0, 0, 0);
  }
  const span = [-1, -.989, -.965, -.93, -.888, -.834, -.77, -.59, -.32, 0, .32, .59, .77, .834, .888, .93, .965, .989, 1];
  const band = (rows: number[], tone: string, d = 0, points = span) =>
    sheet(tone, rows, (i, y) => face(-points[i] * w, y, d), points.length - 1);
  band([.294, .362], black);
  band([.362, .421, .66, .775], '#515858');
  band([.775, .834, 1.116, 1.238], paint);
  band([1.238, 1.349], black);
  band([1.349, 2.612], glass, 0, span.slice(3, -3));
  band([2.612, 2.698], black);
  band([2.698, 2.784], paint);
  band([2.557, 2.613], rubber, .031);
  rounded(paint, back, nose - .145, 2.726, 2.86, width - .075, [.231, .125], .057);
  rounded('#535756', back + .549, back + 1.286, 2.855, 2.897, .798, .093);
  box(paint, back, back + .085, .588, 2.769, 2 * w);
  box('#5a6062', back + .079, back + .096, 1.176, 2.704, 2 * w - .133);
  box('#41494b', back, nose - .329, 1.096, 1.203, 2 * w - .086);
  box('#34383a', nose - .507, nose - .192, 1.211, 1.391, width - .425);
  drivingPosition(b, nose - .997, 1.324, -.576, nose - .175, 2.602);
  for (const z of [.124, .637]) {
    box(upholstery, nose - 1.332, nose - .861, 1.32, 1.448, .438, z);
    add(new THREE.BoxGeometry(.111, .58, .452).rotateZ(.127), upholstery, nose - 1.278, 1.688, z);
    box('#34393d', nose - 1.395, nose - 1.286, 1.965, 2.111, .268, z);
  }
  // Three horizontal grille blades run into tapered orange corner panels.
  const inset = (tone: string, y: number, h: number, lo: number, hi: number, d: number) =>
    sheet(tone, [y, y+h], (i, v) => face((1-i/4) * (v===y ? lo : hi), v, d), 8);
  inset(black, .835, .353, .628, .756, .012);
  for (let j = 0; j < 3; j++) {
    const y = .887 + j * .112, half = .614 + j * .041;
    inset(bead, y, .039, half, half + .011, .026);
    inset(silver, y + .029, .012, half, half + .012, .032);
  }
  inset(black, .411, .291, .52, .634, .018);
  inset('#c2c4bd', .747, .031, .669, .73, .024);
  add(new THREE.CylinderGeometry(.112, .112, .036, 16).rotateZ(Math.PI / 2), black, nose + .052, 1.016, 0);
  add(new THREE.RingGeometry(.072, .086, 16).rotateY(Math.PI/2), silver, nose + .073, 1.016, 0);
  box(black, nose + .011, nose + .053, .461, .628, .576);
  box('#efece4', nose + .053, nose + .061, .483, .609, .526);
  box('#304980', nose + .061, nose + .065, .483, .609, .049, .239);
  add(fleetPlate('6A42871', 1), black, nose + .064, .505, -.019);
  for (const k of [-1, 1]) {
    const edge = k * w, boarding = k > 0;
    const side = (a: number, end: number, lo: number, hi: number, tone: string, d = 0) => {
      sheet(tone, [lo, hi],(i, y) => {
        const far = end === nose ? face(edge, y)[0] : end;
        return [(i ? k : -k) > 0 ? far : a, y, edge + k * d];
      }, 1);
    };
    band([1.349, 2.612], paint, 0, boarding ? span.slice(-4) : span.slice(0, 4));
    band([1.349, 2.612], black, .006, boarding ? [.907, .938] : [-.938, -.907]);
    const arch = (i: number, r: number, d: number): Point3 => {
      const t = Math.PI * (boarding ? 14-i : i) / 14;
      return [axle + r * Math.cos(t), .5 + r * Math.sin(t), edge + k * d];
    };
    sheet(paint, [0, 1], (i, row) => {
      const [x, y, z] = arch(i, .603, 0);
      return [x, row ? 1.202 : y, z];
    }, 14);
    sheet('#464b4b', [0, 1],(i, j) => arch(i, j ? .611 : .548, j ? .003 : .048), 14);
    sheet(black, [0, 1],(i, j) => arch(i, .549, j ? .048 : -.293), 14);
    side(back, axle - .599, .477, 1.204, paint);
    side(back, nose, 2.601, 2.773, paint);
    side(back, back + .235, 1.198, 2.616, paint);
    side(back + .235, axle + .52, 1.195, 1.335, paint);
    side(back + .235, axle + .52, 1.335, 2.613, glass);
    for (const x of [back + .248, axle + .493]) side(x - .027, x + .027, 1.334, 2.608, black, .012);
    side(back + .235, axle + .52, 1.317, 1.365, black, .015);
    side(back + .235, axle + .52, 2.554, 2.616, black, .015);
    side(back + .292, back + .549, 1.213, 1.284, rubber, .013);
    side(back + .318, back + .528, 1.244, 1.265, metal, .019);
    side(back + .223, back + .234, .525, 2.59, black, .009);
    side(axle + .514, axle + .603, .472, 2.675, paint);
    sheet(black, [0, 1],(i, j) => arch(i, j ? .646 : .634, .008), 14);
    side(back + .221, axle - .579, .589, .608, black, .012);
    side(axle + .6, nose, .309, .489, rubber);
    side(axle + .6, nose, .489, 1.207, boarding ? glass : paint);
    side(axle + .6, nose, 1.207, 2.613, glass);
    side(axle + .6, axle + .647, .474, 2.661, black, .012);
    side(axle + .6, nose, 1.164, 1.235, black, .012);
    side(axle + .6, nose, 2.567, 2.644, black, .012);
    if (boarding) {
      // The glazed return follows the wheel arch down to the step.
      sheet(glass, [0, 1],(i, j) => {
        const a = i * Math.PI / 14;
        return [axle + .583 * Math.cos(a), j ? 1.166 : .5 + .621 * Math.sin(a), edge + .017];
      }, 5);
      side(axle + .234, axle + .267, 1.082, 1.292, black, .02);
      side(axle + .526, axle + .611, .506, 1.162, glass, .021);
      side(axle + .59, axle + .621, .454, 2.586, black, .025);
      side(axle + .227, nose, 1.159, 1.206, black, .025);
      side(axle + .505, nose, .447, .499, black, .026);
    }
    box(black, axle + .55, nose - .169, .321, .403, .203, edge-k * .074);
    box(metal, axle + .556, nose - .161, .391, .418, .201, edge-k * .069);
    for (let i = 0; i < 4; i++) box(rubber, axle + .579, nose - .219, .418, .423, .013, edge-k * (.014 + .039 * i));
    add(strut([axle + .687, .465, edge-k * .118], [axle + .687, 2.504, edge-k * .118], .019, 7), '#d7a93e', 0, 0, 0);
    for (const h of [1.507, 2.433]) {
      const x = face(edge, h)[0];
      add(strut([x - .132, h, edge], [x + .07, h + .022, k * (w + .193)], .025, 7), rubber, 0, 0, 0);
    }
    const x = nose - .347, z = edge+k * .186;
    add(strut([x + .048, 1.492, z], [x - .023, 2.513, z], .024, 6), rubber, 0, 0, 0);
    for (const [y, h] of [[2.124, .427], [1.776, .199]]) {
      rounded(black, x - .061, x + .055, y-h * .5, y+h * .5, .221, .042, 0, z);
      box('#9aa3a3', x - .071, x - .063, y-h * .429, y+h * .429, .184, z);
    }
    const strip = (a: number, c: number, lo: number, hi: number, d: number, tone: string) =>
      sheet(tone, [lo, hi],(i, y) => face(k * (a+(c-a) * (boarding ? 8-i : i)/8), y, d), 8);
    strip(.754, 1.107, .464, .743, .023, black);
    strip(.784, 1.075, .684, .715, .034, brightLens);
    strip(1.047, 1.099, .501, .663, .041,'#e2943e');
    for (const [z, r] of [[.85, .075], [.982, .048]]) {
      add(new THREE.CircleGeometry(r, 12).rotateY(Math.PI/2), metal, ...face(k * z, .588, .059));
      add(new THREE.CircleGeometry(r * .669, 12).rotateY(Math.PI/2), HEADLAMP, ...face(k * z, .588, .065));
    }
    strip(.836, 1.082, .854, 1.192, .014,'#e8e8da');
    for (let j = 0; j < 3; j++) sheet('#c82e27', [0, 1],(i, v) => {
      const u = (boarding ? 6-i : i)/6;
      return face(k * (.836 + .246 * u), .853+j * .112+u * .049+v * .061, .023);
    }, 6);
    add(strut(face(k * .857, 1.282, .041), face(k * .346, 1.574, .069), .014, 6), black, 0, 0, 0);
    add(strut(face(k * .114, 1.442, .059), face(k * .877, 1.724, .071), .015, 6), black, 0, 0, 0);
  }
}
