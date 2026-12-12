// KT8D5.RN2P. The ends face opposite directions, so a change of cab
// also swaps the long mirror bracket and the short convex mirror.
import { panelGrid, type Parts, type Point } from './tramPanels.ts';
import type { TramLayout } from './tramStreetModel.ts';

const shadowMetal = '#747876', darkSteel = '#50534f';
const ivory = '#e9e9e3', vermilion = '#cc2626', charcoal = '#313539', black = '#191c20', alloy = '#aaadaa';
export const kt8Width = (y: number) => 1.24 - .049 * Math.max(0, y - 1.35) - .072 * Math.max(0, (y - 2.99) / .16);
export function kt8End(n: number, s: number, y: number, z: number) {
  const centre = .147 - .091 * Math.max(0, y - 1.44);
  return s * (n - centre - .048 * z * z - 1.07 * Math.max(0, Math.abs(z) - .837));
}

export function kt8Body(n: number, l: TramLayout, { add, box, rod }: Parts) {
  const patch = panelGrid(add);
  const mid = l.ends.every(e => e[0] === 'joint');
  const low = -n + (l.ends[1][0] === 'cab' ? 1.44 : 0), high = n - (l.ends[0][0] === 'cab' ? 1.44 : 0);
  box((low + high) / 2, 3.124, 0, high - low, .052, kt8Width(3.15) * 2, '#8a8e8d');
  for (const k of [-1, 1]) {
    const panel = (a: number, b: number, rows: number[], colour?: string, d = 0) => {
      if (b <= a) return;
      patch((i, j) => [(i ? k : -k) > 0 ? b : a, rows[j], k * (kt8Width(rows[j]) + d)], 1, rows.length - 1, colour);
    };
    panel(low, high, [2.623, 2.997], charcoal);
    panel(low, high, [2.997, 3.081, 3.15], ivory);
    panel(low, high, [2.991, 3.009], shadowMetal, .006);
    panel(low, high, [2.5, 2.623], charcoal);
    const base = mid ? 1.065 : 1.487;
    const openings = [...l.doors].sort((a, b) => a[0] - b[0]);
    let cursor = low;
    for (const [stop, next] of [...openings, [high, high]]) {
      const bottom = mid ? .229 : .267;
      // A shallow wheel cutout spans each axle but stops at the step wells.
      const axles = l.bogies.flatMap(x => [x - .79, x + .79]);
      const points = [cursor, stop];
      for (const x of axles) for (const d of [-.461, -.34, .34, .461]) {
        if (x + d > cursor && x + d < stop) points.push(x + d);
      }
      points.sort((a, b) => a - b);
      const sill = (i: number, row: number): Point => {
        const x = points[k > 0 ? i : points.length - 1 - i];
        const clearance = Math.min(...axles.map(a => Math.abs(a - x)));
        const y = bottom + .154 * Math.max(0, Math.min(1, (.461 - clearance) / .121));
        return [x, [y, y + .032, .692][row], k * 1.24];
      };
      patch(sill, points.length - 1, 1, charcoal);
      patch((i, j) => sill(i, j + 1), points.length - 1, 1, ivory);
      // The white line and red waist step down alongside the low-floor entrance.
      const rise = (x: number) => mid ? Math.min(1, Math.max(0, (Math.abs(x) - 1.31) / .87)) : 1;
      const cut = [cursor, ...(mid ? [-2.18, -1.31, 1.31, 2.18].filter(x => x > cursor && x < stop) : []), stop];
      for (let j = 0; j < 2; j++) patch((i, v) => {
        const x = cut[k > 0 ? i : cut.length - 1 - i];
        const heights = [.692, .84 + rise(x) * .355, .973 + rise(x) * .355];
        return [x, heights[j + v], k * 1.24];
      }, cut.length - 1, 1, j ? ivory : vermilion);
      function lining(a: number, b: number, top: number) {
        const breaks = [a, ...cut.filter(x => x > a && x < b), b];
        patch((i, j) => {
          const x = breaks[k > 0 ? i : breaks.length - 1 - i];
          const y = j ? top : .973 + rise(x) * .355;
          return [x, y, k * kt8Width(y)];
        }, breaks.length - 1, 1, charcoal);
      }
      let start = cursor;
      for (const [a, b] of l.windows) {
        if (a < cursor || b > stop) continue;
        const lo = mid ? base + Math.max(rise(a), rise(b)) * .395 : base;
        lining(start, a, 2.5);
        lining(a, b, lo);
        panel(a, b, [lo, 2.5], undefined, .009);
        panel(a, b, [lo, lo + .033], black, .018);
        panel(a, b, [2.475, 2.504], black, .017);
        for (const x of [a, b]) panel(x - .018, x + .018, [lo, 2.506], black, .016);
        panel(a, b, [2.155, 2.192], black, .021);
        panel(a, b, [2.183, 2.198], alloy, .023);
        const centre = (a + b) / 2;
        panel(centre - .02, centre + .02, [2.19, 2.498], '#787e7e', .021);
        panel(a - .074, a - .066, [.321, .696, 1.188], shadowMetal, .006);
        panel(a - .055, a - .019, [.604, .623], shadowMetal, .007);
        start = b;
      }
      lining(start, stop, 2.5);
      cursor = next;
    }
    for (const x of [low, high]) if (Math.abs(x) === n) {
      const a = x - Math.sign(x) * .073;
      panel(a - .064, a + .064, [.263, 1.35, 2.99, 3.082], '#535658', .006);
    }
    for (const x of mid ? [-1.76, 1.76] : [-3.69, .447, 3.31]) {
      box(x, 3.177, k * .346, .745, .052, .552, '#606563');
      box(x, 3.217, k * .346, .676, .042, .469, '#b8b9af');
    }
  }
  if (mid) return;
  const s = high < n ? 1 : -1;
  const inner = s * (n - 1.44);
  const point = (z: number, y: number, d = 0): Point => [kt8End(n, s, y, z) + s * d, y, z];
  const front = (rows: number[], colour?: string, start = -.837, end = .837, d = 0, steps = 8) =>
    patch((i, j) => point(-s * (start + (end - start) * i / steps), rows[j], d), steps, rows.length - 1, colour);
  front([.19, .28], charcoal);
  front([.28, .687], ivory);
  front([.687, 1.134], vermilion);
  front([1.134, 1.27], ivory);
  front([1.27, 1.44, 1.527], black);
  front([1.527, 2.648], undefined, -.774, .774);
  front([2.648, 2.998], black);
  front([2.998, 3.083, 3.15], ivory);
  patch((i, j) => {
    const z = -s * .837 * (i / 4 - 1);
    return [j ? inner : kt8End(n, s, 3.15, z), 3.15, z];
  }, 8, 1, '#8a8e8d');
  box(s * (n - .65), 3.196, 0, .529, .098, .938, '#636868');
  for (const k of [-1, 1]) {
    front([1.527, 2.648], black, k < 0 ? -.837 : .774, k < 0 ? -.774 : .837, 0, 1);
    // Flat chamfers and swept return glass, with an independent corner light.
    const wrap = (t: number, y: number, d = 0): Point => {
      const z = .837 + (kt8Width(y) - .837) * Math.min(1, t * 2);
      const x = kt8End(n, s, y, z);
      return [x + Math.max(0, t * 2 - 1) * (inner - x) + s * d, y, k * (z + d)];
    };
    const strip = (a: number, b: number, rows: number[][], colour?: string, d = 0) => {
      patch((i, j) => {
        const t = (s * k > 0 ? 1 - i : i) ? b : a;
        const [h, to] = rows[j];
        return wrap(t, h + (to - h) * Math.min(1, t * 2), d);
      }, 1, rows.length - 1, colour);
    };
    for (const a of [0, .5]) {
      strip(a, a + .5, [[.19, .267], [.28, .309]], charcoal);
      strip(a, a + .5, [[.28, .309], [.687, .692]], ivory);
      strip(a, a + .5, [[.687, .692], [1.134, 1.195]], vermilion);
      strip(a, a + .5, [[1.134, 1.195], [1.27, 1.328]], ivory);
      strip(a, a + .5, [[1.27, 1.328], [1.44, 1.44], [1.527, 1.51]], black);
      const win = [[1.527, 1.51], [2.648, 2.613], [2.931, 2.866]];
      strip(a, a + .043, win, black);
      strip(a + .043, a + .454, win, undefined);
      strip(a + .454, a + .5, win, black);
      for (const y of [1.938, 2.649]) strip(a + .04, a + .46, [[y, y], [y + .036, y + .036]], black, .008);
      strip(a, a + .5, [[2.931, 2.866], [2.998, 2.997]], black);
      strip(a, a + .5, [[2.998, 2.997], [3.083, 3.081], [3.15, 3.15]], ivory);
    }
    patch((i, j) => {
      const [x, y, z] = wrap((s * k > 0 ? 1 - i : i) / 2, 3.15);
      return [j ? inner : x, y, z];
    }, 1, 1, '#8a8e8d');
    for (let j = 0; j < 7; j++) strip(.564, .829, [[.811 + j * .043, .811 + j * .043], [.831 + j * .043, .831 + j * .043]], '#692829', .008);
    strip(.022, .145, [[.71, .71], [1.131, 1.131]], shadowMetal, .006);
    for (const [y, color] of [[.785, '#a8231c'], [.916, '#c7ccc7'], [1.052, '#d98933']] as const)
      strip(.031, .133, [[y - .055, y - .055], [y + .055, y + .055]], color, .012);
    const z = k * .616;
    const ring = (i: number, r: number, d: number) =>
      point(z - s * Math.cos(i * Math.PI / 8) * r, .921 + Math.sin(i * Math.PI / 8) * r, d);
    patch((i, j) => j ? ring(i, .103, .057) : ring(i, .125, .006), 16, 1, black);
    patch((i, j) => j ? ring(i, .085, .062) : ring(i, .104, .057), 16, 1, alloy);
    patch((i, j) => j ? ring(i, .051, .071) : ring(i, .086, .062), 16, 1, '#ccd0bc', s > 0 ? 2.1 : .22);
    rod(point(z, .921, .048), point(z, .921, .076), .055, '#e5e3d6', s > 0 ? 2.9 : .29, .046, 12);
    rod(point(k * .364, .875, 0), point(k * .364, .875, .053), .071, black);
    rod(point(k * .364, .875, .054), point(k * .364, .875, .063), .046, s > 0 ? '#bcbaa9' : '#cc2820', s > 0 ? .19 : 2);
    box(s * (n - .115), .623, k * .47, .137, .131, .756, alloy);
    box(s * (n - .068), .556, k * .47, .059, .019, .743, darkSteel);
    const returnRail = (i: number, j: number): Point => {
      const t = (s * k > 0 ? 1 - i : i);
      return [s * (n - .048 - t * .229), .553 + j * .135, k * (.841 + t * .168)];
    };
    patch(returnRail, 1, 1, alloy);
    patch((i, j) => {
      const [x, y, z] = returnRail(i, 1);
      return [x - j * s * .159, y, z];
    }, 1, 1, '#c5c6bf');
    rod([s * (n - .058), .632, k * .59], [s * (n - .031), .632, k * .59], .049, '#a92624');
    if (k === s) {
      const arm: Point[] = [[n - .245, 3.126, .529],[n - .231, 3.206, .706],[n - .16, 3.206, 1.259],[n - .113, 3.064, 1.407],[n - .103, 2.733, 1.438]];
      for (let i = 1; i < arm.length; i++) {
        const place = ([x, y, z]: Point): Point => [s * x, y, s * z];
        rod(place(arm[i - 1]), place(arm[i]), .022, black);
      }
      box(s * (n - .104), 2.589, s * 1.438, .091, .366, .149, black);
      box(s * (n - .152), 2.589, s * 1.438, .009, .314, .129, '#adbfc0');
    } else {
      rod(wrap(.449, 1.578), [s * (n - .46), 1.651, k * 1.298], .02, black);
      box(s * (n - .46), 1.702, k * 1.299, .085, .172, .102, black);
    }
  }
  // The head flares out from a vertical hinge under the two bumper halves.
  box(s * (n - .156), .443, 0, .21, .416, .27, black);
  for (const side of [-1, 1]) {
    box(s * (n - .014), .391, side * .107, .237, .155, .041, darkSteel);
    rod([s * (n - .11), .308, side * .336], [s * (n + .064), .364, side * .076], .022, shadowMetal);
  }
  rod([s * (n + .031), .286, 0], [s * (n + .031), .527, 0], .07, '#93948c', 0, .076, 8);
  box(s * (n + .161), .407, 0, .268, .113, .132, '#434744');
  rod([s * (n + .209), .407, 0], [s * (n + .348), .407, 0], .081, darkSteel, 0, .153, 8);
  rod([s * (n + .348), .407, 0], [s * (n + .356), .407, 0], .096, black, 0, .082, 8);
  box(s * (n + .304), .481, -.118, .115, .052, .114, '#7b7f75');
  box(s * (n - .023), .691, 0, .09, .169, .082, alloy);
  // Instrument pod and framed partition door at both ends.
  const contour = [[n - 1.422, 1.497], [n - 1.337, 1.681], [n - 1.092, 1.706], [n - .881, 1.588]];
  patch((i, j) => {
    const t = i / 6 - 1, [x, y] = contour[j];
    return [s * (x - t * t * .115), y - .124 * t * t, s * .927 * t];
  }, 12, 3, '#4e5556', .18);
  box(s * (n - 1.37), 1.617, -.34, .151, .124, .531, '#303537');
  box(s * (n - 1.826), 1.647, -.34, .115, .665, .419, '#404d52');
  box(s * (n - 1.826), 2.009, -.34, .137, .157, .332, '#485459');
  const wall = s * (n - 1.98);
  for (const z of [-1.019, -.275, .365, 1.067]) box(wall, 1.803, z, .074, 1.992, .055, darkSteel);
  box(wall, 2.698, .03, .109, .211, 2.172, '#555c5d');
  box(wall, 1.725, .04, .08, .066, 2.122, '#666d6e');
  box(wall, 1.378, .717, .05, 1.196, .674, '#676e70');
  patch((i, j) => [wall, 1.982 + j * .635, .39 + i * .651], 1, 1);
  box(wall + .056 * s, 1.5, .487, .083, .032, .171, alloy);
  for (const dz of [-.023, .023]) rod(point(dz, 1.387, .043), point(-s * .519 + dz, 1.986, .055), .012, black);
  rod(point(-s * .522, 1.544, .061), point(-s * .524, 2.526, .061), .019, black);
}
