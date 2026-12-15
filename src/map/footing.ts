// Ground cover shared by foot contacts and street lawn placement.
import { onPolygons, signedArea, type Bounds, type Point2, type Polygons } from './geo.ts';
import { KERB_WIDTH } from '../kerbDrop.ts';
import { segDist } from '../network.ts';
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

// Close narrow slivers between a long building face and a parallel road.
// Require a road all along the wall, not just at a corner or a crossing.
export function frontagePaving(solids: Polygons, roads: Areas, box: Bounds): Polygons {
  const strips: Polygons = [];
  if (!solids.length || !(roads.road?.length || roads.sett?.length)) return strips;
  const street = onPolygons([...(roads.road ?? []), ...(roads.sett ?? [])]);
  for (const [ring] of solids) {
    const sign = Math.sign(signedArea(ring));
    for (let i = 0; i < ring.length; i++) {
      const [x,y] = ring[i], [u,v] = ring[(i+1)%ring.length];
      const len = Math.hypot(u-x,v-y);
      if (len < 3) continue;
      const nx = sign*(v-y)/len, ny = sign*(x-u)/len;
      const point = (s: number, d: number): Point2 => [x+(u-x)*s+nx*d, y+(v-y)*s+ny*d];
      const steps = Math.ceil(len/2);
      let clear = false;
      for (let j = 0; j < steps; j++) {
        const s = (j+.5)/steps;
        const [a,b] = point(s,1.15);
        if (a <= box[0] || b <= box[1] || a >= box[2] || b >= box[3] || !street(a,b)) {
          clear = false; break;
        }
        if (!street(...point(s,.1))) clear = true;
      }
      if (clear) strips.push([[point(0,-.65), point(1,-.65), point(1,1.15), point(0,1.15)]]);
    }
  }
  return strips;
}

export function footSurfaces(areas: Areas, roads: Areas, solids?: Polygons) {
  // Road polygons end at the vertical face. The stone cap lies outside them,
  // including inside islands. Keep horizontal edges too, even across a band seam.
  const kerbs = new Map<number, [Point2, Point2][]>();
  for (const polys of [roads.road, roads.sett, roads.trambed, areas.parking]) {
    for (const rings of polys ?? []) for (const ring of rings) {
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i+1)%ring.length];
        const lo = Math.floor((Math.min(a[1],b[1])-KERB_WIDTH)/BAND);
        const hi = Math.floor((Math.max(a[1],b[1])+KERB_WIDTH)/BAND);
        for (let row = lo; row <= hi; row++) {
          let line = kerbs.get(row);
          if (!line) { line = []; kerbs.set(row, line); }
          line.push([a,b]);
        }
      }
    }
  }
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
  if (solids) add({ solids }, 'solids', 'hard');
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
      if (sound === 'grass') {
        const edges = kerbs.get(band);
        if (edges) for (const [a,b] of edges) {
          if (x < Math.min(a[0],b[0])-KERB_WIDTH || x > Math.max(a[0],b[0])+KERB_WIDTH) continue;
          if (segDist(x,y,a,b) <= KERB_WIDTH) return 'hard';
        }
      }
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
