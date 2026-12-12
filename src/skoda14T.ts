// The 14T has a narrow cab within a wider, barrel-sided articulated body.
// The sweeping shoulder runs from the windscreen down past the side light.
import { BufferGeometry, Float32BufferAttribute } from 'three';
import { panelGrid, type Parts, type Point } from './tramPanels.ts';
import type { TramLayout } from './tramStreetModel.ts';

const red = '#d02429', silver = '#bec2c5', shadow = '#797e82', seal = '#202327', dark = '#393e42';
const front: Point[] = [
  // Height, central setback, width at the outer edge of the moulded nose.
  [.15, .263, .741], [.262, .184, .822], [.528, .066, .916], [.71, .015, .945],
  [.942, 0, .963], [1.124, .006, .972], [1.316, .026, .972], [1.41, .042, .967],
  [1.92, .134, .963], [2.41, .245, .939], [2.786, .356, .911], [2.997, .446, .896],
  [3.16, .526, .87], [3.277, .641, .816], [3.35, .788, .717],
];
function sample(y: number, k: number) {
  const idx = front.findIndex(p => p[0] >= y), i = idx < 0 ? front.length - 1 : Math.max(1, idx);
  const a = front[i - 1], b = front[i], t = Math.min(1, Math.max(0, (y - a[0]) / (b[0] - a[0])));
  return a[k] + t * (b[k] - a[k]);
}
export function skoda14End(n: number, s: number, y: number, z: number) {
  const width = sample(y, 2), r = Math.abs(z) / width;
  const roll = .174 * Math.min(1, r) ** 2 + Math.max(0, r - 1) * 1.65;
  return s * (n - sample(y, 1) * (s < 0 ? .54 : 1) - roll);
}
export const skoda14Width = (y: number) => 1.23 - .068 * Math.max(0, (y - 2.45) / .9) - .159 * Math.max(0, (y - 3.08) / .27) ** 2;

