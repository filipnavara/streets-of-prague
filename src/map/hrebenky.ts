import type { TinMesh } from '../tin.ts';

// Na Hřebenkách into Švédská (50.07526, 14.38891). A narrow trench
// in the elevation scan follows the bend. The terrain interpolates
// across it unevenly, leaving several short dips on the carriageway.
export function fitHrebenkyBend(mesh: TinMesh) {
  const x = -5489.76, y = 1739.12;
  const [west, south, east, north] = mesh.box;
  if (x < west || x > east || y < south || y > north) return;

  for (let i = 0; i + 1 < mesh.first.length; i++) {
    const dx = mesh.coords[i * 2] + west - x, dy = mesh.coords[i * 2 + 1] + south - y;
    if (Math.abs(dy) > 19 || dx < -9 || dx > 19) continue;
    // Follow the turn, easing out beyond the kerbs and at both ends.
    const centre = 1.4 + .032 * dy * dy;
    const edge = Math.max(Math.abs(dx - centre) - 4, Math.abs(dy - 1) - 10, 0);
    if (edge >= 6) continue;
    const t = edge / 6, weight = 1 - t * t * (3 - 2 * t);
    // Plane in metres above sea level fitted to the two approaches.
    const grade = 264.50 + .047 * dy - .028 * dx;
    for (let k = mesh.first[i]; k < mesh.first[i + 1]; k++) {
      if (mesh.side[k] === 0) mesh.height[k] += weight * (grade - mesh.height[k]);
    }
  }
}
