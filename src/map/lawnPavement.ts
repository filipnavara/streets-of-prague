import type { TileJSON } from '../contracts.ts';
import { segDist } from '../network.ts';
import { onPolygons, type Bounds, type Polygons } from './geo.ts';
import type { TreeSpot } from './vegetation.ts';
import type { RoadSection } from '../road-grade.ts';

type Layers = Record<string, Polygons | undefined>;
export interface PavementTile {
  roads?: Layers;
  areas?: Layers;
  terraces?: { polys: Polygons }[];
}

export const lawnLayers = ['dtm_green', 'verge', 'lawn', 'ipr_lawn', 'park', 'meadow'];
const lawn = (areas: Layers) =>
  onPolygons(lawnLayers.flatMap((k) => areas[k] ?? []));

// Walk from a straight carriageway edge through contiguous paving to grass.
// Keep the road's longitudinal grade. The uphill bank starts past the stones.
export function lawnSections(
  { roads, areas, terraces }: PavementTile,
  box: Bounds,
  read: (x: number, y: number) => number,
  ref: number,
) {
  const result: RoadSection[] = [];
  if (!roads?.road || !areas || !(roads.pavement || roads.pavement_asphalt)) return result;
  const green = lawn(areas),
    street = onPolygons(roads.road);
  const stepped = onPolygons((terraces ?? []).flatMap((t) => t.polys));
  const paved = onPolygons([...(roads.pavement ?? []), ...(roads.pavement_asphalt ?? [])]);
  for (const poly of roads.road)
    for (const ring of poly)
      for (let i = 0; i < ring.length; i++) {
        const [a, b] = ring[i],
          [u, v] = ring[(i + 1) % ring.length];
        const length = Math.hypot(u - a, v - b);
        if (length < 6) continue;
        const steps = Math.ceil(length / 2);
        for (let j = 0; j < steps; j++) {
          const t = (j + 0.5) / steps,
            x = a + (u - a) * t,
            y = b + (v - b) * t;
          if (Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < 3) continue;
          const sign = street(x - ((v - b) / length) * 0.4, y + ((u - a) / length) * 0.4) ? -1 : 1;
          const dx = (sign * (u - a)) / length,
            dy = (sign * (v - b)) / length;
          const at = (test: (x: number, y: number) => boolean, d: number) => test(x - dy * d, y + dx * d);
          if (!at(street, -1) || !at(paved, 0.35)) continue;
          let width = 0.35;
          while (width < 5.5 && at(paved, width + 0.25)) width += 0.25;
          width += 0.125;
          if (
            width < 1.6 ||
            width > 5.5 ||
            !at(green, width + 0.45) ||
            at(street, width + 0.45) ||
            at(street, width + 1.6)
          )
            continue;
          // A labelled terrace has its own surface. Never bridge its step
          // or change only the unlabelled sampler underneath it.
          if (
            terraces?.length &&
            [0, width / 2, width, width + 1, width + 2].some(
              (d) =>
                at(stepped, d) ||
                stepped(x - dy * d + 3 * dx, y + dx * d + 3 * dy) ||
                stepped(x - dy * d - 3 * dx, y + dx * d - 3 * dy),
            )
          )
            continue;
          const z = read(x, y),
            back = read(x - dy * width, y + dx * width);
          const prev = read(x - dx, y - dy),
            next = read(x + dx, y + dy);
          if (
            Math.abs(prev + next - 2 * z) > 0.09 ||
            Math.abs(next - prev) > 0.28 ||
            Math.abs(read(x + dy, y - dx) - z) > 0.09 ||
            Math.abs(back - z) > 1
          )
            continue;
          result.push({
            x,
            y,
            dx,
            dy,
            left: width,
            right: 0,
            z: z + ref,
            slope: 0.015,
            grade: (next - prev) / 2,
            rough: false,
            bankRise: back - z > 0.06 * width ? back - z : 0,
          });
        }
      }
  return result;
}

// Surveyed centres are rounded to half metres. Allow space for the flared
// foot too, but leave trees planted in the paving (and their grates) alone.
export function clearLawnKerb(
  { trees, areas, roads, box, buildings, walls, fences }: TileJSON,
  sections: RoadSection[],
) {
  const strips = sections.filter((p) => p.bankRise !== undefined);
  if (!strips.length || !trees.length) return trees;
  const green = lawn(areas),
    hard = onPolygons(Object.values(roads).flatMap((p) => p ?? []));
  const built = onPolygons(buildings.map((b) => b.rings));
  const barriers = [...walls, ...(fences ?? [])];
  return trees.map((tree): TreeSpot => {
    const [x, y, kind, , radius] = tree;
    if (kind === 3) return tree;
    const clearance = 0.55 + 0.055 * Math.min(9, radius ?? 5);
    for (const p of strips) {
      const u = x - p.x,
        v = y - p.y,
        gap = v * p.dx - u * p.dy - p.left;
      if (Math.abs(u * p.dx + v * p.dy) > 1.2 || gap < -0.35 || gap >= clearance) continue;
      const a = x - p.dy * (clearance - gap),
        b = y + p.dx * (clearance - gap);
      if (a < box[0] || b < box[1] || a >= box[2] || b >= box[3] || !green(a, b) || hard(a, b) || built(a, b)) continue;
      if (barriers.some(({ pts }) => pts.some((end, i) => i > 0 && segDist(a, b, pts[i - 1], end) < clearance)))
        continue;
      const moved: TreeSpot = [...tree];
      moved[0] = a;
      moved[1] = b;
      return moved;
    }
    return tree;
  });
}
