import { tramIslandNoses } from './tramIslands.ts';
import { tramStopPaint } from './tramStopPaint.ts';
import { gradeBoxes, withDeckProfile, withStreetProfile } from './magistrala.ts';
import { withDeckEnds, withLandings } from './map/pathBridges.ts';
import { withBridgeWalk } from './map/bridgeWalk.ts';
import { stairClearance, stairWallLines, stairSideBands, type StairFit } from './map/stairFit.ts';
import { openPassages } from './map/passageOpenings.ts';
import { passageLining } from './map/passageLining.ts';
import { buildStreetWall, packStreetWalls } from './map/streetFacade.ts';
// Builds a tile off the main thread, which then only turns the arrays into meshes:
//   roofs   OSM buildings extruded, with roofs on their straight skeletons
//           (map/skeleton.ts) and their facade coordinates
//   ipr     IPR's 3D buildings unpacked from the tile's .ipr.bin, with normals and
//           facade coordinates
//   ground  the ground's layers (ground.ts), the bridges above it and the tunnels below
//   land    trees, walls, the collision grid, and where the bridges and tunnels are
//   baseLand  just the collision grid and level masks while a landmark downloads
// Everything stands on the tile's terrain, sampled from the heights sent along.
import * as THREE from 'three';
import { buildBuildings, moravkovaEntrance, wallArrays, SURVEY_WALL_WIDTH } from './map/buildings.ts';
import { planDetails, partArrays } from './map/roofDetails.ts';
import type { DetailArrays, RoofSite } from './map/roofDetails.ts';
import { iprRoofSites } from './map/iprRoofs.ts';
import { fenceArrays } from './map/fences.ts';
import { streetRailings } from './map/railingPlaces.ts';
import { shedArrays, shedCorners } from './map/sheds.ts';
import { treeInstances } from './map/vegetation.ts';
import { furnitureInstances, furnitureMatrices, FURNITURE_SIZE, FLAT_FURNITURE, KNOCKABLE, POST_OWNER, TREE_OWNER, KIND, mappedSpots, treeGrates } from './map/furniture.ts';
import { onPolygons } from './map/geo.ts';
import { bridgeSignSite, signPosts, signGeometry } from './map/signs.ts';
import { directionGeometry } from './map/directions.ts';
import { segDist } from './network.ts';
import type { FenceTile } from './map/fences.ts';
import { Geo, Grid, PARTIAL_WALL, cellsWithin, fillPolys, strokeLines } from './map/geo.ts';
import { styleFor, facadeCoords, paintWalls, mansardCoords, finishWalls, splitWindowRows, WALL_CODES, BLANK } from './facades.ts';
import type { WallLine } from './facades.ts';
import { roofClutter, smokingChimneys } from './map/roofClutter.ts';
import { roofEdges } from './map/roofEdges.ts';
import { crownRoofs } from './map/crownRoofs.ts';
import { shelterLightbox, shelterOf, shelterParts } from './map/stopShelters.ts';
import { withTramTips, groundLayers, layerBuffers, levelMask, zebras, type CrossingEnd } from './ground.ts';
import { flatTerraces, heightSampler, lineReach, stepLineIndex, terraceAt, withRamps } from './terrain.ts';
import { withRoadProfile } from './roadProfiles.ts';
import { withRoadSurfaces } from './roadSurfaces.ts';
import { kerbDrop, withKerbs, type Lowered } from './kerbDrop.ts';
import { skyView } from './map/skyView.ts';
import { hasCopingBand, stepEdges, stampEdges, stampBand, parapetArrays, underDecks, separateWalls } from './stepEdges.ts';
import type { StepEdge } from './stepEdges.ts';
import type { Bounds, Point2 } from './map/geo.ts';
import { fittedHeight, tunnelApron } from './terrain-banks.ts';
import { tinSampler } from './tin.ts';
import { onSolvedFloor } from './solvedTerrain.ts';
import type { HeightGrid, BuildingArrays, LandResult, TreeTrunk, WorkerJobs, WorkerRequest, WorkerResponse } from './contracts.ts';

type LandData = WorkerJobs['land']['data'];
type StyleAt = (x: number, y: number, height: number) => number;

const RES = 2; // collision grid cells per metre

let styles: StyleAt | null = null, stylesOf = '';
// A facade's style by where it is and how tall (facades.ts), for this area.
const styleAt = (bbox: Bounds): StyleAt => {
  if (stylesOf !== bbox.join()) { styles = styleFor({ bbox_wgs84: bbox }); stylesOf = bbox.join(); }
  if (!styles) throw new Error('Facade styles are unavailable');
  return styles;
};
// Things on flat roofs (map/roofDetails.ts): one set of arrays for all the roofs given.
function detailArrays(sites: RoofSite[], ground: (x: number, y: number) => number): DetailArrays | null {
  const sets: DetailArrays[] = [];
  for (const site of sites) {
    const parts = planDetails(site);
    if (parts.length) sets.push(partArrays(parts, site.z, ground));
  }
  if (!sets.length) return null;
  const join = (k: keyof DetailArrays) => {
    const out = new Float32Array(sets.reduce((a, s) => a + s[k].length, 0));
    let o = 0;
    for (const s of sets) { out.set(s[k], o); o += s[k].length; }
    return out;
  };
  return { position: join('position'), normal: join('normal'), color: join('color'), facade: join('facade') };
}
const joinDetails = (a: DetailArrays | null, b: DetailArrays | null): DetailArrays | null => {
  if (!a || !b) return a ?? b;
  const cat = (x: Float32Array, y: Float32Array) => { const out = new Float32Array(x.length + y.length); out.set(x); out.set(y, x.length); return out; };
  return { position: cat(a.position, b.position), normal: cat(a.normal, b.normal), color: cat(a.color, b.color), facade: cat(a.facade, b.facade) };
};
const appendTo = (a: BuildingArrays, d: DetailArrays | null, uv?: (x: number, y: number) => [number, number]): BuildingArrays => {
  if (!d) return a;
  const cat = (x: Float32Array, y: Float32Array) => { const out = new Float32Array(x.length + y.length); out.set(x); out.set(y, x.length); return out; };
  const res: BuildingArrays = { position: cat(a.position, d.position), normal: cat(a.normal, d.normal), color: cat(a.color, d.color), facade: cat(a.facade, d.facade) };
  if (a.drapeUv && uv) {
    const du = new Float32Array((d.position.length / 3) * 2);
    for (let i = 0; i < d.position.length / 3; i++) [du[i * 2], du[i * 2 + 1]] = uv(d.position[i * 3], -d.position[i * 3 + 2]);
    res.drapeUv = cat(a.drapeUv, du);
  }
  return res;
};

