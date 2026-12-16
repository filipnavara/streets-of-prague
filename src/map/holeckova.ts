import { intersection } from 'polyclip-ts';
import type { GroundLevel } from '../ground.ts';
import type { TinMesh } from '../tin.ts';
import type { Ramp } from '../terrain.ts';
import type { TileJSON } from '../contracts.ts';
import { onPolygons, type Bounds, type Point2 } from './geo.ts';

// The lower landing of the stairs at 50.07638, 14.39910. The buffered
// foot tunnel continues past the wall and cuts across both traffic lanes.
const X = -4762.10, Y = 1866.51;
const point = (side: number, along: number): Point2 =>
  [X + .806 * side - .592 * along, Y + .592 * side + .806 * along];

export function fitHoleckova(tile: TileJSON): TileJSON {
  const [a, b, c, d] = tile.box;
  if (X < a || X > c || Y < b || Y > d || !tile.structures) return tile;
  const landing: Ramp = {
    w: 6.2, pts: [[...point(0, -2), 215.32], [...point(0, 2), 215.32], [...point(0, 5), 215.98]],
  };
  const clip = [[point(-40, -1.5), point(40, -1.5), point(40, 60), point(-40, 60)]];
  return { ...tile, structures: tile.structures.map(s =>
    s.kind === 'tunnel' && onPolygons(s.polys)(X, Y) ? { ...s, ramps: [...s.ramps ?? [], landing], polys: intersection(s.polys, clip) } : s) };
}

// Short returns between the staggered terraces run parallel to the
// stairs. Carry the opening through these faces as well as the front.
export function holeckovaLanding(x: number, y: number) {
  return Math.abs(x - X) < 5 && Math.abs(y - Y) < 5;
}

// Several coincident survey edges give the same kerb heights from
// 214.8 to 217.6 m. Fit their lower vertices to the adjacent road's
// measured grade, keeping the garden above the retaining wall intact.
export function fitHoleckovaKerb(mesh: TinMesh) {
  const [a, b, c, d] = mesh.box;
  if (X < a || X > c || Y < b || Y > d) return;
  for (let i = 0; i + 1 < mesh.first.length; i++) {
    const x = mesh.coords[i * 2] + a - X, y = mesh.coords[i * 2 + 1] + b - Y;
    const s = .755 * x + .655 * y, across = -.655 * x + .755 * y;
    if (s < -5 || s > 9 || across < -5 || across > 3) continue;
    for (let k = mesh.first[i]; k < mesh.first[i + 1]; k++) {
      if (mesh.height[k] < 220) mesh.height[k] = 215.32 - .045 * s;
    }
  }
}

// A single concrete portal across the staggered faces. Return its
// soffit and both jambs into the hill to meet the tiled lining.
export function holeckovaPortal(box: Bounds, levels: GroundLevel[],
  panel: (a: number[], b: number[], c: number[], d: number[], normal: number[]) => void) {
  if (X < box[0] || X > box[2] || Y < box[1] || Y > box[3]) return;
  const landing = levels.find(l => l.kind === 'tunnel' && onPolygons(l.polys)(X, Y));
  if (!landing) return;
  const floor = landing.height(X, Y);
  if (!Number.isFinite(floor)) return;
  const corner = (s: number, h: number, depth = -1.6) => {
    const [x, y] = point(s, depth);
    return [x, floor + h, -y];
  };
  const front = [.592, 0, .806];
  const inner = 2.8, outer = 3.5, top = 3.05, cap = 4.3;
  // Back the seams between terraces up to the garden above.
  panel(corner(-4, cap, .1), corner(-4, cap, 3), corner(-4, 7.2, 3), corner(-4, 7.2, .1), [-.806, 0, .592]);
  panel(corner(-4, cap, .1), corner(6, cap, .1), corner(6, 7.2, .1), corner(-4, 7.2, .1), front);
  panel(corner(outer, -.4, .1), corner(6, -.4, .1), corner(6, cap, .1), corner(outer, cap, .1), front);
  for (const sign of [-1, 1]) {
    const i = inner * sign, o = outer * sign;
    panel(corner(i, -.3), corner(o, -.3), corner(o, top), corner(i, top), front);
    for (const s of [i, o]) {
      const n = s === i ? -sign : sign;
      const h = s === i ? top : cap;
      panel(corner(s, -.3), corner(s, -.3, 3), corner(s, h, 3), corner(s, h), [.806 * n, 0, -.592 * n]);
    }
  }
  panel(corner(-outer, top), corner(outer, top), corner(outer, cap), corner(-outer, cap), front);
  for (const h of [top, cap]) {
    const s = h === top ? inner : outer;
    panel(corner(-s, h), corner(s, h), corner(s, h, 3), corner(-s, h, 3), [0, h === top ? -1 : 1, 0]);
  }
}
