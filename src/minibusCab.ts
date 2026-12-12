// Short-bonnet low-entry midibus, based on line 194 in central Prague.
import * as THREE from 'three';
import { HEADLAMP, strut, type Point3, type VehicleBuilder } from './commercialGeometry.ts';
import { fleetPlate, letteringGeometry } from './vehicleLettering.ts';

const ivory = '#e9e7dd', blue = '#315398', trim = '#24292b', rubber = '#181e22', steel = '#8d9496';
const windowTint = '#293c45';
export const miniCab = { join: 1.751, boardX: 2.328, driverX: 2.012, wheel: .401 };

export function minibusCab(b: VehicleBuilder, L: number, W: number, red: string, axle: number) {
  const { add, box, rounded } = b;
  const w = W / 2 - .012, join = miniCab.join;
  // Height, front setback, half width, corner return. The bonnet and the
  // bonded glass meet on one ring instead of two intersecting solids.
  const stations = [
    [.281, .129, .888, .34], [.359, .026, .937, .343], [.532, 0, .977, .376],
    [.683, .026, .966, .368], [.755, .064, .949, .356], [.936, .185, .924, .339],
    [1.046, .319, .902, .329], [1.192, .657, .885, .311], [1.291, .995, .879, .279],
    [1.334, 1.038, .883, .26], [2.251, 1.536, .953, .202], [2.307, 1.565, .963, .209],
    [2.542, 1.596, .972, .208], [2.65, 1.665, .97, .193],
  ];
  const point = (z: number, y: number, d = 0): Point3 => {
    const i = Math.max(1, stations.findIndex(p => p[0] >= y));
    const a = stations[i-1], c = stations[i], t = THREE.MathUtils.clamp((y-a[0])/(c[0]-a[0]), 0, 1);
    const at = (col: number) => a[col]+(c[col]-a[col]) * t;
    const u = Math.abs(z)/at(2);
    return [L-at(1) - .047 * u * u-at(3) * Math.max(0,(u - .69)/.31)**2.4+d, y, z];
  };
  const surface = (colour: string, nx: number, ny: number, at: (i: number, j: number) => Point3) => {
    const p: number[] = [], idx: number[] = [];
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
      const v = p.length/3;
      p.push(...at(i, j));
      if (i && j) idx.push(v-nx-2, v-nx-1, v, v-nx-2, v, v-1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3));
    g.setIndex(idx); g.computeVertexNormals();
    g.userData.cabWindow = colour === windowTint;
    add(g, colour, 0, 0, 0);
  };
  const cross = [-1, -.983, -.94, -.885, -.824, -.745, -.68, -.54, -.342, 0, .342, .54, .68, .745, .824, .885, .94, .983, 1];
  function band(lo: number, hi: number, colour: string, span = cross, d = 0) {
    surface(colour, span.length-1, hi-lo,(i, j) => {
      const row = stations[j+lo];
      return point(-span[i] * row[2], row[0], d);
    });
  }
  band(0, 1, trim); band(1, 3, red); band(3, 8, ivory);
  band(8, 9, rubber); band(9, 10, windowTint, cross.slice(3, -3)); band(10, 11, rubber);
  band(11, 13, blue);
  surface(blue, cross.length-1, 1,(i, j) => {
    const p = point(-cross[i] * .97, 2.65);
    return [j ? join : p[0], p[1], p[2]];
  });
  const intake = (c: string, y: number, h: number, bottom: number, top: number, d: number) =>
    surface(c, 8, 1,(i, j) => point((1-i/4) * (j ? top : bottom), y+j * h, d));
  intake(trim, .539, .315, .361, .502, .022);
  for (const [y, r] of [[.583, .361], [.647, .39], [.719, .432], [.785, .457]]) intake('#464d51', y, .018, r, r + .012, .039);
  intake(steel, .841, .035, .512, .552, .044);
  intake(rubber, .317, .083, .392, .426, .022);
  add(new THREE.CylinderGeometry(.062, .066, .032, 14).rotateZ(Math.PI/2), steel, ...point(0, .841, .06));
  box(trim, L - .022, L + .026, .397, .551, .559);
  box('#ece9df', L + .024, L + .031, .414, .538, .527);
  box('#315798', L + .032, L + .035, .414, .538, .047, .237);
  add(fleetPlate('2A51932', 1), rubber, L + .036, .437, -.023);
  // The destination display sits inside the moulded blue roof cap.
  const board = miniCab.boardX;
  rounded(blue, join - .071, board - .021, 2.248, 2.653, 2.079, [.206, .062], .054);
  rounded(trim, board - .131, board - .004, 2.309, 2.64, 1.673, .062, .025);
  box('#44484d', L-1.583, L - .951, .731, 1.277, 1.554);
  box('#454b50', L-1.478, L-1.07, 1.215, 1.343, 1.619);
  for (const k of [-1, 1]) {
    const edge = w * k;
    band(9, 10, blue, k > 0 ? cross.slice(0, 4) : cross.slice(-4));
    const flank = (row: number): Point3 => point(k * stations[row][2], stations[row][0]);
    const wing = (i: number, from: Point3, to: Point3, count = 1): Point3 => {
      const t = k > 0 ? i/count : 1-i/count;
      return [from[0]+(to[0]-from[0]) * t, from[1]+(to[1]-from[1]) * t, from[2]+(to[2]-from[2]) * t];
    };
    const fender = (i: number, r: number, d = 0): Point3 => {
      const a = (k > 0 ? 14-i : i) * Math.PI/14;
      return [axle+Math.cos(a) * r, miniCab.wheel+Math.sin(a) * r, k * (1.042+d)];
    };
    const belt = (x: number) => w + (.924 - w) * (x - join) / (flank(5)[0] - join);
    // Closed wheel arch. The outer shoulder eases into the same belt as
    // the bonnet. Each colour has a continuous edge right to the tyre.
    const transition = (i: number, row: number): Point3 => {
      const [x, y] = fender(i, .474);
      const h = Math.max(.708, y + .032);
      const outer = 1.042 - .028 * (h-y);
      return [x, [y, h, .936][row], k * [1.042, outer, belt(x)][row]];
    };
    surface(red, 14, 1,(i, j) => transition(i, j));
    surface(ivory, 14, 1,(i, j) => transition(i, j+1));
    surface(ivory, 14, 1,(i, j) => fender(i, j ? .479 : .443, j ? 0 : .016));
    surface(trim, 14, 1,(i, j) => fender(i, .44, j ? .017 : -.337));
    const side = (a: Point3, b: Point3, c: Point3, d: Point3, colour: string) =>
      surface(colour, 1, 1,(i, j) => j ? wing(i, c, d) : wing(i, a, b));
    const lip = (x: number, y: number): Point3 => [x, y, 1.042 * k];
    const left = k > 0 ? 0 : 14, right = 14-left;
    side([join, .39, edge], transition(left, 0), [join, .708, edge], transition(left, 1), red);
    side([join, .708, edge], transition(left, 1), [join, .936, edge], transition(left, 2), ivory);
    const frontX = axle + .474;
    const edgeAt = (j: number) => [lip(frontX, .291), transition(right, 0), lip(frontX, .539),
      transition(right, 1), [frontX, .77, k * (belt(frontX) + .022)] as Point3, transition(right, 2)][j];
    surface(red, 1, 3,(i, j) => wing(i, edgeAt(j), flank(j)));
    surface(ivory, 1, 2,(i, j) => wing(i, edgeAt(j+3), flank(j+3)));
    const hip: Point3 = [join, .936, edge];
    side(hip, flank(5), [join, 1.2, edge], flank(6), ivory);
    side([join, 1.2, edge], flank(6), [join, 1.346, edge], flank(7), ivory);
    side([join, 1.346, edge], flank(7), [join, 1.419, edge], flank(8), ivory);
    side([join, 1.419, edge], flank(8), [join, 1.478, edge], flank(9), trim);
    side([join, 1.478, edge], flank(9), [join, 2.31, edge], flank(10), windowTint);
    side([join, 2.31, edge], flank(10), [join, 2.37, edge], flank(11), trim);
    side([join, 2.37, edge], flank(11), [join, 2.54, edge], flank(12), blue);
    side([join, 2.54, edge], flank(12), [join, 2.65, edge], flank(13), blue);
    box(trim, join - .015, join + .052, 1.339, 2.352, .053, edge);
    add(letteringGeometry(['1914'], .0107).rotateY(k < 0?Math.PI:0), trim, join + .212, 1.224, edge + .004 * k);
    side(flank(10), [board - .041, 2.31, .849 * k], flank(12), [board - .041, 2.517, .884 * k], blue);
    const stalk: Point3 = [L - .981, 1.436, k * 1.194];
    add(strut([L-1.212, 1.377, .927 * k], stalk, .024, 7), trim, 0, 0, 0);
    rounded('#343b40', stalk[0] - .12, stalk[0] + .03, 1.351, 1.573, .146, .039, 0, stalk[2]);
    box('#929fa4', stalk[0] - .131, stalk[0] - .122, 1.369, 1.555, .119, stalk[2]);
    add(strut(point(k * .63, 1.308, .028), point(k * .269, 1.442, .035), .012, 6), trim, 0, 0, 0);
    add(strut(point(k * .094, 1.401, .048), point(k * .651, 1.471, .049), .013, 6), trim, 0, 0, 0);
    // Rising outer tips on the two swept headlamp lenses.
    const corners = [[.694, .487, .708], [.754, .474, .795], [.907, .545, .841], [1.031, .651, .802], [1.076, .727, .774]];
    const lens = (t: number, j: number, d: number) => {
      const [y, a, b] = corners[j];
      return point(k * (a+(b-a) * t), y, d);
    };
    surface('#333c42', 7, 4,(i, j) => lens(k > 0?1-i/7:i/7, j, .016));
    surface('#596572', 7, 4,(i, j) => lens(.068 + .864 * (k > 0?1-i/7:i/7), j, .026));
    for (const [y, z, r] of [[.786, .572, .052], [.893, .707, .063]]) {
      const ring = (i: number, scale: number, d: number) => {
        const a = i * Math.PI / 6;
        return point(k * z-Math.cos(a) * r * scale, y+Math.sin(a) * r * scale, d);
      };
      surface(steel, 12, 1,(i, j) => j ? ring(i, .83, .048) : ring(i, 1.08, .031));
      surface('#c9cdcc', 12, 1,(i, j) => j ? ring(i, .443, .058) : ring(i, .842, .048));
      surface(HEADLAMP, 12, 1,(i, j) => j ? ring(i, .038, .061) : ring(i, .454, .058));
    }
    surface('#d5dadd', 4, 1,(i, j) => lens(.091 + .054 * j, k > 0 ? 4-i : i, .036));
    const fog = point(k * .661, .462, .035);
    add(new THREE.BoxGeometry(.045, .078, .164), trim, ...fog);
    add(new THREE.BoxGeometry(.018, .04, .109), steel, fog[0] + .024, .468, fog[2]);
  }
}