function groundAt(g: HeightGrid | null) {
  if (!g) return () => 0;
  const ref = g.ref ?? 0;
  const base = heightSampler(g.hm, g.box, g.n, g.step, g.labels, terraceAt(g.terraces), flatTerraces(g.terraces, ref), stepLineIndex(g.stepLines, ref, lineReach(g.step), g.unit));
  const own = g.tin ? fittedHeight(tinSampler(g.tin, ref, base).sample, g.tin.fit, ref) : base;
  if (g.roadLevel) {
    const deck = withDeckProfile(own, g.ramps, g.magistrala, g.roadLevel, ref);
    return withTramTips(withDeckEnds(withLandings(deck, g.landings), g.deckEnds), g.tramTips);
  }
  const profiled = withRoadProfile(withRamps(own, g.ramps, ref), g.roadProfile, ref);
  const road = withRoadSurfaces(profiled, g.roadSurfaces, ref, g.roadSurfaces ? terraceAt(g.terraces) : null);
  const street = withStreetProfile(road, g.magistrala, 0, ref, g.tin?.fit?.stairs);
  const surface = withKerbs(withBridgeWalk(street, g.underpass, ref, g.tin?.fit?.stairs), g.kerbs);
  return withTramTips(withLandings(surface, g.landings, g.tin?.fit?.stairs), g.tramTips);
}

function roofs({ buildings, size, origin, ground, bbox, water, stops }: WorkerJobs['roofs']): BuildingArrays {
  const hAt = groundAt(ground);
  // One building at a time, each lifted onto its own ground height (`base`).
  const keys = ['position', 'normal', 'color', 'drapeUv'] as const;
  const parts: Record<(typeof keys)[number], Float32Array[]> = { position: [], normal: [], color: [], drapeUv: [] };
  const sites: RoofSite[] = [];
  const flatSurfaces: ReturnType<typeof buildBuildings>['flatSurfaces'] = [];
  const modeledFacades: [number, number][] = [];
  let vertices = 0;
  // Stop shelters OSM has as buildings (map/stopShelters.ts) are drawn as shelters.
  let shelters: DetailArrays | null = null;
  const lightboxes: number[] = [];
  const marked = buildings.some((b) => b.shelter);
  for (const b of buildings) {
    const sh = stops ? shelterOf(b, stops, marked) : null;
    if (sh) {
      shelters = joinDetails(shelters, partArrays(shelterParts(sh), b.base || 0, hAt));
      const p = shelterLightbox(sh);
      lightboxes.push(p.x, p.y, b.base || 0, p.c, p.s, p.b, p.a);
      continue;
    }
    const built = buildBuildings({ size, origin, buildings: [b] , areas: { water } });
    for (const s of built.sites) sites.push({ ...s, z: s.z + (b.base || 0) });
    for (const { start, end, finish } of built.flatSurfaces) {
      flatSurfaces.push({ start: vertices + start, end: vertices + end, finish });
    }
    const g = built.mesh.geometry;
    const pos = g.attributes.position.array as Float32Array;
    for (let i = 1; i < pos.length; i += 3) pos[i] += b.base || 0;
    const end = vertices + pos.length / 3;
    if (moravkovaEntrance(b.id)) modeledFacades.push([vertices, end]);
    vertices = end;
    for (const k of keys) parts[k].push(g.attributes[k].array as Float32Array);
  }
  const arrays: Record<(typeof keys)[number], Float32Array> = { position: new Float32Array(0), normal: new Float32Array(0), color: new Float32Array(0), drapeUv: new Float32Array(0) };
  for (const k of keys) {
    const n = parts[k].reduce((a, x) => a + x.length, 0);
    arrays[k] = new Float32Array(n);
    let o = 0;
    for (const x of parts[k]) { arrays[k].set(x, o); o += x.length; }
  }
  const [W, H] = size, [ox, oy] = origin;
  const lines: WallLine[] = [], facade = facadeCoords(arrays.position, hAt, styleAt(bbox), lines);
  const c = arrays.color;
  finishWalls(arrays.position, facade, lines, (t) => [Math.round(c[t * 9] * 255), Math.round(c[t * 9 + 1] * 255), Math.round(c[t * 9 + 2] * 255)]);
  for (const { start, end, finish } of flatSurfaces) {
    for (let v = start; v < end; v++) facade[v * 4 + 3] = finish;
  }
  // The authored openings already have geometry and colour.
  for (const [start, end] of modeledFacades) facade.fill(0, start * 4, end * 4);
  return { ...appendTo({ ...arrays, facade }, joinDetails(detailArrays(sites, hAt), shelters), (x, y) => [(x + ox) / W, (y + oy) / H]), streetWalls: packStreetWalls(facade, lines),
    lightboxes: lightboxes.length ? new Float32Array(lightboxes) : undefined };
}

// Whether (x, y) is inside a polygon (outer ring, then holes).
function inPolygon(x: number, y: number, rings: Point2[][]) {
  let inside = false;
  for (const r of rings) {
    for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
      const [xi, yi] = r[i], [xj, yj] = r[j];
      if (yi > y !== yj > y && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
    }
  }
  return inside;
}

const MEASURED_WALL = 15; // pipeline/ipr_buildings.py
const ROOF_WINDOW = 10; // pipeline/roof_details.py
const CHIMNEY = 11;
const METAL = 3;
// Arrays with `d` put in at vertex `at`.
const insertAt = (a: BuildingArrays, d: DetailArrays, at: number): BuildingArrays => {
  const put = (x: Float32Array, y: Float32Array, size: number) => { const out = new Float32Array(x.length + y.length); out.set(x.subarray(0, at * size)); out.set(y, at * size); out.set(x.subarray(at * size), at * size + y.length); return out; };
  return { position: put(a.position, d.position, 3), normal: put(a.normal, d.normal, 3), color: put(a.color, d.color, 3), facade: put(a.facade, d.facade, 4) };
};

