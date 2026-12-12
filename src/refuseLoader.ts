// Fixed fittings around the moving bins on the rear loader. The hinges,
// footboards and two combs share the existing crew and bin centres.
import * as THREE from 'three';
import { strut, type VehicleBuilder } from './commercialGeometry.ts';
import { sideStrip } from './lorryRunningGear.ts';

export function refuseLoader({ add, box, panel }: VehicleBuilder, end: number, width: number) {
  const green = '#426e3d', dark = '#363c3b', steel = '#8b9090', worn = '#b3aea2', orange = '#c76a2a';
  const pivot = (x: number, y: number, z: number, r: number, depth: number, colour: string) =>
    add(new THREE.CylinderGeometry(r, r, depth, 10).rotateX(Math.PI / 2), colour, x, y, z);
  for (const x of [-3.892, -3.251, -2.482, -1.942]) box(dark, x, x + .112, .607, .856, 2.084);
  // Bent sheet floor, with the compactor face set back behind the curtains.
  const pan: [number, number][] = [[-4.425, 1.098], [-4.145, 1.036], [-3.941, 1.055], [-3.77, 1.129],
    [-3.644, 1.257], [-3.553, 1.491], [-3.492, 1.839], [-3.387, 1.839], [-3.441, 1.403],
    [-3.574, 1.173], [-3.762, .992], [-3.964, .931], [-4.26, .953], [-4.425, 1.014]];
  panel(steel, pan, 1.83);
  panel('#505754', [[-3.812, 1.31], [-3.665, 1.351], [-3.457, 1.981], [-3.557, 2.095]], 1.693);
  box(worn, -3.858, -3.692, 1.246, 1.337, 1.752);
  box(dark, -4.478, -4.316, .904, 1.032, 1.976);
  box(orange, -4.481, -4.281, 1.027, 1.104, 1.944);
  box(worn, -4.493, -4.344, 1.092, 1.115, 1.873);
  for (const side of [-1, 1]) {
    const z = side * 1.027;
    box(dark, -4.151, -1.497, .552, .874, .136, z);
    box(steel, -3.952, -1.657, .812, .867, .155, z);
    panel(green, [[-3.95, .779], [-3.955, 1.483], [-3.021, 1.701], [-2.806, 1.132], [-1.558, 1.146], [-1.63, .795]], .184, z);
    panel('#396738', [[-3.98, .834], [-3.97, 2.911], [-3.724, 2.798], [-3.245, 1.077], [-3.142, .838]], .066, z + side * .113);
    for (const x of [-3.705, -2.889, -2.437, -1.901]) {
      panel('#555e53', [[x - .123, .754], [x + .168, .762], [x + .209, 1.334]], .109, z+side * .126);
    }
    // A pin through each end of the visible diagonal ram.
    for (const [x, y, r] of [[-3.474, 1.477, .121], [-1.544, 3.051, .105]]) {
      pivot(x, y, side * 1.204, r, .168, dark);
      pivot(x, y, side * 1.298, r * .591, .033, steel);
      pivot(x, y, side * 1.319, r * .303, .019, dark);
    }
    for (const x of [-3.626, -2.692, -1.878]) sideStrip(add,'#db943e', x, x + .113, .781, .827, side * 1.203);
    const arm = side * .52;
    for (const dx of [-.203, .203]) {
      const centre = arm + dx;
      add(strut([-4.014, 1.002, centre], [-4.587, .558, centre], .064, 7), dark, 0, 0, 0);
      add(strut([-4.194, 1.003, centre], [-4.587, .558, centre], .038, 6), worn, 0, 0, 0);
      pivot(-4.066, .993, centre, .105, .142, orange);
      pivot(-4.575, .548, centre, .093, .173, dark);
    }
    box(orange, -4.682, -4.522, .518, .659, .809, arm);
    box(steel, -4.691, -4.638, .616, .671, .773, arm);
    for (let j = -4; j <= 4; j++) box(dark, -4.674, -4.598, .664, .745, .042, arm+j * .082);
    // Keep the 450 mm riding surface and the approach clear of the comb.
    const step = side * (width/2 - .32);
    panel(dark, [[-end + .031, .383], [-end + .599, .388], [-end + .609, .694], [-end + .477, .579]], .063, step);
    box('#c1a14a', -end - .009, -end + .052, .399, .449, .62, step);
    for (let j = -4; j <= 4; j++) box('#555957', -end + .037, -end + .408, .444, .451, .026, step+j * .061);
    box('#3a403e', -4.174, -4.124, 1.091, 1.64, .204, side * 1.073);
    for (const [y, colour] of [[1.207,'#b82229'], [1.373,'#c7ae48'], [1.487,'#56966a']] as const)
      add(new THREE.CylinderGeometry(.036, .039, .037, 8).rotateZ(Math.PI / 2), colour, -4.187, y, side * 1.074);
    box(dark, -4.107, -4.047, 2.863, 3.103, .301, side * 1.044);
    box('#df9841', -4.133, -4.105, 2.906, 3.066, .08, side * 1.158);
    box('#b3161b', -4.137, -4.096, 2.905, 3.066, .151, side * 1.03);
  }
}
