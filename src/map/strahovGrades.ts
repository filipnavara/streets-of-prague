import type { TinMesh } from '../tin.ts';

// Short ridges across the downhill lanes. Fit the local grade and
// crossfall of the 1 m IPR ground scan, blending back to the original
// triangles over the shoulders. Use the same coordinates on both
// sides of the tile boundaries that cross Na Hřebenkách.
const grades = [
  // East and north in local metres, elevation above sea level, slopes, radii.
  { x: -5297.83, y: 1931.73, z: 286.28, east: -.059, north: -.013, rx: 12, ry: 6 }, // Na Hřebenkách
  { x: -5461.47, y: 1607.51, z: 240.87, east: -.058, north: .055, rx: 7, ry: 9 }, // Zapova
];

export function fitStrahovGrades(mesh: TinMesh) {
  const [west, south, east, north] = mesh.box;
  for (const g of grades) {
    if (g.x + g.rx < west || g.x - g.rx > east || g.y + g.ry < south || g.y - g.ry > north) continue;
    for (let i = 0; i + 1 < mesh.first.length; i++) {
      const x = mesh.coords[i * 2] + west - g.x, y = mesh.coords[i * 2 + 1] + south - g.y;
      const r = Math.max(Math.abs(x) / g.rx, Math.abs(y) / g.ry);
      if (r >= 1) continue;
      const t = Math.max(0, 2 * r - 1), weight = 1 - t * t * (3 - 2 * t);
      const z = g.z + g.east * x + g.north * y;
      for (let k = mesh.first[i]; k < mesh.first[i + 1]; k++) {
        const delta = z - mesh.height[k];
        if (mesh.side[k] === 0 && Math.abs(delta) < .6) mesh.height[k] += weight * delta;
      }
    }
  }
}