export function skoda14Body(n: number, l: TramLayout, { add, box, rod }: Parts) {
  const patch = panelGrid(add);
  const cab = l.ends[0][0] === 'cab', tail = l.ends[1][0] === 'tail';
  const low = tail ? -n + .919 : -n, high = cab ? n - 1.865 : n;
  const fascia = [2.61, 2.785, 2.993, 3.08, 3.16, 3.277, 3.35];
  box((low + high) / 2, 3.318, 0, high - low, .064, 2 * skoda14Width(3.35), '#a3a7aa');
  if (l.bogies.length) {
    const x = cab ? -.6 : 0, len = n * 2 - 2.8;
    box(x, 3.455, 0, len, .229, 1.79, '#969b9e');
    for (const k of [-1, 1]) for (let j = 0; j < 8; j++) {
      box(x + (j - 3.5) * len / 8.6, 3.577, k * .49, .067, .02, .668, '#676e70');
    }
  }
  for (const k of [-1, 1]) {
    const panel = (a: number, b: number, h: number[], colour?: string, d = 0) => {
      if (b - a < .0001) return;
      patch((i, j) => [(i ? k : -k) > 0 ? b : a, h[j], k * (skoda14Width(h[j]) + d)], 1, h.length - 1, colour);
    };
    panel(low, high, fascia, silver);
    panel(low, high, [2.78, 2.799], shadow, .003);
    panel(low, high, [3.064, 3.082], '#8f9499', .004);
    const openings = k > 0 ? [...l.doors].sort((a, b) => a[0] - b[0]) : [];
    const hung = !l.bogies.length;
    const base = hung ? 1.018 : 1.279, top = hung ? 2.367 : 2.586;
    let start = low;
    for (const [stop, next] of [...openings, [high, high]]) {
      const axle = l.bogies[0];
      if (axle !== undefined && start < axle - 1.32 && stop > axle + 1.32) {
        const x = [start, axle - 1.27, axle - 1.184, axle - 1.062, axle + 1.062, axle + 1.184, axle + 1.27, stop];
        const rise = [.22, .22, .344, .394, .394, .344, .22, .22];
        const skirt = (i: number, row: number): Point => {
          const idx = k > 0 ? i : 7 - i;
          return [x[idx], [rise[idx], rise[idx] + .055, .59, base][row], k * 1.23];
        };
        patch(skirt, 7, 1, dark);
        patch((i, j) => skirt(i, j + 1), 7, 2, red);
      } else {
        panel(start, stop, [.22, .294], dark);
        panel(start, stop, [.294, .59, base], red);
      }
      panel(start, stop, [.545, .555], '#972323', .004);
      panel(start, stop, [top, 2.61], hung ? red : silver);
      const count = Math.max(1, Math.round((stop - start) / 1.31));
      const glass = k > 0 ? l.windows : Array.from({ length: count }, (_, i) =>
        [start + .129 + (stop - start) * i / count, start - .129 + (stop - start) * (i + 1) / count]);
      let cursor = start;
      for (const [a, end] of glass) {
        if (a < start || end > stop) continue;
        const b = cab ? Math.min(end, high - .374) : end;
        const frame = hung ? red : silver;
        panel(cursor, a, [base, 2.28, top], frame);
        panel(a, b, [base, 2.28, top]);
        panel(a - .014, a + .031, [base, 2.28, top], seal, .006);
        panel(b - .031, b + .014, [base, 2.28, top], seal, .006);
        panel(a, b, [base - .011, base + .031], seal, .005);
        panel(a, b, [top - .027, top + .011], seal, .005);
        if (!hung) {
          panel(a, b, [2.198, 2.243], seal, .008);
          panel((a + b) / 2 - .017, (a + b) / 2 + .017, [2.23, top], seal, .008);
        }
        panel(a - .076, a - .069, [.31, base - .023], '#912022', .005);
        cursor = b;
      }
      panel(cursor, stop, [base, 2.28, top], hung ? red : silver);
      panel(stop, next, [l.doorTop, 2.61], red);
      start = next;
    }
    for (const a of [low, high]) if (Math.abs(a) === n) {
      const x = a - .066 * Math.sign(a);
      panel(x - .041, x + .041, [.223, 1.26, ...fascia], '#55575a', .004);
      box(x, 1.694, k * 1.145, .109, 2.954, .138, '#626364');
    }
    if (cab) {
      panel(high - .298, high, [.294, .59, 1.279, 2.28, 2.61], silver, .007);
      panel(high - .304, high - .294, [.294, 2.61], shadow, .009);
      panel(high - .298, high, [.803, .814], dark, .013);
    }
  }
  if (!cab && !tail) return;
  const s = cab ? 1 : -1, edge = cab ? high : low;
  const face = (z: number, y: number, d = 0): Point => [skoda14End(n, s, y, z) + s * d, y, z];
  const across = (h: number[], color?: string, a = -1, b = 1, d = 0, count = 14) =>
    patch((i, j) => face(-s * sample(h[j], 2) * (a + i * (b - a) / count), h[j], d), count, h.length - 1, color);
  const sill = cab ? 1.41 : 1.572;
  across([.15, .262], dark);
  across([.262, .528, .71, .942, 1.124, 1.316, sill], silver);
  across([.515, .537], dark, -1, 1, .007);
  across([.699, .724], dark, -1, 1, .009);
  across([1.303, 1.316], shadow, -1, 1, .008);
  across([sill, sill + .065], seal);
  across([sill + .065, 1.92, 2.41, 2.676], undefined, -.918, .918);
  across([2.676, 2.786, 2.997], seal);
  across([2.997, 3.16, 3.277, 3.35], silver);
  patch((i, j) => {
    const z = -s * (i / 7 - 1) * sample(3.35, 2);
    return [j ? edge : skoda14End(n, s, 3.35, z), 3.35, z];
  }, 14, 1, '#a3a7aa');
  for (const k of [-1, 1]) {
    const handed = (i: number, steps: number) => s * k > 0 ? steps - i : i;
    const flank = (t: number, y: number, d = 0): Point => {
      const z = sample(y, 2), x = skoda14End(n, s, y, z);
      const curl = 1 - (1 - t) ** (cab ? 3.68 : 2.13);
      return [x + (edge - x) * t, y, k * (z + (skoda14Width(y) - z) * curl + d)];
    };
    const strip = (a: number, b: number, lines: number[][], color?: string, d = 0, steps = 6) => {
      patch((i, j) => {
        const t = a + (b - a) * handed(i, steps) / steps, [from, to] = lines[j];
        return flank(t, from + t * (to - from), d);
      }, steps, lines.length - 1, color);
    };
    const hip = cab ? .812 : 1.13;
    strip(0, 1, [[.15, .22], [.262, .294]], dark);
    strip(0, 1, [[.262, .294], [.528, .517], [.71, .616], [1.124, .725], [1.316, hip], [sill, 1.186]], silver);
    strip(0, 1, [[1.301, hip - .012], [1.316, hip]], dark, .013);
    const rows = [[sill, 1.186], [1.92, 1.834], [2.41, 2.306], [2.997, 2.53]];
    if (cab) {
      strip(0, .098, rows, silver, 0, 2);
      strip(.098, .165, rows, seal, 0, 2);
      strip(.165, .803, rows, undefined, 0, 6);
      strip(.803, .845, rows, seal, 0, 1);
      strip(.845, 1, rows, silver, 0, 2);
      strip(.096, .846, [[sill, 1.183], [sill + .042, 1.224]], seal, .011);
      strip(.096, .846, [[2.952, 2.482], [2.997, 2.53]], seal, .011);
      strip(.55, .848, [[1.312, .899], [1.521, 1.116]], dark, .021, 3);
      strip(.565, .835, [[1.334, .916], [1.503, 1.1]], silver, .027, 3);
    } else strip(0, 1, rows, silver);
    strip(0, 1, [[2.997, 2.53], [3.16, 2.993], [3.277, 3.16], [3.35, 3.35]], silver);
    // The aft edge of each roof corner ends at a single point.
    const cap = new BufferGeometry();
    cap.setAttribute('position', new Float32BufferAttribute([
      edge, 3.35, k * sample(3.35, 2), ...Array.from({ length: 7 }, (_, i) => flank(handed(i, 6) / 6, 3.35)).flat(),
    ], 3));
    cap.setIndex(Array.from({ length: 6 }, (_, i) => [0, i + 1, i + 2]).flat());
    cap.computeVertexNormals(); add(cap, '#a3a7aa');
    across([sill + .065, 1.92, 2.41, 2.676], seal, k < 0 ? -1 : .918, k < 0 ? -.918 : 1, 0, 2);
    // A slim vertical casting holds three separate circular optics.
    const inset = (a: number, b: number, y: number[], shade: string, d: number) =>
      patch((i, j) => face(k * (a + handed(i, 3) * (b - a) / 3), y[j], d), 3, y.length - 1, shade);
    inset(.654, .94, [.725, .942, 1.124, 1.234], '#565d60', .01);
    inset(.67, .928, [.737, .942, 1.124, 1.22], '#adb2b4', .016);
    for (const [y, r] of [[.435, .044], [.821, .061], [.975, .071], [1.124, .06]]) {
      const p = (i: number, rad: number, d: number) => {
        const angle = Math.PI * i / 6;
        return face(k * .79 - s * Math.cos(angle) * r * rad, y + Math.sin(angle) * r * rad, d);
      };
      patch((i, j) => j ? p(i, 1, .034) : p(i, 1.22, .022), 12, 1, dark);
      patch((i, j) => j ? p(i, .70, .041) : p(i, 1, .034), 12, 1, '#8e9190');
      const tint = !cab ? '#bf2527' : y > 1 ? '#d49153' : '#dbdfd5';
      patch((i, j) => j ? p(i, .438, .051) : p(i, .735, .041), 12, 1, tint, y === .975 ? 2.56 : cab ? .21 : 1.65);
      rod(face(.79 * k, y, .04), face(.79 * k, y, .055), r * .476, tint, y === .975 ? 2.82 : cab ? .41 : 2.16, r * .369, 8);
    }
    inset(.666, .675, [.266, .528, .71], dark, .009);
    if (cab) {
      const z = k * 1.417;
      if (k > 0) {
        // The kerb mirror hangs from a long asymmetric roof arm.
        const arm: Point[] = [[n - .96, 3.319, .598], [n - .711, 3.406, .798], [n - .585, 3.39, 1.087],
          [n - .465, 3.24, 1.313], [n - .377, 3.007, 1.384], [n - .36, 2.567, z]];
        for (let i = 1; i < arm.length; i++) rod(arm[i - 1], arm[i], .036, seal, 0, .033, 6);
      } else rod(flank(.385, 1.753), [n - .443, 1.838, z], .037, seal);
      const y = k > 0 ? 2.406 : 1.954, x = n - (k > 0 ? .36 : .443);
      box(x, y, z, .116, .35, .156, seal);
      box(x - .06, y, z, .01, .309, .132, '#a1aaa8');
    }
  }
  if (cab) {
    rod(face(0, 1.124, .008), face(0, 1.124, .021), .082, dark, 0, .079, 16);
    rod(face(0, 1.124, .022), face(0, 1.124, .028), .047, silver, 0, .047, 12);
    for (const dz of [-.023, .023]) rod(face(dz, 1.397, .041), face(-.612 + dz, 1.982, .079), .014, seal);
    rod(face(-.611, 1.491, .064), face(-.606, 2.518, .074), .018, seal);
  }
}
