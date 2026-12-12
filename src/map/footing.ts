// Ground cover shared by foot contacts and street lawn placement.
import type { Point2, Polygons } from './geo.ts';
import { PITCH_LOOKS } from './pitches.ts';

export type Footing = 'hard' | 'grass' | 'gravel' | 'snow';
type Areas = Record<string, Polygons | undefined>;
// The grass pass asks about nearby points thousands of times. Group
// edges in horizontal strips once per loaded tile. The crossing test is
// the same as onPolygons, including holes and points on horizontal edges.
const BAND = 4;
function ringBands(ring: Point2[]) {
  const edges = new Map<number, number[]>();
  let min = Infinity, max = -Infinity;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const [x, y] = ring[i], [u, v] = ring[j];
    min = Math.min(min, x); max = Math.max(max, x);
    if (y === v) continue;
    const lo = Math.floor(Math.min(y, v) / BAND), hi = Math.floor(Math.max(y, v) / BAND);
    for (let row = lo; row <= hi; row++) {
      let line = edges.get(row);
      if (!line) { line = []; edges.set(row, line); }
      line.push(x, y, u, v);
    }
  }
  return { min, max, edges };
}
type BandRing = ReturnType<typeof ringBands>;
function contains(ring: BandRing, x: number, y: number, band: number) {
  if (x < ring.min || x > ring.max) return false;
  const line = ring.edges.get(band);
  if (!line) return false;
  let inside = false;
  for (let i = 0; i < line.length; i += 4) {
    const a = line[i], b = line[i + 1], u = line[i + 2], v = line[i + 3];
    if ((b > y) !== (v > y) && x < (u - a) * (y - b) / (v - b) + a) inside = !inside;
  }
  return inside;
}

export function footSurfaces(areas: Areas, roads: Areas) {
  const bands = new Map<number, { outer: BandRing; holes: BandRing[]; sound: Footing }[]>();
  function add(source: Areas, keys: string, sound: Footing) {
    const polys = keys.split(' ').flatMap((k) => source[k] ?? []);
    for (const rings of polys) {
      const area = { outer: ringBands(rings[0]), holes: rings.slice(1).map(ringBands), sound };
      for (const row of area.outer.edges.keys()) {
        let group = bands.get(row);
        if (!group) { group = []; bands.set(row, group); }
        group.push(area);
      }
    }
  }
  // Surface paint order, from the exposed top down. A paved path through a
  // park still sounds paved; the park may in turn lie over older aerial imagery.
  add(roads, 'trambed', 'gravel');
  add(roads, 'road sett pavement pavement_asphalt path', 'hard');
  add(roads, 'dirt', 'gravel');
  add(areas, 'parking', 'hard');
  add(areas, 'square_loose', 'gravel');
  add(areas, 'square square_setts square_asphalt pool', 'hard');
  add(areas, 'pitch', 'grass');
  for (let i = PITCH_LOOKS.length - 1; i >= 0; i--) {
    const [key, , pattern] = PITCH_LOOKS[i];
    add(areas, key, pattern === 'concrete' ? 'hard' : pattern === 'dirt' ? 'gravel' : 'grass');
  }
  add(areas, 'orchard wood wood_clearing', 'grass');
  add(areas, 'worn_edge worn ipr_bed', 'gravel');
  add(areas, 'meadow park lawn garden ipr_lawn ipr_grove ipr_meadow ipr_shrubs', 'grass');
  add(areas, 'cover_asphalt cover_paving cover_concrete', 'hard');
  add(areas, 'cover_gravel cover_dirt', 'gravel');
  add(areas, 'cover_grass cover_wood verge dtm_green dtm_garden dtm_wood dtm_pitch field', 'grass');
  add(areas, 'ballast bare', 'gravel');
  return (x: number, y: number): Footing => {
    const band = Math.floor(y / BAND), group = bands.get(band);
    if (!group) return 'hard';
    area: for (const { outer, holes, sound } of group) {
      if (!contains(outer, x, y, band)) continue;
      for (const hole of holes) if (contains(hole, x, y, band)) continue area;
      return sound;
    }
    return 'hard';
  };
}

export function snowFooting(surface: Footing, cover: number, cleared: number): Footing {
  // Footpaths and carriageways are cleared as the day goes on. Snow stays on
  // a lawn or an unpaved track until it melts.
  return cover * (surface === 'hard' ? 1 - .9 * cleared : 1) > .48 ? 'snow' : surface;
}
