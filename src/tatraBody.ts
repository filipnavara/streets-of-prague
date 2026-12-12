// T3R.P street body. Loft both ends and the straight sides from the same
// cross sections, including the roll under the belt and the roof shoulders.
import { BufferGeometry, Float32BufferAttribute } from 'three';
import type { TramLayout } from './tramStreetModel.ts';

type Point = [number, number, number];
type Surface = (u: number, y: number, outset: number) => Point;
type Parts = {
  add: (g: BufferGeometry, colour?: string, glow?: number, pane?: boolean) => void;
  box: (x: number, y: number, z: number, a: number, b: number, c: number, colour: string, glow?: number) => void;
  rod: (a: Point, b: Point, r: number, colour: string, glow?: number, end?: number, sides?: number) => void;
};
const red = '#cc1c22', ivory = '#f0dfb8', rubber = '#242623', rim = '#b7b7aa', steel = '#565b58';
// Height above the track, half-width, reach beyond the end of the saloon.
const sections: Point[] = [
  [.37, 1.126, .784], [.45, 1.166, .843], [.69, 1.218, .951],
  [.87, 1.241, .983], [1.32, 1.25, 1], [1.58, 1.248, .989],
  [1.66, 1.247, .984], [2.52, 1.194, .805], [2.60, 1.183, .777],
  [2.76, 1.156, .709], [2.83, 1.127, .67], [2.91, 1.061, .613],
  [2.99, .891, .481], [3.05, .609, .287],
];
function section(y: number, k: 1 | 2) {
  for (let i = 1; i < sections.length; i++) {
    const a = sections[i - 1], b = sections[i];
    if (y <= b[0]) return a[k] + (b[k] - a[k]) * (y - a[0]) / (b[0] - a[0]);
  }
  return sections.at(-1)![k];
}
export const tatraWidth = (y: number) => section(y, 1);
// u is signed angle divided by a right angle. Negative u runs to the
// viewer's left when looking straight at either end.
function endPoint(s: number, u: number, y: number, d: number): Point {
  const a = u * Math.PI / 2;
  return [s * (6 + (section(y, 2) + d) * Math.cos(a)), y, -s * (tatraWidth(y) + d) * Math.sin(a)];
}
export function tatraEnd(s: number, y: number, z: number) {
  return s * (6 + section(y, 2) * Math.sqrt(Math.max(0, 1 - (z / tatraWidth(y)) ** 2)));
}