// A front-engined conversion has a luggage hatch and a tall rear pane
// instead of the full-size bus's radiator grille.
export function minibusTail({ add, box, rounded }: VehicleBuilder, L: number, W: number, red: string) {
  const x = -L, w = W / 2 - .012;
  const section = (y: number) => y < .39 ? .111 : y > 2.28 ? .079 : .014;
  function belt(lo: number, hi: number, colour: string, a = -1, b = 1, d = 0) {
    const coords: number[] = [], indices: number[] = [];
    for (let i = 0; i <= 18; i++) {
      const t = a+(b-a) * i/18;
      for (const y of [lo, hi]) {
        const turn = Math.max(0,(Math.abs(t) - .742)/.258)**2;
        coords.push(x+section(y)+(.29-section(y)) * turn-d, y, t * w);
      }
      const j = 2 * i;
      if (i) indices.push(j-2, j, j+1, j-2, j+1, j-1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(coords, 3));
    g.setIndex(indices); g.computeVertexNormals();
    g.userData.cabWindow = colour === windowTint;
    add(g, colour, 0, 0, 0);
  }
  belt(.278, .392, trim); belt(.392, 1.096, red); belt(1.096, 1.351, ivory);
  belt(1.351, 1.442, trim); belt(1.442, 2.209, windowTint, -.821, .821);
  belt(2.209, 2.325, trim); belt(2.325, 2.65, blue);
  belt(.731, .746,'#73242e', -.791, .791, .004);
  for (const k of [-1, 1]) {
    belt(1.442, 2.209, trim, k < 0 ? -1 : .821, k < 0 ? -.821 : 1);
    const z = k * .89;
    rounded(trim, x - .017, x + .081, .487, 1.31, .174, .047, 0, z);
    box('#b3161b', x - .025, x - .012, .571, 1.032, .128, z);
    box('#e49b45', x - .025, x - .012, 1.066, 1.215, .128, z);
    box('#cccfc3', x - .025, x - .012, .888, .966, .128, z);
    box('#852e30', x + .002, x + .027, .42, 1.333, .009, k * .756);
  }
  box(trim, x - .026, x + .022, .476, .659, .58);
  box('#f1eee1', x - .031, x - .026, .504, .631, .524);
  box('#315798', x - .033, x - .031, .504, .63, .047, -.236);
  add(fleetPlate('2A51932', -1), rubber, x - .036, .528, .022);
  add(letteringGeometry(['1914'], .016).rotateY(-Math.PI/2), trim, x + .006, 1.169, .469);
  box(trim, x - .016, x + .015, 1.164, 1.212, .188);
  add(strut([x - .009, 1.417, .157], [x - .024, 1.652, -.17], .015, 6), rubber, 0, 0, 0);
  add(strut([x - .027, 1.607, -.442], [x - .027, 1.703, .084], .015, 6), rubber, 0, 0, 0);
}
