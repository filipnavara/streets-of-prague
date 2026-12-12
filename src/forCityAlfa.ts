// Prague 15T4. The wraparound screen, yellow reveal and three separate
// reflector wells follow one swept cab profile. All distances in metres.
import { panelGrid, type Parts, type Point } from './tramPanels.ts';
import type { TramLayout } from './tramStreetModel.ts';

const red = '#d52a28', white = '#ededea', yellow = '#f2b32c', ink = '#202327', seal = '#101419';
const silver = '#a4a8a9', dark = '#45484b';
const outline: Point[] = [
  // Height, centre setback, extra setback at the side of the cab.
  [.15, .197, .514], [.262, .142, .478], [.298, .129, .463],
  [.57, .025, .484], [.724, .005, .488], [.875, 0, .492],
  [1.052, .017, .485], [1.124, .082, .455], [1.32, .102, .466],
  [1.78, .152, .491], [2.28, .248, .522], [2.76, .406, .543],
  [3.084, .552, .567], [3.264, .674, .554], [3.363, .784, .502], [3.42, .945, .416],
];
export const alfaWidth = (y: number) => 1.23 - .145 * Math.max(0, (y - 3.08) / .34) ** 2;
export function alfaEnd(n: number, s: number, y: number, z: number) {
  const idx = outline.findIndex(row => row[0] >= y), b = idx < 0 ? outline.length - 1 : Math.max(1, idx);
  const a = outline[b - 1], h = outline[b], v = Math.max(0, Math.min(1, (y - a[0]) / (h[0] - a[0])));
  const recess = a[1] + (h[1] - a[1]) * v, side = a[2] + (h[2] - a[2]) * v;
  const f = Math.min(1, Math.abs(z) / alfaWidth(y)), curve = f * f * (.65 + .35 * f * f);
  return s * (n - recess * (s > 0 ? 1 : .59) - side * curve * (s > 0 ? 1 : .79));
}

