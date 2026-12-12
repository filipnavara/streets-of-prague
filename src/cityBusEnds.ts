// Low-floor Prague city bus. The shallow bow at each end joins the straight
// glass sides exactly at the return, from the bumper to the destination box.
import * as THREE from 'three';
import { HEADLAMP, TAIL_LAMP, strut, type Point3, type VehicleBuilder } from './commercialGeometry.ts';
import { fleetPlate, letteringGeometry } from './vehicleLettering.ts';

const ivory = '#eeeee8', trim = '#24282c', glass = '#293a41', shadow = '#14191b', alloy = '#a5b0b1';
export function cityBusEnds({ add, box, rounded }: VehicleBuilder, L: number, W: number, red: string) {
  function sheet(colour: string, nx: number, ny: number, at: (i: number, j: number) => Point3) {
    const coords: number[] = [], indices: number[] = [];
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
      const k = coords.length / 3;
      coords.push(...at(i, j));
      if (i && j) indices.push(k-nx-2, k-nx-1, k, k-nx-2, k, k-1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(coords, 3));
    g.setIndex(indices); g.computeVertexNormals();
    g.userData.cabWindow = colour === glass;
    add(g, colour, 0, 0, 0);
  }
  const w = W / 2 - .012;
  for (const s of [1, -1]) {
    const cab = s > 0, depth = cab ? .47 : .29;
    const profile = cab ? [[.27, .101], [.36, .017], [.59, -.009], [.853, 0], [1.046, .01],
      [1.209, .033], [1.537, .043], [2.28, .101], [2.547, .136], [2.863, .136], [2.95, .258]]
      : [[.27, .094], [.363, .017], [.611, 0], [1.096, .003], [1.735, .017], [2.512, .033], [2.85, .052], [2.95, .143]];
    const face = (z: number, h: number, d = 0): Point3 => {
      const i = Math.max(1, profile.findIndex(p => p[0] >= h));
      const [lo, a] = profile[i-1], [hi, b] = profile[i];
      const inset = a + (b-a) * THREE.MathUtils.clamp((h-lo)/(hi-lo), 0, 1);
      const t = Math.abs(z/w);
      const sweep = (cab ? .063 : .018) * t * t + (depth-inset-(cab ? .063 : .018)) * Math.max(0,(t - .73)/.27)**2.4;
      // Blend the lower waist into the side at the window sill.
      const bend = THREE.MathUtils.smoothstep(t, .778, 1);
      const skirt = .111 * THREE.MathUtils.clamp((.59 - h) / .32, 0, 1);
      const rise = .191 * THREE.MathUtils.smoothstep(h, .74, .915) * (1 - THREE.MathUtils.smoothstep(h, 1.173, 1.79));
      const drop = .33 * THREE.MathUtils.smoothstep(h, 1.096, 1.69) * (1 - THREE.MathUtils.smoothstep(h, 1.703, 2.486));
      const shift = bend * (cab ? skirt + rise : -drop);
      return [s * (L-inset-sweep+d), h+shift, z];
    };
    const us = [-1, -.988, -.954, -.921, -.866, -.819, -.757, -.688, -.492, -.27, 0, .27, .492, .688, .757, .819, .866, .921, .954, .988, 1];
    const band = (ys: number[], colour: string, edge = 0, d = 0) => {
      const cols = us.length - 1 - edge * 2;
      sheet(colour, cols, ys.length-1,(i, j) => face(-s * w * us[i+edge], ys[j], d));
    };
    const insert = (rows: [number, number][], colour: string, d: number, steps = 10) =>
      sheet(colour, steps, rows.length-1,(i, j) => face(s * rows[j][1] * (1-2 * i/steps), rows[j][0], d));
    const ink = (text: string, px: number, z: number, y: number, tone: string, d: number) => {
      const g = letteringGeometry([text], px), p = g.attributes.position;
      for (let i=0;i<p.count;i++) p.setXYZ(i, ...face(z-s * p.getX(i), y+p.getY(i), d));
      g.computeVertexNormals(); add(g, tone, 0, 0, 0);
    };
    band([.27, .358], shadow);
    if (cab) {
      band([.358, .59, .854, .915], red);
      band([.915, 1.046, 1.167], ivory);
      band([1.167, 1.209, 1.315], trim);
      band([1.315, 1.537, 2.28, 2.547], glass, 2);
      band([2.547, 2.863, 2.909], trim);
      band([2.909, 2.95], ivory);
      insert([[.781, .514], [.798, .636], [.842, .682], [1.096, .793], [1.167, .889]],'#353a3f', .013);
      insert([[.836, .509], [.865, .588], [.981, .659], [1.043, .703]], shadow, .023);
      insert([[.862, .48], [.917, .561], [.978, .638]],'#4e5455', .036);
      insert([[.894, .095], [1.041, .162]], trim, .041, 4);
      add(new THREE.CylinderGeometry(.052, .053, .021, 12).rotateZ(Math.PI/2), alloy, ...face(0, .965, .052));
      ink('3566', .018, -.507, 1.048,'#f0ece4', .023);
      // The stair-stepped instrument binnacle sits behind the lower frit.
      box('#33393a', L-1.026, L - .312, 1.03, 1.275, 1.099, -.437);
      box('#454c4e', L - .823, L - .324, 1.264, 1.419, .736, -.541);
      box('#252b2b', L - .757, L - .305, 1.402, 1.456, .792, -.541);
      box('#828a86', L - .818, L - .799, 1.261, 1.372, .58, -.541);
      for (const z of [-.56, .56]) {
        add(strut(face(z, 1.224, .037), face(z * .61, 1.435, .059), .015, 6), trim, 0, 0, 0);
        add(strut(face(z - .401, 1.376, .068), face(z + .333, 1.463, .063), .017, 6), trim, 0, 0, 0);
      }
    } else {
      band([.358, .611, 1.096], red);
      band([1.096, 1.691], ivory);
      band([1.691, 1.769], trim);
      band([1.769, 2.493], glass, 3);
      band([2.493, 2.812], trim);
      band([2.812, 2.95], ivory);
      // Rear power pack louvres, framed by the main access door.
      insert([[.801, .754], [.834, .849], [1.411, .851], [1.454, .796]],'#545b60', .019);
      insert([[.849, .813], [1.404, .811]],'#272f33', .026);
      for (let i = 0; i < 8; i++) {
        const y=.876 + .067 * i;
        sheet('#899192', 6, 2,(i, j) => face(s * .802 * (1-i/3), y+[0, .021, .036][j], [.037, .061, .049][j]));
      }
      insert([[1.517, .123], [1.549, .123]], trim, .016, 2);
      ink('3566', .018, -.565, 1.51, trim, .014);
      ink('PID', .015, .643, 1.513,'#a32a39', .017);
      box(shadow, -L + .009, -L + .083, 2.477, 2.818, .714);
      insert([[2.817, .38], [2.847, .38]], TAIL_LAMP, .022, 4);
      for (const y of [.764, 1.657]) insert([[y, .879], [y + .012, .88]], trim, .012);
    }
    const centre = cab ? .483 : .586;
    box(trim, s * L - .026, s * L + .026, centre - .082, centre + .082, .574);
    box('#e9e9df', s * L - .034, s * L + .034, centre - .063, centre + .063, .526);
    box('#295696', s * L - .037, s * L + .037, centre - .063, centre + .063, .045, s * .238);
    add(fleetPlate('5A83661', s), shadow, s * (L + .039), centre - .038, -s * .022);
    for (const k of [-1, 1]) {
      const side = (a: number, b: number, ys: number[], tone: string, d: number, steps=6) =>
        sheet(tone, steps, ys.length-1,(i, j) => face(k * (a+(b-a) * (s * k > 0 ? 1-i/steps : i/steps)), ys[j], d));
      const x = s * (L-depth);
      box(trim, x - .047, x + .047, 1.349, 2.557, .067, k * (w - .019));
      if (cab) {
        side(w * .954, w, [1.315, 1.537, 2.28, 2.547], trim, .001, 2);
        side(w * .931, w * .954, [1.315, 2.547], shadow, .009, 1);
        // Long, corner-wrapped optical unit with separate projectors and
        // a low pair of white running lights below the red bumper crease.
        const lens = [[.617, .786, 1.07], [.645, .741, 1.135], [.697, .72, 1.162],
          [.829, .727, 1.142], [.874, .766, 1.123], [.889, .809, 1.082]];
        for (const [gap, d, colour] of [[0, .013, shadow], [.014, .021,'#6c787c']] as const) {
          sheet(colour, 8, lens.length-1,(i, j) => {
            const [y, a, b] = lens[j], f=k > 0 ? 1-i/8 : i/8;
            return face(k * (a+gap+f * (b-a-2 * gap)), y+gap * (j<2?1:j>3?-1:0), d);
          });
        }
        for (const [z, r] of [[.813, .077], [.975, .066], [1.073, .046]]) {
          const ring = (i: number, scale: number, d: number) => {
            const a = i * Math.PI/6;
            return face(k * z-Math.cos(a) * r * scale, .766+Math.sin(a) * r * scale, d);
          };
          sheet('#bcc4c4', 12, 1,(i, j) => j ? ring(i, .753, .043) : ring(i, 1.117, .03));
          sheet(z > 1 ? '#dfab6d' : '#495962', 12, 1,(i, j) => j ? ring(i, .457, .055) : ring(i, .758, .043));
          sheet(z > 1 ? '#e2b783' : HEADLAMP, 12, 1,(i, j) => j ? ring(i, .039, .061) : ring(i, .471, .055));
        }
        side(.676, 1.017, [.406, .522], trim, .018);
        side(1.054, w, [.354, .407],'#363b3c', .009);
        side(1.067, 1.129, [.757, .814],'#dd9941', .051, 3);
        side(.718, .914, [.439, .489], HEADLAMP, .027);
        side(.947, .996, [.438, .497],'#bdc1b6', .027, 2);
        side(.972, 1.079, [2.835, 2.869],'#dba451', .012, 3);
        // The large mirrors hang forward from a curved, braced arm.
        const arm: Point3[] = [[L - .623, 2.683, k * (w - .017)], [L - .434, 2.743, k * (w + .148)],
          [L - .152, 2.683, k * (w + .239)], [L - .094, 2.573, k * (w + .239)], [L - .105, 2.189, k * (w + .239)]];
        for (let i=1;i<arm.length;i++) add(strut(arm[i-1], arm[i], .023, 6), trim, 0, 0, 0);
        for (const [h, dy] of [[2.392, .318], [2.139, .152]]) {
          const z=k * (w + .22);
          rounded(trim, L - .19, L - .057, h-dy/2, h+dy/2, .196, .043, 0, z);
          box('#9aa6a5', L - .195, L - .19, h-dy * .42, h+dy * .42, .16, z);
        }
      } else {
        side(w * .921, w, [1.769, 2.493], trim, 0, 3);
        side(.918, 1.137, [.509, 1.636], shadow, .019);
        side(.937, 1.118, [.578, .763, .883], TAIL_LAMP, .027);
        side(.937, 1.118, [.909, 1.057],'#c7ccc7', .027);
        side(.937, 1.118, [1.089, 1.333], TAIL_LAMP, .027);
        side(.937, 1.118, [1.358, 1.53],'#e3a34c', .027);
        for (const h of [.652, .727, 1.158, 1.235]) side(.95, 1.098, [h, h + .014],'#de5658', .036, 3);
        side(.866, .881, [.764, 1.096, 1.657], trim, .017, 1);
        side(.746, .949, [2.641, 2.708], TAIL_LAMP, .012, 3);
      }
    }
  }
}
