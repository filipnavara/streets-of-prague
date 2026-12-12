// Škoda 52T ForCity Plus Praha. The black ends and their lights share a
// continuous section. The offset red front panel turns with the direction.
import { panelGrid, type Parts, type Point } from './tramPanels.ts';
import type { TramLayout } from './tramStreetModel.ts';

const darkRubber = '#101416', charcoal = '#3e4345';
const grey = '#d7d9d9', red = '#ce2130', graphite = '#292b2e', mask = '#171a1f', trim = '#656a70';
export function plusWidth(y: number) {
  return 1.25 - .038 * Math.max(0, y - 1.225) - .139 * Math.max(0, (y - 3.14) / .36) ** 2;
}
export function plusEnd(n: number, s: number, y: number, z: number) {
  const u = Math.min(1, Math.abs(z) / plusWidth(y));
  const chin = .105 * Math.max(0, (.736 - y) / .55) ** 2;
  const brow = Math.max(0, y - .92) ** 1.51 * (s > 0 ? .104 : .061) + .194 * Math.max(0, (y - 3.176) / .324) ** 2;
  return s * (n - chin - brow - .168 * u * u - .246 * u ** 7);
}

export function forCityPlus(n: number, index: number, l: TramLayout, { add, box, rod }: Parts) {
  const patch = panelGrid(add);
  const cab = index === 0, tail = index === 4;
  const low = tail ? -n + 1.074 : -n, high = cab ? n - 1.743 : n;
  // Small lowercase transit identifiers built from strokes on each panel.
  const mark = (at: (u: number, v: number) => Point) => {
    const stroke = (a: number, b: number, c: number, d: number) =>
      patch((i, j) => at(i ? c : a, j ? d : b), 1, 1, red);
    stroke(0, -.024, .015, .068); stroke(.008, .053, .057, .068);
    stroke(.046, .003, .061, .063); stroke(.009, 0, .057, .015);
    stroke(.079, 0, .094, .068); stroke(.079, .079, .094, .095);
    stroke(.11, .006, .125, .062); stroke(.117, 0, .169, .015);
    stroke(.117, .053, .167, .068); stroke(.156, 0, .171, .095);
  };
  const hood = [2.83, 3.14, 3.29, 3.413, 3.473, 3.5];
  box((low + high) / 2, 3.461, 0, high - low, .078, 2 * plusWidth(3.5), '#979da0');
  if (cab || tail) {
    const x = cab ? -.6 : 0, len = n * 2 - 3;
    box(x, 3.59, 0, len, .204, 1.807, '#8a9093');
    for (let i = 0; i < 4; i++) {
      const centre = x + (i - 1.5) * len / 4;
      box(centre, 3.7, 0, len / 4 - .072, .023, 1.748, '#a3a6a8');
      for (let j = 0; j < 5; j++) box(centre - .479 + j * .23, 3.719, -.29, .114, .014, .881, '#6c7174');
    }
  }
  for (const k of [-1, 1]) {
    const panel = (a: number, b: number, h: number[], colour?: string, d = 0) => {
      if (b <= a) return;
      patch((i, j) => [(i ? k : -k) > 0 ? b : a, h[j], k * (plusWidth(h[j]) + d)], 1, h.length - 1, colour);
    };
    // Match the section breaks and red bands from the published side elevation.
    const painted = (a: number, b: number, h: number[], upper: boolean) => {
      if (!cab && !tail) {
        panel(a, b, h, !upper || index === 2 ? red : grey);
        return;
      }
      const split = n * (1 - 2 * (cab ? upper ? .45 : .62 : upper ? .55 : .4));
      panel(a, Math.min(b, split), h, cab ? red : grey);
      panel(Math.max(a, split), b, h, cab ? grey : red);
    };
    painted(low, high, hood, true);
    panel(low, high, [2.783, 2.83], mask);
    panel(low, high, [3.116, 3.135], '#777b7d', .005);
    const openings = k > 0 ? [...l.doors].sort((a, b) => a[0] - b[0]) : [];
    let cursor = low;
    for (const [stop, next] of [...openings, [high, high]]) {
      const axle = l.bogies[0];
      if (axle !== undefined && cursor < axle - 1.041 && stop > axle + 1.041) {
        const x = [cursor, axle - 1.04, axle - .969, axle - .872, axle + .872, axle + .969, axle + 1.04, stop];
        const rise = [.198, .198, .317, .372, .372, .317, .198, .198];
        patch((i, j) => {
          const m = k > 0 ? i : 7 - i;
          return [x[m], j ? .397 : rise[m], k * 1.244];
        }, 7, 1, graphite);
      } else panel(cursor, stop, [.198, .397], graphite);
      painted(cursor, stop, [.397, 1.039], false);
      panel(cursor, stop, [.421, .431], '#75797b', .005);
      panel(cursor, stop, [1.039, 1.158], mask);
      const count = Math.max(1, Math.round((stop - cursor) / 1.604));
      const panes = k > 0 ? l.windows : Array.from({ length: count }, (_, j) =>
        [cursor + .069 + j * (stop - cursor) / count, cursor - .069 + (j + 1) * (stop - cursor) / count]);
      let start = cursor;
      for (const [a, b] of panes) {
        if (a < cursor || b > stop) continue;
        panel(start, a, [1.158, 1.225, 2.783], mask);
        panel(a, b, [1.158, 1.225, 2.783]);
        panel(a, b, [2.33, 2.383], graphite, .009);
        panel(a, b, [2.742, 2.783], mask, .006);
        if (b - a > .6) {
          const mid = (a + b) / 2;
          panel(mid - .014, mid + .014, [2.374, 2.761], graphite, .01);
          panel(a - .041, a - .031, [.401, 1.035], trim, .008);
          panel(a - .022, a - .003, [.963, .981], trim, .008);
        }
        start = b;
      }
      panel(start, stop, [1.158, 1.225, 2.783], mask);
      panel(stop, next, [l.doorTop, 2.783], mask);
      cursor = next;
    }
    if (cab || tail) {
      const centre = cab ? high - .694 : low + .694;
      mark((u, v) => [centre + k * (u - .085), .798 + v, k * 1.254]);
    }
    for (const x of [low, high]) if (Math.abs(x) === n) {
      const a = x - Math.sign(x) * .07;
      panel(a - .054, a + .054, [.214, 1.225, 2.83, 3.14, 3.29, 3.413], graphite, .006);
      box(a, 1.675, k * 1.136, .134, 2.95, .133, darkRubber);
    }
  }
  if (!cab && !tail) return;
  const s = cab ? 1 : -1, edge = cab ? high : low;
  const face = (z: number, y: number, d = 0): Point => [plusEnd(n, s, y, z) + s * d, y, z];
  const across = (a: number, b: number, h: number[], colour?: string, d = 0, count = 20, glow = 0) =>
    patch((i, j) => face(-s * (a + (b - a) * i / count) * plusWidth(h[j]), h[j], d), count, h.length - 1, colour, glow);
  const bumper = [.188, .293, .49, .59, .606, .772];
  // The seam is a real row in each pressing, with identical edge samples.
  across(-1, 1, [.133, .188], graphite, 0, 32);
  for (const [a, b, colour, count] of [[-1, 0, grey, 16], [0, .531, red, 8], [.531, 1, grey, 8]] as const) {
    across(a, b, bumper.slice(0, 4), colour, 0, count);
    across(a, b, [.59, .606], trim, 0, count);
    across(a, b, [.606, .772], colour, 0, count);
  }
  mark((u, v) => face(s * (.428 - u), .646 + v, .01));
  across(-1, 1, [.772, .848, 1.052, 1.162], graphite, 0, 32);
  across(-1, 1, [1.162, 1.225, 1.318], mask);
  const windscreen = [1.318, 1.751, 2.154, 2.563];
  across(-.923, .923, windscreen, undefined, 0, 24);
  across(-1, 1, [2.563, 2.83, 3.14, 3.29, 3.413, 3.473, 3.5], mask, 0, 24);
  patch((i, j) => {
    const z = -s * (i / 12 - 1) * plusWidth(3.5);
    return [j ? edge : plusEnd(n, s, 3.5, z), 3.5, z];
  }, 24, 1, '#939799');
  for (const k of [-1, 1]) {
    const along = (a: number, b: number, rows: number[], tone: string, d: number, steps: number, glow = 0) =>
      across(k > 0 ? a : -b, k > 0 ? b : -a, rows, tone, d, steps, glow);
    along(.923, 1, windscreen, mask, 0, 4);
    along(.523, .535, bumper, '#474a4d', .008, 1);
    along(.452, .46, [.772, 1.052, 1.162], '#101318', .008, 1);
    along(.992, 1, [1.134, 1.318, 1.751, 2.154, 2.563, 2.83, 3.14, 3.29, 3.413], grey, .006, 1);
    const flank = (a: number, b: number, rows: number[], tone?: string, d = 0) => {
      patch((i, j) => {
        const t = (s * k > 0 ? i : 1 - i) ? b : a, y = rows[j], z = k * plusWidth(y);
        return [edge + t * (plusEnd(n, s, y, z) - edge), y, z + d * k];
      }, 1, rows.length - 1, tone);
    };
    flank(0, 1, [.133, .188], graphite);
    flank(0, 1, [...bumper, .848, 1.052], grey);
    flank(0, 1, [.59, .606], trim, .003);
    flank(0, 1, [3.116, 3.135], '#777b7d', .005);
    flank(0, 1, [1.052, 1.225, 1.318], mask);
    flank(0, .147, windscreen, mask); flank(.147, .938, windscreen); flank(.938, 1, windscreen, mask);
    flank(0, 1, [2.563, 2.83], mask);
    flank(0, 1, hood, grey);
    flank(.147, .938, [2.291, 2.333], mask, .008);
    // Horizontal light pockets wrap up at the corner. Three short light
    // guides sit inboard of the circular projector on the driving end.
    const rows = [[.57, .874, 1.002], [.602, .846, 1.041], [.706, .85, 1.061],
      [.784, .854, 1.071], [.86, .871, 1.073], [.923, .919, 1.06], [.951, .965, 1.029]];
    for (const [inset, depth, colour] of [[0, .014, '#484c4e'], [.017, .024, darkRubber]] as const) {
      patch((i, j) => {
        const [u, lo, hi] = rows[k > 0 ? i : rows.length - 1 - i];
        return face(-s * k * (u + (.76 - u) * inset * 4) * 1.25, j ? hi - inset : lo + inset, depth);
      }, rows.length - 1, 1, colour);
    }
    const lamp = (u: number, r: number, tone: string, glow: number) => {
      const lens = (i: number, scale: number, d: number) => {
        const a = i * Math.PI / 7;
        return face(-s * (k * u * 1.25 + r * scale * Math.cos(a)), .966 + r * scale * Math.sin(a), d);
      };
      patch((i, j) => j ? lens(i, 1, .037) : lens(i, 1.177, .027), 14, 1, '#767d7e');
      patch((i, j) => j ? lens(i, .524, .042) : lens(i, 1, .037), 14, 1, tone, glow);
      const z = -s * k * u * 1.25;
      rod(face(z, .966, .026), face(z, .966, .048), r * .558, cab ? '#e0e1d4' : '#c52a24', glow, r * .462, 10);
    };
    lamp(.839, .058, cab ? '#e2e8e8' : '#c02c32', cab ? 2.8 : 2);
    if (cab) {
      for (const u of [.666, .701, .736]) along(u, u + .015, [.903, 1.017], '#dde5e4', .041, 1, 2.68);
      const z = k * 1.389;
      rod([s * (n - .924), 2.645, k * 1.173], [s * (n - .657), 2.546, z], .037, graphite);
      box(s * (n - .657), 2.372, z, .118, .366, .165, graphite);
      box(s * (n - .72), 2.372, z, .013, .316, .145, '#aeb8b9');
    } else {
      lamp(.678, .046, '#992429', .36);
      along(.756, .82, [.409, .458], '#b7292c', .014, 2);
    }
  }
  rod(face(0, 1.02, .014), face(0, 1.02, .025), .064, '#a5b0b4', .09, .064, 14);
  rod(face(0, 1.02, .026), face(0, 1.02, .029), .043, charcoal, .09, .043, 10);
  across(-.081, .081, [.797, .862], darkRubber, .018, 2);
  for (const dz of [-.021, .021]) rod(face(-s * .139 + dz, 1.158, .058), face(-s * .648 + dz, 1.851, .079), .012, mask);
  rod(face(-s * .644, 1.357, .068), face(-s * .656, 2.319, .066), .016, mask);
}