// A flat roof nobody measured (a face the photo mesh shows only in shade, a building it
// doesn't cover) comes from the pipeline in its tile colour greyed: 35 % of the tiles'
// terracotta in grey 138 (flat_roof in pipeline/ipr_buildings.py), which is meant as
// grey and comes out pink, in big plain faces among the measured roofs. These are those
// eight colours exactly, by the pipeline's palette (ROOF_TILES), and what they are drawn
// as instead: the same with 12 % of the tiles, a warm grey. (Changing the formula in the
// pipeline would mean rebuilding every building; a map built with it changed simply has
// none of these colours.)
const ROOF_TILES = [0xb2644b, 0xa6543f, 0xbf7256, 0x9e5442, 0xad5f45, 0xa8634f, 0xba6e50, 0xa15540];
const PINK_FLAT = new Map(ROOF_TILES.flatMap((hex) => {
  const tile = [hex >> 16, (hex >> 8) & 255, hex & 255], mix = (share: number) => tile.map((v) => Math.round(v * share + 138 * (1 - share)));
  const was = mix(0.35), grey = mix(0.12);
  // (A half rounds down in the pipeline's Python where it rounds up here: either.)
  return [0, 1].map((down) => [(((was[0] - (Math.abs((tile[0] * 0.35 + 89.7) % 1 - 0.5) < 1e-6 ? down : 0)) << 16) | (was[1] << 8) | was[2]), grey] as const);
}));

