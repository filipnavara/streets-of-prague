// The close Prague water tender. +x is the nose, +z the passenger side, metres.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

type Point = [number, number, number];
type Add = (g: THREE.BufferGeometry, colour: string, x: number, y: number, z: number) => void;
type Builder = {
  add: Add;
  box: (colour: string, x0: number, x1: number, y0: number, y1: number, width: number, z?: number) => void;
  rounded: (colour: string, x0: number, x1: number, y0: number, y1: number, width: number, radius: number, bevel?: number, z?: number) => void;
};
type Rect = [number, number, number, number];
const red = '#c4161c', white = '#efefe7', rubber = '#24282a', steel = '#999f9d', alloy = '#bdc4c3';
const shutter: Rect = [2, 2, 508, 252], tread: Rect = [2, 258, 508, 508], plate: Rect = [510, 388, 794, 454];
const frontWord: Rect = [514, 2, 1022, 84], doorWord: Rect = [514, 90, 1022, 162];
const chevrons: Rect = [514, 170, 1022, 254], gauges: Rect = [513, 260, 828, 382];

export function fireEngineStreet({ add, box, rounded: roundedBody }: Builder) {
  function rounded(c: string, a: number, b: number, lo: number, hi: number, w: number, radius: number, bevel = 0, z = 0) {
    if (b-a > 1.8) return roundedBody(c, a, b, lo, hi, w, radius, bevel, z);
    if (bevel < .014) return box(c, a, b, lo, hi, w, z);
    const r = Math.min(bevel, .46 * Math.min(b-a, hi-lo, w));
    add(new RoundedBoxGeometry(b-a, hi-lo, w, 1, r), c, (a+b)/2, (lo+hi)/2, z);
  }
  function grid(colour: string, cols: number, rows: number, at: (i: number, j: number) => Point, glass = false) {
    const xyz: number[] = [], idx: number[] = [];
    for (let j = 0; j <= rows; j++) for (let i = 0; i <= cols; i++) {
      const k = xyz.length / 3;
      xyz.push(...at(i, j));
      if (i && j) idx.push(k-cols-2, k-cols-1, k, k-cols-2, k, k-1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(xyz, 3));
    g.setIndex(idx); g.computeVertexNormals();
    g.userData.cabWindow = glass; add(g, colour, 0, 0, 0);
  }
  function quad(colour: string, a: Point, b: Point, c: Point, d: Point, print?: Rect, glass = false) {
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute([...a, ...b, ...c, ...d], 3));
    g.setIndex([0, 1, 2, 0, 2, 3]);
    g.computeVertexNormals();
    if (print) {
      const [l, t, r, b] = print.map((p, i) => i % 2 ? 1 - p / 512 : p / 1024);
      g.setAttribute('uv', new THREE.Float32BufferAttribute([l, b, r, b, r, t, l, t], 2));
      g.userData.printed = true;
    }
    g.userData.cabWindow = glass;
    add(g, colour, 0, 0, 0);
  }
  function tube(colour: string, radius: number, a: Point, b: Point, segments = 10, tip = radius) {
    const from = new THREE.Vector3(...a), to = new THREE.Vector3(...b), axis = to.clone().sub(from);
    const g = new THREE.CylinderGeometry(tip, radius, axis.length(), radius < .045 ? 6 : segments, 1, radius < .045);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), axis.normalize()));
    from.lerp(to, .5);
    add(g, colour, from.x, from.y, from.z);
  }
  const endFace = (x: number, z: number, y: number, width: number, height: number, print: Rect) => {
    const dz = Math.sign(x) * width / 2;
    quad('#ffffff', [x, y, z + dz], [x, y, z - dz], [x, y + height, z - dz], [x, y + height, z + dz], print);
  };
  const deck = (x0: number, x1: number, y: number, w: number, z = 0) =>
    quad('#ffffff', [x0, y, z + w / 2], [x1, y, z + w / 2], [x1, y, z - w / 2], [x0, y, z - w / 2], tread);
  function skirt(x0: number, x1: number, axle: number, high: number, s: number, z: number) {
    const shape = new THREE.Shape();
    shape.moveTo(x0, .49); shape.lineTo(axle - .59, .49);
    shape.absarc(axle, .49, .59, Math.PI, 0, true);
    shape.lineTo(x1, .49); shape.lineTo(x1, high); shape.lineTo(x0, high); shape.closePath();
    const g = new THREE.ExtrudeGeometry(shape, { depth: .065, bevelEnabled: false, curveSegments: 13 });
    add(g, red, 0, 0, s * z - (s > 0 ? .065 : 0));
    const points: Point[] = [];
    for (let i = 0; i <= 18; i++) {
      const a = Math.PI * i / 18;
      points.push([axle + .60 * Math.cos(a), .49 + .60 * Math.sin(a), s * (z + .006)]);
    }
    const lip = new THREE.TubeGeometry(new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p))), 18, .037, 6, false);
    add(lip, rubber, 0, 0, 0);
    // Fold the arch back over the tyre. No red from the cargo box
    // should show through the gap above the shoulder.
    grid('#1e2224', 20, 2,(i, j) => {
      const t = (s > 0 ? 20-i : i) * Math.PI/20;
      const r = [.544, .576, .619][j];
      return [axle + r * Math.cos(t), .49+r * Math.sin(t), s * (z+[.019, .029, .012][j])];
    });
    grid(rubber, 20, 1,(i, j) => {
      const t = (s > 0 ? 20-i : i) * Math.PI/20;
      return [axle + .545 * Math.cos(t), .49 + .545 * Math.sin(t), s * (z - .344+j * .363)];
    });
  }
  box('#313636', -4.13, 4.14, .32, .68, 1.68);
  for (const axle of [2.76, -1.72]) for (const side of [-1, 1]) {
    const y = .515, outer = 1.225, rear = axle < 0;
    // Cross section of the tyre and pressed rim, measured inward from its outer face.
    const revolve = (colour: string, section: number[][]) => {
      const profile = section.map(([r, inset]) => new THREE.Vector2(r, -inset));
      const g = new THREE.LatheGeometry(profile, 24).rotateX(side * Math.PI / 2);
      add(g, colour, axle, y, side * outer);
    };
    revolve('#333537', [[.298, .285], [.398, .30], [.484, .274], [.515, .227], [.515, .066],
    [.498, .030], [.464, .011], [.39, 0], [.319, .005], [.295, .022]]);
    revolve('#444849', [[.431, .004], [.437, .001], [.444, .004]]);
    revolve(alloy, [[.298, .030], [.308, .002], [.298, -.014], [.272, -.009], [.258, .033],
    [.21, rear ? .085 : .054], [.158, rear ? .077 : .037], [.125, rear ? .058 : .012]]);
    const disc = (r: number, x: number, height: number, inset: number, c: string, n = 8) =>
      add(new THREE.CircleGeometry(r, n).rotateY(side < 0 ? Math.PI : 0), c, x, height, side * (outer - inset));
    disc(.19, axle, y, rear ? .07 : .035, rear ? '#69706f' : '#9ba1a0', 20);
    tube('#767f80', .106, [axle, y, side * (outer - (rear ? .078 : .035))], [axle, y, side * (outer + (rear ? .068 : .024))], 16, .089);
    for (let i = 0; i < 10; i++) {
      const a = 2 * Math.PI * i / 10, dx = Math.cos(a), dy = Math.sin(a);
      disc(.030, axle + dx * .226, y + dy * .226, rear ? .055 : .029, '#343a3a');
      disc(.018, axle + dx * .139, y + dy * .139, rear ? .056 : .016, '#575e5e', 6);
    }
  }
  rounded(red, -4.22, 1.03, 1.10, 2.94, 2.46, .09, .04);
  rounded(red, 1.12, 4.044, 1.10, 1.78, 2.46, .084, .046);
  box('#31383b', 1.19, 3.99, 1.71, 1.78, 2.18);
  rounded(red, 1.14, 3.99, 2.89, 3.055, 2.40, .18, .055);
  box(red, 1.14, 1.25, 1.74, 2.94, 2.32);
  box('#464d50', 1.239, 1.278, 1.748, 2.911, 2.237);
  box('#626767', 1.291, 3.874, 2.862, 2.903, 2.171);
  for (const x of [1.764, 2.33, 3.238]) box('#5a6062', x, x + .068, 1.803, 2.829, .035);
  rounded('#363c3d', 3.626, 4.114, 1.739, 1.962, 2.10, .12, .038);
  rounded('#292f31', 3.54, 3.986, 1.91, 2.081, .764, .096, .041, -.552);
  box('#5c6466', 3.513, 3.581, 1.946, 2.039, .591, -.552);
  box('#31383a', 3.434, 3.998, 1.741, 2.188, .388, .092);
  box('#72888d', 3.422, 3.439, 1.976, 2.156, .305, .092);
  for (const z of [-.013, .061, .134, .207]) box('#a2adac', 3.413, 3.431, 1.889, 1.929, .038, z);
  for (const z of [-.65, .592]) tube('#484f51', .026, [1.382, 2.793, z], [3.589, 2.793, z]);
  // The screen and its rolled header share stations across the front.
  // Lower panels return behind the cab's side stripe at the same corners.
  const stations = [-1, -.988, -.961, -.919, -.857, -.779, -.689, -.54, -.38, -.2, 0, .2, .38, .54, .689, .779, .857, .919, .961, .988, 1];
  const screen = (u: number, v: number): Point =>
    [4.206 - .247 * v - .12 * u * u, 1.815 + 1.055 * v + .026 * u * u, 1.102 * u * (1 - .035 * v)];
  grid('#42555d', 20, 2, (i, j) => screen(-stations[i], j/2), true);
  for (const y of [0, 1]) {
    grid(rubber, 20, 1, (i, j) => {
      const [x, h, z] = screen(-stations[i], y);
      return [x + .012, h - .037+j * .073, z];
    });
    grid(red, 20, 2, (i, j) => {
      const u = -stations[i], [x, h, z] = screen(u, y);
      const t = y ? j/2 : 1-j/2;
      return [x - .022 * t, h+(y ? .137 : -.115) * t, z * (1 + .064 * t)];
    });
  }
  grid('#32383b', 20, 1, (i, j) => {
    const u = -stations[i], [x, h, z] = screen(u, 1);
    return [x + .067-j * .04, h - .096+j * .091, z];
  });
  const nose = (z: number, y: number, out = 0): Point => {
    const f = Math.abs(z)/1.23;
    const lip = .091 * THREE.MathUtils.smoothstep(y, .402, .582) - .096 * THREE.MathUtils.smoothstep(y, .839, .988);
    return [4.216 + lip - .048 * f * f - (.226+lip) * Math.max(0,(f - .733)/.267)**2.1 + out, y, z];
  };
  const course = (h: number[], colour: string, d = 0) =>
    grid(colour, 20, h.length-1,(i, j) => nose(-stations[i] * 1.23, h[j], d));
  course([.365, .424], rubber);
  course([.424, .582, .839, .934], white);
  course([.934, .966], rubber);
  course([.966, 1.105, 1.301], red);
  course([1.301, 1.56], white);
  course([1.56, 1.666, 1.773], red);
  course([1.712, 1.797], rubber, .008);
  for (const s of [-1, 1]) {
    // Chamfered corner intakes alongside the grille.
    for (let j = 0; j < 3; j++) {
      const y = 1.013 + j * .091;
      grid('#542128', 5, 1,(i, h) => nose(s * (.868 + .311 * (s > 0 ? 1 - i/5 : i/5)), y + .038 * h, .013));
    }
  }
  for (const s of [-1, 1]) {
    const z = s * 1.199;
    skirt(-4.18, 1.00, -1.72, 1.22, s, 1.22);
    skirt(1.19, 4.10, 2.76, 1.24, s, 1.19);
    grid(red, 4, 6,(i, j) => {
      const v = j/6, t = s > 0 ? 1-i/4 : i/4;
      const [x, y, z] = screen(s, v);
      return [x + .029 - .248 * t * t, y - .039+(v - .5) * .084, z+s * (.153 * t * (2-t))];
    });
    tube(rubber, .029, screen(s, 0), screen(s, 1), 8);
    const sidePane = (back: number, frontLow: number, frontHigh: number) => {
      const a: Point = [back, 1.84, z], b: Point = [frontLow, 1.84, z], c: Point = [frontHigh, 2.855, z * .974], d: Point = [back, 2.855, z * .974];
      if (s > 0) quad('#42555d', a, b, c, d, undefined, true);
      else quad('#42555d', b, a, d, c, undefined, true);
      for (const [p, q] of [[a, b], [b, c], [c, d], [d, a]]) tube(rubber, .026, p, q, 6);
    };
    sidePane(1.32, 2.42, 2.42); sidePane(2.56, 4.075, 3.82);
    box(red, 2.44, 2.55, 1.76, 2.92, .085, z * .984);
    box(red, 1.20, 1.32, 1.76, 2.92, .095, z * .984);
    tube(red, .056, [4.075, 1.80, z], [3.82, 2.90, z * .973], 8);
    // A front and rear seat with a head restraint, visible through opposite panes.
    for (const x of [1.61, 2.87]) {
      rounded('#41494b', x - .20, x + .27, 1.72, 1.86, .57, .07, .045, s * .56);
      rounded('#373e40', x - .20, x - .07, 1.78, 2.28, .56, .06, .036, s * .56);
      for (const offset of [-.083, .083]) tube(steel, .012, [x - .141, 2.253, s * .56+offset], [x - .141, 2.347, s * .56+offset]);
      rounded('#454d4d', x - .193, x - .039, 2.306, 2.489, .347, .059, .059, s * .56);
      tube('#32383a', .023, [x - .124, 2.307, s * .768], [x + .165, 1.863, s * .323]);
    }
    tube(rubber, .019, [4.208, 1.793, s * .762], [4.196, 2.012, s * .312]);
    tube(rubber, .016, [4.113, 1.961, s * .897], [4.201, 2.045, s * .097]);
    tube(steel, .017, [1.348, 2.526, z], [2.378, 2.526, z]);
    for (const x of [1.28, 2.49, 3.95]) box('#7f1920', x, x + .014, 1.09, 1.76, .012, s * 1.233);
    box(white, 1.18, 3.97, 1.301, 1.56, .018, s * 1.234);
    const a = 2.504, b = 3.734, face = s * 1.246;
    quad('#ffffff', [s > 0 ? a : b, 1.32, face], [s > 0 ? b : a, 1.32, face], [s > 0 ? b : a, 1.55, face], [s > 0 ? a : b, 1.55, face], doorWord);
    for (const x of [1.38, 2.63]) rounded(rubber, x, x + .18, 1.605, 1.665, .035, .018, .008, s * 1.236);
    for (const x of [1.591, 3.683]) {
      box('#33393a', x - .299, x + .287, .394, 1.082, .061, s * 1.165);
      for (const h of [.407, .731]) {
        box(steel, x - .278, x + .275, h, h + .048, .249, s * 1.155);
        deck(x - .278, x + .275, h + .051, .252, s * 1.155);
        box('#d3d5ca', x - .282, x + .28, h + .029, h + .069, .039, s * 1.271);
        for (const k of [-1, 1]) box('#4f5556', x+k * .244 - .019, x+k * .244 + .019, h + .049, h + .278, .092, s * 1.195);
      }
      const railX = x > 3 ? 3.855 : 1.356;
      tube(alloy, .023, [railX, 1.164, s * 1.264], [railX, 1.713, s * 1.264]);
      for (const y of [1.175, 1.699]) tube(steel, .021, [railX, y, s * 1.221], [railX, y, s * 1.265]);
    }
    tube('#323739', .035, [3.76, 2.72, s * 1.16], [3.87, 2.71, s * 1.43]);
    tube('#323739', .03, [3.87, 2.71, s * 1.43], [3.87, 2.16, s * 1.43]);
    rounded(rubber, 3.80, 3.97, 2.13, 2.57, .19, .058, .035, s * 1.42);
    box('#85969a', 3.795, 3.805, 2.18, 2.52, .145, s * 1.42);

    for (const [x0, x1, low] of [[-4.10, -2.57, 1.15], [-2.49, -.93, 1.16], [-.85, .90, .67]]) {
      const frame = s * 1.235, skin = s * 1.251;
      box(rubber, x0, x1, low, 2.72, .024, frame);
      const l = s > 0 ? x0 + .046 : x1 - .046, r = s > 0 ? x1 - .046 : x0 + .046;
      quad('#ffffff', [l, low + .05, skin], [r, low + .05, skin], [r, 2.68, skin], [l, 2.68, skin], shutter);
      box(alloy, x0 + .035, x1 - .035, low + .03, low + .095, .045, skin);
      const mid = (x0 + x1) / 2;
      box(rubber, mid - .145, mid + .145, low + .12, low + .20, .040, skin);
      tube(steel, .021, [mid - .112, low + .165, skin + s * .024], [mid + .112, low + .165, skin + s * .024]);
      box(steel, x0 - .014, x0 + .012, low, 2.74, .027, skin);
    }
    // The side outlet is also where the deployed brigade hose starts.
    const px = -3.70;
    box('#434b4d', px - .32, px + .32, .71, 1.14, .024, s * 1.227);
    tube(alloy, .13, [px, .97, s * 1.227], [px, .97, s * 1.275], 12);
    tube('#535a5b', .085, [px, .97, s * 1.276], [px, .97, s * 1.288], 10);
    for (const x of [-3.18, -.56, .70]) box('#dc9b43', x, x + .085, .63, .675, .028, s * 1.235);
    box('#e1da83', -4.10, .94, 2.77, 2.818, .025, s * 1.225);
    box('#747d7d', -4.10, .95, 2.94, 3.00, .08, s * 1.16);
    for (const x of [-3.91, -1.71, .78]) tube(steel, .023, [x, 2.98, s * 1.16], [x, 3.15, s * 1.16]);
    tube(alloy, .026, [-4.02, 3.15, s * 1.16], [.90, 3.15, s * 1.16]);
  }
  add(new THREE.TorusGeometry(.20, .023, 6, 20).rotateY(Math.PI / 2 - .42), rubber, 3.58, 2.02, -.57);
  tube('#363d40', .052, [3.83, 1.75, -.57], [3.58, 2.02, -.57]);
  // Lettered white waist, tapered cooling aperture and lower towing beam.
  endFace(4.222, 0, 1.308, 1.426, .244, frontWord);
  const intake = (c: string, lo: number, hi: number, a: number, b: number, d: number) =>
    grid(c, 12, 1,(i, j) => nose((1-i/6) * (j?b:a), j?hi:lo, d));
  intake('#171c1e', .961, 1.298, .693, .872, .012);
  for (let j = 0; j < 4; j++) {
    const half = .673+j * .041, y=.987+j * .077;
    intake('#444d50', y, y + .047, half, half + .017, .028);
    intake('#939c9e', y + .034, y + .046, half, half + .014, .032);
  }
  intake('#272c30', .458, .766, .489, .584, .016);
  for (let i=-3;i<=3;i++) box('#555e61', 4.306, 4.323, .545, .741, .027, i * .143);
  box('#2c3236', 4.312, 4.344, .494, .662, .578);
  endFace(4.346, 0, .521, .528, .116, plate);
  for (const s of [-1, 1]) {
    const bezel = [[.511, .684, 1.012], [.564, .613, 1.087], [.766, .677, 1.149], [.854, .759, 1.129], [.876, .801, 1.072]];
    const lightFace = (i: number, j: number, d: number, shrink=0): Point => {
      const [y, a, b] = bezel[j], f=s>0 ? 1-i/8 : i/8;
      return nose(s * (a+shrink+(b-a-2 * shrink) * f), y+shrink * (1-j/2), d);
    };
    grid('#1d2327', 8, 4,(i, j) => lightFace(i, j, .013));
    grid('#525e64', 8, 4,(i, j) => lightFace(i, j, .022, .025));
    for (const [z, r] of [[.756, .084], [.953, .07]]) {
      const circle = (i: number, size: number, d: number) => {
        const a = i * Math.PI/7;
        return nose(s * z-Math.cos(a) * r * size, .702+Math.sin(a) * r * size, d);
      };
      grid(alloy, 14, 1,(i, j) => j ? circle(i, .794, .049) : circle(i, 1.153, .028));
      grid('#879296', 14, 1,(i, j) => j ? circle(i, .536, .058) : circle(i, .812, .049));
      grid('#fff6d8', 14, 1,(i, j) => j ? circle(i, .03, .063) : circle(i, .544, .058));
    }
    grid('#75878e', 8, 4,(i, j) => lightFace(i, j, .077, .022), true);
    grid('#ecece7', 8, 1,(i, j) => nose(s * (.756 + .302 * (s > 0 ? 1 - i/8 : i/8)), .812+j * .023, .086));
    grid('#e6a14a', 6, 1,(i, j) => nose(s * (.712 + .282 * (s > 0 ? 1 - i/6 : i/6)), .566+j * .029, .085));
    rounded(rubber, 3.54, 3.86, 3.05, 3.20, .32, .055, .025, s * .65);
    rounded('#214c85', 3.53, 3.87, 3.204, 3.39, .73, .065, .035, s * .62);
    rounded(rubber, -3.98, -3.62, 2.95, 3.29, .37, .04, .012, s * 1.0);
    rounded('#285891', -3.95, -3.65, 3.285, 3.395, .31, .052, .025, s * 1.0);
  }
  box('#51595b', 3.56, 3.84, 3.18, 3.25, 1.83);
  for (const s of [-1, 1]) for (let j = 0; j < 5; j++) {
    const z = s * (.366+j * .131);
    box('#6e98b9', 3.866, 3.883, 3.241, 3.344, .096, z);
    box('#9cb7ca', 3.884, 3.887, 3.274, 3.301, .075, z);
  }

  deck(-4.10, .98, 2.95, 2.30);
  for (const z of [.43, .91]) for (const h of [3.035, 3.145])
    box(alloy, -3.80, .68, h, h + .052, .045, z);
  for (let x = -3.71; x < .67; x += .30) tube(steel, .022, [x, 3.085, .44], [x, 3.085, .90]);
  for (const z of [-.61, -.88]) {
    tube('#3a4242', .089, [-3.55, 3.047, z], [.43, 3.047, z], 16);
    for (const x of [-3.55, -2.25, -.62, .32]) tube(alloy, .098, [x, 3.047, z], [x + .095, 3.047, z], 12);
  }
  rounded(steel, -3.75, -2.55, 2.98, 3.24, .58, .055, .026, -.06);
  tube('#7d8380', .145, [.96, 2.95, 0], [.96, 3.2, 0]);
  tube(red, .126, [.96, 3.19, 0], [1.39, 3.2, 0]);
  tube('#515a5c', .118, [1.36, 3.20, 0], [1.70, 3.20, 0], 14, .076);

  // Rear working bay, flanked by upright combination lamps and a fold-down step.
  box(rubber, -4.24, -4.17, .76, 2.77, 1.87);
  endFace(-4.247, 0, 1.68, 1.78, 1.035, shutter);
  box(steel, -4.27, -4.21, 1.64, 1.70, 1.80);
  box('#667072', -4.25, -4.20, .83, 1.61, 1.78);
  box('#454d51', -4.272, -4.233, 1.181, 1.634, 1.204);
  endFace(-4.28, 0, 1.21, 1.13, .395, gauges);
  for (const z of [-.175, .006]) {
    add(new THREE.TorusGeometry(.074, .009, 5, 16).rotateY(-Math.PI/2), alloy, -4.289, 1.424, z);
  }
  box(steel, -4.31, -4.26, 1.603, 1.628, 1.21);
  box(rubber, -4.296, -4.231, 1.742, 1.799, .398);
  tube(alloy, .014, [-4.312, 1.771, -.177], [-4.312, 1.771, .177]);
  for (const s of [-1, 1]) {
    const z = s * .56;
    tube('#474e51', .169, [-4.241, 1.016, z], [-4.286, 1.016, z], 16);
    tube('#a2aaa8', .125, [-4.268, 1.016, z], [-4.368, 1.016, z], 16);
    tube('#373b3d', .098, [-4.365, 1.016, z], [-4.374, 1.016, z], 14);
    add(new THREE.TorusGeometry(.124, .017, 5, 16).rotateY(-Math.PI/2), alloy, -4.372, 1.016, z);
    for (let i = 0; i < 4; i++) {
      const a = i * Math.PI/2;
      add(new THREE.BoxGeometry(.061, .053, .047).rotateX(a), steel, -4.359, 1.016 + .143 * Math.cos(a), z + .143 * Math.sin(a));
    }
    box('#a9adab', -4.389, -4.37, .996, 1.037, .151, z);
    box('#474e4d', -4.268, -4.231, 1.266, 1.577, .196, s * .732);
    for (const y of [1.338, 1.484]) tube(y > 1.4 ? '#b83826' : '#537493', .041, [-4.261, y, s * .731], [-4.304, y, s * .731], 10);
    box(rubber, -4.246, -4.18, .62, 1.51, .215, s * 1.055);
    for (const [y, c] of [[.72, '#b3161b'], [.91, '#c88237'], [1.10, '#b3161b']] as const)
      box(c, -4.261, -4.239, y, y + .14, .17, s * 1.055);
    tube(alloy, .028, [-4.29, 1.72, s * 1.063], [-4.29, 2.61, s * 1.063]);
  }
  rounded('#5c6565', -4.37, -4.03, .38, .55, 2.33, .065, .02);
  deck(-4.37, -4.24, .555, 2.21);
  endFace(-4.246, 0, 2.79, 2.24, .13, chevrons);
  endFace(-4.374, 0, .405, 2.14, .12, chevrons);
  endFace(-4.266, 0, .675, .52, .112, plate);
}
