import type { TileJSON } from '../contracts.ts';
import { onPolygons, type Bounds } from './geo.ts';

const X = -5753.35, Y = 2316.24;
const atWalkway = ([x0, y0, x1, y1]: Bounds) => x0 <= X && X <= x1 && y0 <= Y && Y <= y1;

// The enclosed walkway over Zátopkova (50.080446, 14.385223) is a
// single storey. The city shell extends it down through the road. Match
// its four surveyed corners so the adjoining stadium walls stay grounded.
export function raiseStrahovWalkway(pos: Float32Array, box: Bounds) {
  if (!atWalkway(box)) return;
  const corners = [[-5784.57, 2318.40], [-5784.45, 2313.24], [-5736.42, 2319.48], [-5736.29, 2314.33]];
  const vertices: number[] = [];
  let roof = -Infinity, base = Infinity;
  const matches = (j: number) => corners.some(([x, y]) => Math.abs(pos[j] - x) < .05 && Math.abs(pos[j + 2] + y) < .05);
  for (let i = 0; i < pos.length; i += 9) {
    if (!matches(i) || !matches(i + 3) || !matches(i + 6)) continue;
    for (let j = i + 1; j < i + 9; j += 3) {
      vertices.push(j);
      roof = Math.max(roof, pos[j]);
      base = Math.min(base, pos[j]);
    }
  }
  if (vertices.length !== 36 || roof - base < 8) return;
  // Move the underside and the wall feet together before generating
  // normals, window rows and street-level details.
  for (const j of vertices) if (pos[j] === base) pos[j] = roof - 4.5;
}

// The same enclosed corridor appears as a street-level slab in the
// older terrain. It carries no routed edges. Keep the two tunnels below
// it paired with their height grids when dropping the duplicate deck.
export function withoutWalkwayDeck(tile: TileJSON, heights: Float32Array[]): TileJSON {
  if (!atWalkway(tile.box) || !tile.structures) return tile;
  const i = tile.structures.findIndex(s => s.kind === 'bridge' && s.polys.length === 1 &&
    s.polys[0][0].length === 4 && onPolygons(s.polys)(X, Y));
  if (i < 0) return tile;
  const level = tile.structures[i].level;
  if (tile.drive?.some(e => e.level === level) || tile.walk?.some(e => e.level === level)) return tile;
  heights.splice(i, 1);
  return { ...tile, structures: tile.structures.filter((_, j) => j !== i) };
}