// IPR Praha's 3D buildings for a tile (pipeline/ipr_buildings.py): triangles with
// positions in centimetres from the tile corner, a colour per triangle and, in newer
// data, a material per triangle. Those in a landmark's footprint (`hide`) are left
// out: the landmark stands there instead.
function ipr({ buffer, box: [x0, y0], absolute, ground, bbox, hide, clutter, footprints }: WorkerJobs['ipr']): BuildingArrays {
  const all = new DataView(buffer).getUint32(0, true);
  const p16 = new Int16Array(buffer, 8, all * 9);
  const colAt = 8 + all * 18 + ((4 - ((8 + all * 18) % 4)) % 4);
  const c8 = new Uint8Array(buffer, colAt, all * 3);
  // Newer data: a byte per triangle after the colours, the roof's material (0 not known;
  // pitched: 1 tiles, 2 slate, 3 sheet metal, 4 copper; flat: 5 bitumen, 6 membrane,
  // 7 gravel, 8 planted, 9 paving; 10 a roof window), passed on as the facade
  // attribute's w.
  // On walls, MEASURED_WALL: their colour was measured on the photo mesh, so paintWalls
  // leaves it as it is; 11 a chimney, which keeps its colour too. That's the byte's lower
  // half; on walls the upper half is the facade's style plus one, where the pipeline
  // picked it by the building's age (0: the game picks, styleFor).
  const m8 = buffer.byteLength >= colAt + all * 4 ? new Uint8Array(buffer, colAt + all * 3, all) : null;
  // Chimneys and roof windows go after everything else, in the order they came, so they
  // can be counted and left out as one run of triangles (BuildingArrays.parts).
  let kept: number[] = [];
  const extras: number[] = [];
  for (let t = 0; t < all; t++) {
    const x = x0 + (p16[t * 9] + p16[t * 9 + 3] + p16[t * 9 + 6]) / 300, y = y0 + (p16[t * 9 + 2] + p16[t * 9 + 5] + p16[t * 9 + 8]) / 300;
    if (hide.some((rings) => inPolygon(x, y, rings))) continue;
    const m = m8 ? m8[t] & 15 : 0;
    (m === ROOF_WINDOW || m === CHIMNEY ? extras : kept).push(t);
  }
  let own = kept.length;
  for (const t of extras) kept.push(t);
  const low = (o: number) => (m8 ? m8[kept[o]] & 15 : 0);
  let n = kept.length;
  let pos = new Float32Array(n * 9), col = new Float32Array(n * 9);
  const c = new THREE.Color();
  for (let o = 0; o < n; o++) {
    const t = kept[o];
    const grey = PINK_FLAT.get((c8[t * 3] << 16) | (c8[t * 3 + 1] << 8) | c8[t * 3 + 2]);
    if (grey) c.setRGB(grey[0] / 255, grey[1] / 255, grey[2] / 255, THREE.SRGBColorSpace);
    else c.setRGB(c8[t * 3] / 255, c8[t * 3 + 1] / 255, c8[t * 3 + 2] / 255, THREE.SRGBColorSpace);
    for (let v = 0; v < 3; v++) {
      const s = t * 9 + v * 3, i = o * 9 + v * 3;
      const h = p16[s + 1] / 100;
      pos[i] = x0 + p16[s] / 100;
      pos[i + 1] = h;
      pos[i + 2] = -(y0 + p16[s + 2] / 100);
      const k = absolute ? 1 : 0.62 + 0.38 * Math.min(1, h / 6); // older data: darker towards the street
      col[i] = c.r * k; col[i + 1] = c.g * k; col[i + 2] = c.b * k;
    }
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.computeVertexNormals();
  const lines: WallLine[] = [];
  let normals = g.attributes.normal.array as Float32Array;
  let facade = facadeCoords(pos, groundAt(ground), styleAt(bbox), lines, footprints);
  const code = (o: number) => (m8 ? m8[kept[o]] >> 4 : 0);
  if (m8) for (let o = 0; o < n; o++) {
    const style = WALL_CODES[code(o)]?.[0];
    if (!code(o) || style === undefined || !(facade[o * 12 + 2] > 0)) continue; // not given, or a roof
    for (let f = o * 12 + 3; f < o * 12 + 12; f += 4) {
      const was = facade[f], whole = Math.floor(was);
      facade[f] = style + (whole >= BLANK ? BLANK : 0) + (was - whole);
    }
  }
  const base = (o: number): [number, number, number] => { const t = kept[o] * 3; return [c8[t], c8[t + 1], c8[t + 2]]; };
  finishWalls(pos, facade, lines, base, code);
  // Walls whose bays hold different numbers of window rows are cut between those bays
  // (facades.ts); the pieces stand where their triangle stood and answer to its number.
  const cut = splitWindowRows([{ array: pos, size: 3 }, { array: col, size: 3 }, { array: g.attributes.normal.array as Float32Array, size: 3 }, { array: facade, size: 4 }], facade, lines);
  if (cut) {
    [pos, col, normals, facade] = cut.arrays;
    kept = Array.from(cut.parent, (o) => kept[o]);
    own = cut.parent.findIndex((o) => o >= own); if (own < 0) own = cut.parent.length;
    n = kept.length;
  }
  paintWalls(pos, col, facade, base,
    m8 ? (o) => low(o) === MEASURED_WALL || low(o) === CHIMNEY : undefined);
  if (m8) for (let o = 0; o < n; o++) {
    const m = low(o);
    if (m && m <= ROOF_WINDOW) for (let v = 0; v < 3; v++) facade[(o * 3 + v) * 4 + 3] = m; // roofs only
  }
  // The level tops of pitched roofs are sheet metal, whatever the photos made of them.
  const nrm = normals;
  const crowns = m8 ? crownRoofs(pos, facade, nrm, own) : new Set<number>();
  const material = (o: number) => (crowns.has(o) ? METAL : low(o));
  mansardCoords(pos, facade, lines);
  // The edges of the roofs' faces, for the ridge tiles, gutters and valleys (not the extras: chimneys and roof windows).
  roofEdges(pos, facade, own);
  // Roof windows (pipeline/roof_details.py): two triangles (A, B, C) and (A, C, D), B
  // across the slope from A and D up it. Their facade coordinates: 0-1 across and up
  // the window, and its width.
  if (m8) for (let o = 0; o + 1 < n; o++) {
    if (low(o) !== ROOF_WINDOW || low(o + 1) !== ROOF_WINDOW) continue;
    const a = o * 9, ux = pos[a + 3] - pos[a], uy = pos[a + 4] - pos[a + 1], uz = pos[a + 5] - pos[a + 2];
    const d = (o + 1) * 9 + 6, vx = pos[d] - pos[a], vy = pos[d + 1] - pos[a + 1], vz = pos[d + 2] - pos[a + 2];
    const lu = ux * ux + uy * uy + uz * uz || 1, lv = vx * vx + vy * vy + vz * vz || 1;
    for (let t = o; t <= o + 1; t++) for (let v = 0; v < 3; v++) {
      const q = t * 9 + v * 3, f = (t * 3 + v) * 4;
      const px = pos[q] - pos[a], py = pos[q + 1] - pos[a + 1], pz = pos[q + 2] - pos[a + 2];
      facade[f] = (px * ux + py * uy + pz * uz) / lu;
      facade[f + 1] = (px * vx + py * vy + pz * vz) / lv;
      facade[f + 2] = Math.sqrt(lu);
    }
    o++;
  }
  const result: BuildingArrays = { position: pos, color: col, normal: nrm, facade };
  if (!m8) return { ...result, streetWalls: packStreetWalls(facade, lines) };
  const hAt = groundAt(ground);
  // In the order: the buildings, the things on flat roofs, the chimneys and roof windows,
  // then the roof clutter.
  const flat = detailArrays(iprRoofSites(pos, material, hAt), hAt);
  const more = clutter ? roofClutter(pos, col, facade, own, material, lines, hAt) : null;
  const built = flat ? insertAt(result, flat, own * 3) : result;
  const extrasAt = own * 3 + (flat ? flat.position.length / 3 : 0);
  return { ...appendTo(built, more), streetWalls: packStreetWalls(facade, lines.filter(l => l.tris.every(t => t < own))), parts: { extras: extrasAt, clutter: extrasAt + (n - own) * 3 }, chimneys: smokingChimneys(pos, own, low) };
}

// Walkable/drivable cells: 0 free, 255 solid, 254 free but walled in (a closed
// courtyard). Only cells reachable from the street network (`seeds`: x, y pairs
// along every street and path in the tile) count as free.
function tileGrid(geo: Geo, t: WorkerJobs['baseLand']['data'], seeds: Float64Array, edges: StepEdge[],
  onStairs: ReturnType<typeof stairClearance>, stairs: StairFit[] | undefined, floor?: WorkerJobs['land']['landmarkFloor']) {
  const grid = new Grid(geo, RES, (ctx, s) => {
    ctx.fillStyle = '#000';
    ctx.fillRect(0, 0, ctx.canvas.width, ctx.canvas.height);
    ctx.fillStyle = '#fff';
    if (t.areas.water) fillPolys(ctx, geo, t.areas.water, s);
    ctx.strokeStyle = '#fff';
    const { normal, measured } = stairWallLines(t.walls, onStairs);
    ctx.lineWidth = 0.9 * s;
    strokeLines(ctx, geo, normal, s);
    if (measured.length) {
      ctx.lineWidth = Math.max(1, SURVEY_WALL_WIDTH * s);
      strokeLines(ctx, geo, measured, s);
    }
    // Bridges are open ground, unless they have levels of their own (see tiles.ts):
    // then the ground under them stays as it is (a river, or a street under a flyover).
    if (!t.levels) {
      ctx.fillStyle = '#000';
      fillPolys(ctx, geo, [...(t.areas.bridge || []), ...(t.roads.bridge || [])], s);
    }
    ctx.fillStyle = '#fff';
    fillPolys(ctx, geo, t.buildings.map((b) => b.rings), s);
    fillPolys(ctx, geo, t.sheds.map((shed) => [shedCorners(shed)]), s);
    // Gateways and passages through buildings stay open, a little past both ends
    // (mapped passages often stop just short of the building's edge).
    ctx.strokeStyle = '#000';
    ctx.lineCap = 'square';
    for (const p of t.passages) {
      ctx.lineWidth = p.w * s;
      strokeLines(ctx, geo, [p.pts], s);
    }
    if (floor) {
      ctx.fillStyle = '#000';
      fillPolys(ctx, geo, floor.pavement, s);
      ctx.fillStyle = '#fff';
      fillPolys(ctx, geo, floor.walls, s);
    }
  });
  const { w, h, cells } = grid;
  for (let i = 0; i < cells.length; i++) cells[i] = cells[i] > 100 ? 255 : 0;
  // The tops of quay walls and retaining walls stop you like a wall (stepEdges.ts).
  const bands = stairSideBands(stairs);
  if (bands.length || edges.some(hasCopingBand)) grid.wallCells = new Map();
  for (const band of bands) stampBand(band, cells, w, h, (x, y) => geo.px(x, y, RES), grid.wallCells!);
  stampEdges(edges, cells, w, h, (x, y) => geo.px(x, y, RES), grid.wallCells);
  const seen = new Uint8Array(cells.length), stack: number[] = [];
  for (let s = 0; s < seeds.length; s += 2) {
    const [u, v] = geo.px(seeds[s], seeds[s + 1], RES);
    const i = Math.floor(u), j = Math.floor(v);
    if (i < 0 || j < 0 || i >= w || j >= h) continue;
    const k = j * w + i;
    if (!cells[k] && !seen[k]) { seen[k] = 1; stack.push(k); }
  }
  const visit = (n: number) => { if (!cells[n] && !seen[n]) { seen[n] = 1; stack.push(n); } };
  while (stack.length) {
    const k = stack.pop()!, x = k % w;
    if (x > 0) visit(k - 1);
    if (x < w - 1) visit(k + 1);
    if (k >= w) visit(k - w);
    if (k + w < cells.length) visit(k + w);
  }
  for (let i = 0; i < cells.length; i++) if (!cells[i] && !seen[i]) cells[i] = 254;
  return grid;
}

// Keep the owner of cells that would be free without one particular trunk.
// The trees a car can snap (src/treeFalls.ts): broadleaf ones with a crown no wider than
// this (radius, m), the young ones (under YOUNG) more easily, and small conifers; and the
// shrubs, which a car ploughs through, flattening them. The big and old trees stand
// whatever hits them.
const SNAPS = 3.2, YOUNG = 2.2, SMALL_CONIFER = 2;
// m/s into it that snaps it, the share of the car's speed it takes, and how it goes down
// (0 falls over, 1 is flattened).
const SNAP = { young: [5.5, 0.25, 0], small: [9, 0.45, 0], conifer: [6, 0.3, 0], shrub: [2.5, 0.15, 1] } as const;

// The trunks into the grid. Those of trees a car can snap are noted in looseCells as
// TREE_OWNER and their index, and listed in `breakable`: [index, ground, tough, give, reach,
// how it goes down] each.
function stampTrunks(grid: Grid, geo: Geo<LandData>, { matrices, count, big, shrubs, conifers }: LandResult['trees'], looseCells: Map<number, number[]>,
  ground: (x: number, y: number) => number, breakable: number[], standing?: Set<number>) {
  const owners = new Map<number, TreeTrunk>(), broadleaf = count - big - shrubs - conifers;
  for (let i = 0; i < count; i++) {
    const e = matrices.subarray(i * 16, i * 16 + 16);
    const x = e[12], y = -e[14];
    const crown = Math.hypot(e[0], e[1], e[2]);
    // (One with no room under a low deck is drawn at no size: nothing stands there.)
    if (crown < 0.01) continue;
    const rad = 0.35 + crown * 0.06;
    // (A shrub flattens however small: one squeezed under a deck too.)
    const snap = i >= broadleaf + big && i < count - conifers ? SNAP.shrub
      : crown < 0.5 ? null : i < broadleaf && crown <= SNAPS ? (crown < YOUNG ? SNAP.young : SNAP.small)
      : i >= count - conifers ? (crown <= SMALL_CONIFER ? SNAP.conifer : null) : null;
    const owner = snap ? TREE_OWNER + i : -1;
    // (Its reach: as far out as its cells go, a cell's half diagonal past its radius.)
    if (snap) breakable.push(i, ground(x, y), snap[0], snap[1], rad + 0.4, snap[2]);
    const [u, v] = geo.px(x, y, RES);
    const col = Math.floor(u), row = Math.floor(v);
    // Include the corners of the raster cells in the clearance test.
    const trunk = { stem: { x, y, radius: rad }, x: (col + 0.5) / RES - geo.ox, y: geo.H - (row + 0.5) / RES - geo.oy, radius: rad + Math.SQRT1_2 / RES };
    const R = Math.ceil(rad * RES);
    for (let j = -R; j <= R; j++) {
      for (let k = -R; k <= R; k++) {
        if (Math.hypot(j, k) > rad * RES) continue;
        const cu = col + k, cv = row + j;
        if (cu < 0 || cv < 0 || cu >= grid.w || cv >= grid.h) continue;
        const cell = cv * grid.w + cu;
        const was = grid.cells[cell], shared = looseCells.get(cell);
        if (was === 0) owners.set(cell, trunk);
        else owners.delete(cell); // Another trunk, wall, or fixture also blocks it.
        // (A tree that snaps frees its cells, unless something fixed holds them too.)
        if (owner >= 0 && (was === 0 || was === PARTIAL_WALL)) looseCells.set(cell, [was, owner]);
        else if (owner >= 0 && shared) shared.push(owner);
        else looseCells.delete(cell);
        grid.cells[cell] = 255;
        standing?.add(cell);
      }
    }
  }
  return owners;
}

function joinWalls(a: LandResult['walls'], b: LandResult['walls']): LandResult['walls'] {
  if (!b.position.length) return a;
  const cat = (x: Float32Array, y: Float32Array) => { const out = new Float32Array(x.length + y.length); out.set(x); out.set(y, x.length); return out; };
  return { position: cat(a.position, b.position), normal: cat(a.normal, b.normal), uv: cat(a.uv, b.uv) };
}

function baseLand({ data, seeds, ground, box, structures }: WorkerJobs['baseLand']): Pick<LandResult, 'cells' | 'masks' | 'wallCells'> {
  const geo = new Geo(data);
  const edges = ground && data.stepEdges ? stepEdges(ground.terraces, data.areas.water ?? [], groundAt(ground), ground.box, data.crossers,
    null, ground.tin?.fit?.stairPortals, ground.tin?.fit?.tunnelCaps) : [];
  data.walls = separateWalls(data.walls, edges, ground?.tin?.fit?.portals, ground?.tin?.fit?.tunnelCaps);
  const onStairs = stairClearance(ground?.tin?.fit?.stairs);
  const { cells, wallCells } = tileGrid(geo, data, seeds, edges, onStairs, ground?.tin?.fit?.stairs);
  return { cells, wallCells, masks: structures.map(l => levelMask(box, l.polys, l.level)) };
}

function land({ data, seeds, ground, bridges, levelHeights, box, structures, replacedCityWalls, landmarkFloor, solved }: WorkerJobs['land']): LandResult {
  const geo = new Geo(data), hAt = groundAt(ground);
  // How much room a tree has under the bridges (Infinity where there's none over it).
  const decks = bridges.map((b) => groundAt(b));
  const room = (x: number, y: number) => {
    let r = Infinity;
    for (const d of decks) {
      const h = d(x, y) - hAt(x, y);
      if (h > 0) r = Math.min(r, h);
    }
    return r;
  };
  const onStairs = stairClearance(ground?.tin?.fit?.stairs);
  const caps = ground?.tin?.fit?.tunnelCaps;
  const paved = caps?.length ? (x: number, y: number) => onStairs?.(x, y) || tunnelApron(caps, x, y, hAt) : onStairs;
  const trees = treeInstances(geo, hAt, room, paved);
  if (paved) data.trees = data.trees.filter(([x,y]) => !paved(x,y));
  const edges = ground && data.stepEdges ? stepEdges(ground.terraces, data.areas.water ?? [], hAt, ground.box, data.crossers,
    null, ground.tin?.fit?.stairPortals, ground.tin?.fit?.tunnelCaps) : [];
  data.walls = separateWalls(data.walls, edges, ground?.tin?.fit?.portals, ground?.tin?.fit?.tunnelCaps);
  // (No parapet up through a low deck over a step: underDecks.)
  const overSteps = edges.length ? structures.flatMap((s, i) => {
    const g = levelHeights?.[i];
    return s.level > 0 && g?.level === s.level ? [{ on: onPolygons(s.polys), at: groundAt(g.heights) }] : [];
  }) : [];
  const walls = joinWalls(wallArrays(data, hAt, replacedCityWalls, landmarkFloor?.replacedWalls, !!ground?.tin?.fit?.roadGrades), parapetArrays(underDecks(edges, overSteps), ground?.tin?.fit?.roadGrades ? hAt : undefined));
  // Prague's railings and chains among the fences, and railings beside the zebras (map/railingPlaces.ts).
  const onLevel = new Map<number, (x: number, y: number) => number>();
  const levelAt = (level: number) => {
    if (!onLevel.has(level)) { const g = levelHeights?.find(l => l.level === level); if (g) onLevel.set(level, groundAt(g.heights)); }
    return onLevel.get(level);
  };
  const fit = ground?.tin?.fit, cuts = fit?.sections?.filter(p => p.underpass);
  const crossing = cuts?.length && ground?.tin && fit ? { cuts, upper: groundAt({ ...ground,
    tin: { ...ground.tin, fit: { ...fit, sections: fit.sections?.filter(p => !p.underpass) } },
  }) } : undefined;
  const railings = streetRailings({ ...data, fences: data.fences ?? [], box });
  // An unlabelled bridge railing crossing a cutting belongs to the road
  // overhead. The deck outline can end just inside the surveyed railing.
  for (const p of fit?.boxes ?? []) {
    if (p.level) continue;
    for (const line of railings) {
      if (line.level || line.kind !== 'railing') continue;
      const across = line.pts.some(([x,y],i) => {
        if (!i) return false;
        const [u,v] = line.pts[i-1], dx = x-u, dy = y-v;
        const cross = dy*p.dx-dx*p.dy;
        if (Math.abs(cross) < .35*Math.hypot(dx,dy) || !cross) return false;
        const t = ((p.y-v)*p.dx-(p.x-u)*p.dy)/cross;
        const along = (u+dx*t-p.x)*p.dx+(v+dy*t-p.y)*p.dy;
        return t>=0 && t<=1 && along>=0 && along<=p.length;
      });
      if (across) line.level = p.deck;
    }
  }
  const onRoad = onPolygons([...(data.roads.road || []), ...(data.roads.sett || []), ...(data.roads.dirt || [])]);
  const fences = fenceArrays({ fences: railings, onRoad }, hAt, levelAt, crossing, edges);
  const sheds = shedArrays(data.sheds, hAt);
  const grid = tileGrid(geo, data, seeds, edges, onStairs, ground?.tin?.fit?.stairs, landmarkFloor);
  const furniture = ground && data.furnitureEnabled ? furnitureInstances(new Geo({ ...data, buildings: data.furnitureBuildings }), trees, hAt) : { matrices: furnitureMatrices([]), spots: [] };
  // OSM's bins, bike stands, parking machines, bollards, post boxes and the rest where it
  // maps them (mappedFurniture.ts), each square to its street, and the tree grates. (The
  // survey's standing hydrants are left out: Prague's hydrants are underground.)
  if (ground && data.furnitureEnabled && (data.mapped?.length || data.trees?.length || data.plannedFurniture?.length)) {
    // (Not one the game's carriageway covers: its streets are not always as wide as the real ones.)
    if (data.mapped?.length) {
      // Where the map has its own benches and bins, the inferred ones near them go.
      let cabinetObstruction: ((x: number, y: number) => boolean) | undefined;
      const cabinetBlocked = (x: number, y: number) => {
        cabinetObstruction ??= onPolygons([...data.furnitureBuildings.map(b => b.rings), ...(data.roads.trambed ?? []), ...(data.areas.water ?? [])]);
        if (grid.at(x, y) === 255 || cabinetObstruction(x, y)) return true;
        for (let n = 0; n < data.reserved.length; n += 2)
          if (Math.hypot(data.reserved[n] - x, data.reserved[n + 1] - y) < .33) return true;
        return (data.trees ?? []).some(([tx, ty]) => Math.hypot(tx - x, ty - y) < .43);
      };
      let playObstruction: ReturnType<typeof onPolygons> | undefined;
      const playBlocked = (x: number, y: number) => {
        playObstruction ??= onPolygons([...(data.areas.pool ?? []), ...(data.areas.parking ?? []), ...data.structures]);
        return playObstruction(x, y);
      };
      const mapped = mappedSpots(data.mapped, data.buildings, onRoad, hAt, cabinetBlocked, data.mappedSizes, playBlocked);
      furniture.spots = furniture.spots.filter(p => (p.kind !== KIND.bench && p.kind !== KIND.bin) || !mapped.some(m => m.kind === p.kind && Math.hypot(m.x - p.x, m.y - p.y) < 12));
      furniture.spots.push(...mapped);
    }
    if (data.plannedFurniture) furniture.spots.push(...data.plannedFurniture);
    furniture.spots.push(...treeGrates(data.trees ?? [], data.areas, onRoad, box, hAt));
    furniture.matrices = furnitureMatrices(furniture.spots);
  }
  // The traffic signs (map/signs.ts): off the carriageway, a few to a post, or on the wall.
  // And the direction plates and boards (map/directions.ts).
  let signs: LandResult['signs'] = null, directions: LandResult['directions'] = null;
  // (Each post: the ground it stands on, which mesh (0 the signs, 1 the direction plates)
  // and which part of it it holds up, -1 a gantry's, that can't be knocked over.)
  const posts: { x: number; y: number; z: number; mesh: number; part: number; deck?: number }[] = [];
  if (ground && (data.signs?.points.length || data.directions?.length)) {
    const inside = onPolygons(data.buildings.map(b => b.rings));
    if (data.signs?.points.length) {
      const onBridge = fit?.roadGrades && bridgeSignSite(data.roadEdges, structures.flatMap(s => {
        const at = s.level > 0 && levelAt(s.level);
        return at ? [{ level: s.level, on: onPolygons(s.polys), at }] : [];
      }), hAt);
      const standing = signPosts(data.signs.points, data.signs.names, onRoad, inside, hAt, onBridge);
      signs = signGeometry(standing, data.signs.names, data.signs.cols);
      standing.forEach((p, i) => { if (!p.wall) posts.push({ x: p.x, y: p.y, z: p.z, mesh: 0, part: i, deck: p.deck }); });
    }
    if (data.directions?.length) {
      directions = directionGeometry(data.directions, onRoad, inside, hAt);
      for (let i = 0; directions && i < directions.posts.length; i += 4) {
        if (directions.posts[i + 2]) continue;
        const x = directions.posts[i], y = directions.posts[i + 1];
        posts.push({ x, y, z: hAt(x, y), mesh: 1, part: directions.postParts[i / 4] });
      }
    }
  }
  // Where the ground is solved apart the tile's own walls and steps go with its ground, before
  // anything is stood there: a bin on one's line is still a bin that can be knocked over.
  // Sheds, stop shelters and landmarks' walls stay, as they are drawn.
  const standing = solved ? new Set<number>() : undefined;
  if (solved && standing) {
    const built = onPolygons(data.buildings.filter(b => !b.shelter).map(b => b.rings)), fences: FenceTile['fences'] = data.fences;
    const stays = onPolygons([...data.sheds.map(s => [shedCorners(s)]), ...data.buildings.filter(b => b.shelter).map(b => b.rings), ...(landmarkFloor?.walls ?? [])]);
    const hedges = (fences ?? []).filter(f => f.kind === 'hedge');
    cellsWithin(grid, solved, (k, x, y) => {
      if (!grid.cells[k] || built(x, y) || hedges.some(({ pts }) => pts.some((p, i) => i > 0 && segDist(x, y, pts[i - 1], p) < 1))) return;
      if (grid.cells[k] === 255 && stays(x, y)) standing.add(k); else grid.cells[k] = 0;
    });
  }
  // The same solid-cell convention as tree trunks, stamped before parking.
  // (A sign post as a 12 cm square.)
  // (`spot`: the index in furniture.spots of a piece a car can knock loose, POST_OWNER and
  // its index in `posts` for a sign post one can knock over, else -1.)
  type Solid = { x: number; y: number; angle: number; size: readonly [number, number]; spot: number };
  const solid = [...furniture.spots.flatMap<Solid>((p, spot) => {
    if (FLAT_FURNITURE.has(p.kind)) return [];
    if (p.kind === KIND.swing) {
      // The A-frames and seat are solid. Leave the openings between them walkable.
      return [-1.28, 0, 1.28].map(u => ({ x: p.x + Math.cos(p.angle) * u, y: p.y + Math.sin(p.angle) * u,
        angle: p.angle, size: u ? [.10, .89] as const : [.32, .10] as const, spot: -1 }));
    }
    return [{ x: p.x, y: p.y, angle: p.angle, size: p.size ?? FURNITURE_SIZE[p.kind], spot: KNOCKABLE.has(p.kind) ? spot : -1 }];
  }),
    // A post on a deck still participates in height-aware post collisions.
    // Keep its index, but never stamp it into the street underneath.
    ...posts.flatMap((p, k) => p.deck ? [] : [{ x: p.x, y: p.y, angle: 0, size: [0.06, 0.06] as const, spot: p.part >= 0 ? POST_OWNER + k : -1 }])];
  const signPostList = new Float32Array(posts.flatMap(p => [p.x, p.y, p.z, p.mesh, p.part]));
  // The cells only knockable pieces made solid: cell → [what the cell was, the spots…].
  const looseCells = new Map<number, number[]>(), fixed = new Set<number>();
  for (const p of solid) {
    const [hx, hy] = p.size, c = Math.cos(p.angle), s = Math.sin(p.angle);
    const [u, v] = geo.px(p.x, p.y, RES), rad = Math.hypot(hx, hy) + 0.35, R = Math.ceil(rad * RES);
    for (let j = -R; j <= R; j++) for (let i = -R; i <= R; i++) {
      const col = Math.floor(u) + i, row = Math.floor(v) + j;
      const x = (col + 0.5) / RES - geo.ox - p.x, y = geo.H - (row + 0.5) / RES - geo.oy - p.y;
      if (Math.abs(c * x + s * y) <= hx + 0.15 && Math.abs(-s * x + c * y) <= hy + 0.15 && col >= 0 && row >= 0 && col < grid.w && row < grid.h) {
        const cell = row * grid.w + col, was = grid.cells[cell], owners = looseCells.get(cell);
        if (p.spot < 0 || (was === 255 && !owners) || fixed.has(cell)) { looseCells.delete(cell); fixed.add(cell); } // a wall or a post blocks it too
        else if (owners) { if (!owners.includes(p.spot)) owners.push(p.spot); } else looseCells.set(cell, [was, p.spot]);
        grid.cells[cell] = 255;
        standing?.add(cell);
      }
    }
  }
  const breakable: number[] = [];
  const trunkCells = stampTrunks(grid, geo, trees, looseCells, hAt, breakable, standing);
  return { trees, walls, fences, sheds, furniture, signs, directions, signPosts: signPostList, breakableTrees: new Float32Array(breakable), cells: grid.cells, wallCells: grid.wallCells, trunkCells, looseCells, standing, masks: structures.map((l) => levelMask(box, l.polys, l.level)) };
}

function isRequest(value: unknown): value is WorkerRequest {
  if (typeof value !== 'object' || value === null) return false;
  const message = value as Record<string, unknown>;
  return typeof message.id === 'number' && ['roofs', 'ipr', 'ground', 'land', 'baseLand', 'sky', 'streetFacade', 'passage', 'kerbs', 'tramPaint'].includes(String(message.type))
    && typeof message.data === 'object' && message.data !== null;
}

function transferBuffers(arrays: BuildingArrays): ArrayBuffer[] {
  const buffers = Object.values(arrays).filter((array) => array instanceof Float32Array || array instanceof Uint32Array).map((array) => array.buffer);
  if (buffers.some((buffer) => !(buffer instanceof ArrayBuffer))) throw new Error('Building transfer requires ArrayBuffer storage');
  return buffers as ArrayBuffer[];
}

const worker = self as DedicatedWorkerGlobalScope;
worker.onmessage = async (event: MessageEvent<unknown>) => {
  if (!isRequest(event.data)) {
    const id = typeof event.data === 'object' && event.data !== null && 'id' in event.data ? event.data.id : null;
    if (typeof id === 'number') worker.postMessage({ id, error: 'Unknown tile job' } satisfies WorkerResponse);
    return;
  }
  const { id } = event.data;
  try {
    switch (event.data.type) {
      case 'passage': {
        const { paths, houses, box, ground, floor, landmarks, facades } = event.data.data;
        const result = passageLining(paths, houses, box, onSolvedFloor(groundAt(ground), floor), landmarks, facades);
        worker.postMessage({id, result} satisfies WorkerResponse, result ? Object.values(result).map(a => a.buffer) : []);
        break;
      }
      case 'streetFacade': {
        const d = event.data.data, ids = Uint32Array.from({ length: d.position.length / 9 }, (_, i) => i);
        const result = buildStreetWall(d, d.sky, ids);
        worker.postMessage({ id, result } satisfies WorkerResponse, result ? Object.values(result).map(a => a.buffer) : []);
        break;
      }
      case 'roofs': {
        const d = event.data.data;
        const arrays = roofs(d);
        const result = d.passages?.length ? openPassages(arrays, d.passages, onSolvedFloor(groundAt(d.ground), d.floor)) : arrays;
        worker.postMessage({ id, result } satisfies WorkerResponse, transferBuffers(result));
        break;
      }
      case 'ipr': {
        const d = event.data.data;
        const arrays = ipr(d);
        const result = d.passages?.length ? openPassages(arrays, d.passages, onSolvedFloor(groundAt(d.ground), d.floor)) : arrays;
        worker.postMessage({ id, result } satisfies WorkerResponse, transferBuffers(result));
        break;
      }
      case 'ground': {
        const { d, ground, levels, ...opts } = event.data.data;
        const started = performance.now();
        // (The layers take the terrain's own heights, and the kerbs beside them: a layer is
        // street or pavement as a whole, right up to its edge.)
        const boxes = [...(ground?.roadSurfaces?.map(p => p.box) ?? []), ...gradeBoxes(ground?.magistrala), ...gradeBoxes(ground?.tin?.fit?.roadGrades)];
        if (ground?.underpass) boxes.push(ground.underpass.box);
        if (ground?.stepLines) d.channelBanks = ground.stepLines.filter(l => l.channel)
          .map(l => l.pts.map(([x, y]): [number, number] => [x, y]));
        d.landings = ground?.landings;
        d.tramTips = ground?.tramTips;
        const result = groundLayers(d, {
          ...opts, height: ground ? groundAt({ ...ground, kerbs: null }) : null, kerbs: ground?.kerbs, roadProfile: ground?.roadProfile, fine: ground?.tin ? opts.fine ?? 2 : undefined,
          roadSurfaceBoxes: boxes.length ? boxes : undefined, tin: ground?.tin,
          steps: ground?.labels || ground?.tin?.fit?.banks ? ground.terraces ?? [] : null,
          levels: levels ? levels.map((l) => ({ level: l.level, kind: l.kind, polys: l.polys, deckSurface: l.deckSurface, bearingSeats: l.bearingSeats,
            roads: l.roads, flight: l.ramps?.find(r => r.stairTo), height: groundAt(l.heights) })) : null,
        });
        result.ms = performance.now() - started;
        result.triangles = { ground: 0, walls: 0 };
        for (const l of result.layers) result.triangles[l.wall ? 'walls' : 'ground'] += l.geometry.index.length / 3;
        worker.postMessage({ id, result } satisfies WorkerResponse, layerBuffers(result));
        break;
      }
      case 'kerbs': {
        const { box, low, joins, align, halo, crossings, info, edges, road, refugeCrossings } = event.data.data;
        const result = kerbDrop(box, low, joins, align, halo, loweredKerbs(box, low, crossings, info, edges, road, refugeCrossings));
        worker.postMessage({ id, result } satisfies WorkerResponse, result ? [result.drop.buffer, ...(result.fade ? [result.fade.cells.buffer] : [])] as ArrayBuffer[] : []);
        break;
      }
      case 'tramPaint': {
        const { box, pavements, roads, trams, crossings, halts, bays, around } = event.data.data;
        const islands = tramIslandNoses(pavements, roads, trams, crossings, box);
        const stopLanes = halts.length ? tramStopPaint(halts, pavements.concat(around.pavements), roads.concat(around.roads), trams.concat(around.trams), crossings.concat(around.crossings), box, bays.concat(around.bays)) : { paint: [], area: [], lanes: [] };
        worker.postMessage({ id, result: { islands, stopLanes } } satisfies WorkerResponse);
        break;
      }
      case 'sky': {
        const result = skyView(event.data.data);
        worker.postMessage({ id, result } satisfies WorkerResponse, [result.texels.buffer, ...result.walls.map((a) => a.buffer)] as ArrayBuffer[]);
        break;
      }
      case 'baseLand': {
        const result = baseLand(event.data.data);
        worker.postMessage({ id, result } satisfies WorkerResponse, [result.cells.buffer, ...result.masks.map(m => m.cells.buffer)] as ArrayBuffer[]);
        break;
      }
      case 'land': {
        const result = land(event.data.data);
        const buffers = [result.trees.matrices.buffer, result.trees.colours.buffer, result.trees.yearly.buffer, result.trees.outlines.buffer, result.walls.position.buffer, result.walls.normal.buffer, result.walls.uv.buffer, ...Object.values(result.fences.fence).map((a) => a.buffer), ...Object.values(result.fences.hedge).map((a) => a.buffer), ...Object.values(result.fences.rail).map((a) => a.buffer), result.fences.sections.buffer, ...Object.values(result.sheds).map((a) => a.buffer), result.cells.buffer, ...result.masks.map((m) => m.cells.buffer)];
        if (result.trees.perennials) buffers.push(result.trees.perennials.buffer);
        buffers.push(...result.furniture.matrices.map(a => a.buffer));
        if (result.signs) buffers.push(...Object.values(result.signs).map(a => a.buffer));
        if (result.directions) buffers.push(...Object.values(result.directions).map(a => a.buffer));
        if (buffers.some((buffer) => !(buffer instanceof ArrayBuffer))) throw new Error('Land transfer requires ArrayBuffer storage');
        worker.postMessage({ id, result } satisfies WorkerResponse, buffers as ArrayBuffer[]);
        break;
      }
    }
  } catch (err) {
    worker.postMessage({ id, error: String(err instanceof Error ? err.stack || err.message : err) } satisfies WorkerResponse);
  }
};

// The kerbs lowered at the tile's zebras: at each end ground.ts lays out (past a parking
// lane or bay mapped across it, to the pavement's kerb), unless OSM says the kerb there is
// raised (crossingInfo.ts). Most of Prague's marked crossings have their kerbs lowered.
function loweredKerbs(box: Bounds, low: Point2[][][], crossings: Point2[][] = [], info?: import('./crossingInfo.ts').CrossingRecord[],
  edges: Parameters<typeof zebras>[1] = [], road: Point2[][][] = [], survey?: import('./ground.ts').RefugeCrossings): Lowered[] {
  if (!survey?.legs.length && (!crossings.length || !edges.length)) return [];
  const ends: CrossingEnd[] = [];
  zebras(crossings, edges, road, box, ends, info, survey);
  const blocked = onPolygons(low), out: Lowered[] = [];
  for (const e of ends) {
    if (e.kerb === 0) continue;
    let kerb = 0;
    while (kerb < 3 && blocked(e.at[0] + e.out[0] * (kerb + 0.05), e.at[1] + e.out[1] * (kerb + 0.05))) kerb += 0.1;
    if (kerb >= 3) continue;
    out.push({ at: [e.at[0] + e.out[0] * kerb, e.at[1] + e.out[1] * kerb], out: e.out, along: e.along, half: e.width / 2 + 0.5 });
  }
  return out;
}