export function tatraBody(l: TramLayout, { add, box, rod }: Parts) {
  // Share vertices along each curve. At a paint break the matching tangents
  // on either side keep a continuous reflection along the tram.
  function patch(at: (u: number, v: number) => Point, cols: number, rows: number, colour?: string, light = 0) {
    const pos: number[] = [], indices: number[] = [];
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
      const k = pos.length / 3;
      pos.push(...at(i, j));
      if (i && j) indices.push(k - cols - 2, k - cols - 1, k, k - cols - 2, k, k - 1);
    }
    const g = new BufferGeometry();
    g.setAttribute('position', new Float32BufferAttribute(pos, 3));
    g.setIndex(indices); g.computeVertexNormals();
    add(g, colour, light, !colour);
  }
  // Developed coordinates on the panels, in metres along the straight side
  // and fractions of a quadrant around the two ends.
  function band(at: Surface, a: number, b: number, rows: number[], colour?: string, d = 0, steps = 1) {
    patch((i, j) => at(a + (b - a) * i / steps, rows[j], d), steps, rows.length - 1, colour);
  }
  function frame(at: Surface, a: number, b: number, lo: number, hi: number, end = false) {
    const su = end ? .55 : 1, steps = end ? 8 : 1;
    const r = end ? .108 : .079;
    // The gasket follows the curved glass right round the corner. Fill its
    // four outside corners with enamel where they meet the square opening.
    const corners = [[b, hi, -1, -1], [a, hi, 1, -1], [a, lo, 1, 1], [b, lo, -1, 1]];
    const path = (i: number, j: number, t: number, d: number) => {
      const [x, y, dx, dy] = corners[i % 4], angle = (i + j / 3) * Math.PI / 2;
      return at(x + (dx * r + Math.cos(angle) * (r - t)) * su, y + dy * r + Math.sin(angle) * (r - t), d);
    };
    for (let i = 0; i < 4; i++) {
      const [x, y] = corners[i];
      const n = i % 2 ? 1 : steps;
      const arc = (u: number, t: number, d: number) => {
        if (u <= 3) return path(i, u, t, d);
        const p = path(i, 3, t, d), q = path(i + 1, 0, t, d);
        if (n === 1) return q;
        const x1 = corners[(i + 1) % 4][0];
        return at(x + Math.sign(x1 - x) * r * su + (x1 - x - 2 * Math.sign(x1 - x) * r * su) * (u - 3) / n, p[1], d);
      };
      const corner = new BufferGeometry();
      corner.setAttribute('position', new Float32BufferAttribute([
        ...at(x, y, .006), ...[0, 1, 2, 3].flatMap(j => path(i, j, -.005, .006)),
      ], 3));
      corner.setIndex([0, 2, 1, 0, 3, 2, 0, 4, 3]); corner.computeVertexNormals(); add(corner, ivory);
      patch((u, v) => arc(u, v ? .029 : -.006, v ? .014 : .009), n + 3, 1, rubber);
    }
  }
  function skin(at: Surface, a: number, b: number, end: boolean) {
    const n = end ? 20 : 1;
    if (end) {
      // The centre of the valance is cut away below the impact rail.
      band(at, a, -.309, [.37, .45, .69, .77], ivory, 0, 7);
      band(at, .309, b, [.37, .45, .69, .77], ivory, 0, 7);
      band(at, -.31, .31, [.37, .45, .69, .77], '#302f2c', -.083, 6);
    } else {
      // Clip wheel wells to the same door spans as the straight sill. The
      // opposite side has an unbroken run of panels over both bogies.
      let cursor = a;
      for (const x of [...l.bogies].sort((a, b) => a - b)) {
        const lo = Math.max(a, x - 1.144), hi = Math.min(b, x + 1.144);
        if (hi <= lo) continue;
        if (cursor < lo) band(at, cursor, lo, [.37, .45, .69, .77], ivory);
        const cuts = [lo, lo + .046, lo + .144, hi - .144, hi - .046, hi];
        const rise = [.37, .558, .675, .675, .558, .37];
        patch((i, j) => at(cuts[i], j === 0 ? rise[i] : j === 1 ? .69 : .77, 0), 5, 2, ivory);
        cursor = hi;
      }
      if (cursor < b) band(at, cursor, b, [.37, .45, .69, .77], ivory);
    }
    band(at, a, b, [.77, .87, 1.32, 1.58], red, 0, n);
    band(at, a, b, [1.58, 1.66], ivory, 0, n);
    band(at, a, b, [.776, .819], steel, .014, n);
    band(at, a, b, [.800, .822], rim, .019, n);
    band(at, a, b, [1.574, 1.595], rim, .008, n);
  }
  function crown(at: Surface, a: number, b: number, end: boolean) {
    const n = end ? 20 : 1;
    band(at, a, b, [2.52, 2.60, 2.76, 2.83, 2.91, 2.99, 3.05], ivory, 0, n);
    band(at, a, b, [2.748, 2.784], '#b6a989', .007, n);
    band(at, a, b, [2.771, 2.789], '#e3d6af', .022, n);
  }
  for (const sz of [-1, 1]) {
    const at: Surface = (u, y, d) => [u * sz, y, sz * (tatraWidth(y) + d)];
    const openings = sz > 0 ? [...l.doors].reverse() : [];
    const windows = sz > 0 ? l.windows : Array.from({ length: 8 }, (_, j) => [-5.88 + j * 1.49, -4.54 + j * 1.49]);
    let start = -6;
    for (const [stop, next] of [...openings, [6, 6]]) {
      skin(at, start, stop, false);
      const panels = Math.round((stop - start) / 1.33);
      for (let k = 1; k < panels; k++) {
        const seam = start + (stop - start) * k / panels;
        const well = l.bogies.some(x => Math.abs(seam - x) < 1.15);
        band(at, seam - .004, seam + .004, [well ? .683 : .411, .69, .762], '#a4977c', .003);
        band(at, seam - .004, seam + .004, [.949, 1.32, 1.56], '#9c302d', .003);
        for (const offset of [-.09, .09]) band(at, seam + offset - .024, seam + offset + .024, [.711, .733], '#8f6557', .005);
      }
      if (stop - start > 2.8) {
        const x = start + .255;
        for (let k = 0; k < 6; k++) band(at, x, x + .473, [1.052 + .037 * k, 1.07 + .037 * k], '#712c2b', .005);
      }
      let cursor = start;
      for (const [a, b] of windows) {
        if (a < start || b > stop) continue;
        band(at, cursor, a, [1.66, 2.52], ivory);
        band(at, a, b, [1.66, 2.52]);
        frame(at, a, b, 1.66, 2.52);
        band(at, a + .02, b - .02, [2.194, 2.233], rubber, .007);
        band(at, a + .02, b - .02, [2.21, 2.234], rim, .011);
        const mid = (a + b) * .5;
        band(at, mid - .019, mid + .019, [2.228, 2.501], steel, .009);
        band(at, mid - .014, mid + .002, [2.228, 2.501], rim, .013);
        cursor = b;
      }
      band(at, cursor, stop, [1.66, 2.52], ivory);
      start = next;
    }
    crown(at, -6, 6, false);
    for (const x of l.bogies) {
      box(x, .379, sz * .945, 1.82, .121, .132, '#55564f');
      for (const dx of [-.71, .71]) {
        rod([x + dx, .293, sz * .841], [x + dx, .293, sz * 1.053], .128, steel, 0, .105, 8);
        box(x + dx, .294, sz * 1.054, .131, .134, .052, '#76776b');
      }
    }
  }
  // Back the open wheel bays so the far pavement cannot show above an axle.
  box(0, .648, 0, 12.52, .372, 1.508, '#333432');
  box(0, 3.025, 0, 12, .05, 1.218, '#999993');
  box(5.276, 3.081, 0, 1.294, .115, 1.174, red);
  box(5.276, 3.168, 0, 1.231, .123, 1.136, ivory);
  for (let i = -3; i <= 3; i++) box(5.893, 3.167, i * .126, .008, .076, .071, steel);
  for (const s of [-1, 1]) {
    const at: Surface = (u, y, d) => endPoint(s, u, y, d);
    skin(at, -1, 1, true); crown(at, -1, 1, true);
    const cap = new BufferGeometry();
    cap.setAttribute('position', new Float32BufferAttribute([
      s * 6, 3.05, 0, ...Array.from({ length: 21 }, (_, i) => at(i / 10 - 1, 3.05, 0)).flat(),
    ], 3));
    cap.setIndex(Array.from({ length: 20 }, (_, i) => [0, i + 1, i + 2]).flat());
    cap.computeVertexNormals(); add(cap, '#999993');
    // Split curved windscreen with two small quarter lights and solid posts.
    const panes = [[-.963, -.625], [-.584, -.016], [.016, .584], [.625, .963]];
    let cursor = -1;
    for (const [a, b] of panes) {
      band(at, cursor, a, [1.66, 2.52], ivory);
      band(at, a, b, [1.66, 2.52], undefined, 0, 8);
      frame(at, a, b, 1.66, 2.52, true);
      cursor = b;
    }
    band(at, cursor, 1, [1.66, 2.52], ivory);
    // End rubbing rail with a rubber insert. The central towing head sits
    // below it, separated from the skirt by a recessed dark socket.
    const bumper = [[.714, .004], [.739, .069], [.766, .081], [.841, .081], [.871, .063], [.879, .003]];
    patch((i, j) => at((i / 18 - .5) * 1.67, bumper[j][0], bumper[j][1]), 18, bumper.length - 1, rim);
    band(at, -.837, .837, [.773, .826], rubber, .084, 18);
    box(s * 6.841, .51, 0, .197, .256, .338, '#43433e');
    box(s * 7.054, .82, 0, .097, .185, .091, steel);
    rod([s * 6.905, .506, 0], [s * 7.386, .506, 0], .095, steel, 0, .066);
    rod([s * 6.941, .506, 0], [s * 7.01, .506, 0], .121, '#6c6d61', 0, .106);
    rod([s * 7.294, .506, 0], [s * 7.478, .506, 0], .085, '#4e524d', 0, .153, 8);
    rod([s * 7.48, .506, 0], [s * 7.494, .506, 0], .108, '#242925', 0, .095, 8);
    rod([s * 7.371, .384, 0], [s * 7.371, .626, 0], .047, '#838475', 0, .047, 6);
    box(s * 7.425, .541, .113, .132, .09, .077, '#847c69');
    for (const side of [-1, 1]) {
      const z = side * .622, y = s > 0 ? 1.25 : 1.31;
      // Lathed bezel with an enamel transition into the curved end moulding.
      const optic = (z: number, y: number, r: number, tint: string, glow: number) => {
        const nose = tatraEnd(s, y, z);
        const circle = (i: number, k: number, d: number, follow = false): Point => {
          const a = Math.PI * i / 8, h = y + Math.sin(a) * k * r, w = z - s * Math.cos(a) * k * r;
          return [(follow ? tatraEnd(s, h, w) : nose) + d * s * r, h, w];
        };
        patch((i, j) => j ? circle(i, 1.12, .43) : circle(i, 1.47, -.015, true), 16, 1, red);
        patch((i, j) => j ? circle(i, .98, .51) : circle(i, 1.14, .43), 16, 1, rubber);
        patch((i, j) => j ? circle(i, .844, .464) : circle(i, 1.01, .566), 16, 1, rim);
        patch((i, j) => circle(i, [.856, .683][j], [.463, .449][j]), 16, 1, s > 0 ? '#8d9491' : '#76211d', .31);
        patch((i, j) => circle(i, [.69, .426][j], [.451, .516][j]), 16, 1, tint, glow);
        const lens = new BufferGeometry();
        lens.setAttribute('position', new Float32BufferAttribute([
          ...circle(0, 0, .554), ...Array.from({ length: 16 }, (_, i) => circle(i, .426, .516)).flat(),
        ], 3));
        lens.setIndex(Array.from({ length: 16 }, (_, i) => [0, i + 1, (i + 1) % 16 + 1]).flat());
        lens.computeVertexNormals(); add(lens, tint, glow);
        if (s > 0) for (const dz of [-.037, 0, .037]) {
          const x = nose + s * (dz ? .067 : .069);
          box(x, y, z + dz, .003, dz ? .094 : .128, .006, '#c2c6bb', 1.64);
        }
      };
      if (s > 0) optic(z, y, .123, '#e1decc', 2.65);
      else {
        optic(z, y, .078, '#ae221b', 2.2);
        optic(z, y - .191, .063, '#e9b470', .25);
      }
      const u = side * .65;
      band(at, u - .032, u + .032, [1.146, 1.389], '#48413b', .019, 2);
      band(at, u - .026, u + .026, [1.271, 1.373], '#df832c', .024, 2);
      band(at, u - .026, u + .026, [1.16, 1.256], '#c3c0ad', .024, 2);
    }
  }
}
