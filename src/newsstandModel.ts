import * as THREE from 'three';
import { box, finish, join, rod, type Swatch } from './furnitureParts.ts';

const sign: Swatch = [4.5, 3.5, 507.5, 66.5], daily: Swatch = [4.5, 372.5, 201.5, 499.5];
function cover(i: number): Swatch {
  const x = 4 + 128 * (i % 4), y = 74 + 148 * Math.floor(i / 4);
  return [x + .5, y + .5, x + 119.5, y + 139.5];
}
const page = (w: number, h: number, patch: Swatch) => finish(new THREE.PlaneGeometry(w, h), '#ffffff', patch);

// Local +z faces the pavement. The hatch has an actual opening above the sill.
export function newsstand(detail: boolean) {
  const green = '#56776a', trim = '#294f45', zinc = '#979e95', cream = '#ded6ba', wood = '#a08a6d';
  const parts = [box(3.22, .43, 2.08, 0, -.057, 0, '#89867b'),
    box(2.15, .16, .43, -.32, -.018, 1.20, '#a49f91'),
    box(3.2, 1.01, .08, 0, .65, .98, green),
    box(3.34, .15, 2.19, 0, 2.74, 0, trim), box(3.39, .065, 2.25, 0, 2.85, 0, zinc)];
  // The metal hatch slopes down towards its drip edge.
  parts.push(box(2.08, .045, .78, 0, 0, 0, green).rotateX(.18).translate(-.32, 2.28, 1.35));
  if (!detail) {
    parts.push(box(3.2, 2.53, 2.04, 0, 1.405, 0, green),
      box(2.01, 1.04, .025, -.32, 1.69, 1.027, '#413e36'),
      box(2.1, .055, .38, -.32, 1.135, 1.04, wood));
    return join(parts);
  }

  parts.push(box(3.12, 2.53, .10, 0, 1.405, -.966, green),
    page(2.98, 1.31, [211.5, 374.5, 426.5, 495.5]).translate(0, 1.82, -.913),
    box(.10, 2.53, 2.00, -1.55, 1.405, 0, green), box(.10, 2.53, 2.00, 1.55, 1.405, 0, green),
    box(.22, 1.27, .10, -1.46, 1.74, .965, green), box(.81, 1.27, .10, 1.17, 1.74, .965, green),
    box(3.22, .34, .12, 0, 2.51, .98, trim), page(2.48, .296, sign).translate(0, 2.515, 1.046),
    box(2.12, .071, .53, -.32, 1.126, .99, wood), box(2.14, .022, .037, -.32, 1.148, 1.251, zinc));
  // Corner folds, panel joints and a locked service door in the back.
  for (const x of [-1.57, 1.57]) for (const z of [-1, 1]) parts.push(box(.075, 2.46, .06, x, 1.37, z, trim));
  for (const x of [-.80, 0, .80]) parts.push(box(.018, .89, .012, x, .66, 1.024, trim));
  parts.push(box(.81, 1.99, .027, .61, 1.15, -1.023, trim), box(.76, 1.94, .03, .61, 1.15, -1.033, green),
    box(.12, .024, .056, .86, 1.10, -1.059, zinc));
  for (let i = 0; i < 4; i++) parts.push(box(.42, .017, .024, .61, .44 + i * .048, -1.059, trim));
  // Folded ribs on the underside of the steel hatch and the bar along its leading edge.
  for (const x of [-1.23, -.75, -.25, .26, .62]) parts.push(box(.022, .021, .73, 0, 0, 0, zinc)
    .rotateX(.18).translate(x, 2.246, 1.347));
  parts.push(box(2.11, .047, .032, -.32, 2.21, 1.734, zinc),
    box(3.15, .024, .023, 0, 1.05, 1.029, trim));
  for (const x of [-1.27, .63]) parts.push(rod([x, 1.92, 1.02], [x, 2.23, 1.59], .013, 6, zinc));
  for (const x of [-1.11, 0, 1.11]) parts.push(box(.016, .025, 2.17, x, 2.798, 0, '#b6b9aa'));

  // The shelves can be seen through either end of the hatch. Set the stock forward of
  // the back wall and leave space on the counter for the till and folded newspapers.
  for (let row = 0; row < 2; row++) {
    const y = 1.47 + row * .40;
    parts.push(box(2.86, .034, .33, 0, y, -.70, wood));
    for (let i = 0; i < 7; i++) {
      const x = -1.18 + i * .255 + row * .04, h = .265 + .022 * ((row + i) % 3);
      parts.push(page(.21, h, cover((i + row * 3) % 8)).rotateX(-.11).translate(x, y + h / 2 + .02, -.59));
    }
  }
  parts.push(box(.27, .093, .22, .39, 1.21, .89, '#3a3b36'),
    box(.23, .14, .034, 0, 0, 0, '#454943').rotateX(-.31).translate(.39, 1.305, .81),
    box(.34, .065, .257, -.91, 1.20, .97, '#c6bb9d'),
    page(.335, .246, daily).rotateX(-Math.PI / 2).translate(-.91, 1.235, .97));

  // Till keypad, a cup and the folded edges of a second stack of dailies.
  parts.push(box(.20, .007, .105, .39, 1.26, .927, '#9a9890'),
    rod([-.48, 1.163, .93], [-.48, 1.269, .93], .041, 10, cream, .047),
    finish(new THREE.CircleGeometry(.039, 10).rotateX(-Math.PI / 2).translate(-.48, 1.27, .93), '#624836'));
  for (let i = 0; i < 3; i++) parts.push(box(.111, .009, .011, .38, 1.265, .892 + i * .032, '#505450'));
  for (let i = 0; i < 4; i++) parts.push(box(.34, .003, .005, -.91 + i % 2 * .002, 1.179 + i * .012, 1.10, '#9c9788'));

  // A glazed notice case on the end wall, with a folded return round the frame.
  parts.push(box(.055, 1.14, .88, 1.615, 1.63, -.13, zinc),
    box(.058, 1.09, .83, 1.619, 1.63, -.13, '#58605c'),
    page(.742, .946, cover(5)).rotateY(Math.PI / 2).translate(1.65, 1.63, -.13));
  // Three tiers beside the window. Their wire lips hold the actual printed covers.
  parts.push(box(.72, 1.34, .045, 1.13, 1.55, 1.033, '#35443c'));
  for (let row = 0; row < 3; row++) {
    const y = 1.06 + row * .426;
    for (let i = 0; i < 3; i++)
      parts.push(page(.211, .294, cover((row * 3 + i) % 8)).rotateX(-.14).translate(.899 + i * .232, y + .15, 1.084));
    parts.push(box(.74, .024, .124, 1.13, y, 1.089, zinc),
      rod([.77, y + .081, 1.135], [1.49, y + .081, 1.135], .009, 5, zinc));
  }
  // Folded dailies in a shallow wire basket on the front, below the sill.
  for (const x of [-1.10, -.69]) parts.push(page(.387, .268, daily).rotateX(-.18).translate(x, .86, 1.075));
  parts.push(box(.85, .022, .14, -.895, .718, 1.081, zinc),
    rod([-1.32, .783, 1.13], [-.47, .783, 1.13], .009, 5, zinc));
  return join(parts);
}
