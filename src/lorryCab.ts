// European forward-control cabs. All section heights and offsets are in
// metres. The visor, wing returns and lenses follow the cab pressings.
import * as THREE from 'three';
import { HEADLAMP, strut, type Point3, type VehicleBuilder } from './commercialGeometry.ts';
import { fleetPlate } from './vehicleLettering.ts';
import { drivingPosition } from './commercialCab.ts';

const paint = '#ffffff', trim = '#24292c', rubber = '#181e20', steel = '#9b9e9c', lamp = '#b7c8ce';
const dark = '#34393b', cover = '#435261';
const bright = '#d7d9d4', glass = '#223540', charcoal = '#3a4042';
type Pair = [number, number];

export function lorryCab(b: VehicleBuilder, n: number, back: number, width: number, sleeper: boolean) {
  const { add, box, rounded, panel } = b;
  const w = width / 2 - (sleeper ? .061 : .094), axle = n - 1.1;
  const sill = sleeper ? 1.923 : 1.607, top = sleeper ? 3.018 : 2.598;
  const roof = sleeper ? 3.827 : 3.024, door = n - (sleeper ? 1.792 : 1.678);
  const stations: Point3[] = [
    // Height, setback at centre, return depth at the front corners.
    [.318, .087, .245], [.424, -.012, .302], [.607, -.041, .337],
    [.843, -.028, .347], [.913, .017, .321], [1.124, .006, .309],
    [sill - .176, .022, .338], [sill, .067, .363], [sill + .093, .074, .368],
    [top, sleeper ? .268 : .231, .316], [top + .088, .275, .321],
    [top + .158, .339, .349], [top + (sleeper ? .351 : .262), sleeper ? .453 : .541, .343],
    [roof - .094, sleeper ? .814 : .988, .29], [roof, sleeper ? 1.104 : 1.163, .216],
  ];
  const sample = (y: number, key: number) => {
    const end = stations.findIndex(p => p[0] >= y), i = end < 0 ? stations.length - 1 : Math.max(1, end);
    const a = stations[i - 1], b = stations[i];
    return a[key] + (b[key] - a[key]) * THREE.MathUtils.clamp((y - a[0]) / (b[0] - a[0]), 0, 1);
  };
  // Step the upper rear wall away from the refrigeration pack.
  const rear = (y: number) => back + (sleeper ? 0 : .196 * THREE.MathUtils.smoothstep(y, top - .041, top + .155));
  const hip = (y: number) => w - .045 * Math.max(0, y - sill) - .092 * Math.max(0, (y - top) / (roof - top)) ** 2;
  const front = (y: number, z: number) => {
    const t = Math.abs(z) / hip(y);
    return n - sample(y, 1) - .055 * t * t - sample(y, 2) * Math.max(0, (t - .714) / .286) ** 2.42;
  };
  const face = (z: number, y: number, d = 0): Point3 => [front(y, z) + d, y, z];
  function surface(colour: string, nx: number, ny: number, pt: (i: number, j: number) => Point3) {
    const xyz: number[] = [], ids: number[] = [];
    for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) {
      const k = xyz.length / 3;
      xyz.push(...pt(i, j));
      if (i && j) ids.push(k - nx - 2, k - nx - 1, k, k - nx - 2, k, k - 1);
    }
    const g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.Float32BufferAttribute(xyz, 3));
    g.setIndex(ids); g.computeVertexNormals();
    if (colour === glass || colour === cover) g.userData.cabWindow = true;
    add(g, colour, 0, 0, 0);
  }
  const spans = [-1, -.989, -.965, -.932, -.885, -.832, -.768, -.71, -.54, -.28, 0, .28, .54, .71, .768, .832, .885, .932, .965, .989, 1];
  function band(heights: number[], colour: string, d = 0, points = spans) {
    surface(colour, points.length - 1, heights.length - 1, (i, j) => {
      const y = heights[j];
      return face(-points[i] * hip(y), y, d);
    });
  }
  band([.318, .424], charcoal);
  band([.424, .607, .843], sleeper ? paint : '#51585b');
  band([.843, .883], trim);
  band([.883, .913, 1.124, sill - .176, sill], paint);
  const screen = [-.916, -.888, -.837, -.775, -.687, -.525, -.295, 0, .295, .525, .687, .775, .837, .888, .916];
  band([sill, sill + .093], rubber);
  band([sill + .093, top], glass, 0, screen);
  band([top, top + .088], trim);
  band(stations.slice(10).map(p => p[0]), paint);
  // A shallow brow folds down over the top of the windscreen.
  band([top - .092, top - .041, top + .024], charcoal, .069);
  band([top - .088, top - .076], steel, .075);
  surface(paint, spans.length - 1, 1, (i, j) => {
    const z = -spans[i] * hip(roof);
    return [j ? rear(roof) : front(roof, z), roof, z];
  });
  const rearWall = [1.046, sill, top, ...stations.slice(10).map(p => p[0])];
  surface(paint, 1, rearWall.length - 1, (i, j) => {
    const y = rearWall[j];
    return [rear(y), y, (i ? 1 : -1) * hip(y)];
  });
  if (sleeper) {
    // Tall tapered side extensions funnel air into the gap at the trailer.
    for (const k of [-1, 1]) {
      const ext = [1.208, 2.013, top, top + .351, roof - .094, roof];
      surface(paint, 2, ext.length - 1, (i, j) => {
        const y = ext[j], t = k > 0 ? 2 - i : i;
        return [back + .008 - t * (.168 + j * .014), y, k * (hip(y) + .008 + t * .026)];
      });
      box(trim, back - .039, back + .022, 1.176, top, .061, k * (w - .027));
    }
    surface(paint, 4, 1, (i, j) => [back + .008 - j * .536, roof + j * .104 - .013 * (i - 2) ** 2,
      (i - 2) * (hip(roof) + j * .053) / 2]);
  }
  box(trim, back + .045, n - .411, 1.173, sill - .115, 2 * w - .109);
  box('#494c4e', back + .082, back + .108, sill - .083, top, 2 * hip(top) - .13);
  box('#33393a', n - .541, n - .215, sill + .014, sill + .107, 1.829);
  box('#b0aba0', back + .093, n - .651, top - .041, top, 2 * hip(top) - .139);
  if (sleeper) {
    box('#474e51', back + .09, door - .037, 1.394, sill + .011, 2 * w - .208);
    box('#737979', back + .097, door - .062, sill, sill + .09, 2 * w - .254);
  }
  drivingPosition(b, n - 1.05, sill - .032, -w * .509, n - .163, top - .025);
  box('#454b50', n - 1.31, n - .839, sill - .23, sill + .053, .459, w * .5);
  add(new THREE.BoxGeometry(.111, .556, .455).rotateZ(.126), '#555c61', n - 1.283, sill + .284, w * .5);
  box('#444a50', n - 1.398, n - 1.274, sill + .523, sill + .675, .275, w * .5);

  // Tapered cooler inlet and bumper. The day cab has three bright blades
  // under the service flap. The sleeper has a deep grille with twin ledges.
  const intake = (rows: Pair[], colour: string, d: number, steps = 10) =>
    surface(colour, steps, rows.length - 1, (i, j) => face(rows[j][1] * (1 - 2 * i / steps), rows[j][0], d));
  const mouth: Pair[] = sleeper ? [[.417, .548], [.548, .635], [.812, .742], [.974, .783], [1.278, .828], [1.485, .813], [1.549, .767]]
    : [[.887, .672], [.948, .731], [1.222, .808], [1.359, .822], [1.409, .787]];
  intake(mouth, '#53595a', .018);
  intake(mouth.map(([y, w], i) => [y + (i === 0 ? .022 : i === mouth.length - 1 ? -.022 : 0), w - .033]), rubber, .026);
  if (!sleeper) intake([[.406, .522], [.478, .607], [.719, .674], [.755, .663]], rubber, .014);
  for (const [y, half] of (sleeper ? [[.563, .593], [.793, .688], [1.019, .748], [1.245, .77], [1.433, .758]]
    : [[.491, .548], [.644, .585], [.993, .679], [1.152, .725], [1.306, .766]])) {
    intake([[y - .021, half - .016], [y, half], [y + .028, half + .003]], sleeper ? charcoal : '#53595b', .045, 6);
    intake([[y + .018, half], [y + .031, half]], sleeper && y < 1.27 ? '#656c6e' : steel, .052, 6);
  }
  if (sleeper) {
    intake([[1.587, .719], [1.698, .773], [1.809, .771]], trim, .014);
    intake([[1.793, .754], [1.814, .756]], steel, .024);
    for (let i = -5; i <= 5; i++) {
      const z = i * .109;
      add(strut(face(z, .945, .032), face(z, 1.453, .036), .005, 4, true), '#373e41', 0, 0, 0);
    }
  }
  // Reflective European plates in the bumper recess.
  box(trim, n + .04, n + .108, .431, .598, .564);
  box('#e4e6df', n + .108, n + .116, .453, .577, .523);
  box('#204887', n + .116, n + .12, .454, .576, .047, .238);
  add(fleetPlate(sleeper ? '7A21645' : '3A75182', 1), '#22292d', n + .118, .478, -.023);
  const badge = sleeper ? 1.695 : 1.489;
  intake([[badge - .031, .139], [badge + .035, .139]], '#aaafad', .043, 3);
  for (const side of [-1, 1]) {
    const p = (i: number, nx: number) => side > 0 ? nx - i : i;
    const corner = (a: number, b: number, h: number[], colour: string, d = 0) =>
      surface(colour, 4, h.length - 1, (i, j) => face(side * (a + (b - a) * p(i, 4)/4) * hip(h[j]), h[j], d));
    corner(.916, 1, [sill + .093, top], paint);
    corner(.906, .932, [sill + .093, top], trim, .009);
    corner(.251, .387, [top + .031, top + .066], '#e3b761', .009);
    corner(.838, .916, [top + .033, top + .071], '#edcf99', .011);
    const wing = (h: number[], colour: string, start: number, end: number, d = 0) =>
      surface(colour, 1, h.length - 1, (i, j) => {
        const y = h[j], z = side * hip(y);
        return [(i ? side : -side) > 0 ? (end === n ? front(y, z) : end) : start === back ? rear(y) : start, y, z + d * side];
      });
    const shoulder = [sill, sill + .093, top, ...stations.slice(10).map(p => p[0])];
    wing(shoulder.slice(2), paint, back, n);
    wing([1.101, sill - .176, sill], paint, back, n);
    wing([sill, sill + .093, top], paint, back, door);
    wing([sill, sill + .093], trim, door, n);
    wing([sill + .093, top - .077], glass, door + .056, n);
    wing([sill + .093, top - .077], trim, door, door + .056);
    wing([top - .077, top], trim, door, n);
    wing([sill + .108, top - .076], trim, door + .304, door + .333, .009);
    wing([.633, 1.104, sill, top], trim, door - .022, door - .008, .012);
    wing([sill - .163, sill - .067], trim, door + .081, door + .356, .019);
    wing([sill - .132, sill - .103], steel, door + .113, door + .317, .029);
    wing([1.124, 1.139], trim, door, n, .009);
    wing([1.162, 1.184], '#42484a', door + .048, n - .522, .006);
    if (sleeper) {
      wing([1.025, 1.041], trim, back + .075, door - .021, .011);
      wing([sill + .032, sill + .059], trim, back + .073, door - .042, .011);
      wing([1.046, sill + .059], trim, back + .065, back + .075, .011);
      wing([1.412, 1.454], trim, back + .124, back + .289, .016);
    }
    const z = side * w;
    // The mudguard is a real opening, with an inset dark return and flared lip.
    const arch = (i: number, r: number, dz: number): Point3 => {
      const a = i * Math.PI / 14;
      return [axle + r * Math.cos(a), .5 + r * Math.sin(a), z + side * dz];
    };
    surface(paint, 14, 1, (i, j) => {
      const [x, y] = arch(p(i, 14), .608, 0);
      return [x, j ? 1.115 : y, z];
    });
    surface(sleeper ? paint : charcoal, 14, 1, (i, j) => arch(p(i, 14), j ? .611 : .558, j ? .008 : .064));
    surface(trim, 14, 1, (i, j) => arch(p(i, 14), .558, j ? .064 : -.354));
    wing([.508, 1.103], sleeper ? paint : charcoal, back, axle - .603);
    // The treads turn in behind the lamps. Set the well into the side
    // pressing and close its forward end against the curved bumper.
    const step = n - .505;
    const stepY = sleeper ? [ .404, .643, .883 ] : [ .425, .728 ];
    const stepTop = sleeper ? 1.095 : .94;
    const cornerX = (y: number) => front(y, z);
    const stop = n - .251;
    surface(trim, 1, 1, (i, j) => [i === (side > 0 ? 1 : 0) ? stop : step, j ? stepTop : .388, z - side * .161]);
    surface(sleeper ? paint : charcoal, 1, 4, (i, j) => {
      const y = [.38, .607, .843, .913, 1.104][j], t = side > 0 ? i : 1-i;
      return [t ? cornerX(y) : step, y, z];
    });
    for (const y of stepY) {
      box(trim, step + .009, n - .233, y, y + .163, .067, z - side * .021);
      box(steel, step + .016, n - .213, y, y + .032, .153, z - side * .019);
      for (let j = 0; j < 3; j++) box(dark, step + .031, n - .224, y + .032, y + .037, .015, z + side * (.031 - j * .042));
    }
    wing([stepTop, 1.112], paint, step, n);
    corner(.864, 1, [.386, .422, .488], sleeper ? paint : charcoal, .018);
    // A broad swept housing on the rigid, a tall hooked one on the tractor.
    const lights = (rows: Point3[], colour: string, d: number, cols = 8) =>
      surface(colour, cols, rows.length-1,(i, j) => {
        const [y, a, b] = rows[j];
        return face(side * (a + (b-a) * p(i, cols)/cols), y, d);
      });
    const outline: Point3[] = sleeper ? [[.495, .738, 1.02], [.561, .721, 1.114], [.819, .823, 1.158], [1.101, .896, 1.135], [1.274, .978, 1.096]]
      : [[.548, .701, .969], [.603, .658, 1.063], [.756, .677, 1.097], [.828, .72, 1.076]];
    lights(outline, rubber, .023);
    const lightZ = sleeper ? .973 : .806, lightY = sleeper ? .826 : .695;
    for (const [x, y, r] of [[lightZ, lightY, .072], [sleeper ? .913 : .976, sleeper ? .656 : .705, .051]]) {
      const ring = (i: number, scale: number, d: number) => {
        const angle = Math.PI * i / 6;
        return face(side * x - Math.cos(angle) * r * scale, y + Math.sin(angle) * r * scale, d);
      };
      surface(steel, 12, 1,(i, j) => j ? ring(i, .81, .051) : ring(i, 1.13, .034));
      surface(lamp, 12, 1,(i, j) => j ? ring(i, .437, .056) : ring(i, .814, .05));
      const [cx, cy, cz] = ring(0, 0, .056);
      add(new THREE.CircleGeometry(r * .451, 12).rotateY(Math.PI / 2), HEADLAMP, cx, cy, cz);
    }
    // The two reflectors share a cover. The guide runs along its rim.
    lights(outline, cover, .077);
    if (sleeper) {
      lights([[.533, .77, .817], [.809, .862, .896], [1.087, .926, .965], [1.213, .985, 1.035]], bright, .085, 2);
      lights([[.535, .78, 1.013], [.563, .79, 1.056]], bright, .085);
      lights([[1.132, 1.028, 1.116], [1.194, 1.036, 1.105]], '#edac43', .084, 3);
    } else {
      lights([[.776, .741, 1.057], [.802, .759, 1.047]], bright, .083);
      lights([[.598, 1.027, 1.063], [.745, 1.042, 1.093]], '#e6a14a', .084, 2);
    }
    // Mirror arms and twin panes. Anchor them to the window posts.
    const x = n - .551, outside = side * (w + .183);
    for (const h of [sill + .145, top - .052]) {
      add(strut([x - .161, h, z-side * .033], [x + .043, h, outside], .024, 6, true), trim, 0, 0, 0);
    }
    add(strut([x + .043, sill + .145, outside], [x + .043, top - .052, outside], .024, 6), trim, 0, 0, 0);
    for (const [h, height] of [[top - .354, .395], [top - .654, .161]]) {
      rounded(trim, x - .089, x + .051, h-height * .5, h+height * .5, .204, .043, 0, outside);
      box('#869899', x - .097, x - .089, h-height * .44, h+height * .44, .171, outside);
    }
    // Linked wiper arms sit just ahead of the raked windscreen.
    add(strut(face(side * .78, sill + .016, .041), face(side * .357, sill + .195, .067), .013, 5), trim, 0, 0, 0);
    add(strut(face(side * .088, sill + .167, .067), face(side * .891, sill + .257, .067), .014, 5), trim, 0, 0, 0);
  }
}