export function forCityAlfa(n: number, l: TramLayout, { add, box, rod }: Parts) {
  const patch = panelGrid(add);
  const cab = l.ends[0][0] === 'cab', tail = l.ends[1][0] === 'tail';
  const low = tail ? -n + 1.15 : -n, high = cab ? n - 1.76 : n;
  const roof = [3.08, 3.264, 3.363, 3.42];
  // Keep the entire bogie below the saloon floor. Closed axle ends at
  // y=.365 leave clearance for the low boarding platform over the wheels.
  box(0, .279, 0, n * 2 - 1.28, .179, 2.084, '#292d30');
  for (const x of l.bogies) {
    box(x, .247, 0, 1.974, .217, 1.853, '#393e3f');
    for (const k of [-1, 1]) for (const dx of [-.79, .79]) {
      const axle = x + dx;
      const wheel = (i: number, r: number, out: number): Point => {
        const a = i * Math.PI / 10;
        return [axle + k * Math.cos(a) * r, .293 - Math.sin(a) * r, k * (.746 + out)];
      };
      patch((i, j) => wheel(10 - i, .29, j ? .069 : -.069), 10, 1, '#636868');
      patch((i, j) => wheel(10 - i, j ? .213 : .29, j ? .079 : .069), 10, 1, '#888981');
      patch((i, j) => wheel(10 - i, j ? .088 : .213, j ? .084 : .079), 10, 1, '#414548');
      box(axle, .256, k * .899, .293, .189, .162, '#545758');
      box(axle, .238, k * .988, .143, .106, .036, '#767971');
    }
  }
  if (l.joint) {
    const gap = l.joint, mid = -n - gap / 2;
    box(mid, 1.737, 0, gap + .25, 2.83, 2.05, '#292c2d');
    for (const side of [-1, 1]) {
      // Continuous concertina with alternating deep valleys and narrow ridges.
      patch((i, j) => [-n + .14 - (side > 0 ? 14 - i : i) * (gap + .28) / 14,
        j ? 3.202 : .337, side * (i % 2 ? 1.174 : 1.049)], 14, 1, '#575a5b');
      for (let i = 0; i < 7; i++) {
        const x = -n + .14 - (i + .5) * (gap + .28) / 7;
        box(x, 1.766, side * 1.172, .015, 2.871, .017, '#777a78');
      }
    }
    for (let i = 0; i < 7; i++) box(-n + .14 - (i + .5) * (gap + .28) / 7, 3.21, 0, .041, .063, 2.291, dark);
  }
  // Low roof fairings and repeated ventilation grilles over the equipment.
  box((low + high) / 2, 3.388, 0, high - low, .064, 2 * alfaWidth(3.42), '#939799');
  box(0, 3.509, 0, 2 * n - (cab || tail ? 2.4 : 1.2), .193, 1.715, '#888d8f');
  for (const sz of [-1, 1]) {
    const panel = (a: number, b: number, h: number[], colour?: string, d = 0) => {
      if (b - a < .0001) return;
      patch((i, j) => [(sz > 0 ? i : 1 - i) ? b : a, h[j], sz * (alfaWidth(h[j]) + d)], 1, h.length - 1, colour);
    };
    panel(low, high, roof, white);
    for (const x of [low, high]) {
      if (Math.abs(x) < n - .01) continue;
      const t = Math.sign(x);
      panel(x - .083 * t - .035, x - .083 * t + .035, [.28, .715, 1.15, 2.66, ...roof], dark, .006);
      box(x - .046 * t, 1.725, sz * 1.157, .092, 2.905, .143, '#333638');
    }
    panel(low, high, [2.69, 3.08], ink);
    panel(low, high, [2.662, 2.69], seal);
    const openings = sz > 0 ? [...l.doors].sort((a, b) => a[0] - b[0]) : [];
    let start = low;
    for (const [stop, next] of [...openings, [high, high]]) {
      if (stop > start) {
        panel(start, stop, [.215, .28], dark);
        panel(start, stop, [.28, .715], red);
        panel(start, stop, [.715, 1.15], white);
        panel(start, stop, [1.15, 1.228], ink);
        let cursor = start;
        // The left side continues through the bays opposite the six doors.
        const count = Math.max(1, Math.round((stop - start) / 1.48));
        const glazing = sz > 0 ? l.windows : Array.from({ length: count }, (_, j) =>
          [start + .075 + j * (stop - start) / count, start - .075 + (j + 1) * (stop - start) / count]);
        for (const [a, b] of glazing) {
          if (a < start || b > stop) continue;
          panel(cursor, a, [1.228, 2.662], ink);
          panel(a, b, [1.228, 2.662]);
          panel(a, b, [2.282, 2.333], ink, .007);
          panel(a, b, [2.329, 2.343], dark, .009);
          const mid = (a + b) / 2;
          panel(mid - .019, mid + .019, [2.333, 2.662], seal, .012);
          for (const x of [(mid + a) / 2, (mid + b) / 2]) panel(x - .061, x + .061, [2.562, 2.581], seal, .012);
          panel(a - .043, a - .034, [.288, 1.15], '#585e61', .004);
          panel(a - .025, a - .009, [.769, .784], dark, .006);
          cursor = b;
        }
        panel(cursor, stop, [1.228, 2.662], ink);
      }
      if (next > stop) {
        panel(stop, next, [l.doorTop, 2.662], ink);
        panel(stop, next, [l.doorTop + .03, l.doorTop + .056], '#42474a', .018);
        panel(stop + .23, next - .23, [l.doorTop + .044, l.doorTop + .057], '#aeaa88', .021);
      }
      start = next;
    }
    // Long rounded red bogie covers within a dark reveal.
    for (const axle of l.bogies) {
      if (Math.abs(axle) > n) continue;
      const a = Math.max(low, axle - 1.38), b = Math.min(high, axle + 1.38);
      if (sz > 0 && l.doors.some(([x, y]) => a < y && b > x)) continue;
      const stops = [a, a + .092, a + .202, a + .355, b - .355, b - .202, b - .092, b];
      const rise = [.314, .44, .527, .552, .552, .527, .44, .314];
      panel(a, b, [.235, .715], '#22272b', .009);
      patch((i, j) => {
        const k = sz > 0 ? i : 7 - i;
        return [stops[k], j ? rise[k] : .26, sz * (1.25 - j * .007)];
      }, 7, 1, red);
    }
    for (let x = -n + 1.69; x < n - 1.52; x += 1.58) {
      box(x, 3.61, sz * .481, 1.46, .018, .684, '#73797b');
      for (let i = 0; i < 5; i++) box(x, 3.626, sz * (.212 + i * .13), 1.431, .018, .061, '#a3a6a4');
    }
  }
  for (const s of [1, -1]) {
    if (s > 0 ? !cab : !tail) continue;
    const edge = s > 0 ? high : low;
    const face = (z: number, y: number, d = 0): Point => [alfaEnd(n, s, y, z) + s * d, y, z];
    const across = (heights: number[], colour?: string, a = -1, b = 1, d = 0, steps = 20) => {
      patch((i, j) => face(-s * alfaWidth(heights[j]) * (a + (b - a) * i / steps), heights[j], d), steps, heights.length - 1, colour);
    };
    across([.15, .262], '#333638');
    across([.262, .298, .57, .724], red);
    across([.724, .875, 1.052, 1.124], white);
    across([1.124, 1.32], ink);
    across([1.32, 1.78, 2.28, 2.76], undefined, -.93, .93);
    across([2.76, 3.084, 3.264], ink);
    across([3.264, 3.363, 3.42], s > 0 ? yellow : white);
    // Close the swept top between the saloon roof and the windscreen brow.
    patch((i, j) => {
      const z = -s * (i / 10 - 1) * alfaWidth(3.42);
      return [j ? edge : alfaEnd(n, s, 3.42, z), 3.42, z];
    }, 20, 1, '#a1a5a4');
    for (const k of [-1, 1]) {
      const flank = (heights: number[], colour?: string, a = 0, b = 1, d = 0) => {
        patch((i, j) => {
          const y = heights[j], z = k * alfaWidth(y), f = (s * k > 0 ? i : 1 - i) ? b : a;
          return [edge + f * (alfaEnd(n, s, y, z) - edge), y, z + d * k];
        }, 1, heights.length - 1, colour);
      };
      flank([.15, .262], '#2b3032');
      flank([.262, .298, .57, .724], red);
      flank([.724, .875, 1.052, 1.124, 1.15], white);
      flank([1.15, 1.32], ink);
      const sideRows = [1.32, 1.78, 2.28, 2.76];
      flank(sideRows, ink, 0, .134);
      flank(sideRows, undefined, .134, .919);
      flank(sideRows, ink, .919, 1);
      flank([2.28, 2.327], seal, .134, .919, .006);
      flank([2.31, 2.76], seal, .51, .542, .006);
      flank([2.76, 3.08], ink); flank(roof, white);
      const along = (rows: number[], lo: number, hi: number, colour: string, d = 0) =>
        across(rows, colour, k > 0 ? lo : -hi, k > 0 ? hi : -lo, d, 2);
      along(sideRows, .93, 1, ink);
      if (s > 0) along([1.124, ...sideRows, 3.084, 3.264], .962, 1, yellow, .009);
      // A formed aluminium return surrounds three small projector recesses.
      const point = (z: number, h: number, d: number) => face(z * k, h, d);
      const surround = [[.455, .845, .988], [.501, .811, 1.031], [.64, .815, 1.06], [.79, .829, 1.084],
        [.942, .856, 1.10], [1.077, .904, 1.108], [1.149, .978, 1.109], [1.182, 1.041, 1.108]];
      // Sample both handed recesses in the same order as the nose, including
      // the sharp change in rake just above the outboard projector.
      patch((i, j) => {
        const [z, lo, hi] = surround[s * k > 0 ? surround.length - 1 - i : i];
        return point(z, lo + (hi - lo) * j / 5, j === 0 || j === 5 ? .012 : .021);
      }, surround.length - 1, 5, silver);
      const lamps = [[.574, .916, .061], [.788, .941, .067], [1.006, 1.014, .053], [.946, .606, .046]];
      for (const [z, y, r] of lamps) {
        const lens = (i: number, radius: number, depth: number, pull = 0) => {
          const a = i * Math.PI / 6;
          return point(z - s * k * Math.cos(a) * r * radius - pull, y + Math.sin(a) * r * radius, depth);
        };
        patch((i, j) => j ? lens(i, 1.09, .039) : lens(i, 1.42, .024, .031), 12, 1, y < .7 ? '#b92526' : '#676c71');
        patch((i, j) => j ? lens(i, .75, .048) : lens(i, 1.094, .04), 12, 1, seal);
        patch((i, j) => j ? lens(i, .51, .056) : lens(i, .77, .05), 12, 1, '#a7b0ae', .25);
        patch((i, j) => j ? lens(i, .191, .066) : lens(i, .524, .056), 12, 1,
          s < 0 ? '#9b201e' : '#bcc6c7', s < 0 ? 1.93 : 2.26);
        rod(point(z, y, .054), point(z, y, .069), r * .24, s < 0 ? '#dd3325' : '#e6ecdc', s < 0 ? 2.4 : 2.74, r * .197, 8);
      }
      const seam = [.268, .57, .724, .875, 1.052, 1.124];
      patch((i, j) => point(.444 - (seam[j] - .724) * .068 + s * k * (.5 - i) * .009, seam[j], .012), 1, seam.length - 1, dark);
    }
    if (s > 0) {
      across([.87, 1.052, 1.114], yellow, -.387, .387, .011, 10);
      rod(face(0, .986, .012), face(0, .986, .021), .079, ink, 0, .078, 16);
      rod(face(0, .986, .021), face(0, .986, .028), .054, silver, 0, .054, 12);
      // Curved driver's desk, control plinth and the divider from the saloon.
      const desk = [[n - 1.37, 1.341], [n - 1.32, 1.495], [n - 1.214, 1.55],
        [n - 1.039, 1.524], [n - .942, 1.449], [n - .79, 1.374]];
      patch((i, j) => {
        const t = i / 12 - 1, [x, y] = desk[j];
        return [x - t * t * .152, y - t * t * .08, .995 * t];
      }, 24, desk.length - 1, '#373f42', .11);
      box(n - 1.255, 1.265, -.34, .448, .372, .667, '#424749', .15);
      box(n - 1.448, 1.435, -.34, .131, .055, .721, '#252d30', .18);
      for (const x of [-.574, -.479, -.20, -.107]) box(n - 1.481, 1.47, x, .065, .018, .059, '#9ca7a3', .26);
      box(n - 2, 1.608, -.20, .068, 2.385, 1.88, '#3c4246', .13);
      box(n - 1.96, 2.069, -.34, .03, 1.21, 1.226, '#293338', .09);
      for (const z of [-1.052, .716]) box(n - 1.89, 1.848, z, .129, 2.249, .075, '#5e6564');
      box(n - 1.913, 2.79, -.161, .152, .149, 1.809, '#6d716f');
      // Two linked arms and the upright blade are visible against the sky.
      for (const z of [-.025, .025]) {
        rod(face(z, 1.222, .042), face(.346 + z, 1.65, .063), .013, ink, 0, .013, 5);
        rod(face(.346 + z, 1.65, .063), face(.722 + z, 2.019, .067), .012, ink, 0, .012, 5);
      }
      rod(face(.7, 1.50, .081), face(.738, 2.046, .078), .021, seal, 0, .018, 6);
      rod(face(.738, 2.046, .078), face(.748, 2.577, .065), .018, seal, 0, .014, 6);
    }
  }
}
