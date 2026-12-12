import * as THREE from 'three';
import { fleetPlate } from './vehicleLettering.ts';
import { strut, TAIL_LAMP, type VehicleBuilder } from './commercialGeometry.ts';

const rubber = '#232527', shadow = '#34383a', steel = '#929998', alloy = '#bbbdb8';
type Pair = [number, number];

// Small fittings sit on the side or rear face. A flat reflective strip
// has no visible end caps or back and needs only two triangles.
export function sideStrip(add: VehicleBuilder['add'], colour: string, a: number, b: number, lo: number, hi: number, z: number) {
  const panel = new THREE.PlaneGeometry(b - a, hi - lo);
  if (z < 0) panel.rotateY(Math.PI);
  add(panel, colour, (a + b) / 2, (lo + hi) / 2, z);
}

// A continuous shoulder and inset rim, with fewer rings on the inside twin.
// An articulated trailer has single wide tyres on its three close axles.
export function haulageAxle({ add, box }: VehicleBuilder, x: number, W: number, role: 'steer' | 'drive' | 'trailer') {
  const count = role === 'trailer' ? 16 : 20;
  const drive = role === 'drive', deep = role === 'trailer' ? .397 : .29;
  for (const k of [-1, 1]) {
    const z = k * (W / 2 - .054);
    function turn(profile: Pair[], colour: string) {
      const geo = new THREE.LatheGeometry(profile.map(([r, d]) => new THREE.Vector2(r, d)), count);
      add(geo.rotateX(k * Math.PI / 2), colour, x, .5, z);
    }
    turn([[.276, -deep], [.452, -deep], [.5, .037-deep], [.5, -.069], [.479, -.031], [.417, -.002], [.303, -.01]], rubber);
    if (drive) turn([[.26, -.606], [.475, -.606], [.5, -.568], [.5, -.348], [.471, -.316], [.289, -.316]], rubber);
    turn([[.313, -.014], [.305, .007], [.278, .009], [.246, drive ? -.067 : -.038],
      [.176, drive ? -.096 : -.067], [.119, -.017]], alloy);
    turn([[.119, -.043], [.121, .003], [.094, drive ? .078 : .036], [.008, drive ? .078 : .036]], '#62696b');
    for (let i = 0; i < 10; i++) {
      const a = i * Math.PI / 5;
      const disc = (r: number, offset: number, t: number, d: number, colour: string) => {
        const g = new THREE.PlaneGeometry(2 * r, 2 * r);
        if (r > .02) {
          const p = new Float32Array(18);
          for (let j = 0; j < 6; j++) {
            p[3 * j] = r * Math.cos(j * Math.PI / 3);
            p[3 * j + 1] = r * Math.sin(j * Math.PI / 3);
          }
          g.setAttribute('position', new THREE.BufferAttribute(p, 3));
          g.setIndex([0, 1, 2, 0, 2, 3, 0, 3, 4, 0, 4, 5]);
          g.deleteAttribute('normal'); g.computeVertexNormals();
        } else g.rotateZ(t);
        if (k < 0) g.rotateY(Math.PI);
        add(g, colour, x + Math.cos(t) * offset, .5 + Math.sin(t) * offset, z + k * d);
      };
      disc(.033, .21, a, drive ? -.069 : -.038, '#35393a');
      disc(.014, .146, a + .31, -.024, '#a1aaa8');
    }
    if (role !== 'steer') {
      const edge = z - k * (drive ? .294 : .179);
      const guard = new THREE.CylinderGeometry(.554, .554, drive ? .644 : .453, 12, 1, true, -.5 * Math.PI, Math.PI);
      add(guard.rotateX(-Math.PI / 2), shadow, x, .5, edge);
      box(rubber, x - .577, x - .536, .176, .627, drive ? .612 : .426, edge);
    }
  }
}

