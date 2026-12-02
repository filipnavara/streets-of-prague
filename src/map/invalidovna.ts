import { difference } from 'polyclip-ts';
import type { Landmark, TileJSON } from '../contracts.ts';
import { boxOf, meet } from '../countrysideJoin.ts';
import { onPolygons } from './geo.ts';

// A mapped service area paves the entire quadrangle, including the four
// surveyed garden beds. Keep the cross paths and perimeter lane between them.
export function invalidovnaGarden(tile: TileJSON, landmark: Landmark): TileJSON {
  const court = landmark.polygons.find(rings => rings.length > 1)?.[1];
  if (!court || !tile.roads.road) return tile;
  const inside = onPolygons([[court]]);
  const beds = tile.areas.dtm_green?.filter(([ring]) => ring.every(([x, y]) => inside(x, y)));
  if (!beds?.length) return tile;
  const bounds = boxOf(court);
  const road = tile.roads.road.flatMap(rings => meet(boxOf(rings[0]), bounds)
    ? difference(rings, ...beds) : [rings]);
  return { ...tile, roads: { ...tile.roads, road } };
}