export function cargoFittings({ add, box }: VehicleBuilder, n: number, width: number, roof: number, bodyFront: number, semi: boolean) {
  const rearStrip = (colour: string, x: number, y: number, z: number, w: number, h: number) =>
    add(new THREE.PlaneGeometry(w, h).rotateY(-Math.PI / 2), colour, x, y, z);
  const back = -n, frame = '#51575a', reflector = '#be3132';
  box(frame, back - .032, back - .02, 1.121, roof, .049);
  box(shadow, back - .045, back + .12, .677, 1.139, width - .116);
  box(steel, back - .091, back - .068, .486, .56, width - .193);
  box('#e4e6df', back - .071, back - .045, .784, .918, .532);
  box('#254e8f', back - .076, back - .071, .785, .917, .045, -.24);
  add(fleetPlate(semi ? '4A67531' : '3A75182', -1), '#22292d', back - .075, .813, .024);
  for (const k of [-1, 1]) {
    const edge = k * (width / 2 - .024);
    rearStrip(reflector, back - .039,(1.18+roof - .097)/2, k * (width/2 - .086), .042, roof-1.277);
    for (const y of [1.209, roof - .114]) rearStrip(reflector, back - .039, y + .018, k * (width * .25), width/2 - .21, .036);
    for (const z of [.027, width / 2 - .056]) {
      box(shadow, back - .041, back - .019, 1.176, roof - .053, .019, k * z);
    }
    for (const y of [1.149, roof - .079]) box(shadow, back - .041, back - .019, y, y + .02, width * .5 - .035, k * width * .25);
    for (const side of semi ? [.298, .891] : [.391]) {
      const z = k * side;
      add(strut([back - .084, 1.254, z], [back - .084, roof - .128, z], .026, 8), steel, 0, 0, 0);
      for (const y of [1.254, roof - .164]) {
        box(steel, back - .111, back - .039, y, y + .061, .113, z);
        box(shadow, back - .12, back - .042, y - .021, y, .133, z);
      }
      for (const y of [1.306, 1.981, roof - .229]) box(frame, back - .103, back - .034, y, y + .046, .098, z);
      box(frame, back - .106, back - .081, 1.526, 1.581, .305, z+k * .092);
      box(alloy, back - .112, back - .092, 1.541, 1.57, .196, z+k * .129);
    }
    for (const y of [1.48, 2.28, roof - .34]) {
      add(strut([back - .077, y - .039, k * (width * .5 - .075)], [back - .077, y + .108, k * (width * .5 - .075)], .036, 8), frame, 0, 0, 0);
      box(steel, back - .088, back - .047, y - .009, y + .076, .211, k * (width * .5 - .151));
      box(shadow, back - .092, back - .082, y + .021, y + .044, .026, k * (width * .5 - .206));
    }
    const a = k * (width/2 - .342);
    box(rubber, back - .085, back - .033, .769, 1.035, .518, a);
    box(TAIL_LAMP, back - .103, back - .08, .79, 1.011, .292, a-k * .033);
    box('#e59a32', back - .104, back - .089, .79, 1.011, .117, a+k * .179);
    box('#dce2da', back - .106, back - .091, .796, .983, .063, a-k * .21);
    box('#eb6961', back - .106, back - .101, .901, .919, .265, a-k * .025);
    for (let x = back + .197; x < bodyFront - .081; x += 1.091) {
      sideStrip(add,'#dfd69f', x, Math.min(x+1.018, bodyFront - .038), 1.136, 1.167, edge+k * .045);
      sideStrip(add,'#d49745', x, x + .091, 1.067, 1.124, edge+k * .048);
    }
    box('#b32931', back - .027, back + .065, roof - .19, roof - .119, .097, edge);
    if (!semi) {
      // Strapped tank and battery housing behind the underrun guard.
      const z = k * (width / 2 - .319);
      add(new THREE.CylinderGeometry(.278, .278, 1.318, 12).rotateZ(Math.PI / 2), '#898f8d', .296, .798, z);
      for (const x of [-.119, .714]) {
        add(new THREE.CylinderGeometry(.29, .29, .069, 12, 1, true).rotateZ(Math.PI / 2), frame, x, .798, z);
      }
      box(frame, -1.47, -.536, .574, 1.074, .527, z);
      box('#72787a', -1.42, -.591, .701, 1.012, .03, z+k * .275);
      for (const x of [-1.235, -.77]) box(shadow, x, x + .05, .631, 1.066, .042, z+k * .286);
      for (const x of [-1.763, -.462, .948, 1.727]) {
        box(frame, x, x + .064, .504, 1.126, .073, edge-k * .138);
        box(steel, x - .041, x + .102, 1.018, 1.089, .396, edge-k * .259);
      }
    }
    if (semi) {
      // Chassis prop legs and their diagonal stays under the curtain.
      box(frame, bodyFront-2.551, bodyFront-2.354, .279, 1.142, .177, k * .836);
      box(steel, bodyFront-2.621, bodyFront-2.291, .236, .307, .277, k * .836);
      add(strut([bodyFront-2.449, .503, k * .818], [bodyFront-3.298, 1.086, k * .818], .036, 5), frame, 0, 0, 0);
    }
  }
}
