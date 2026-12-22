import { historicCore } from './facades.ts';
import { crossingAt, type CrossingRecord } from './crossingInfo.ts';
import { shortenStripEdges } from './map/stripTriangles.ts';
import { stairFrame, stairOpening, STAIR_HEADROOM, type StairPortal } from './map/stairPortal.ts';
import { squareFlight, stairDetail } from './map/stairFit.ts';
import { crossoverJoint, crossoverTimbers, middleFace, onVinohradyFace, yardSide } from './map/vinohradyCutting.ts';
import { difference, intersection, union } from 'polyclip-ts';
import { gradeSampler, type RailGrades } from './map/railGrades.ts';
import { HEAD as RAIL_TOP, PLATFORM, platformGrade, TIE_SPACING, easeRailJog, trackLayout, tieSpan, type Platforms } from './map/railway.ts';
import { deckForks } from './map/deckFork.ts';
import type { BoxPass } from './deck-approach.ts';
import { cycleBridgeLayers, cycleSpan } from './map/rokytkaBridge.ts';
import { splitTunnelEarth, tunnelPrisms, TunnelIndex } from './map/tunnelEarth.ts';
import { DECK_REVEAL, RAIL_SPRING, railClearance, portalFrame, PORTAL_REVEAL, PORTAL_RIM, tunnelClearance, tunnelInterior } from './map/tunnelInterior.ts';
import * as THREE from 'three';
import { clipLine, segCross, onPolygons, signedArea } from './map/geo.ts';
import { WATER } from './terrain.ts';
import { roadProfileBounds } from './roadProfiles.ts';
import type { RoadProfile } from './roadProfiles.ts';
import { STONE_REPEAT, STONE_TOP, stoneFoot } from './map/wallPanels.ts';
import { BOUNDARY_PROBE, stepSides, tileCut, RAIL_GAP } from './stepEdges.ts';
import { TerrainStepIndex, cutTerrainSteps } from './terrain-cut.ts';
import { edgeHeightSampler, conformTerrainEdges } from './terrain-edges.ts';
import { quayPoints, steepGround } from './terrain-banks.ts';
import type { TinMesh } from './tin.ts';
import type { Terrace } from './terrain.ts';
import { offsetLine, segDist } from './network.ts';
import { bayTapers, cutOut, cyclePaint, finishLines, medianGuides, omitDivider } from './streetPaint.ts';
import { junctionPaint } from './junctionPaint.ts';
import type { Point2, Bounds, Polygons } from './map/geo.ts';
import type { GroundLayer } from './surface.ts';
import { pavingRaster, refineRasterRoad, roadRasterGeometry, type RoadRaster } from './roadRaster.ts';
import { PITCH_LOOKS } from './map/pitches.ts';
import { coverGeometry } from './map/utility.ts';
import type { UtilityMark } from './map/utility.ts';
import type { StationTracks } from './stationTracks.ts';
import { edgeOffset } from './roadside-geometry.ts';
import { KERB_HEIGHT, KERB_WIDTH, dropAt, lowerAt, streetDepth, type KerbDrop } from './kerbDrop.ts';
import { bridgeFlightGeometry, bridgeOpening, landingCuts } from './map/bridgeFlights.ts';
import { type deckStairs, joinArrays, stairGeometry, surveyedStairGeometry, type MappedStair, type SurveyedStair } from './map/stairs.ts';
import { splitQuietWater } from './map/waterBody.ts';
import { LAID_PATTERNS, PAINT_ON_SETTS, layAlongStreets, layMosaic, layingAngles } from './laying.ts';
import { type Carriageway, Survey, besideBeds, carriagewayMiddle, carriagewayWidth, divide, lanesEachWay, middleLine, twinsOf } from './laneMiddle.ts';

type RailGrade = ReturnType<typeof gradeSampler>;

export interface GroundTileData {
  corridorPaint?: import('./terrain-banks.ts').TerrainFit['corridorPaint'];
  mapBounds?: Bounds;
  railGrades?: RailGrades;
  tramTips?: TramTip[];
  pathBridges?: import('./map/pathBridges.ts').PathBridge[];
  landings?: import('./map/pathBridges.ts').Landing[];
  areas: Record<string, Polygons | undefined>;
  roads: Record<string, Polygons | undefined>;
  rails: { kind: string; pts: Point2[]; tunnel?: boolean }[];
  // The stretches of tram track on a bridge, each with its level (pipeline/structures.py,
  // OnLevels), in a tile with bridges; not in older maps.
  deckRails?: { level: number; rail?: boolean; pts: Point2[] }[];
  // Railway stretches assigned to bridge levels by OnLevels or the survey overlay.
  bridgeTracks?: { level: number; pts: Point2[] }[];
  // The railway beyond the tile's edge, where a track leaves it on the ground (pipeline/
  // rail_reach.py): points with the ground's height there, the last at a deck's height where
  // it runs onto a bridge (`deck`), for carriedRails. Heights as the game's (the tile's map
  // has them above sea level; tiles.ts takes off the reference). Not in older maps.
  railReach?: RailReach[];
  station?: StationTracks;
  platforms?: Platforms;
  channelBanks?: Point2[][]; // river edges inferred from a centre line, without a paved quay
  weirs?: Point2[][];
  crossings?: Point2[][];
  refugeCrossings?: RefugeCrossings;
  // What OSM says about the crossings' ends round the tile: tactile paving and the kerb
  // (crossingInfo.ts). Not with older maps.
  crossingInfo?: CrossingRecord[];
  bbox?: Bounds; // the area's, in WGS84: where the historic core is (its tactile paving is stone)
  marks?: Point2[][];
  utility?: UtilityMark[]; // surveyed covers and drains (pipeline/ipr_utility.py)
  stairs?: MappedStair[];
  deckStairs?: ReturnType<typeof deckStairs>;
  flights?: SurveyedStair[]; // the technical map's stairs (pipeline/dtm_stairs.py), drawn in place of OSM's they cover
  ref?: number; // the game's zero in m a.s.l., for the flights' heights
}
export interface LevelMask { level: number; w: number; h: number; cells: Uint8Array; box: Bounds }
// `ms` and `triangles`: what the tile's ground cost to build (dev panel and the TIN plan's baseline).
export interface GroundResult { layers: GroundLayer[]; masks: LevelMask[]; ms?: number; triangles?: { ground: number; walls: number } }
export interface GroundRoadEdge {
  tags?: import('./map/signs.ts').StreetTags;
  turnLane?: boolean;
  divided?: boolean;
  deckWidths?: number[]; // Width at each point of a flaring slip lane.
  u: string; v: string; hw: string; pts: Point2[]; width: number;
  lanes?: number | null; oneway?: boolean; bridge?: boolean; tunnel?: boolean; surface?: string;
  split?: [number, number] | null; // a two-way street's lanes [this way, the other] (laneMiddle.ts)
  maxspeed?: number | null;
  named?: boolean; // false: the map gives it no street name (true or unknown otherwise)
  name?: string; // on a bridge: the street's name (for BALUSTRADES)
  level?: number; // on a bridge or in a tunnel: its level, where the map says (see groundLayers)
  kerb?: [number | null, number | null]; // the kerbs' distance from the centre line, [right, left]
  park?: [string | null, string | null]; // how OSM says cars park on the [right, left]
  // Where the survey has the street's middle along it (laneMiddle.ts): its width, with
  // `centre` the middle line cut to the tile (on the edge's first piece; none on the others).
  carriageway?: Carriageway;
  centre?: Point2[][];
  deck?: [number, number, number, number][]; // on a bridge: [x, y, right kerb, left kerb] at its two ends (deckSides)
}
// A way in a tunnel, for the openings in the walls across its mouths (tunnelDoors).
export interface TunnelWay { pts: Point2[]; tunnel?: boolean; level?: number; rail?: boolean }
// side: at a step in the ground, which side's height (terrain.ts, heightSampler).
type HeightAt = (x: number, y: number, side?: number | boolean) => number;
// A bridge or tunnel level of the tile, with its height at a point (NaN off it).
// (`ballast` and `grass`: a deck on IPR's bridge carries its street's track bed and verges too.)
type OpeningEnd = [[number, number, number], [number, number, number]];
export interface DeckSurface {
  continuation?: [string, string]; paint?: Point2[][]; road: Polygons; pavement: Polygons; ballast?: Polygons; grass?: Polygons;
  abutments?: { ends: [OpeningEnd, OpeningEnd]; roof: [number, number] }[];
  backfill?: Polygons; // a surveyed bank alongside the deck, below the kerb
}
export interface GroundLevel {
  flight?: import('./terrain.ts').Ramp; level: number; kind: 'bridge' | 'tunnel'; polys: Polygons; height: HeightAt; deckSurface?: DeckSurface; roads?: boolean;
  bearingSeats?: [number, number, number][][]; // intersection with a measured abutment at its crest, metres above sea level
}
type GroundGeometry = GroundLayer['geometry'];

// The present-day ground as real geometry: one mesh per surface kind, triangulated
// from OSM polygons, coloured by procedural shaders (shading.ts). Paint, rails and
// kerb lines are thin strips on top. Layers are drawn in a fixed order with no depth
// writes, so they never z-fight however far the camera pulls back.
//
// This part only works out the geometry, as plain arrays, so it runs in the tile
// workers (tileWorker.ts); surface.ts makes the meshes.

// A kerb: how wide its line of granite is, and how far either side of the carriageway's
// edge is looked at to tell whether it has one (m).
const KERB_REACH = 0.6, GUTTER_WIDTH = 1.1;
// How dark the street's wear is at most (the shade layer's own), and of that how much the
// gutter takes at the kerb (the soft shade goes by the square of it).
const WEAR_SHADE = 0.42, GUTTER_PEAK = 0.9;
// How dark the grime along a tram rail is at most (railGrime).
const RAIL_GRIME_SHADE = 0.5;
// (The greens were set a little darker with the filmic tone curve, grade.ts: it keeps more of a
// sunlit colour's strength than the curve before it. The asphalt is Prague's old, worn grey,
// a little darker than a granite kerb: photographs of Újezd and Anděl on an overcast day in
// December 2026 put it level with the facades in brightness, about 1.5 times what it came out.
// The setts are a granite grey, a little under half as bright as the white of a crossing
// painted on them, as in a photograph of a worn crossing that December; a touch warm here,
// so that they come out a plain grey under the overcast sky's blue.)
export const COLORS = {
  pavement: '#92908c', square: '#d7d3cb', squareSetts: '#94908a', path: '#d8cbb6', dirt: '#bfa87e', worn: '#b49f72',
  // (The grass a mown city lawn's olive, as in the aerial photos, not a lime: about 40 %
  // saturated. It came out near 60 % in the sun before, and read as felt.)
  park: '#6e8a4e', garden: '#6c8c4c', wood: '#394a2b', orchard: '#7a8f50', pitch: '#628a50',
  field: '#b9b27a', yard: '#a9a69e', dtmYard: '#85837e', ballast: '#99948a', bare: '#bba888',
  water: '#4d7680', pool: '#62aec2', asphalt: '#7a797a', sett: '#807b76', parking: '#807f7d',
  bed: '#6f5b43', shrubBed: '#5d6b3c', iron: '#3f3d3b',
  // (A tram's ballast: brown stone stained by the rails' rust, darker than the asphalt beside it.)
  trackBallast: '#6c6258',
  bridge: '#6d6c6a', steel: '#3a3b3d', paint: '#efede4', cycleBox: '#b24c3c', tactile: '#8e4a3e', tactileStone: '#a9a49a', kerb: '#aba79e', granite: '#9a9893',
  quay: '#7c776c', retainingWall: '#9d988c', funicular: '#6e6a62', slab: '#8e8b84', stairStone: '#aca596', stairNose: '#bdb6a8', tunnel: '#46484c', tunnelWall: '#a59f93',
};
// Paint of parking bays by paid-parking zone: [zone, colour, dashes].
const BAY_PAINT: [string | null, string, Point2 | null][] = [
  ['RES', '#3d7be0', null], ['MIX', COLORS.paint, [0.5, 0.5]], ['VIS', COLORS.paint, [0.5, 0.5]], [null, COLORS.paint, null],
];

// Land with a use but no mapped surface (osm_area.py): fields, work yards, railway
// land, ground being dug up. Drawn just above the plain base, under everything else.
const LAND_USE: [string, string][] = [
  ['field', 'field'], ['yard', 'concrete'], ['ballast', 'gravel'], ['bare', 'dirt'],
];
const WOOD_EDGE_WIDTH = 6, WOOD_EDGE_SHADE = 0.5, WOOD_EDGE_MIN_AREA = 1500;
// Surveyed courtyards and greenery fill unmapped ground. OSM and photo cover
// remain above these layers wherever their more specific shapes overlap.
const DTM_LAND: [string, string, string][] = [
  ['dtm_yard', COLORS.dtmYard, 'concrete'],
  ['dtm_green', COLORS.park, 'lawn'], ['dtm_garden', COLORS.garden, 'garden'],
  ['dtm_wood', COLORS.wood, 'wood'], ['dtm_pitch', COLORS.pitch, 'pitch'],
];
// What the aerial photographs say the unmapped ground is made of (ground_cover.py,
// layers.merge_cover), above those and under everything mapped. Tree canopy comes
// as wood.
const COVER: [string, string, string][] = [
  ['cover_grass', '#84a05a', 'grass'],
  ['cover_dirt', '#b39d78', 'dirt'], ['cover_gravel', '#a39d92', 'gravel'],
  ['cover_concrete', '#aeaaa0', 'concrete'], ['cover_paving', '#b7b0a3', 'slabs'],
  ['cover_asphalt', '#7f8285', 'asphalt'],
];

function polygons(polys: Polygons, raster: RoadRaster | null = null, strip = false): GroundGeometry {
  const pos: number[] = [], idx: number[] = [];
  for (const rings of polys) {
    const contour = rings[0].map(([x, y]) => new THREE.Vector2(x, y));
    const holes = rings.slice(1).map((r) => r.map(([x, y]) => new THREE.Vector2(x, y)));
    const base = pos.length / 3;
    for (const v of [contour, ...holes].flat()) pos.push(v.x, 0, -v.y);
    for (const [a, b, c] of THREE.ShapeUtils.triangulateShape(contour, holes)) idx.push(base + a, base + b, base + c);
  }
  return finish(pos, idx, null, raster, strip);
}

// Quads along polylines, `w` metres wide. `dash` = [on, off] in metres for dashed lines.
// `hold`: the strip keeps a width in pixels when seen from high up (held in shading.ts).
function strips(lines: Point2[][], w: number, dash: Point2 | null = null, hold = false): GroundGeometry {
  const pos: number[] = [], idx: number[] = [];
  const quad = (a: Point2, b: Point2) => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const nx = ((b[1] - a[1]) / len) * w / 2, ny = (-(b[0] - a[0]) / len) * w / 2;
    const i = pos.length / 3;
    pos.push(a[0] + nx, 0, -(a[1] + ny), a[0] - nx, 0, -(a[1] - ny), b[0] - nx, 0, -(b[1] - ny), b[0] + nx, 0, -(b[1] + ny));
    idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
  };
  for (const pts of lines) {
    if (!dash) {
      // Extend each segment by half the width so joints overlap instead of gapping.
      for (let i = 0; i < pts.length - 1; i++) {
        const a = pts[i], b = pts[i + 1], len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
        const ex = ((b[0] - a[0]) / len) * w * 0.5, ey = ((b[1] - a[1]) / len) * w * 0.5;
        quad(i ? [a[0] - ex, a[1] - ey] : a, i < pts.length - 2 ? [b[0] + ex, b[1] + ey] : b);
      }
      continue;
    }
    const [on, off] = dash;
    let s = 0, drawing = true, left = on;
    for (let i = 0; i < pts.length - 1; i++) {
      let a = pts[i];
      const b = pts[i + 1];
      let seg = Math.hypot(b[0] - a[0], b[1] - a[1]);
      while (seg > 1e-6) {
        const step = Math.min(seg, left);
        const t = step / seg;
        const c: Point2 = [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
        if (drawing) quad(a, c);
        a = c;
        seg -= step;
        left -= step;
        s += step;
        if (left <= 1e-6) { drawing = !drawing; left = drawing ? on : off; }
      }
    }
  }
  const g = finish(pos, idx);
  if (!hold) return g;
  // Each vertex's offset from the centre line it was drawn along (finish() adds vertices
  // where the strip crosses the terrain's grid, so they are measured afterwards).
  const segs: number[] = [];
  for (const pts of lines) for (let i = 0; i < pts.length - 1; i++) segs.push(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1]);
  const P = g.position, out = new Float32Array(P.length);
  for (let v = 0; v < P.length; v += 3) {
    const x = P[v], y = -P[v + 2];
    let best = Infinity, ox = 0, oy = 0;
    for (let k = 0; k < segs.length && best > 1e-6; k += 4) {
      const ax = segs[k], ay = segs[k + 1], dx = segs[k + 2] - ax, dy = segs[k + 3] - ay;
      if (Math.abs(x - ax) > w + Math.abs(dx) && Math.abs(x - segs[k + 2]) > w + Math.abs(dx)) continue;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
      const qx = x - ax - dx * t, qy = y - ay - dy * t, d = qx * qx + qy * qy;
      if (d < best) { best = d; ox = qx; oy = qy; }
    }
    out[v] = ox; out[v + 1] = -oy; out[v + 2] = w;
  }
  return { ...g, hold: out };
}

// The across-track coordinate profiles the rail head; distance along a strip
// places joints across a kerb. Both follow bends and the same
// terrain cuts as the rest of the street.
function surfaceRibbon(lines: Point2[][], bands: readonly (readonly [number, number])[], across: boolean): GroundGeometry {
  const pos: number[] = [], idx: number[] = [], coord: number[] = [];
  for (const pts of lines) {
    if (pts.length < 2) continue;
    for (const [from, to] of bands) {
      const inside = offsetLine(pts, from), outside = offsetLine(pts, to);
      const dx = pts[1][0] - pts[0][0], dy = pts[1][1] - pts[0][1];
      let along = (pts[0][0] * dx + pts[0][1] * dy) / (Math.hypot(dx, dy) || 1);
      for (let j = 0; j < pts.length; j++) {
        if (j) along += Math.hypot(pts[j][0] - pts[j - 1][0], pts[j][1] - pts[j - 1][1]);
        const i = pos.length / 3;
        pos.push(inside[j][0], 0, -inside[j][1], outside[j][0], 0, -outside[j][1]);
        coord.push(across ? 0 : along, across ? 1 : along);
        if (j && to > from) idx.push(i - 2, i - 1, i, i - 1, i + 1, i);
        else if (j) idx.push(i - 2, i, i - 1, i - 1, i, i + 1);
      }
    }
  }
  const { alpha, ...g } = finish(pos, idx, coord);
  return alpha ? { ...g, trackCoord: alpha } : g;
}
const tramRails = (lines: Point2[][]) => surfaceRibbon(lines, [[-.648, -.792], [.648, .792]], true);
const kerbRibbon = (lines: Point2[][], width: number) => surfaceRibbon(lines, [[-width / 2, width / 2]], false);

// A street's kerbs: the row of granite on the pavement's edge, and its face down to the
// carriageway (a kerb's height lower: kerbDrop.ts). `right`: which side of each line the
// pavement is on. The ground's layers cover each other by their order and not by depth, so
// the face has a second side: seen from the pavement it shows as more of the granite's
// top, over the strip of gutter the kerb would hide.
function kerbStones(lines: Point2[][], right: boolean[]): GroundGeometry {
  if (groundHeight && kerbField) {
    // Where the kerb is lowered at a crossing, the stone comes down with the pavement.
    const H = groundHeight, k = kerbField;
    return raisedKerbs(lines, right, (x, y) => H(x, y) - lowerAt(k, x, y), (x, y) => Math.max(0, kerbDepth(x, y, STREET) - lowerAt(k, x, y)), !!k.coverage);
  }
  const top = joinRibbons([surfaceRibbon(lines.filter((_, k) => right[k]), [[0, KERB_WIDTH]], false), surfaceRibbon(lines.filter((_, k) => !right[k]), [[-KERB_WIDTH, 0]], false)]);
  return { ...top, kerbAt: arrisDistance(top.position, lines) };
}

// The two faces must meet at exactly the same samples. Draping the top separately
// exposes the lawn between the chords of the face and the finer terrain triangles.
function kerbSamples(line: Point2[]) {
  // Follow the same midpoint splits as the asphalt triangles at the foot.
  const xyz = line.flatMap(([x,y]) => [x,0,-y]);
  const { refine, max } = groundRefinement(xyz, null);
  const pts = [line[0]];
  function edge(i: number, j: number, pass: number) {
    const x = xyz[i*3], z = xyz[i*3+2], u = xyz[j*3], v = xyz[j*3+2];
    const d2 = (u-x)**2 + (v-z)**2;
    if (pass < splitLimit() && (d2 > max*max || refine?.(i,j,d2))) {
      const m = xyz.length/3;
      xyz.push((x+u)/2,0,(z+v)/2);
      edge(i,m,pass+1);
      edge(m,j,pass+1);
    } else pts.push([u,-v]);
  }
  for (let j = 1; j < line.length; j++) edge(j-1,j,0);
  return pts;
}

export function raisedKerbs(lines: Point2[][], right: boolean[], H: (x:number,y:number) => number, depth: (x:number,y:number) => number, fitted = false): GroundGeometry {
  const pos: number[] = [], nor: number[] = [], idx: number[] = [], coord: number[] = [], face: number[] = [];
  for (const [k, line] of lines.entries()) {
    const pts = kerbSamples(line);
    const back = (fitted ? edgeOffset : offsetLine)(pts, right[k] ? KERB_WIDTH : -KERB_WIDTH);
    // Let the back of the stone meet the pavement on a bank. A vertical
    // step behind the kerb must not pull the whole cap up the hillside.
    const rearHeight = fitted ? back.map(([x, y]) => H(x, y)) : null;
    const dx0 = pts[1][0] - pts[0][0], dy0 = pts[1][1] - pts[0][1];
    let along = (pts[0][0] * dx0 + pts[0][1] * dy0) / (Math.hypot(dx0, dy0) || 1); // (as surfaceRibbon counts it: the joints run on down the face)
    for (let j = 0; j < pts.length - 1; j++) {
      const a = pts[j], b = pts[j + 1], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
      if (len < 1e-6) continue;
      // Towards the carriageway (in the mesh's x, z).
      const out = right[k] ? -1 : 1, nx = (dy / len) * out, nz = (dx / len) * out;
      const p = a, q = b, sp = along, sq = along + len;
      along = sq;
      const dp = depth(...p), dq = depth(...q), hp = H(...p), hq = H(...q);
      const top = pos.length / 3;
      for (const [i, h, s] of [[j, hp, sp], [j+1, hq, sq]]) {
        const pt = pts[i], rear = back[i];
        const rise = rearHeight ? Math.max(-.04, Math.min(.04, rearHeight[i] - h)) : 0;
        pos.push(pt[0],h,-pt[1], rear[0],h+rise,-rear[1]);
        const slope = rise / KERB_WIDTH, up = 1 / Math.hypot(1, slope);
        for (let k = 0; k < 2; k++) nor.push(nx*slope*up, up, nz*slope*up);
        coord.push(s,s);
        face.push(0,KERB_WIDTH);
      }
      if (right[k]) idx.push(top,top+1,top+2, top+1,top+3,top+2);
      else idx.push(top,top+2,top+1, top+1,top+2,top+3);
      if (dp < 0.005 && dq < 0.005) continue;
      // The face as the street sees it, lit as a wall; then the same again as the
      // pavement sees it, lit as the top.
      for (const front of [true, false]) {
        const base = pos.length / 3;
        pos.push(p[0], hp - dp, -p[1], q[0], hq - dq, -q[1], q[0], hq, -q[1], p[0], hp, -p[1]);
        for (let v = 0; v < 4; v++) nor.push(...(front ? [nx, 0, nz] : [0, 1, 0]));
        coord.push(sp, sq, sq, sp);
        // (Down the face; the pavement's view of it, more of the top, back from the edge.)
        face.push(...(front ? [-dp, -dq, 0, 0] : [dp, dq, 0, 0]));
        // (Low p, low q, high q is anticlockwise seen from the right of p → q.)
        if (front !== right[k]) idx.push(base, base + 1, base + 2, base, base + 2, base + 3);
        else idx.push(base, base + 2, base + 1, base, base + 3, base + 2);
      }
    }
  }
  return {
    position: new Float32Array(pos), normal: new Float32Array(nor), index: new Uint32Array(idx),
    trackCoord: new Float32Array(coord), kerbAt: new Float32Array(face),
  };
}
// How far each vertex of a kerb's top is from the nearest kerb line (the stone's street edge),
// in metres: the segments are looked up by the 2 m square they pass through.
function arrisDistance(position: Float32Array, lines: Point2[][]) {
  const C = 2, cells = new Map<number, number[]>(), key = (i: number, j: number) => i * 100003 + j;
  for (const pts of lines) for (let j = 0; j + 1 < pts.length; j++) {
    const [a, b] = [pts[j], pts[j + 1]];
    for (let i = Math.floor((Math.min(a[0], b[0]) - KERB_WIDTH) / C); i <= Math.floor((Math.max(a[0], b[0]) + KERB_WIDTH) / C); i++)
      for (let k = Math.floor((Math.min(a[1], b[1]) - KERB_WIDTH) / C); k <= Math.floor((Math.max(a[1], b[1]) + KERB_WIDTH) / C); k++) {
        const list = cells.get(key(i, k)); if (list) list.push(a[0], a[1], b[0], b[1]); else cells.set(key(i, k), [a[0], a[1], b[0], b[1]]);
      }
  }
  const out = new Float32Array(position.length / 3);
  for (let v = 0; v < out.length; v++) {
    const x = position[v * 3], y = -position[v * 3 + 2], segs = cells.get(key(Math.floor(x / C), Math.floor(y / C)));
    let best = KERB_WIDTH * KERB_WIDTH;
    if (segs) for (let k = 0; k < segs.length; k += 4) {
      const ax = segs[k], ay = segs[k + 1], dx = segs[k + 2] - ax, dy = segs[k + 3] - ay;
      const t = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
      best = Math.min(best, (x - ax - dx * t) ** 2 + (y - ay - dy * t) ** 2);
    }
    out[v] = Math.sqrt(best);
  }
  return out;
}
function joinRibbons(parts: GroundGeometry[]): GroundGeometry {
  const used = parts.filter((g) => g.index.length);
  if (used.length < 2) return used[0] ?? parts[0];
  const [a, b] = used, at = a.position.length / 3;
  return {
    position: new Float32Array([...a.position, ...b.position]), normal: new Float32Array([...a.normal, ...b.normal]),
    index: new Uint32Array([...a.index, ...Array.from(b.index, (i) => i + at)]),
    trackCoord: new Float32Array([...(a.trackCoord ?? new Float32Array(at)), ...(b.trackCoord ?? new Float32Array(b.position.length / 3))]),
  };
}

// Keep the lawn on the right so the stone sits entirely inside the path.
// Split long edges where the neighbouring surface changes. Tile cuts are
// artificial edges and must never get a row of stones.
function pathBorder(paths: Polygons, green: Polygons, hard: Polygons, cut: (a: Point2, b: Point2) => boolean) {
  const lines: Point2[][] = [];
  if (paths.length && green.length) {
    const grass = onPolygons(green), blocked = onPolygons([...paths, ...hard]);
    for (const rings of paths) rings.forEach((source, k) => {
      const ring = (signedArea(source) > 0) === (k === 0) ? source : [...source].reverse();
      let line: Point2[] | undefined;
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length];
        const dx = b[0] - a[0], dy = b[1] - a[1], length = Math.hypot(dx, dy);
        if (length < .001) continue;
        if (cut(a, b)) { line = undefined; continue; }
        const count = Math.ceil(length / 1.5);
        for (let j = 0; j < count; j++) {
          const x = a[0] + dx * (j + .5) / count + .14 * dy / length;
          const y = a[1] + dy * (j + .5) / count - .14 * dx / length;
          if (!grass(x, y) || blocked(x, y)) { line = undefined; continue; }
          if (!line) {
            line = [[a[0] + dx * j / count, a[1] + dy * j / count]];
            lines.push(line);
          }
          line.push([a[0] + dx * (j + 1) / count, a[1] + dy * (j + 1) / count]);
        }
      }
    });
  }
  const stones = surfaceRibbon(lines, [[-.13, 0]], false);
  if (!stones.index.length) return stones;
  const soil = surfaceRibbon(lines, [[0, .16]], false);
  const border = joinRibbons([stones, soil]);
  const across = arrisDistance(border.position, lines);
  for (let i = stones.position.length / 3; i < across.length; i++) across[i] *= -1;
  return { ...border, kerbAt: across };
}

// A soft band just outside each ring, fading from `alpha` at the ring to 0.
function skirts(ringsList: Polygons, width: number, outside: boolean, skip: (a: Point2, b: Point2) => boolean = () => false): GroundGeometry {
  const { pos, idx, alpha } = skirtParts(ringsList, width, outside, skip);
  return finish(pos, idx, alpha);
}
// The same before it is laid on the ground, to be joined with other shading (`peak`: how
// dark at the ring, 1 the layer's own shade).
type Shading = { pos: number[]; idx: number[]; alpha: number[] };
function skirtParts(ringsList: Polygons, width: number, outside: boolean, skip: (a: Point2, b: Point2) => boolean = () => false, peak = 1): Shading {
  const pos: number[] = [], alpha: number[] = [], idx: number[] = [];
  for (const rings of ringsList) {
    rings.forEach((ring, k) => {
      const ccw = signedArea(ring) > 0;
      // Outer rings fade outwards, holes (courtyards) fade into the hole.
      const d = (k === 0) === ccw ? width : -width;
      const closed = [...ring, ring[0], ring[1]];
      const off = offsetLine(closed, outside ? d : -d).slice(1, -1);
      const inner = closed.slice(1, -1);
      const n = inner.length;
      const base = pos.length / 3;
      for (let i = 0; i < n; i++) {
        pos.push(inner[i][0], 0, -inner[i][1], off[i][0], 0, -off[i][1]);
        alpha.push(peak, 0);
      }
      for (let i = 0; i < n; i++) {
        if (skip(inner[i], inner[(i + 1) % n])) continue;
        const a = base + i * 2, b = base + ((i + 1) % n) * 2;
        idx.push(a, a + 1, b + 1, a, b + 1, b);
      }
    });
  }
  return { pos, idx, alpha };
}

// Follow the same exposed sections as the granite. A single midpoint
// on a long polygon edge can carry a dark stripe across a side street.
function edgeShade(lines: Point2[][], right: boolean[], from: number, to: number, peak: number): Shading {
  const pos: number[] = [], alpha: number[] = [], idx: number[] = [];
  lines.forEach((line, k) => {
    const sign = right[k] ? 1 : -1;
    const a = from ? edgeOffset(line, from * sign) : line, b = edgeOffset(line, to * sign);
    for (let i = 0; i < line.length; i++) {
      const v = pos.length / 3;
      pos.push(a[i][0], 0, -a[i][1], b[i][0], 0, -b[i][1]);
      alpha.push(peak, 0);
      if (i) idx.push(v-2, v-1, v, v-1, v+1, v);
    }
  });
  return { pos, alpha, idx };
}

// What traffic leaves on asphalt, as shading to go with the gutters': a dark stripe of oil
// down the middle of every lane, heavier where cars wait before a junction, and here and
// there a patch of newer, darker asphalt where the street was dug up: a rectangle laid along
// the street, or a long narrow trench. From above these are what make a carriageway look
// driven on; none of it is surveyed, so which spot has a patch is made up (the same each
// time, from where the street lies), but lanes, widths and junctions are the map's.
// On a street of several lanes a patch keeps to one lane: laid across the lane lines, a
// dark rectangle read as a painted zone (a player took one on Wilsonova for a blue
// parking zone, November 2026).
const OIL = { half: 0.6, base: 0.62, vary: 0.26, wait: 0.34, queue: 24, step: 4 };
const PATCH = { every: 46, long: [2, 9], wide: [0.8, 2.6], trench: 0.22, dark: [0.5, 0.74], laneMargin: 0.5 };
const UNWORN = new Set(['service', 'pedestrian', 'living_street', 'track', 'footway', 'path', 'cycleway', 'steps']);
function streetWear(edges: GroundRoadEdge[], [x0, y0, x1, y1]: Bounds,
  fitted?: true | [string, string][]): Shading {
  const pos: number[] = [], idx: number[] = [], alpha: number[] = [];
  const rnd = (x: number, y: number, k: number) => { const v = Math.sin(x * 127.1 + y * 311.7 + k * 74.7) * 43758.5453; return v - Math.floor(v); };
  const onBorder = (p: Point2) => Math.min(Math.abs(p[0] - x0), Math.abs(p[0] - x1), Math.abs(p[1] - y0), Math.abs(p[1] - y1)) < 0.05;
  // Junctions: a street's end where three or more ways meet (and not where the tile cut it).
  const ways = new Map<string, Set<string>>();
  for (const e of edges) for (const [a, b] of [[e.u, e.v], [e.v, e.u]]) { let w = ways.get(a); if (!w) ways.set(a, (w = new Set())); w.add(b); }
  const junction = (id: string, p: Point2) => !onBorder(p) && (ways.get(id)?.size ?? 0) >= 3;
  for (const e of edges) {
    if (COBBLED.has(e.surface ?? '') || UNWORN.has(e.hw) || e.bridge || e.tunnel) continue;
    if (!e.oneway && e.u > e.v) continue; // (a two-way street has an edge each way: once)
    const W = e.width, n = e.lanes || 0;
    const offsets: number[] = [];
    if (e.oneway) { const lanes = Math.max(1, n || 1), lw = W / lanes; for (let k = 0; k < lanes; k++) offsets.push(-W / 2 + (k + 0.5) * lw); }
    else { const [mine, other] = lanesEachWay(e), lw = W / (mine + other); for (let k = 0; k < mine + other; k++) offsets.push(W / 2 - (k + 0.5) * lw); }
    // The centre line at even steps, with how far along each point is.
    const pts: Point2[] = [], at: number[] = [];
    let total = 0;
    for (let i = 0; i < e.pts.length - 1; i++) {
      const a = e.pts[i], b = e.pts[i + 1], len = Math.hypot(b[0] - a[0], b[1] - a[1]), steps = Math.max(1, Math.round(len / OIL.step));
      for (let k = i ? 1 : 0; k <= steps; k++) { pts.push([a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps]); at.push(total + len * k / steps); }
      total += len;
    }
    if (pts.length < 2 || total < 6) continue;
    // A fitted continuation is split only for rendering. Let the tyre
    // traces reach the same intensity on either side of the split.
    const continuous = fitted === true || fitted?.some(([u,v]) => u === e.u && v === e.v);
    const first = junction(e.u, e.pts[0]), last = junction(e.v, e.pts[e.pts.length - 1]);
    // (Lighter traffic leaves less: by how wide the street is.)
    const busy = Math.min(1, 0.55 + W / 16);
    for (const off of offsets) {
      const mid = off ? offsetLine(pts, off) : pts, left = offsetLine(pts, off + OIL.half), right = offsetLine(pts, off - OIL.half);
      if (mid.length !== pts.length || left.length !== pts.length || right.length !== pts.length) continue;
      const base = pos.length / 3;
      for (let i = 0; i < pts.length; i++) {
        const wait = Math.max(first ? 1 - at[i] / OIL.queue : 0, last ? 1 - (total - at[i]) / OIL.queue : 0, 0);
        const v = (OIL.base + (rnd(Math.round(mid[i][0]), Math.round(mid[i][1]), 1) - 0.5) * 2 * OIL.vary) * busy + OIL.wait * wait * wait;
        const fade = continuous ? Math.min(1, at[i]/12, (total-at[i])/12) : 1;
        const wear = OIL.base*busy + fade*(v-OIL.base*busy);
        pos.push(left[i][0], 0, -left[i][1], mid[i][0], 0, -mid[i][1], right[i][0], 0, -right[i][1]);
        alpha.push(0, Math.min(0.95, Math.max(0, wear)), 0);
      }
      for (let i = 0; i < pts.length - 1; i++) {
        const a = base + i * 3, b = a + 3;
        idx.push(a, a + 1, b + 1, a, b + 1, b, a + 1, a + 2, b + 2, a + 1, b + 2, b + 1);
      }
    }
    // Patches: every so often along the street, by where it starts.
    const seedX = Math.round(e.pts[0][0] * 2), seedY = Math.round(e.pts[0][1] * 2);
    const place = (s: number) => {
      let i = 0;
      while (i < at.length - 2 && at[i + 1] < s) i++;
      const t = (s - at[i]) / Math.max(1e-6, at[i + 1] - at[i]), a = pts[i], b = pts[i + 1], len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
      return { p: [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t] as Point2, tx: (b[0] - a[0]) / len, ty: (b[1] - a[1]) / len };
    };
    for (let k = 0, s = 5 + rnd(seedX, seedY, 2) * PATCH.every; s < total - 12; k++, s += PATCH.every * (0.4 + rnd(seedX, seedY, 3 + k) * 1.2)) {
      const trench = rnd(seedX, seedY, 40 + k) < PATCH.trench;
      const long = trench ? 10 + rnd(seedX, seedY, 60 + k) * 16 : PATCH.long[0] + rnd(seedX, seedY, 60 + k) * (PATCH.long[1] - PATCH.long[0]);
      let wide = trench ? 0.6 + rnd(seedX, seedY, 80 + k) * 0.3 : Math.min(W - 0.8, PATCH.wide[0] + rnd(seedX, seedY, 80 + k) * (PATCH.wide[1] - PATCH.wide[0]));
      // In one of the lanes (the lane centres are the oil stripes' offsets), or anywhere
      // across a street of one lane.
      let side: number;
      if (offsets.length > 1) {
        const lane = W / offsets.length;
        wide = Math.min(wide, lane - 2 * PATCH.laneMargin);
        const centre = offsets[Math.min(offsets.length - 1, Math.floor(rnd(seedX, seedY, 100 + k) * offsets.length))];
        side = centre + (rnd(seedX, seedY, 140 + k) - 0.5) * Math.max(0, lane - wide - 2 * PATCH.laneMargin);
      } else side = (rnd(seedX, seedY, 100 + k) - 0.5) * Math.max(0, W - wide - 0.6);
      // Keep synthetic resurfacing rectangles out of the landing transition.
      // Their straight ends look like a break in the fitted asphalt from above.
      const margin = continuous ? OIL.queue : 3;
      if (s < margin || s + long > total - margin || wide < 0.5) continue;
      const v = PATCH.dark[0] + rnd(seedX, seedY, 120 + k) * (PATCH.dark[1] - PATCH.dark[0]);
      // (In pieces along the street, so a patch follows a bend.)
      const pieces = Math.max(1, Math.round(long / 4)), base = pos.length / 3;
      for (let j = 0; j <= pieces; j++) {
        const { p, tx, ty } = place(s + long * j / pieces);
        for (const o of [side + wide / 2, side - wide / 2]) { pos.push(p[0] - ty * o, 0, -(p[1] + tx * o)); alpha.push(v); }
      }
      for (let j = 0; j < pieces; j++) { const a = base + j * 2; idx.push(a, a + 1, a + 3, a, a + 3, a + 2); }
    }
  }
  return { pos, idx, alpha };
}
// Grime along a tram rail let into the street: dirt, grease and the brake sand the wheels
// grind in collect in a dark smear either side of the rail, darkest at the steel and gone
// a hand's width or two out, heavier in blotches along it (as photographed at Újezd,
// December 2026). Drawn under the rails, which cover the middle of each strip.
const RAIL_GRIME = { rail: 0.72, half: 0.3, step: 1.4, base: 0.62, vary: 0.34 };
function railGrime(lines: Point2[][]): Shading {
  const pos: number[] = [], idx: number[] = [], alpha: number[] = [];
  const rnd = (x: number, y: number) => { const v = Math.sin(x * 127.1 + y * 311.7) * 43758.5453; return v - Math.floor(v); };
  for (const line of lines) {
    const pts: Point2[] = [];
    for (let i = 0; i < line.length - 1; i++) {
      const a = line[i], b = line[i + 1], steps = Math.max(1, Math.round(Math.hypot(b[0] - a[0], b[1] - a[1]) / RAIL_GRIME.step));
      for (let k = i ? 1 : 0; k <= steps; k++) pts.push([a[0] + (b[0] - a[0]) * k / steps, a[1] + (b[1] - a[1]) * k / steps]);
    }
    if (pts.length < 2) continue;
    for (const side of [-1, 1]) {
      const rail = side * RAIL_GRIME.rail;
      const mid = offsetLine(pts, rail), inner = offsetLine(pts, rail - RAIL_GRIME.half), outer = offsetLine(pts, rail + RAIL_GRIME.half);
      if (mid.length !== pts.length || inner.length !== pts.length || outer.length !== pts.length) continue;
      const base = pos.length / 3;
      for (let i = 0; i < pts.length; i++) {
        const v = RAIL_GRIME.base + (rnd(Math.round(mid[i][0] * 3), Math.round(mid[i][1] * 3)) - 0.5) * 2 * RAIL_GRIME.vary;
        pos.push(inner[i][0], 0, -inner[i][1], mid[i][0], 0, -mid[i][1], outer[i][0], 0, -outer[i][1]);
        alpha.push(0, Math.min(0.95, Math.max(0, v)), 0);
      }
      for (let i = 0; i < pts.length - 1; i++) {
        const a = base + i * 3, b = a + 3;
        idx.push(a, a + 1, b + 1, a, b + 1, b, a + 1, a + 2, b + 2, a + 1, b + 2, b + 1);
      }
    }
  }
  return { pos, idx, alpha };
}
function joinShading(parts: Shading[]): Shading {
  const pos: number[] = [], idx: number[] = [], alpha: number[] = [];
  for (const part of parts) {
    const base = pos.length / 3;
    for (const v of part.pos) pos.push(v);
    for (const v of part.alpha) alpha.push(v);
    for (const i of part.idx) idx.push(i + base);
  }
  return { pos, idx, alpha };
}

// Split every edge longer than `max` metres (in halves, repeatedly) so a flat mesh can
// follow the terrain. The decision is per edge, so neighbours split the same edges and
// no cracks open between them. `extra`: an optional per-vertex value to interpolate.
// `also(i, j, d2)`: another reason to split an edge (d2: its length squared).
function subdivide(pos: number[], idx: number[], extra: number[] | null, max: number, also: ((i: number, j: number, d2: number) => boolean) | null = null, turn = false) {
  const max2 = max * max;
  // The split decision depends only on the edge. Once all three pass,
  // save this triangle and only revisit its unfinished neighbours.
  const done: number[] = [];
  for (let pass = 0; pass < splitLimit(); pass++) {
    const mids = new Map<number, number>();
    const long = (i: number, j: number) => {
      const dx = pos[i * 3] - pos[j * 3], dz = pos[i * 3 + 2] - pos[j * 3 + 2], d2 = dx * dx + dz * dz;
      return d2 > max2 || (!!also && also(i, j, d2));
    };
    const mid = (i: number, j: number) => {
      const k = i < j ? i * 4194304 + j : j * 4194304 + i;
      let m = mids.get(k);
      if (m === undefined) {
        m = pos.length / 3;
        pos.push((pos[i * 3] + pos[j * 3]) / 2, 0, (pos[i * 3 + 2] + pos[j * 3 + 2]) / 2);
        if (extra) extra.push((extra[i] + extra[j]) / 2);
        mids.set(k, m);
      }
      return m;
    };
    const out: number[] = [];
    let split = false;
    for (let t = 0; t < idx.length; t += 3) {
      const a = idx[t], b = idx[t + 1], c = idx[t + 2];
      const s0 = long(a, b), s1 = long(b, c), s2 = long(c, a);
      if (!s0 && !s1 && !s2) { done.push(a, b, c); continue; }
      split = true;
      const m0 = s0 ? mid(a, b) : -1, m1 = s1 ? mid(b, c) : -1, m2 = s2 ? mid(c, a) : -1;
      if (s0 && s1 && s2) out.push(a, m0, m2, m0, b, m1, m2, m1, c, m0, m1, m2);
      else if (s0 && s1) out.push(m0, b, m1, a, m0, m1, a, m1, c);
      else if (s1 && s2) out.push(m1, c, m2, a, b, m1, a, m1, m2);
      else if (s0 && s2) out.push(a, m0, m2, m0, b, c, m0, c, m2);
      else if (s0) out.push(a, m0, c, m0, b, c);
      else if (s1) out.push(a, b, m1, a, m1, c);
      else out.push(a, b, m2, m2, b, c);
    }
    if (turn && split && pass < 11) shortenStripEdges(pos, out);
    idx = out;
    if (!split) return done;
  }
  for (const i of idx) done.push(i);
  return done;
}

// Set while a Surfaces is being built: terrain height (m) at a point, or null for flat.
let groundHeight: HeightAt | null = null;
let groundMax = 8; // m: the longest edge of the ground's triangles (finer on a TIN tile, tin.ts)
// Set while the ground of a tile with steps in it is built (banks, retaining walls: see
// pointLabels in terrain.ts): the label of the side a point is on (the water, a terrace
// or the plain ground), and the outlines the steps run along. Every layer is cut along
// them, so the ground on each side lies at its own height right up to the step.
let sideOf: ((x: number, y: number) => number) | null = null;
let terraceOutlines: Polygons = []; // (the water's among them)
let terraceSides: ReturnType<typeof stepSides> = null;
let stepIndex: TerrainStepIndex | null = null;
let groundBox: Bounds | null = null;
let fittedTile = false;
let nearFine: ReturnType<typeof nearMarkers> | undefined;
// Only actual treads need the tighter tolerance, even on a tile that
// also has a long quay wall. Both still share the tile border sampler.
let stairEdges: ReturnType<typeof stairDetail>;
let treadEdges: ReturnType<typeof stairDetail>;
function splitLimit() {
  // A diagonal through a 250 m tile can still cross a riser after
  // twelve halvings. Visit only the unfinished triangles.
  return treadEdges && !afloat ? 15 : 12;
}
let steepCells: ReturnType<typeof steepGround> = null;
let abutments: Bounds[] | undefined;
let landingBoxes: Bounds[] | undefined;
let roadBoxes: Bounds[] | null = null;
const ROAD_FINE = 2; // m between draped samples in the experimental corridor
// Set while the water itself is built: all of it lies at the water's level.
let afloat = false;
// Raised kerbs (kerbDrop.ts): the tile's, and how the layer being built lies. STREET: it
// is carriageway, a kerb's height below the terrain right up to its edge. ON_STREET: it
// lies on whatever is under it (paint, rails, covers), down on a street and up on a square.
let kerbField: KerbDrop | null = null;
const TERRAIN = 0, STREET = 1, ON_STREET = 2;
let lies = TERRAIN;
const street = <T>(build: () => T): T => { lies = STREET; try { return build(); } finally { lies = TERRAIN; } };
const onStreet = <T>(build: () => T): T => { lies = ON_STREET; try { return build(); } finally { lies = TERRAIN; } };
// (The pavement is at the terrain's height, but behind a lowered kerb at a crossing, which
// comes down to the street: lowerAt.)
const kerbDepth = (x: number, y: number, how = lies) => (!kerbField ? 0 : how === TERRAIN ? lowerAt(kerbField, x, y) : how === STREET ? KERB_HEIGHT * streetDepth(kerbField, x, y) : dropAt(kerbField, x, y));
const STEP_FINE = 2; // m between a layer's points along a step, so the cut follows its bends
// Draping by error (STREET_QUALITY.groundFlat; docs/terrain-tin-plan.md): when set, the
// ordinary ground's triangles may be this long (m), and an edge is split below it, down to
// groundMax, only where the ground bends: the terrain or the kerbs' depth more than
// FLAT_TOLERANCE off the straight line between its ends. The test reads positions only, so
// every layer splits a shared border alike and no cracks open between them. 0: every edge
// split down to groundMax, as before.
let flatMax = 0;
const FLAT_TOLERANCE = 0.03; // m
// Within DECK_EDGE of the outline of a deck with its street's own surfaces, the ground is
// draped to DECK_TOLERANCE: the street's road runs onto the deck there at the terrain's
// height, and the road's last triangle at Poděbradská, over the dip towards the hollow,
// lay 1.7 cm under it: the ground's paving showed in a pale line between the two roads.
const DECK_EDGE = 2, DECK_TOLERANCE = 0.005, DECK_FINE = 0.5; // m
let deckEdge: ((x: number, y: number) => boolean) | null = null;
function nearOutline(polys: Polygons) {
  const on = onPolygons(polys), d = DECK_EDGE;
  return (x: number, y: number) => {
    const here = on(x, y);
    return on(x + d, y) !== here || on(x - d, y) !== here || on(x, y + d) !== here || on(x, y - d) !== here;
  };
}
function bender(pos: number[]) {
  const H = groundHeight!, at = sideOf;
  const heights = (x: number, y: number, side: number | false): [number, number, number] =>
    [H(x, y, side), kerbDepth(x, y, STREET), kerbDepth(x, y, ON_STREET)];
  const sides: (number | false)[] = [], cache: [number, number, number][] = [], said = new Map<number, boolean>();
  const sideAt = (i: number) => (sides[i] ??= at ? at(pos[i * 3], -pos[i * 3 + 2]) : false);
  const of = (i: number) => (cache[i] ??= heights(pos[i * 3], -pos[i * 3 + 2], sideAt(i)));
  // (Asked again for the same edge on every pass and by both its triangles: answered once.
  // An edge across a step is split anyway, so its samples take one end's side.)
  return (i: number, j: number, bank: boolean | 'shoulder' | 'stair' = false, tolerance = .12) => {
    const key = i < j ? i * 4194304 + j : j * 4194304 + i;
    let bent = said.get(key);
    if (bent !== undefined) return bent;
    const a = of(i), b = of(j), side = sideAt(i), ax = pos[i * 3], ay = -pos[i * 3 + 2], bx = pos[j * 3], by = -pos[j * 3 + 2];
    // A fitted road can turn sharply up a bank within a single triangle.
    // Reuse the cached endpoints and only probe short edges on a slope.
    if (bank === 'shoulder' && Math.abs(a[0] - b[0]) <= (kerbField?.coverage ? .04 : .2)) return false;
    // On short edges at steep banks, catch only large errors in the ground
    // itself. Crossings of actual steps are already cut on their outline.
    if (bank === true || bank === 'stair') {
      // A fitted tread replaces the earlier terrace labels. Probe the
      // middle on its own surface, independent of edge orientation.
      const tread = bank === 'stair';
      bent = (tread || side === sideAt(j)) &&
        Math.abs(H((ax+bx)/2, (ay+by)/2, tread ? undefined : side) - (a[0]+b[0])/2) > tolerance;
      said.set(key, bent);
      return bent;
    }
    bent = false;
    for (const t of [0.5, 0.25, 0.75]) {
      const x = ax + (bx - ax) * t, y = ay + (by - ay) * t, h = heights(x, y, side);
      const tol = deckEdge?.(x, y) ? DECK_TOLERANCE :
        kerbField?.coverage && bank === 'shoulder' ? .012 : FLAT_TOLERANCE;
      if (Math.abs(h[0] - (a[0] + (b[0] - a[0]) * t)) > tol || Math.abs(h[1] - (a[1] + (b[1] - a[1]) * t)) > tol
        || Math.abs(h[2] - (a[2] + (b[2] - a[2]) * t)) > tol) { bent = true; break; }
    }
    said.set(key, bent);
    return bent;
  };
}

const WALL_MIN = 0.03; // m: a step lower than this gets no wall
// A tunnel's mouth in a wall: where a wall at a step stands across a tunnel's way with
// the tunnel's floor at its foot (an underpass's portal: Divadelní under Národní), the
// wall is open up to DOOR_H over the floor, about where the lining's soffit is
// (map/tunnelInterior.ts), and only the lintel above is drawn. Set with the steps:
// the tunnel's floor and opening at a point of a wall running (ux, uy).
const DOOR_H = 4.4, DOOR_FOOT = 1.5, DOOR_ACROSS = 0.42; // m, m, cosine
let doorAt: ((x: number, y: number, ux: number, uy: number, foot?: number) => { rail: boolean; reveal?: boolean; floor: number; height: number; wx: number; wy: number; framed?: boolean; arch?: (d: number) => { height: number; radial: number } } | undefined) | null = null;
// The openings themselves, as the tunnel's dark (DOOR_DARK), for the views from above
// (`aboveOnly`): there the tunnel isn't drawn behind them and they showed the sky.
const DOOR_DARK = '#1e1f21';
type DoorPanels = { railEnds: Point2[]; rim: ReturnType<typeof quads>; dark: ReturnType<typeof quads>; frame: ReturnType<typeof quads>; uv: number[] };
let doorFill: DoorPanels | null = null;

function tunnelDoors(levels: GroundLevel[], edges: TunnelWay[], sharedFace = false, portals?: StairPortal[], caps?: TunnelCap[]): typeof doorAt {
  const tunnels = levels.filter((l) => l.kind === 'tunnel').map((l) => ({
    level: l.level, on: onPolygons(l.polys), polys: l.polys, height: l.height,
    ways: edges.filter((e) => e.tunnel && (e.level === undefined || e.level === l.level)),
    rail: edges.some((e) => e.tunnel && e.rail && e.level === l.level),
  })).filter((t) => t.ways.length);
  if (!tunnels.length) return null;
  // The paired railway tracks under Vinohradská can have different
  // level IDs. Measure each opening across both halves of its floor.
  const face = sharedFace ? union(tunnels.flatMap(t => t.polys)) : null;
  return (x, y, ux, uy, foot = -Infinity) => {
    for (const t of tunnels) {
      if (!t.on(x, y)) continue;
      const floor = t.height(x, y);
      // Overlapping bores at Vítkov: a lower track cannot open a
      // portal in a wall whose foot is several metres above it.
      if (Number.isNaN(floor) || floor < foot - RAIL_SPRING) continue;
      // The tunnel's way where it passes nearest: a wall along it is the cutting's side, not its mouth.
      let best = Infinity, wx = 0, wy = 0, rail = false;
      for (const { pts, rail: isRail } of t.ways) {
        for (let i = 0; i < pts.length - 1; i++) {
          const [ax, ay] = pts[i], dx = pts[i + 1][0] - ax, dy = pts[i + 1][1] - ay, len2 = dx * dx + dy * dy;
          if (len2 < 1e-9) continue;
          const u = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / len2));
          const d = (x - ax - dx * u) ** 2 + (y - ay - dy * u) ** 2;
          if (d < best) { best = d; rail = !!isRail; const len = Math.sqrt(len2); wx = dx / len; wy = dy / len; }
        }
      }
      if (best === Infinity) continue;
      // The measured frame includes its own returns. The old end-wall
      // generator would add another pair angled towards the nearer rail.
      const tram = caps?.find(c => c.tram && c.level === t.level && Math.hypot(c.start[0]-x,c.start[1]-y) < c.half+2);
      if (tram) {
        // The bore footprint runs a few metres past its headwall. The
        // measured sides of the cutting meet the frame here. Cutting a
        // second doorway along either track leaves a slit to the sky.
        if (Math.abs(ux * wx + uy * wy) > .9) continue;
        return { rail: false, floor, wx, wy, height: tunnelClearance(2*tram.half, 0), framed: true };
      }
      if (!t.rail && portals?.some(p => p.level === t.level && Math.hypot(p.x-x,p.y-y) < p.half+2)) return { rail: false, floor, wx, wy, height: 3.2, framed: true };
      // At a staggered railway portal, a short return runs *along*
      // the tracks between the two headwalls. Measure the vault across
      // the tracks there too, or the return stands inside the opening.
      const reveal = Math.abs(ux * wx + uy * wy) >= DOOR_ACROSS;
      const projection = reveal ? uy * wx - ux * wy : 1;
      if (reveal) {
        if (!rail || best > 2.45 ** 2) continue;
        if (!t.ways.some(w => w.rail && [w.pts[0], w.pts.at(-1)].some(p => p && Math.hypot(p[0]-x, p[1]-y) < 6))) continue;
      }
      const tx = reveal ? -wy : ux, ty = reveal ? wx : uy;
      // Intersect this face with the bore. The jambs sit just inside the
      // lining, the lintel just below its lowest panel. Otherwise daylight
      // shows between them, especially where the road slopes down.
      let left = Infinity, right = Infinity;
      const bore = rail && face && onVinohradyFace(x, y) ? face : t.polys;
      for (const poly of bore) for (const ring of poly) for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length];
        const u = (a[0] - x) * ty - (a[1] - y) * tx, v = (b[0] - x) * ty - (b[1] - y) * tx;
        if ((u > 0) === (v > 0)) continue;
        const f = u / (u - v);
        const d = (a[0] - x + f * (b[0] - a[0])) * tx + (a[1] - y + f * (b[1] - a[1])) * ty;
        if (d < 0) left = Math.min(left, -d); else right = Math.min(right, d);
      }
      if (Math.min(left, right) < .12) continue;
      const width = (left + right) * Math.abs(tx * wy - ty * wx);
      if (rail && width >= 4 && width <= 12) {
        const arch = (d: number) => {
          const across = (left + d * projection) / (left + right);
          return { height: railClearance(width, across) - .12, radial: 2 * across - 1 };
        };
        return { rail, reveal, floor, wx, wy, arch, height: arch(0).height };
      }
      if (reveal) continue;
      return { rail, floor, wx, wy, height: Math.min(DOOR_H, tunnelClearance(width, 0) - .12) };
    }
  };
}

function nearRoad(pos: number[], i: number, j: number) {
  if (!roadBoxes) return false;
  const ax = pos[i * 3], ay = -pos[i * 3 + 2], bx = pos[j * 3], by = -pos[j * 3 + 2];
  for (const [x0, y0, x1, y1] of roadBoxes) {
    if (Math.min(ax, bx) <= x1 && Math.max(ax, bx) >= x0
        && Math.min(ay, by) <= y1 && Math.max(ay, by) >= y0) return true;
  }
  return false;
}

// Keep the ordinary 8 m mesh away from steps, with closer samples along them.
// The actual cuts follow every outline, including narrow enclosed terraces and
// three levels meeting; triangle-corner labels alone cannot detect those cases.
function cutAtSteps(pos: number[], idx: number[], extra: number[] | null, at: (x: number, y: number) => number,
  refineRoads: ((i: number, j: number, d2: number) => boolean) | null, max = groundMax, turn = false) {
  const side: number[] = [];
  const sideAt = (i: number) => (side[i] ??= at(pos[i * 3], -pos[i * 3 + 2]));
  const crossesStep = (i: number, j: number, d2: number) => d2 > STEP_FINE * STEP_FINE && sideAt(i) !== sideAt(j);
  const refine = refineRoads ? (i: number, j: number, d2: number) => crossesStep(i, j, d2) || refineRoads(i, j, d2) : crossesStep;
  idx = subdivide(pos, idx, extra, max, refine, turn);
  const cut = cutTerrainSteps(pos, idx, extra, at, stepIndex!);
  stepIndex!.collectBase(cut.pos, cut.side);
  return cut;
}

// The retaining wall replaces the vertical part of a terrain step.
// Where two surveyed edges differ by millimetres, the base can still
// contain a near-vertical sliver between them. The depth pass lowers it
// into the opening, punching a dotted line through the arch and track.
function removePortalSlivers(g: GroundGeometry, ends: Point2[]) {
  const { position: p, index } = g;
  let kept = 0;
  for (let i = 0; i < index.length; i += 3) {
    const a = 3 * index[i], b = 3 * index[i + 1], c = 3 * index[i + 2];
    const rise = Math.max(p[a+1], p[b+1], p[c+1]) - Math.min(p[a+1], p[b+1], p[c+1]);
    if (rise > .5) {
      const x = p[a], z = p[a+2], u = p[b] - x, v = p[b+2] - z, s = p[c] - x, t = p[c+2] - z;
      const span = Math.max(Math.hypot(u, v), Math.hypot(s, t), Math.hypot(u-s, v-t));
      if (Math.abs(u*t - v*s) <= span * .003 && ends.some(q => Math.hypot(x - q[0], z + q[1]) < 16)) continue;
    }
    index[kept++] = index[i];
    index[kept++] = index[i+1];
    index[kept++] = index[i+2];
  }
  if (kept < index.length) g.index = index.slice(0, kept);
}

// A terrace can start beside another mid-panel, or overlap it by a
// millimetre. Split exactly where either probe in stepSides.boundary
// crosses the neighbouring outline, before deciding who owns each piece.
function wallTransitions(a: Point2, b: Point2, stations: number[]) {
  if (!stepIndex) return;
  const dx = b[0] - a[0], dy = b[1] - a[1], length = Math.hypot(dx, dy);
  const d = BOUNDARY_PROBE;
  const near = stepIndex.near(Math.min(a[0], b[0]) - d, Math.min(a[1], b[1]) - d,
    Math.max(a[0], b[0]) + d, Math.max(a[1], b[1]) + d);
  const count = stations.length;
  for (const s of near) {
    const sx = s.b[0] - s.a[0], sy = s.b[1] - s.a[1], cross = dx * sy - dy * sx;
    if (Math.abs(cross) < 1e-10) continue;
    for (const side of [-d, d]) {
      const px = s.a[0] - a[0] + side * dy / length, py = s.a[1] - a[1] - side * dx / length;
      const t = (px * sy - py * sx) / cross, u = (px * dy - py * dx) / cross;
      if (u >= 0 && u <= 1 && t > 0 && t < 1) stations.push(t);
    }
  }
  if (stations.length > count) stations.sort((a, b) => a - b);
}

// Sweep the stone course from the actual stepped wall to a single
// vertical plane across the track. Returns running along the tracks
// therefore have depth but do not introduce a step in the front arch.
interface ArchEdge {
  a: number[];
  b: number[];
  normal: number[];
  reveal: boolean;
  floor: number;
  radial: [number, number];
  base: [number[], number[]];
}
function portalStone(edges: ArchEdge[], rim: ReturnType<typeof quads>) {
  const links = new Map<string, ArchEdge[]>();
  const key = (p: number[]) => p.join(',');
  for (const edge of edges) for (const p of [edge.a, edge.b]) {
    const at = key(p);
    if (!links.has(at)) links.set(at, []);
    links.get(at)!.push(edge);
  }
  const seen = new Set<ArchEdge>();
  for (const seed of edges) {
    if (seen.has(seed) || seed.reveal) continue;
    const run = [seed];
    seen.add(seed);
    let dx = 0, dz = 0;
    for (const e of run) {
      if (!e.reveal) {
        const length = Math.hypot(e.b[0] - e.a[0], e.b[2] - e.a[2]);
        dx += length * e.normal[0];
        dz += length * e.normal[2];
      }
      for (const p of [e.a, e.b]) for (const next of links.get(key(p))!) {
        if (seen.has(next) || Math.abs(next.floor - seed.floor) > 1) continue;
        seen.add(next);
        run.push(next);
      }
    }
    const length = Math.hypot(dx, dz);
    if (length < .01) continue;
    const nx = dx / length, nz = dz / length, normal = [nx, 0, nz];
    const along = (p: number[]) => nx * p[0] + nz * p[2];
    const across = (p: number[]) => -nz * p[0] + nx * p[2];
    const ends = run.flatMap(e => [e.a, e.b]);
    const front = Math.max(...ends.map(along)) + .16;
    const lo = Math.min(...ends.map(across)), hi = Math.max(...ends.map(across));
    const width = hi - lo + .24;
    const full = width >= 4 && width <= 12;
    const shift = (p: number[], d: number, s: number, h: number) =>
      [p[0] + nx * d - nz * s, h, p[2] + nz * d + nx * s];
    const sections = new Map<string, { inner: number[]; outer: number[]; back: number[] }>();
    function section(e: ArchEdge, i: 0 | 1) {
      const p = i ? e.b : e.a, id = key(p);
      const known = sections.get(id);
      if (known) return known;
      const t = (across(p) - lo + .12) / width;
      const radial = full ? 2 * t - 1 : (2 * t < 1 ? -1 : 1) * Math.abs(e.radial[i]);
      const h = full ? seed.floor + railClearance(width, t) - .12 : p[1];
      const rise = .42 * Math.sqrt(Math.max(0, 1 - radial * radial));
      const d = front - along(p);
      const inner = shift(p, d, 0, h), outer = shift(p, d, .42 * radial, h + rise);
      const back = shift(p, 0, .42 * radial, p[1] + rise);
      const tip = links.get(id)!.length === 1;
      if (tip && Math.abs(radial) > .9) {
        const z = Math.min(e.floor, e.base[i][1]), foot = shift(p, 0, .42 * radial, z);
        const a = shift(p, d, 0, z), b = shift(p, d, .42 * radial, z);
        const side = [nz * radial, 0, -nx * radial];
        rim.quad(a, inner, outer, b, normal);
        rim.quad(shift(p, 0, 0, z), p, inner, a, side);
        rim.quad(foot, back, outer, b, side.map(v => -v));
      } else if (tip) {
        rim.quad(p, inner, outer, back, [nz * radial, 0, -nx * radial]);
      }
      const result = { inner, outer, back };
      sections.set(id, result);
      return result;
    }
    for (const e of run) {
      const a = section(e, 0), b = section(e, 1);
      rim.quad(a.inner, b.inner, b.outer, a.outer, normal);
      rim.quad(e.a, e.b, b.inner, a.inner, [0, -1, 0]);
      rim.quad(a.back, b.back, b.outer, a.outer, [0, 1, 0]);
    }
  }
}

// The walls at the steps: along the outlines of the water and the terraces, between the
// heights of the ground on either side (a quay wall, a retaining wall; a natural bank is
// hardly a step), facing the lower side. The two sides of a stepped quay
// share the same stone, but only the river face has a continuous coping.
function stepWalls(lines: Point2[][], outlineIds: number[]) {
  const wet = quads(), dry = quads(), stone = quads(), H = groundHeight, sides = terraceSides;
  const wetUV: number[] = [], dryUV: number[] = [], stoneUV: number[] = [];
  if (!H || !sides) return { quay: polygons([]), dry: polygons([]), stone: polygons([]) };
  const trim: ArchEdge[] = [];
  // The neighbouring panels may sample different grades or use different
  // guide tracks. Give their common vertical edge exactly one crown height.
  const crowns = new Map<string, number>();
  function crown(p: number[], h: number, floor: number) {
    const key = p.join(',');
    const known = crowns.get(key);
    if (known !== undefined && Math.abs(known - h) < .5 && known > floor) return known;
    crowns.set(key, h);
    return h;
  }
  // Snap only corresponding wall samples within the survey rounding
  // error. The height and ownership probes still use the original line.
  const corners = new Map<string, Point2>();
  function weld(p: number[]) {
    const x = Math.round(p[0] / .003), y = Math.round(p[1] / .003);
    for (let i = x - 1; i <= x + 1; i++) for (let j = y - 1; j <= y + 1; j++) {
      const q = corners.get(i + ',' + j);
      if (q && Math.hypot(p[0] - q[0], p[1] - q[1]) < .003) {
        p[0] = q[0];
        p[1] = q[1];
        return;
      }
    }
    corners.set(x + ',' + y, [p[0], p[1]]);
  }
  for (const [o, pts] of lines.entries()) {
    const measured = sides.measured?.has(sides.outlines[outlineIds[o]]);
    let station = 0;
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i], b = pts[i + 1], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
      if (len < 1e-6) continue;
      // The sides on the left of a → b and on its right.
      const nx = -dy / len, ny = dx / len;
      // Measure along the original outline, including gaps and doorways.
      // Projecting along each panel's normal makes joints jump at bends.
      const start = station;
      station += len;
      const nearRail = doorFill?.railEnds.some(p => segDist(p[0], p[1], a, b) < 16);
      let stations = stepIndex?.stations(a, b);
      // A jamb can fall between two ground samples. Split the panel at
      // that point instead of rounding the opening to the nearest sample.
      if (doorAt) {
        const open = (t: number) => {
          const x = a[0] + dx * t, y = a[1] + dy * t;
          const face = nearRail && sides.boundary(outlineIds[o], x, y, nx, ny);
          const foot = face ? Math.min(H(x, y, face.left), H(x, y, face.right)) : undefined;
          return !!doorAt!(x, y, dx / len, dy / len, foot);
        };
        const pieces = Math.max(1, Math.ceil(len / STEP_FINE));
        stations ??= Array.from({ length: pieces + 1 }, (_, j) => j / pieces);
        if (nearRail) wallTransitions(a, b, stations);
        for (let j = stations.length - 1; j > 0; j--) {
          let lo = stations[j - 1], hi = stations[j];
          const before = open(lo);
          if (before === open(hi)) continue;
          while ((hi - lo) * len > .005) {
            const mid = (lo + hi) / 2;
            if (open(mid) === before) lo = mid; else hi = mid;
          }
          stations.splice(j, 0, (lo + hi) / 2);
        }
      }
      if (doorAt && stations) {
        // Only subdivide the face over a railway arch. Both neighbouring
        // panels evaluate the curve at the exact same edge station.
        for (let j=stations.length-1;j>0;j--) {
          const lo=stations[j-1], hi=stations[j], mid=(lo+hi)/2;
          const count=Math.ceil((hi-lo)*len/.35);
          if (count>1 && doorAt(a[0]+dx*mid,a[1]+dy*mid,dx/len,dy/len)?.arch)
            stations.splice(j,0,...Array.from({length:count-1},(_,i)=>lo+(hi-lo)*(i+1)/count));
        }
      }
      const n = stations ? stations.length - 1 : Math.max(1, Math.ceil(len / STEP_FINE));
      for (let k = 0; k < n; k++) {
        const u = stations ? stations[k] : k / n, v = stations ? stations[k + 1] : (k + 1) / n;
        const p = [a[0] + dx * u, a[1] + dy * u], r = [a[0] + dx * v, a[1] + dy * v];
        // A second outline can cross the panel or run centimetres
        // beside it. Read the immediate neighbours of this piece.
        const mx = (p[0] + r[0]) / 2, my = (p[1] + r[1]) / 2;
        const face = sides.boundary(outlineIds[o], mx, my, nx, ny);
        if (!face) continue;
        const { left, right } = face;
        const pl = H(p[0], p[1], left), pr = H(p[0], p[1], right), rl = H(r[0], r[1], left), rr = H(r[0], r[1], right);
        if (Math.abs(pl - pr) < WALL_MIN && Math.abs(rl - rr) < WALL_MIN) continue;
        // A bank lower than the water (a slipway, a quay awash in the terrain model) has
        // no wall: it would face the land, and show from the water as a hole in the bank.
        if (left === WATER ? pl + rl > pr + rr : right === WATER && pr + rr > pl + rl) continue;
        const quay = left === WATER || right === WATER;
        let p0 = Math.min(pl, pr), r0 = Math.min(rl, rr);
        const p1 = Math.max(pl, pr), r1 = Math.max(rl, rr);
        const door = doorAt?.(mx, my, dx / len, dy / len, (p0 + r0) / 2);
        if (nearRail && !quay) {
          weld(p);
          weld(r);
          if (p[0] === r[0] && p[1] === r[1]) continue;
        }
        // A rail portal can open onto a bridge above the street. Keep
        // the abutment below the track and the lintel above it.
        if (door?.rail && door.floor - (p0 + r0) / 2 >= DOOR_FOOT && door.floor < (p1 + r1) / 2 - DOOR_FOOT) {
          panel(p0, r0, door.floor, door.floor, doorFill);
          p0 = r0 = door.floor;
        }
        // A bank can cover part of the upright jamb at the far side
        // of a skew mouth. Carry the arch to the edge of the bore.
        const open = door && Math.abs(door.floor - (p0 + r0) / 2) < (door.arch ? RAIL_SPRING : DOOR_FOOT);
        if (open) {
          const pd = p0, rd = r0;
          const half = (v - u) * len / 2;
          p0 = Math.min(p1, Math.max(p0, door.floor + (door.arch?.(-half).height ?? door.height)));
          r0 = Math.min(r1, Math.max(r0, door.floor + (door.arch?.(half).height ?? door.height)));
          if (door.arch && p1 - p0 > .45 && r1 - r0 > .45) {
            p0 = crown(p, p0, pd);
            r0 = crown(r, r0, rd);
          }
          if (doorFill && (p0 > pd || r0 > rd)) {
            const out = pl + rl < pr + rr ? 1 : -1, normal = [nx * out, 0, -ny * out];
            const D0 = [p[0], pd, -p[1]], D1 = [p[0], p0, -p[1]], E0 = [r[0], rd, -r[1]], E1 = [r[0], r0, -r[1]];
            if (out > 0) doorFill.dark.quad(E0, D0, D1, E1, normal); else doorFill.dark.quad(D0, E0, E1, D1, normal);
            // Return the jamb into the hillside to meet the lining,
            // which starts only once the roof has enough cover.
            const depth = (nx * door.wx + ny * door.wy) * out > 0 ? -1.6 : 1.6;
            if (door.arch) {
              // Vault return between the portal face and the lining.
              if (!door.reveal) {
                const back = (p: number[]) => [p[0] + depth * door.wx, p[1], p[2] - depth * door.wy];
                doorFill.frame.quad(D1, E1, back(E1), back(D1), [0, -1, 0]);
                const l = (start + u * len) / 6, r = (start + v * len) / 6;
                doorFill.uv.push(l, 0, r, 0, r, .36, l, .36);
              }
              // A projecting stone course follows the vault and turns down
              // at the jambs. Leave it off where the bank cuts the crown.
              if (p1 - p0 > .45 && r1 - r0 > .45) {
                trim.push({ a: D1, b: E1, normal, reveal: !!door.reveal, floor: door.floor,
                  radial: [door.arch(-half).radial, door.arch(half).radial], base: [D0, E0] });
              }
            }
            if (!door.framed) for (const [a, b, sign] of [[D0, D1, 1], [E0, E1, -1]] as const) {
              const ux = sign * dx / len, uy = sign * dy / len;
              if (door.reveal || doorAt?.(a[0] - ux * .01, -a[2] - uy * .01, ux, uy, door.floor)) continue;
              const back = (v: number[]) => [v[0] + depth * door.wx, v[1], v[2] - depth * door.wy];
              doorFill.frame.quad(a, back(a), back(b), b, [ux, 0, -uy]);
              const h = a[1] / 4.5, top = b[1] / 4.5, w = Math.abs(depth) / 6;
              doorFill.uv.push(0, h, w, h, w, top, 0, top);
            }
          }
          if (p1 - p0 < WALL_MIN && r1 - r0 < WALL_MIN) continue;
        }
        // The narrow strip just outside a jamb overlaps the bore by
        // .12 m. It belongs to the same face as the lintel.
        const post = doorAt && !door && ([[p, -1], [r, 1]] as const).some(([v, sign]) =>
          doorAt!(v[0] + sign * .02 * dx / len, v[1] + sign * .02 * dy / len, dx / len, dy / len));
        const masonry = measured || sides.retained?.(mx, my);
        const frame = (open || post) && !quay ? doorFill : null;
        // Where a return tapers to zero height, clamping each end to
        // its own wall top leaves a triangular fin below the lintel.
        // Collapse the low end at the header of the framed opening.
        if (open && door.framed) {
          const header = door.floor + door.height;
          panel(Math.max(p0, header), Math.max(r0, header), Math.max(p1, header), Math.max(r1, header), frame);
        } else panel(p0, r0, p1, r1, frame);

        function panel(p0: number, r0: number, p1: number, r1: number, frame: DoorPanels | null) {
          const P0 = [p[0], p0, -p[1]], P1 = [p[0], p1, -p[1]];
          const R0 = [r[0], r0, -r[1]], R1 = [r[0], r1, -r[1]];
          // Facing the lower side: the wall is drawn from there only.
          const out = pl + rl < pr + rr ? 1 : -1;
          const normal = [nx * out, 0, -ny * out];
          const q = frame?.frame ?? (quay ? wet : masonry ? stone : dry);
          const uv = frame?.uv ?? (quay ? wetUV : masonry ? stoneUV : dryUV);
          const [a0, b0, b1, a1] = out > 0 ? [R0, P0, P1, R1] : [P0, R0, R1, P1];
          q.quad(a0, b0, b1, a1, normal);
          // Use the same height datum as the stair stringers. Only the
          // water's edge has an atlas whose top course follows the coping.
          const repeat = quay ? STONE_REPEAT : 6;
          const from = (start + len * (out > 0 ? v : u)) / repeat;
          const to = (start + len * (out > 0 ? u : v)) / repeat;
          if (quay) uv.push(from, stoneFoot(a1[1] - a0[1]), to, stoneFoot(b1[1] - b0[1]), to, STONE_TOP, from, STONE_TOP);
          else uv.push(from, a0[1] / 4.5, to, b0[1] / 4.5, to, b1[1] / 4.5, from, a1[1] / 4.5);
        }
      }
    }
  }
  if (doorFill && trim.length) portalStone(trim, doorFill.rim);
  return {
    quay: { ...joined(polygons([]), wet), uv: new Float32Array(wetUV) },
    stone: { ...joined(polygons([]), stone), uv: new Float32Array(stoneUV) },
    dry: { ...joined(polygons([]), dry), uv: new Float32Array(dryUV) },
  };
}

// Both the base and its surface layers need the same spacing near the
// surveyed rim. Index the markers once, preserving the exact radius.
function nearMarkers(points: Point2[]) {
  const bins = new Map<number, Point2[]>();
  const radius = 3.5;
  const cell = (x: number) => Math.floor(x / 4);
  for (const p of points) {
    for (let a = cell(p[0] - radius); a <= cell(p[0] + radius); a++) {
      for (let b = cell(p[1] - radius); b <= cell(p[1] + radius); b++) {
        const key = a * 65536 + b;
        const list = bins.get(key);
        if (list) list.push(p);
        else bins.set(key, [p]);
      }
    }
  }
  return (x: number, y: number) => {
    const list = bins.get(cell(x) * 65536 + cell(y));
    if (list) for (const p of list) if ((x - p[0]) ** 2 + (y - p[1]) ** 2 < radius ** 2) return true;
    return false;
  };
}

function groundRefinement(pos: number[], raster: RoadRaster | null) {
  const refineRaster = raster ? refineRasterRoad(pos, raster, groundHeight!, sideOf) : null;
  const road = !afloat && (roadBoxes || refineRaster)
    ? (i: number, j: number, d2: number) => (d2 > ROAD_FINE * ROAD_FINE && nearRoad(pos, i, j)) || !!refineRaster?.(i, j, d2) : null;
  let refine = road, max = groundMax;
  if (flatMax > groundMax || ((steepCells || abutments || nearFine) && !afloat)) {
    // Longer edges, split where the ground bends (the road surfaces' finer spacing too).
    const bends = bender(pos), fine2 = groundMax * groundMax;
    const steep = !afloat && steepCells?.near;
    const bankFine = groundMax > 2 ? 2 : 1;
    refine = (i, j, d2) => {
      // On a steep bank a half-metre chord can bury the first riser.
      // Split only chords that miss the continuous grade beneath the stone.
      if (stairEdges && !afloat && d2 > .07 ** 2 && d2 <= .5 ** 2) {
        const x = (pos[3*i]+pos[3*j])/2, y = -(pos[3*i+2]+pos[3*j+2])/2;
        if (treadEdges && treadEdges(x, y, false) > 1) return bends(i, j, 'stair', .015);
        if (d2 > .125 ** 2 && stairEdges !== treadEdges && stairEdges(x, y, false) > 1) return bends(i, j, true, .02);
      }
      // A setback behind the slab can be narrower than the last road
      // triangles. Split only edges that actually span a steep drop.
      if (landingBoxes && !afloat && d2 > .125 ** 2 && d2 <= .5 ** 2) {
        const x = (pos[3 * i] + pos[3 * j]) / 2, y = -(pos[3 * i + 2] + pos[3 * j + 2]) / 2;
        for (const [x0, y0, x1, y1] of landingBoxes)
          if (x >= x0 && x <= x1 && y >= y0 && y <= y1) return bends(i, j, true, .3);
      }
      // The street and underlying terrain bend together around the wall end.
      // Keep both meshes within half a metre here to avoid exposed wedges.
      if (nearFine && !afloat && d2 > 0.25) {
        const x = (pos[3 * i] + pos[3 * j]) / 2, y = -(pos[3 * i + 2] + pos[3 * j + 2]) / 2;
        if (nearFine(x, y)) return true;
      }
      // Fitted shoulders can turn from pavement to a steep bank in
      // less than a metre. Split short chords only where the actual
      // surface departs from the triangle, without crossing step labels.
      if (kerbField?.coverage && !afloat && d2 <= fine2 && d2 > .25 ** 2 && nearRoad(pos, i, j)) {
        if (d2 <= .5 ** 2) return bends(i, j, true, .025);
        if (bends(i, j, 'shoulder')) return true;
      }
      if (steep && d2 <= fine2 && d2 > .5 ** 2 && steep((pos[3 * i] + pos[3 * j]) / 2, -(pos[3 * i + 2] + pos[3 * j + 2]) / 2, 2)) {
        return bends(i, j, true, .04);
      }
      if (d2 > fine2 || road?.(i, j, d2)) return bends(i, j);
      if (!afloat && d2 > .5 ** 2 && nearRoad(pos, i, j) && bends(i, j, 'shoulder')) return true;
      // A short abutment can rise a full storey in one metre on
      // previously flat ground. Check the fitted edge here even
      // when there was no steep triangle in the original survey.
      if (abutments && !afloat && d2 > bankFine * bankFine / 4) {
        const x = (pos[3 * i] + pos[3 * j]) / 2, y = -(pos[3 * i + 2] + pos[3 * j + 2]) / 2;
        for (const [x0, y0, x1, y1] of abutments)
          if (x >= x0 && x <= x1 && y >= y0 && y <= y1) return bends(i, j, true);
      }
      // Where a bank cuts through a short edge, one more split
      // keeps pavement from spanning the drop. Reserve the extra
      // vertices for errors over 30 cm at the finest spacing.
      if (!steep || d2 <= bankFine * bankFine / 4) return false;
      return steep((pos[3 * i] + pos[3 * j]) / 2, -(pos[3 * i + 2] + pos[3 * j + 2]) / 2) && bends(i, j, true, d2 <= 1 ? .3 : .12);
    };
    max = Math.max(flatMax, groundMax);
  }
  return { refine, max };
}

function finish(pos: number[], idx: number[], extra: number[] | null = null, raster: RoadRaster | null = null, strip = false): GroundGeometry {
  // Wind every triangle to face up, so lighting never sees a back face.
  for (let t = 0; t < idx.length; t += 3) {
    const a = idx[t] * 3, b = idx[t + 1] * 3, c = idx[t + 2] * 3;
    const up = (pos[b + 2] - pos[a + 2]) * (pos[c] - pos[a]) - (pos[b] - pos[a]) * (pos[c + 2] - pos[a + 2]);
    if (up < 0) [idx[t + 1], idx[t + 2]] = [idx[t + 2], idx[t + 1]];
  }
  if (groundHeight) {
    let side: number[] | null = null;
    const { refine, max } = groundRefinement(pos, raster);
    const turn = strip && !afloat && fittedTile;
    if (sideOf && !afloat) ({ pos, idx, side, extra } = cutAtSteps(pos, idx, extra, sideOf, refine, max, turn));
    else idx = subdivide(pos, idx, extra, max, refine, turn);
    if (groundBox) ({ pos, idx, extra, side } = conformTerrainEdges(pos, idx, extra, side, groundBox, STEP_FINE, stairEdges));
    for (let i = 0, k = 0; i < pos.length; i += 3, k++) pos[i + 1] = groundHeight(pos[i], -pos[i + 2], afloat ? WATER : side ? side[k] : false) - kerbDepth(pos[i], -pos[i + 2]);
  }
  const nor = new Float32Array(pos.length);
  for (let i = 1; i < nor.length; i += 3) nor[i] = 1;
  return { position: new Float32Array(pos), normal: nor, index: new Uint32Array(idx), ...(extra ? { alpha: new Float32Array(extra) } : {}) };
}

// Every ground layer of a tile, in drawing order: { order, geometry, color, pattern }
// for a surface ("blend": drawn see-through, like the bridges' shadows) and
// { order, geometry, shade } for the soft shading at shores and round buildings.
// `d`: the tile's areas, roads, rails, weirs and crossings; `box`: its extent;
// `edges`: car network edges for the centre lines (already clipped to the tile);
// `buildings`: the ones to shade round; `parkingZones`: the paid-parking category
// of each parking area (or null); `height`: terrain height at a point, or null.
//
// With `levels` (the tile's bridges and tunnels, pipeline/structures.py), the ground
// stays bare under the bridges and over the tunnels, and each level comes on its own:
// - a bridge level as a slab ({ ..., slab: true }, with its edges and parapets) and
//   what's on it ({ ..., deck: true }: its surface, tram tracks, road paint);
// - a tunnel level as its floor, walls and road paint ({ ..., tunnel: true }), under
//   the ground, where the game only shows it round you when you're in it.
// Each such layer has its `level`, and the game draws what's on it only where that
// level's mask (in `masks`: the level rasterised, rows from the north) says it is.
//
// `steps`: the terrain knows the steps in it (the tile's terraces; its water is in `d`),
// so the layers are cut along them and the steps get walls (see `sideOf`).
//
// Setts, mosaic, slabs and concrete carry which way they are laid (`lay`: laying.ts).
export function groundLayers(d: GroundTileData, options: Parameters<typeof builtGround>[1]): GroundResult {
  const result = builtGround(d, options);
  for (const l of result.layers) {
    if (!l.wall && !l.geometry.lay && l.pattern && LAID_PATTERNS.has(l.pattern)) l.geometry.lay = layingAngles(l.geometry.position, l.geometry.index, options.box);
  }
  // Road paint on setts lets their joints show through (pPaint in webgpu.ts): it carries
  // the laying of the setts under it, plus PAINT_ON_SETTS, or 0 off them. (Where setts lie
  // over setts, a square's over the street's, the top ones are those seen: first.)
  const setts = result.layers.filter((l) => !l.wall && l.pattern === 'setts' && l.geometry.lay).sort((a, b) => b.order - a.order);
  for (const l of result.layers) if (!l.wall && l.pattern === 'paint') l.geometry.lay = paintLaying(l.geometry.position, l.geometry.index, setts.map((s) => s.geometry));
  return result;
}
// For each vertex of the paint: the laying of the setts it lies on (the triangle round it,
// at about the same height, in the first of `setts` that has one there, or failing that a corner of the setts within 0.7 m, for paint
// that reaches the kerb), plus PAINT_ON_SETTS; 0 where there are none. A piece of paint
// up to 15 m across (a crossing's stripe, an arrow) takes one laying throughout,
// most of its corners' (the triangle round its middle's, if any): where its corners lie on
// setts laid two ways, or partly off them, the shader would otherwise blend the angles and
// draw the stones under it turned askew to those round it.
export function paintLaying(position: Float32Array, index: ArrayLike<number>, setts: GroundGeometry[]) {
  const out = settsLayingAt(position, setts);
  const n = out.length, parent = Int32Array.from({ length: n }, (_, i) => i);
  const root = (i: number): number => { while (parent[i] !== i) i = parent[i] = parent[parent[i]]; return i; };
  for (let t = 0; t < index.length; t += 3) {
    const a = root(index[t]);
    parent[root(index[t + 1])] = a; parent[root(index[t + 2])] = a;
  }
  const pieces = new Map<number, number[]>();
  for (let v = 0; v < n; v++) { const r = root(v); const list = pieces.get(r); if (list) list.push(v); else pieces.set(r, [v]); }
  const SMALL = 15, small: { verts: number[]; lay: number }[] = [], middles: number[] = [];
  for (const verts of pieces.values()) {
    let x0 = Infinity, x1 = -Infinity, z0 = Infinity, z1 = -Infinity, y = 0;
    for (const v of verts) {
      x0 = Math.min(x0, position[v * 3]); x1 = Math.max(x1, position[v * 3]);
      z0 = Math.min(z0, position[v * 3 + 2]); z1 = Math.max(z1, position[v * 3 + 2]); y += position[v * 3 + 1] / verts.length;
    }
    if (x1 - x0 > SMALL || z1 - z0 > SMALL) continue;
    const votes = new Map<number, number>();
    for (const v of verts) votes.set(out[v], (votes.get(out[v]) ?? 0) + 1);
    let lay = 0, most = 0;
    for (const [k, c] of votes) if (c > most) { most = c; lay = k; }
    small.push({ verts, lay });
    middles.push((x0 + x1) / 2, y, (z0 + z1) / 2);
  }
  // The setts under each piece's middle, looked up all at once (one grid over the setts).
  const middle = settsLayingAt(new Float32Array(middles), setts, false);
  small.forEach(({ verts, lay }, i) => {
    if (lay && middle[i]) lay = middle[i];
    for (const v of verts) out[v] = lay;
  });
  return out;
}
function settsLayingAt(position: Float32Array, setts: GroundGeometry[], corners = true) {
  const out = new Float32Array(position.length / 3);
  if (!setts.length) return out;
  const C = 2, key = (i: number, k: number) => i * 100003 + k, cells = new Map<number, number[]>();
  setts.forEach((g, s) => {
    const P = g.position, I = g.index;
    for (let t = 0; t < I.length; t += 3) {
      const xs = [P[I[t] * 3], P[I[t + 1] * 3], P[I[t + 2] * 3]], zs = [P[I[t] * 3 + 2], P[I[t + 1] * 3 + 2], P[I[t + 2] * 3 + 2]];
      for (let i = Math.floor((Math.min(...xs) - .7) / C); i <= Math.floor((Math.max(...xs) + .7) / C); i++)
        for (let k = Math.floor((Math.min(...zs) - .7) / C); k <= Math.floor((Math.max(...zs) + .7) / C); k++) {
          const list = cells.get(key(i, k)); if (list) list.push(s, t); else cells.set(key(i, k), [s, t]);
        }
    }
  });
  for (let v = 0; v < out.length; v++) {
    const x = position[v * 3], y = position[v * 3 + 1], z = position[v * 3 + 2];
    const list = cells.get(key(Math.floor(x / C), Math.floor(z / C)));
    if (!list) continue;
    let near = Infinity;
    for (let j = 0; j < list.length; j += 2) {
      const g = setts[list[j]], t = list[j + 1], P = g.position, I = g.index, a = I[t] * 3, b = I[t + 1] * 3, c = I[t + 2] * 3;
      if (Math.abs(P[a + 1] - y) > 1.5) continue;
      const d = (P[b + 2] - P[c + 2]) * (P[a] - P[c]) + (P[c] - P[b]) * (P[a + 2] - P[c + 2]);
      const l1 = ((P[b + 2] - P[c + 2]) * (x - P[c]) + (P[c] - P[b]) * (z - P[c + 2])) / d;
      const l2 = ((P[c + 2] - P[a + 2]) * (x - P[c]) + (P[a] - P[c]) * (z - P[c + 2])) / d;
      if (l1 >= 0 && l2 >= 0 && l1 + l2 <= 1) { out[v] = g.lay![I[t]] + PAINT_ON_SETTS; break; }
      if (corners) for (const i of [a, b, c]) {
        const e = (P[i] - x) ** 2 + (P[i + 2] - z) ** 2;
        if (e < near && e < .49) { near = e; out[v] = g.lay![i / 3] + PAINT_ON_SETTS; }
      }
    }
  }
  return out;
}
// The road survey can stop a metre or two before the physical deck.
// Fill only the missing asphalt at a connected end. Never project the
// length of the bridge onto a crossing street or the river below.
export function bridgeAprons(roads: GroundTileData['roads'], streets: GroundRoadEdge[], approaches: GroundRoadEdge[],
  ground: HeightAt, deck: HeightAt, on: (x: number, y: number) => boolean): Polygons {
  const result: Polygons = [];
  if (!roads.bridge?.length || !streets.length) return result;
  const paved = onPolygons([...(roads.road ?? []), ...(roads.sett ?? [])]), mapped = onPolygons(roads.bridge);
  for (const e of streets) {
    if (e.pts.length < 2 || COBBLED.has(e.surface ?? '')) continue;
    const sides = deckSides(e, [], on);
    for (const i of [0, e.pts.length - 1]) {
      const [x, y] = e.pts[i], [u, v] = e.pts[i ? i - 1 : 1], len = Math.hypot(x - u, y - v);
      if (len < .2 || !approaches.some(a => a.pts.length && [a.pts[0], a.pts.at(-1)!].some(([px, py]) => Math.hypot(px - x, py - y) < .3))) continue;
      const dx = (x - u) / len, dy = (y - v) / len;
      const point = (s: number, t: number): Point2 => [x + dx * s - dy * t, y + dy * s + dx * t];
      const h = deck(...point(-1, 0));
      if (!(Math.abs(h - ground(x, y)) < .65)) continue;
      const [r, l] = sides[i], left = i ? l : r, right = i ? r : l;
      const gap = [-.5, 0, .5, 1, 1.5].some(s => [-right * .7, 0, left * .7].some(t => {
        const q = point(s, t);
        return mapped(...q) && !on(...q) && !paved(...q);
      }));
      if (!gap || !paved(...point(3, 0))) continue;
      result.push([[point(-1, -right), point(3, -right), point(3, left), point(-1, left)]]);
    }
  }
  return result;
}

function builtGround(d: GroundTileData, { box, edges = [], tunnelWays = [], buildings = [], parkingZones = [], kerbPaint = [], arrows = [], stopCuts = [], boxPaint = [], height = null, levels = null, steps = null, roadProfile, roadSurfaceBoxes, paint = true, rasterRoads = false, fine, flat = 0, kerbs = null, tin }: {
  box: Bounds; edges?: GroundRoadEdge[]; buildings?: { rings: Point2[][] }[];
  tunnelWays?: TunnelWay[]; // the footways and paths in tunnels: their mouths open too (Žižkovský tunel)
  parkingZones?: (string | null)[]; height?: HeightAt | null; levels?: GroundLevel[] | null; steps?: Terrace[] | null;
  kerbPaint?: { cat: string; pts: Point2[] }[]; // the zone lines along kerbside parking rows (parking.ts kerbPaint)
  arrows?: Polygons; // the lanes' arrows (laneArrows.ts)
  stopCuts?: Polygons; // beyond each stop line, where the lines between its lanes end (laneArrows.ts)
  boxPaint?: Polygons; // the cyclists' boxes' red (laneArrows.ts)
  // false: no lane lines (see TILE_LOOK in tiles.ts)
  paint?: boolean;
  roadProfile?: RoadProfile;
  roadSurfaceBoxes?: Bounds[];
  rasterRoads?: boolean;
  fine?: number;
  tin?: TinMesh;
  flat?: number; // m: draping by error (flatMax), 0 for off
  kerbs?: KerbDrop | null; // the tile's raised kerbs (kerbDrop.ts); `height` is the terrain's, without them
}): GroundResult {
  if (tin?.fit?.stairs && d.flights) {
    const flights = d.flights.slice();
    for (const f of tin.fit.stairs) if (f.index >= 0) flights[f.index] = squareFlight(f);
    d = { ...d, flights };
  }
  paintRoads = paint;
  groundMax = fine ?? 8;
  flatMax = flat;
  // The steps in the terrain: which side a point is on, and their outlines (stepEdges.ts).
  const sides = height ? stepSides(steps, d.areas.water ?? []) : null;
  const cutting = tin?.fit?.cutting;
  const at = sides && cutting ? yardSide(cutting, sides.at) : sides?.at ?? null;
  const outlines = sides?.outlines ?? [];
  const stepped = <R>(build: () => R): R => {
    treadEdges = stairEdges = stairDetail(tin?.fit?.stairs);
    let finePoints: Point2[] | undefined;
    const rim = quayPoints(tin?.fit);
    if (rim.length) {
      (finePoints ??= []).push(...rim);
      const flights = stairEdges;
      const atRim = nearMarkers(rim);
      // The builder copies every station of a crossing wall to both
      // tiles, with just the polygon clipped. Refine both sides of the
      // seam equally so interpolation never spans the height of the wall.
      const shared = tin?.fit?.banks?.runs.filter(run => run[0].shelf !== undefined && run[0].cut) ?? [];
      stairEdges = (x, y, border = true) => {
        if (!border && atRim(x, y)) return 16;
        if (border && shared.some(run => run.some(p => (x-p.x)**2 + (y-p.y)**2 < 3.5**2))) return 16;
        return flights?.(x, y, border) ?? 1;
      };
    }
    groundHeight = height ? edgeHeightSampler(height, box, STEP_FINE, stairEdges) : null;
    groundBox = height ? box : null;
    roadBoxes = height ? roadSurfaceBoxes ?? (roadProfile ? [roadProfileBounds(roadProfile)] : null) : null;
    sideOf = at;
    terraceOutlines = outlines;
    terraceSides = sides;
    stepIndex = at ? new TerrainStepIndex(outlines) : null;
    for (const f of tin?.fit?.stairs ?? []) {
      if (f.profile && f.edges) {
        // On wide flights the shoulders can lie well beyond the
        // centre's refinement radius. Follow the actual cross sections.
        let last = -Infinity;
        for (let i=0; i<=f.count; i++) {
          const s = f.profile[i][0];
          if (s-last < 2 && i !== f.count) continue;
          // A level landing can be several metres long without a riser.
          // Keep the pavement between successive sections in the fine mesh too.
          const steps = i ? Math.ceil((s-last)/4) : 1;
          const [a,b] = f.edges[i], n = Math.ceil((b-a)/4);
          for (let k=0; k<steps; k++) {
            const station = k ? s + (last-s)*k/steps : s;
            for (let j=0; j<n; j++) {
              const w = a+(b-a)*(j+.5)/n;
              (finePoints ??= []).push([f.x + f.dx*station - f.dy*w, f.y + f.dy*station + f.dx*w]);
            }
          }
          last = s;
        }
        continue;
      }
      (finePoints ??= []).push([f.x, f.y], [f.x + f.dx * f.length, f.y + f.dy * f.length]);
    }
    // Refine only where a ground projection meets the real deck.
    for (const p of tin?.fit?.roadGrades ?? []) if (p[14]) {
      const r = p[1] + 1;
      (landingBoxes ??= []).push([Math.min(p[2], p[6]) - r, Math.min(p[3], p[7]) - r,
        Math.max(p[2], p[6]) + r, Math.max(p[3], p[7]) + r]);
    }
    steepCells = tin ? steepGround(tin, tin.fit?.grade) : null;
    for (const p of tin?.fit?.landings ?? []) if (p.shortSpan) {
      const w = Math.abs(p.dy) * p.half + 3, h = Math.abs(p.dx) * p.half + 3;
      (abutments ??= []).push([p.x - w, p.y - h, p.x + w, p.y + h]);
    }
    // A recovered cutting can be steep even where the input was flat.
    for (const run of tin?.fit?.banks?.runs ?? []) {
      if (!run[0].graded) continue;
      for (const { x, y } of [run[0], run[run.length - 1]]) {
        (finePoints ??= []).push([x, y]);
      }
    }
    for (const p of tin?.fit?.deckJoints ?? []) {
      const r = Math.max(p.left,p.right)+5;
      (abutments ??= []).push([p.x-r,p.y-r,p.x+r,p.y+r]);
    }
    const cuts = tin?.fit?.sections?.filter(p => p.underpass || p.shared);
    if (cuts?.length) {
      const r = Math.max(...cuts.map(p => Math.max(p.left, p.right))) + 6;
      const xs = cuts.map(p => p.x), ys = cuts.map(p => p.y);
      (abutments ??= []).push([Math.min(...xs) - r, Math.min(...ys) - r, Math.max(...xs) + r, Math.max(...ys) + r]);
    }
    for (const p of tin?.fit?.landings ?? []) if (p.continuation) {
      const r = p.half + 6, x = p.x + p.dx * p.length, y = p.y + p.dy * p.length;
      (abutments ??= []).push([Math.min(p.x, x) - r, Math.min(p.y, y) - r, Math.max(p.x, x) + r, Math.max(p.y, y) + r]);
    }
    if (tin?.fit?.flyover) {
      const { x, y } = tin.fit.flyover;
      (abutments ??= []).push([x - 33, y - 33, x + 33, y + 33]);
    }
    // (Not with the trial's roads drawn from a picture, ?roadraster: they have no outline to step down at.)
    fittedTile = !!tin?.fit?.roadGrades;
    nearFine = finePoints && nearMarkers(finePoints);
    kerbField = height && !rasterRoads ? kerbs : null;
    try { return build(); } finally {
      fittedTile = false;
      nearFine = treadEdges = stairEdges = undefined;
      abutments = landingBoxes = undefined;
      steepCells = kerbField = groundHeight = sideOf = null;
      terraceOutlines = [];
      terraceSides = stepIndex = groundBox = roadBoxes = null;
    }
  };
  if (!levels) return { layers: stepped(() => layers(d, { box, formation: !!tin?.fit?.railBed || !!tin?.fit?.boxes?.some(p => !p.level), edges, buildings, parkingZones, kerbPaint, arrows, stopCuts, boxPaint, rasterRoads })), masks: [] };
  let T = height || (() => 0);
  // (A street on the ground with a level is on a bridge over an underpass's cutting
  // there, pipeline/structures.py's cuttings: painted on its deck.)
  const onDeck = (e: GroundRoadEdge) => !e.tunnel && (e.level === undefined ? !!e.bridge : e.level > 0);
  const masks = levels.map((l) => levelMask(box, l.polys, l.level));
  const on = (k: number, x: number, y: number) => onMask(masks[k], x, y);
  // Each street on a bridge or in a tunnel is painted on one level, and each stretch of
  // tram track on a bridge lies on one: the level the map gives it (`level`,
  // `deckRails`: where two bridges cross, the outlines alone can't say which deck). A
  // map from before it did: the level most of the street lies on (not a flyover it
  // passes under), and for the tracks the lowest bridge they're on.
  const indexOf = new Map(levels.map((l, i) => [l.level, i]));
  const joints = tin?.fit?.deckJoints ?? [];
  if (joints.length) edges = alignDividedPaint(edges, joints);
  const paintOn = new Map<number, GroundRoadEdge[]>();
  for (const e of edges) {
    if (!onDeck(e) && !e.tunnel) continue;
    const k = e.level !== undefined && indexOf.has(e.level) ? indexOf.get(e.level)! : mostlyOn(e.pts, (x, y) => levels.map((l, i) => (l.kind === (onDeck(e) ? 'bridge' : 'tunnel') && on(i, x, y) ? i : -1)).filter((i) => i >= 0));
    if (k >= 0) paintOn.set(k, [...(paintOn.get(k) || []), e]);
  }
  const junction = tin?.fit?.flyover;
  if (junction) {
    const { stub, join, from, to } = junction;
    // The short connector duplicates part of the continuous slab.
    // Carry its asphalt onto that slab once, flaring into the circle.
    const near = (a: Point2, b: Point2) => Math.hypot(a[0] - b[0], a[1] - b[1]) < .3;
    const i = indexOf.get(from)!, k = indexOf.get(to)!;
    const moved = (paintOn.get(i) ?? []).filter(e => e.pts.some(p => near(p, stub)) && e.pts.some(p => near(p, join)));
    paintOn.set(i, (paintOn.get(i) ?? []).filter(e => !moved.includes(e)));
    const len = Math.hypot(stub[0] - join[0], stub[1] - join[1]);
    const back: Point2 = [stub[0] + (stub[0] - join[0]) * 14 / len, stub[1] + (stub[1] - join[1]) * 14 / len];
    const approach = moved.slice(0, 1).map((e): GroundRoadEdge => ({
      ...e, pts: [back, stub, join], deck: [[...back, junction.radius, e.width], [...join, e.width / 2, e.width / 2]],
    }));
    paintOn.set(k, [...(paintOn.get(k) ?? []), ...approach]);
  }
  // Use the mapped railway stretches on each deck. A bridge with no car road can
  // also be a footbridge over the railway. Older maps without assigned tracks keep
  // their rails on the ground, except where the survey overlay supplies them. A railway
  // tunnel's track (a level below 0: pipeline/rail_tunnels.py) lies on its floor, and the
  // open track's last metres along it out of a portal there too, not on the ground.
  // (A tunnel's from where the ground stands over it, underCover: the ground's in front.)
  const { lines: railWays, tracks: bridgeTracks } = alignRailDecks(railLines(d), (d.station?.bridgeTracks ?? d.bridgeTracks ?? [])
    .filter((r) => levels.some((l) => l.kind === (r.level > 0 ? 'bridge' : 'tunnel') && l.level === r.level)), levels, box, d.mapBounds);
  const floors = levels.filter((l) => l.kind === 'tunnel').map((l) => ({ level: l.level, on: onPolygons(l.polys) }));
  // (Only where the track is drawn: a tunnel's door, its lining and its bores go by the map's.)
  const { open: openTracks, drawn: drawnTracks } = height
    ? underCover(bridgeTracks, T, (level, x, y) => levels.find((l) => l.level === level)?.height(x, y) ?? NaN,
      (level, x, y) => floors.some((f) => f.level === level && f.on(x, y))) : { open: [], drawn: bridgeTracks };
  // (The ground's own track is cut where the map's tunnel starts, as before: both are at
  // the floor there, and a cut at the face, every 4 m as splitByLevel walks, left the
  // ground's track on the hill over the mouth.)
  const runs = splitByLevel(railDeckJoints(railWays, bridgeTracks), (x, y, a, b) => {
    const raised = bridgeTracks.some(({ pts }) => pts.some((p, i) => {
      const q = pts[i + 1];
      if (!q || segDist(x, y, p, q) > 0.25) return false;
      // Another railway can cross beneath this track too.
      const dot = (b[0] - a[0]) * (q[0] - p[0]) + (b[1] - a[1]) * (q[1] - p[1]);
      return Math.abs(dot) > 0.9 * Math.hypot(b[0] - a[0], b[1] - a[1]) * Math.hypot(q[0] - p[0], q[1] - p[1]) && endsOn(pts, a, b);
    }));
    return raised ? -1 : 0;
  }).get(0) ?? [];
  // Use the same surveyed edge as the head fit and network checker.
  // The half-metre road mask can extend beyond a skew abutment.
  const railOutlines = new Map<number, ReturnType<typeof onPolygons>>();
  const { onGround, extensions } = railContinuations(runs, bridgeTracks, (level, x, y) => {
    let inside = railOutlines.get(level);
    if (!inside) {
      inside = onPolygons(levels[indexOf.get(level)!].polys);
      railOutlines.set(level, inside);
    }
    return inside(x, y);
  });
  const railSpans = [...bridgeTracks, ...extensions];
  // Fill the gap where a mapped rail tunnel starts before its mouth.
  const laid = (x: number, y: number) => onGround.some((pts) => pts.some((p, i) => i + 1 < pts.length && segDist(x, y, p, pts[i + 1]) <= 0.25));
  onGround.push(...(splitByLevel(openTracks, (x, y) => laid(x, y) ? -1 : 0).get(0) ?? []));
  // The tram tracks the same way: a stretch on a deck is drawn there, not on the ground
  // under it as well (the ramp up to Barrandov had both, its tracks along the ground
  // beneath it). With the map's `deckRails`, those stretches; on an older map, wherever a
  // bridge's outline is.
  const trams = d.rails.filter((r) => r.kind === 'tram').map((r) => r.pts);
  const deckTrams = (d.deckRails ?? []).filter((r) => indexOf.has(r.level));
  const tramParts = d.deckRails && splitTrams(trams, deckTrams, levels);
  const tramsDown = (tramParts ?? splitByLevel(trams,
    (x, y) => levels.some((l, i) => l.kind === 'bridge' && on(i, x, y)) ? -1 : 0)).get(0) ?? [];
  // The tunnel floor is hidden in front of a portal. Continue its grooves
  // on the street until the ground rises away from the floor.
  const tramBores = deckTrams.filter(r => r.level < 0);
  // The mapped cutting already carries its grade across tile clips. A
  // second, tile-local blend around a rail tip would open a seam there.
  const portalHeight = tramPortalHeights(tramBores.filter(r =>
    !tin?.fit?.tunnelCaps?.some(c => c.tram && c.level === r.level)), box, levels, T);
  if (height && tramBores.length) {
    height = T = portalHeight(T);
    const floors = new Map(tramBores.map(({ level }) =>
      [level, portalHeight(levels[indexOf.get(level)!].height, level)]));
    const { open } = underCover(tramBores, T, (level, x, y) => floors.get(level)!(x, y));
    tramsDown.push(...open);
  }
  if (tramParts && height && !d.tramTips) {
    T = tramApproaches(height, levels, tramParts);
    height = T;
  }
  // A deck's height where the railway runs onto it, for the track carried up to it.
  const railDecks = (x: number, y: number, dx: number, dy: number) => {
    for (const { level, pts } of railSpans) {
      for (let i = 0; i < pts.length - 1; i++) {
        if (segDist(x, y, pts[i], pts[i + 1]) > 0.5) continue;
        const ex = pts[i + 1][0] - pts[i][0], ey = pts[i + 1][1] - pts[i][1];
        if (Math.abs(dx * ex + dy * ey) < 0.9 * Math.hypot(dx, dy) * Math.hypot(ex, ey)) continue;
        if (!staysOn(pts, x, y, dx, dy)) continue;
        const l = levels.find((v) => v.level === level);
        if (!l) continue;
        // (Right at the deck's end its outline may have no height: a little way onto it, as the
        // map beyond the tile's edge reads it, pipeline/rail_reach.py.)
        const len = Math.hypot(ex, ey) || 1, inward = Math.sign(dx * ex + dy * ey) || 1;
        for (const k of [0, 0.5, 1, 2]) {
          const h = l.height(x + (ex / len) * k * inward, y + (ey / len) * k * inward);
          if (Number.isFinite(h)) return h;
        }
      }
    }
    return NaN;
  };
  // (A railway tunnel's mouth opens over its track, as a street's over its carriageway.)
  const railTunnels = bridgeTracks.filter((r) => r.level < 0).map((r) => ({ pts: r.pts, tunnel: true, level: r.level, rail: true }));
  doorAt = height ? tunnelDoors(levels, [...edges, ...tunnelWays, ...railTunnels,
    ...tramBores.map(r => ({ ...r, tunnel: true }))], !!cutting, tin?.fit?.stairPortals, tin?.fit?.tunnelCaps) : null;
  const panels: DoorPanels | null = doorAt ? { railEnds: railTunnels.flatMap(r => r.pts.length ? [r.pts[0], r.pts[r.pts.length - 1]] : []), rim: quads(true), dark: quads(), frame: quads(true), uv: [] } : null;
  doorFill = panels;
  const approaches = edges.filter(e => !onDeck(e) && !e.tunnel);
  const aprons = levels.flatMap((l, k) => l.kind === 'bridge' && !l.deckSurface
    ? bridgeAprons(d.roads, paintOn.get(k) ?? [], approaches, T, l.height, (x, y) => on(k, x, y)) : []);
  const base = { ...d, corridorPaint: tin?.fit?.corridorPaint ?? d.corridorPaint,
    roads: aprons.length ? { ...d.roads, road: [...(d.roads.road ?? []), ...aprons] } : d.roads };
  const grade = d.railGrades && gradeSampler(d.railGrades,d.ref ?? 0);
  const railJoints = bridgeTracks.some(t => t.level > 0) ? new Map<string, number>() : undefined;
  let lower: GroundLayer[];
  const surfaced = levels.filter((l) => l.kind === 'bridge' && (l.deckSurface || joints.length)).flatMap((l) => l.polys);
  deckEdge = surfaced.length ? nearOutline(surfaced) : null;
  try {
    lower = stepped(() => layers(base, { box, junction, formation: !!tin?.fit?.railBed || !!tin?.fit?.boxes?.some(p => !p.level), edges: approaches, buildings, parkingZones, kerbPaint, arrows, stopCuts, boxPaint, bridges: false, rasterRoads, railways: onGround, trams: tramsDown, railDecks, railJoints, crossover: !!cutting, mouthFloors: openTracks }));
  } finally { doorAt = null; doorFill = null; }
  let tramsOn = new Map<number, Point2[][]>();
  if (tramParts) {
    for (const r of deckTrams) {
      const k = indexOf.get(r.level)!;
      if (levels[k].deckSurface?.ballast?.length) tramsOn.set(k, tramParts.get(r.level) ?? []);
      else tramsOn.set(k, [...(tramsOn.get(k) || []), r.pts]);
    }
  } else {
    tramsOn = splitByLevel(trams, (x, y) => {
      let best = -1;
      levels.forEach((l, i) => { if (l.kind === 'bridge' && on(i, x, y) && (best < 0 || l.level < levels[best].level)) best = i; });
      return best;
    });
  }
  const upper: GroundLayer[] = [];
  // The railway's tracks on the ground and on the decks, for the decks' sides they cross.
  const crossing = [...railWays, ...bridgeTracks.filter((r) => r.level >= 0 && r.pts.length > 1).map((r) => r.pts)];
  const walkOpenings: ReturnType<typeof tunnelPrisms> = [];
  const bores: ReturnType<typeof tunnelPrisms> = [];
  const railway = new Map<number, Point2[][]>();
  for (const track of railSpans) {
    const lines = railway.get(track.level);
    if (lines) lines.push(track.pts); else railway.set(track.level, [track.pts]);
  }
  // (Each tunnel's track as it is laid: underCover's `drawn`.)
  const laidRailway = new Map<number, Point2[][]>();
  for (const track of drawnTracks) if (track.level < 0) laidRailway.set(track.level, [...(laidRailway.get(track.level) ?? []), track.pts]);
  const lowerFine = groundMax;
  // Bridge decks and tunnel floors keep their original TIN precision even when
  // the ordinary ground uses fewer triangles on a lower graphics tier.
  if (fine !== undefined) groundMax = Math.min(groundMax, 2);
  const lowerFlat = flatMax;
  flatMax = 0; // (the decks and tunnel floors as before)
  // Tunnel levels that overlap at about one height: Žižkovský tunel's side galleries
  // (their own level, -1, at the main passage's height on -2). The smaller level's walls
  // are left out where they'd stand inside the larger one's floor, across its passage;
  // the larger keeps its walls whole, and the galleries (closed to the public) stay
  // behind them. Leaving out both left the corners of each opening as posts.
  // Larger by reach, the diagonal of its outline's box, not by area: in the tile of the
  // junction the galleries' floor had 16 m² more than the passage's (its outline cut at
  // the portal's face), kept its walls, and they stood across the passage. A passage runs
  // on through the tile (250 m there); a gallery complex is compact (86 m).
  const reach = (polys: Polygons) => {
    const pts = polys.flatMap((rings) => rings[0] ?? []);
    if (!pts.length) return 0;
    const xs = pts.map((p) => p[0]), ys = pts.map((p) => p[1]);
    return Math.hypot(Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
  };
  const bored = levels.flatMap((l, k) => l.kind === 'bridge' ? [] : [{
    level: l.level, on: onPolygons(l.polys), height: l.height, reach: reach(l.polys),
    ends: (paintOn.get(k) ?? []).flatMap(e => e.pts.length > 1 ? [
      { at: e.pts[0], next: e.pts[1], width: e.width },
      { at: e.pts.at(-1)!, next: e.pts.at(-2)!, width: e.width },
    ] : []),
  }]);
  const sharedBore = (level: number, H: HeightAt) => {
    const own = bored.find(o => o.level === level)!;
    // Where a carriageway changes level, the two floor outlines can stop
    // just short of each other. Keep the full width of the connecting street
    // open through that seam. Never open a parallel bore or a crossing above.
    const others = bored.filter(o => o !== own).map(o => ({
      o, joins: o.ends.filter(({ at: [x, y] }) => own.ends.some(({ at: [u, v] }) => x === u && y === v)),
    })).filter(({ o, joins }) => joins.length || o.reach > own.reach);
    const opening = ({ at: [u, v], next: [a, b], width }: typeof own.ends[number], x: number, y: number) => {
      const dx = a - u, dy = b - v, length = Math.hypot(dx, dy);
      return length > .01 && Math.abs((x - u) * dx + (y - v) * dy) <= SHARED_REACH * length &&
        Math.abs((x - u) * dy - (y - v) * dx) < width / 2 * length;
    };
    // Within SHARED_REACH of its floor, too: the stubs just outside its edge showed
    // through the gap the larger level's lining leaves where a gallery joins it.
    const near = (o: typeof own, x: number, y: number) => [[0, 0], [1, 0], [-1, 0], [0, 1], [0, -1]]
      .some(([dx, dy]) => o.on(x + dx * SHARED_REACH, y + dy * SHARED_REACH));
    return others.length ? (x: number, y: number) => others.some(({ o, joins }) =>
      (joins.length ? o.on(x, y) || joins.some(e => opening(e, x, y)) : near(o, x, y)) && Math.abs(o.height(x, y) - H(x, y)) < SHARED_BORE) : undefined;
  };
  try {
    levels.forEach((l, k) => {
      const H = (x: number, y: number) => { const h = l.height(x, y); return Number.isNaN(h) ? T(x, y) : h; };
      if (l.kind === 'bridge') {
        if (l.flight) {
          const { body, edges, stone } = bridgeFlightGeometry(l.flight, d.ref ?? 0, T);
          const deck = { slab: true, level: l.level, blend: null };
          upper.push({ ...deck, geometry: stone, order: -502, color: COLORS.slab, pattern: l.flight.pier ? 'masonry' : 'concrete' },
            { ...deck, geometry: body, order: -501, color: COLORS.stairStone, pattern: 'stairStone' },
            { ...deck, geometry: edges, order: -500, color: COLORS.stairNose, pattern: 'concrete' });
          return;
        }
        const first = junction?.from === l.level;
        const polys = first ? l.polys.filter((_, i) => i !== junction.overlap) : l.polys;
        const cycle = polys.find(cycleSpan);
        const ordinary = cycle ? polys.filter(p => p !== cycle) : polys;
        if (cycle) upper.push(...cycleBridgeLayers(box, l.level, H));
        if (!ordinary.length) return;
        // What's on the deck floats a hand's breadth above the slab: they're
        // triangulated differently, so they'd cut into each other. Towards the deck's ends,
        // where it meets the ground, the slab sinks instead and the surface comes down to
        // the deck's height: the street on the ground runs onto it at that height, and the
        // surface's 12 cm over it stood across Poděbradská's carriageways as a kerb.
        // And the end itself takes the height of the ground just outside it, when that's
        // within DECK_MATCH: a few centimetres between them showed as a line across the road.
        const flushEnds: DeckEnd[] = [], meet = deckMeet(flushEnds, H, T);
        // (The slab's top sinks further there than the surface floats over it in the middle:
        // under the ground's depth, which lies GROUND_DEPTH_DROP under the ground. The
        // ground's colours keep none, and a slab just under the road was drawn over it.)
        groundHeight = (x: number, y: number) => { const [lift, off] = meet(x, y); return H(x, y) + off - DECK_END_SINK * (1 - lift); };
        const stone = (paintOn.get(k) || []).some((e) => !!e.name && BALUSTRADES.has(e.name));
        // (A deck with its street's own surfaces is draped by error, down to DECK_FINE
        // where it bends: at its ends, where it follows the ground outside (and the curtain
        // does, DECK_FINE apart), its road stood a centimetre over the curtain between
        // corners 2 m apart, and the ground under it showed in a line.)
        const deckMax = groundMax;
        if (l.deckSurface) { flatMax = deckMax; groundMax = Math.min(deckMax, DECK_FINE); }
        const paths = d.pathBridges?.filter(p => p.level === l.level) ?? [];
        const openings = (d.landings ?? []).filter(a => a.level === l.level).map(a => ({
          pts: [[a.x-a.dx,a.y-a.dy],[a.x+2*a.dx,a.y+2*a.dy]] as Point2[], width: 2*a.half+.5
        }));
        // A bridge can start at a tunnel mouth. The road centre may be
        // in the neighbouring tile but both halves of the slab must open.
        for (const cap of tin?.fit?.tunnelCaps ?? []) if (cap.deck === l.level || cap.continuations?.includes(l.level))
          openings.push({ pts: [cap.start, cap.end], width: 2*cap.half });
        // Continue a street over any extra slab beyond its network node,
        // including the asphalt and markings over a skew joint.
        const spanStreets = [...(paintOn.get(k) ?? [])];
        for (const joint of tin?.fit?.deckJoints ?? []) if (joint.stub === l.level) {
          const street = approaches.find(e => e.oneway && e.pts.length > 1 &&
            segDist(joint.x,joint.y,e.pts.at(-2)!,e.pts.at(-1)!) < .15);
          if (street) spanStreets.push({...street, pts:street.pts.slice(-2)});
        }
        for (const s of levels) if (s.flight?.stairTo === l.level) openings.push(bridgeOpening(s.flight));
        for (const landing of d.deckStairs?.openings ?? []) {
          if (landing.levels.includes(l.level)) openings.push(landing);
        }
        const extensions: GroundRoadEdge[] = [];
        if (!l.deckSurface && spanStreets.length && tin?.fit?.deckJoints?.length) for (const e of approaches) {
          if (e.pts.length < 2 || !e.oneway) continue;
          for (const reverse of [false, true]) {
            const line = reverse ? [...e.pts].reverse() : e.pts;
            const [[x,y],[a,b]] = line;
            if (!spanStreets.some(w => w.hw === e.hw && w.pts.some(([u,v]) => Math.hypot(x-u,y-v) < .15))) continue;
            const len = Math.hypot(a-x,b-y);
            if (!len || !on(k,x+(a-x)/len,y+(b-y)/len)) continue;
            const pts = [line[0], line[1]];
            if (reverse) pts.reverse();
            extensions.push({ ...e, pts });
          }
        }
        const divided = spanStreets.some(e => e.divided);
        const footOnly = !l.roads && !stone && !l.deckSurface && !railway.has(l.level) && !tramsOn.has(k) && !paintOn.has(k);
        upper.push(...deckSlab(ordinary, box, masks[k], H, T, l.level, stone, l.deckSurface,
          [...spanStreets, ...extensions, ...openings, ...(tramsOn.get(k) || []).map((pts) => ({ pts, width: TRAM_BED }))],
          flushEnds, footOnly ? paths.map(p => p.pts) : [], crossing, tin?.fit?.boxes, d.ref, l.bearingSeats));
        // At a fitted joint both surfaces agree. Ease out the usual
        // extra lift so the slab front stays below the road.
        const joint = first ? junction.upper : junction?.to === l.level ? junction.stub : undefined;
        const reach = first ? 7 : 15;
        const ends = tin?.fit?.landings?.filter(p => p.span?.level === l.level);
        const approachLift = divided ? () => .012 : !joint && !ends?.length ? () => DECK_FLOAT : (x: number, y: number) => {
          let d = joint ? Math.hypot(x - joint[0], y - joint[1]) : Infinity;
          for (const p of ends ?? []) d = Math.min(d, Math.hypot(x - p.x, y - p.y));
          return .015 + .105 * Math.min(1, Math.max(0, (d - reach) / 5));
        };
        // Extend the asphalt to the slab edge through a skew joint.
        let streets = [...spanStreets, ...extensions];
        if (ends?.length) streets = streets.map(e => ({
          ...e, pts: e.pts.map(([x, y]): Point2 => {
            const end = ends.find(p => Math.hypot(x - p.x, y - p.y) < .3);
            return end ? [x + end.dx, y + end.dy] : [x, y];
          }),
        }));
        // A ground link can start inside the slab. Paint its actual
        // clipped centre line on both tiles until it leaves the overlap.
        for (const p of tin?.fit?.landings ?? []) if (p.continuation === l.level) {
          for (const e of edges) {
            if (onDeck(e) || e.tunnel || !e.oneway || e.pts.length < 2) continue;
            const distance = ([x, y]: Point2) => (x - p.x) * p.dx + (y - p.y) * p.dy;
            const line = distance(e.pts[0]) < distance(e.pts.at(-1)!) ? e.pts : [...e.pts].reverse();
            const [[x, y], [u, v]] = line;
            if (distance(line[0]) < -4 || distance(line[0]) > p.length ||
              Math.abs((x - p.x) * p.dy - (y - p.y) * p.dx) > 2 * p.half ||
              (u - x) * p.dx + (v - y) * p.dy < .9 * Math.hypot(u - x, v - y)) continue;
            const pts: Point2[] = [[x - p.dx, y - p.dy]];
            for (const q of line.slice(1)) {
              pts.push(q);
              if (distance(q) >= p.length || !on(k, ...q)) break;
            }
            streets = [...streets, { ...e, pts: line === e.pts ? pts : pts.reverse() }];
          }
        }
        if (first) streets = streets.map(e => {
          const pts = e.pts.map(([x, y]): Point2 => Math.hypot(x - junction.upper[0], y - junction.upper[1]) < .3
            ? [x - junction.limit[0] * 4, y - junction.limit[1] * 4] : [x, y]);
          return { ...e, pts };
        });
        groundHeight = (x, y) => { const [lift, off] = meet(x, y); return H(x, y) + off + approachLift(x, y) * lift; };
        upper.push(...deckLayers(ordinary, tramsOn.get(k) || [], streets, l.level, railway.get(l.level),
          l.deckSurface, !!l.roads, railJoints, grade, box, base.corridorPaint?.replaced));
        // Keep the ramp as the walking surface. Build the stone treads
        // above its paving, independent of streets or water underneath.
        const flights = d.deckStairs?.flights.filter(s => s.level === l.level);
        if (flights?.length) {
          const { body, edges } = stairGeometry(flights, box, groundHeight, () => false, true);
          const deck = { deck: true, exact: true, level: l.level };
          if (body.index.length) upper.push({ ...deck, geometry: body, order: -501, color: COLORS.stairStone, pattern: 'stairStone', blend: null });
          if (edges.index.length) upper.push({ ...deck, geometry: edges, order: -500, color: COLORS.stairNose, pattern: 'concrete', blend: null });
        }
        groundMax = deckMax; flatMax = 0;
      } else {
        const floor = portalHeight(H, l.level);
        groundHeight = floor;
        const traffic = [...(paintOn.get(k) ?? []).map(e => e.pts), ...railway.get(l.level) ?? [], ...tramsOn.get(k) ?? []];
        const polys = l.polys.filter(r => !walkBore(r, tunnelWays, traffic, l.level, box, floor, T, walkOpenings, upper, d.roads.road));
        if (!polys.length) return;
        bores.push(...tunnelPrisms(polys, floor));
        const caps = tin?.fit?.tunnelCaps?.flatMap(c => c.level === l.level ? [c] :
          c.continuations?.includes(l.level) ? [{ ...c, backing: false }] : []);
        upper.push(...tunnelLayers(polys, box, masks[k], floor, T, paintOn.get(k) || [], l.level, sharedBore(l.level, H), railway.get(l.level), laidRailway.get(l.level) ?? [], grade, tramsOn.get(k),
          tramBores.some(r => r.level === l.level && r.rail),
          tin?.fit?.roadGrades ? tunnelWays.filter(w => w.level === l.level).map(w => w.pts) : [], caps));
        if (!traffic.length && tunnelWays.some(w => w.level === l.level)) {
          for (const p of tin?.fit?.boxes ?? []) {
            if (p.level === l.level) upper.push(walkReturns(p, d.ref ?? 0));
          }
        }
      }
    });
  } finally { groundHeight = null; groundMax = lowerFine; flatMax = lowerFlat; deckEdge = null; }
  const shells: {cap: TunnelCap; clearance?: number; underDeck: boolean}[] = [];
  const finishFrame = (panels: DoorPanels, opening?: TunnelIndex) => {
    if (!panels.frame.idx.length) return;
    const geometry = { ...joined(polygons([]), panels.frame), uv: new Float32Array(panels.uv) };
    if (opening) {
      // Existing step walls have their own returns. Clip those too, or
      // the end of a skewed return can stand across a lane as a post.
      const outside = splitTunnelEarth(geometry, opening);
      if (outside !== undefined) geometry.index = geometry.index.slice(0, outside);
      panels.frame = quads(true);
      panels.uv = [];
    }
    if (geometry.index.length) lower.push({ order: -1000, geometry, color: COLORS.retainingWall, pattern: 'concrete', blend: null, wall: true });
  };
  let roadOpening: TunnelIndex | undefined;
  // Cut draped triangles that climb the retaining face inside the
  // doorway permanently. Keep the pavement underfoot and roof above.
  if (walkOpenings.length || tin?.fit?.stairPortals?.length || tin?.fit?.tunnelCaps?.length) {
    const cuts = (tin?.fit?.stairPortals ?? []).flatMap(p =>
      tunnelPrisms(stairOpening(p), () => p.floor, .12, STAIR_HEADROOM + .1));
    cuts.push(...walkOpenings);
    const roads: ReturnType<typeof tunnelPrisms> = [], throughFloor = cuts.slice();
    for (const cap of tin?.fit?.tunnelCaps ?? []) {
      const bore = levels.find(l => l.level === cap.level);
      if (!bore && !cap.floor) continue;
      // The outside corners of a wide mouth can lie outside its floor
      // grid. Use the same centre elevations as the lining. At a raised
      // exit the hillside can project in front of the mapped deck joint.
      const over = levels.find((l, k) => l.level > 0 && on(k, ...cap.start));
      const [x, y] = cap.start, dx = cap.end[0] - x, dy = cap.end[1] - y;
      const length2 = dx*dx + dy*dy;
      const entry = cap.floor?.[0] ?? bore!.height(x, y);
      const exit = cap.floor?.[1] ?? bore!.height(...cap.end);
      if (length2 < .01 || !Number.isFinite(entry + exit)) continue;
      // Follow the approach grade even in front of the headwall. A
      // clamped end height cuts through asphalt on a descending road.
      const floor = (u: number, v: number) => entry + ((u-x)*dx + (v-y)*dy) / length2 * (exit - entry);
      const mouth = capStrip(cap, cap.deck || over ? -DECK_REVEAL : -PORTAL_REVEAL);
      const top = tunnelClearance(cap.half * 2, .5) + PORTAL_RIM;
      roads.push(...tunnelPrisms([mouth], floor, .15, top));
      // Preserve the approach asphalt. Cut walls and vegetation below
      // the floor as well, or a wall's depth pass leaves a strip of sky
      // across the lane even after its visible face has been clipped.
      throughFloor.push(...tunnelPrisms([mouth], floor, -.18, top));
      // The approach on the floor can start at the very same XY as the
      // roof. Only follow a surface that actually passes above the lining.
      const roof = tin?.fit?.surfacePaths?.find(r => r.headwall && r.pts[0][2] - (d.ref ?? 0) - entry > top &&
        Math.hypot(r.pts[0][0]-x, r.pts[0][1]-y) < .05);
      const upper = over?.height(x, y);
      const underDeck = !cap.deck && upper !== undefined && upper - entry > top;
      const clearance = roof ? Math.min(roof.pts[0][2] - entry, roof.pts.at(-1)![2] - exit) - (d.ref ?? 0) - .06 :
        underDeck ? upper - entry - .06 : undefined;
      shells.push({ cap: { ...cap, floor: [entry, exit] }, clearance, underDeck });
    }
    const openings = new TunnelIndex([...cuts, ...roads]);
    if (roads.length) roadOpening = cuts.length ? new TunnelIndex(roads) : openings;
    const fullDepth = roads.length ? new TunnelIndex(throughFloor) : openings;
    for (const { geometry, pattern, wall } of lower) {
      const soft = pattern === 'lawn' || pattern === 'meadow' || pattern === 'garden' ||
        pattern === 'grass' || pattern === 'flowerbed';
      const outside = splitTunnelEarth(geometry, soft || wall ? fullDepth : openings);
      if (outside !== undefined) geometry.index = geometry.index.slice(0, outside);
    }
  }
  if (bores.length) {
    const index = new TunnelIndex(bores);
    if (panels?.railEnds.length) {
      for (const layer of lower) if (layer.base) removePortalSlivers(layer.geometry, panels.railEnds);
    }
    // The dark portal face is already hidden at street level. A second
    // cut through it creates slivers between adjacent opening panels.
    for (const layer of lower) if (!layer.aboveOnly) layer.outsideTunnel = splitTunnelEarth(layer.geometry, index);
  }
  // These faces were already cut to the lining. Clipping them a
  // second time to the larger earth prism opens the headwall to sky
  // while the car is inside and its chase camera is still outside.
  if (panels) {
    if (roadOpening) finishFrame(panels, roadOpening);
    const panel = (a: number[], b: number[], c: number[], d: number[], normal: number[]) => {
      panels.frame.quad(a, b, c, d, normal);
      const u = Math.hypot(b[0] - a[0], b[2] - a[2]) / 6;
      const v = Math.hypot(d[0] - a[0], d[1] - a[1], d[2] - a[2]) / 4.5;
      panels.uv.push(0, 0, u, 0, u, v, 0, v);
    };
    for (const portal of tin?.fit?.stairPortals ?? []) stairFrame(portal, levels, panel);
    for (const { cap, clearance, underDeck } of shells) portalFrame(cap, box, panel, panels.dark.quad, clearance, underDeck);
    if (panels.dark.idx.length) {
      const order = Math.max(...lower.map((l) => l.order)) + 1;
      lower.push({ order, geometry: joined(polygons([]), panels.dark), color: DOOR_DARK, pattern: 'flat', blend: null, aboveOnly: true, oneSided: true });
    }
  }
  // Staggered twin portals expose the side of the central pier. The
  // earth cut removes its lower half, so continue the concrete frame
  // along the bore until it intersects the neighbouring headwall.
  const caps = tin?.fit?.tunnelCaps ?? [];
  if (panels) for (const cap of caps) for (const other of caps) {
    if (other === cap) continue;
    const axis = (c: TunnelCap) => Math.atan2(c.end[1]-c.start[1], c.end[0]-c.start[0]);
    const a = axis(cap), b = axis(other), dot = Math.cos(a-b);
    if (dot < .99) continue;
    const dx = other.start[0]-cap.start[0], dy = other.start[1]-cap.start[1];
    const side = dx*Math.sin(a)-dy*Math.cos(a);
    const gap = Math.abs(side)-cap.half-other.half;
    if (gap < 0 || gap > 2.5) continue;
    const nx = Math.sign(side)*Math.sin(a), ny = -Math.sign(side)*Math.cos(a);
    const x = cap.start[0]+nx*cap.half, y = cap.start[1]+ny*cap.half;
    const depth = ((other.start[0]-x)*Math.cos(b)+(other.start[1]-y)*Math.sin(b))/dot;
    if (depth <= 0 || depth > 12) continue;
    const floor = levels.find(l => l.level === cap.level)?.height;
    if (!floor) continue;
    const u = x+depth*Math.cos(a), v = y+depth*Math.sin(a);
    const h = floor(...cap.start), k = floor(u,v);
    panels.frame.quad([x,h-.2,-y],[u,k-.2,-v],[u,k+5.2,-v],[x,h+5.2,-y],[nx,0,-ny]);
    panels.uv.push(0,0,depth/6,0,depth/6,1.2,0,1.2);
  }
  if (panels) finishFrame(panels);
  if (panels?.rim.idx.length) {
    lower.push({ order: -1000, geometry: joined(polygons([]), panels.rim), color: '#b8afa0', pattern: 'flat', blend: null, solid: true });
  }
  return { layers: [...lower, ...upper], masks };
}

// The typed arrays in a tile's ground, to hand them over from a worker without copying.
export const layerBuffers = ({ layers, masks }: GroundResult): ArrayBuffer[] => {
  const buffers = [
    ...layers.flatMap((l) => [...Object.values(l.geometry).map((a) => a.buffer), ...(l.raster ? [l.raster.cells.buffer] : [])]),
    ...masks.map((m) => m.cells.buffer),
  ];
  if (buffers.some((buffer) => !(buffer instanceof ArrayBuffer))) throw new Error('Ground transfer requires ArrayBuffer storage');
  return buffers as ArrayBuffer[];
};

export const DECK_RES = 2; // level mask cells per metre

// A level rasterised: 255 where it is, 0 elsewhere, rows from the north.
export function levelMask([x0, y0, x1, y1]: Bounds, polys: Polygons, level: number): LevelMask {
  const w = Math.ceil((x1 - x0) * DECK_RES), h = Math.ceil((y1 - y0) * DECK_RES);
  const c = new OffscreenCanvas(w, h), ctx = c.getContext('2d', { willReadFrequently: true });
  if (!ctx) throw new Error('Cannot create level mask canvas');
  ctx.fillStyle = '#fff';
  for (const rings of polys) {
    ctx.beginPath();
    for (const ring of rings) {
      ring.forEach(([x, y], i) => ctx[i ? 'lineTo' : 'moveTo']((x - x0) * DECK_RES, (y1 - y) * DECK_RES));
      ctx.closePath();
    }
    ctx.fill('evenodd');
  }
  const img = ctx.getImageData(0, 0, w, h).data, cells = new Uint8Array(w * h);
  for (let i = 0; i < cells.length; i++) cells[i] = img[i * 4] > 127 ? 255 : 0;
  return { level, w, h, cells, box: [x0, y0, x1, y1] };
}

const onMask = (mask: LevelMask, x: number, y: number) => {
  const [x0, , , y1] = mask.box;
  const i = Math.floor((x - x0) * DECK_RES), j = Math.floor((y1 - y) * DECK_RES);
  return i >= 0 && j >= 0 && i < mask.w && j < mask.h && mask.cells[j * mask.w + i] > 0;
};

// Points every 3 m along a line.
function along(pts: Point2[], step = 3): Point2[] {
  const out: Point2[] = [];
  for (let i = 0; i < pts.length - 1; i++) {
    const [ax, ay] = pts[i], [bx, by] = pts[i + 1], n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / step));
    for (let s = 0; s < n; s++) out.push([ax + ((bx - ax) * s) / n, ay + ((by - ay) * s) / n]);
  }
  return out;
}

// Which of the levels `at(x, y)` lists a line mostly lies on (-1: none).
function mostlyOn(pts: Point2[], at: (x: number, y: number) => number[]) {
  const count = new Map<number, number>();
  for (const [x, y] of along(pts)) for (const k of at(x, y)) count.set(k, (count.get(k) || 0) + 1);
  let best = -1, most = 0;
  for (const [k, n] of count) if (n > most) { best = k; most = n; }
  return best;
}

// A railway tunnel's track is the tunnel's from where the ground stands over it, and the
// ground's in front of that. The map's tunnel starts out in front of the wall across its
// mouth (2 m and more: where the hill's slope began, pipeline/rail_tunnels.py's extend),
// and laid on the tunnel's floor from there its track showed twice and not at all: the
// bed a few centimetres over the ground's own track for the first metres, then nothing
// under the ground's slope up the face (the ground's depth hides what is under it), 1.5 m
// of bare gravel before Libeň's mouth. `tracks`: the tile's bridgeTracks; `ground`,
// `floor(level, x, y)`: the heights. Gives the tracks with each tunnel's cut back from
// its ends to where the ground isn't at its floor (within MOUTH_AT of it; MOUTH_LOOK at most: a
// tunnel that long in the open is left as it is), and what was cut off (`open`).
// `drawn`: the tunnels' tracks as the game lays them on their floors. `slab(level, x, y)`:
// whether a tunnel's floor is drawn there. Where the map's tunnel is longer than the hill
// its floor lies in the open (16 m of it in front of Karlín's portal), over the ground's
// track wherever the terrain's mesh doesn't hide it: a gravel pad with no track. So the
// tunnel's track is laid from where its floor starts, over the ground's and sleeper on
// sleeper with it (each run from its open end, a whole number of sleepers in), and
// whichever of the two shows, the track runs on.
export const RAIL_HEAD = .072, RAIL_OFFSET = (1.435 + RAIL_HEAD) / 2;
const RAIL_BED = 3.2; // m: the drawn track's ballast
const SLEEPERS = TIE_SPACING; // m between them
const MOUTH_AT = 0.5, MOUTH_LOOK = 40, MOUTH_FLOOR = 3; // m
export function underCover<R extends { level: number; pts: Point2[] }>(tracks: R[], ground: (x: number, y: number) => number,
  floor: (level: number, x: number, y: number) => number, slab?: (level: number, x: number, y: number) => boolean): { tracks: R[]; open: Point2[][]; drawn: R[] } {
  const out: R[] = [], open: Point2[][] = [], drawn: R[] = [];
  for (const r of tracks) {
    if (r.level >= 0 || r.pts.length < 2) { out.push(r); drawn.push(r); continue; }
    const pts = [...along(r.pts, 1), r.pts[r.pts.length - 1]];
    // Open: the ground at the floor. (Lower, the track is carried there and the ground
    // isn't its: Hlavní nádraží's tunnels come out 13 m over the street under their bridge.
    // Higher by a metre or two, it is the slope in front of a face, which the floor runs
    // under. With no height, nothing says it is open.)
    const isCovered = ([x, y]: Point2) => { const over = ground(x, y) - floor(r.level, x, y); return !(Math.abs(over) < MOUTH_AT); };
    // A portal cut at a tile edge can leave less than a sleeper of
    // exposed floor. With no covered sample reach() has no face to find.
    // Continue the approach through that piece, retaining the tunnel shell.
    const covered = pts.map(isCovered);
    if (!covered.some(Boolean) && r.pts.slice(1).reduce((length, [x,y], i) =>
      length + Math.hypot(x-r.pts[i][0], y-r.pts[i][1]), 0) < SLEEPERS) {
      open.push(r.pts);
      continue;
    }
    // The first open point in front of the face, between a covered sample and an open one:
    // where the tunnel's track ends and the ground's begins (on the hill, the ground's
    // first point was 17 m up and its track carried down from there).
    const edge = (inside: Point2, outside: Point2, isIn: (p: Point2) => boolean): Point2 => {
      let a = inside, b = outside;
      for (let n = 0; n < 5; n++) {
        const m: Point2 = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
        if (isIn(m)) a = m; else b = m;
      }
      return b;
    };
    const mouth = (inside: Point2, outside: Point2) => edge(inside, outside, isCovered);
    const reach = (from: number, step: number) => {
      let k = from, m = 0;
      for (; k >= 0 && k < pts.length && !covered[k]; k += step) {
        if (k !== from) m += Math.hypot(pts[k][0] - pts[k - step][0], pts[k][1] - pts[k - step][1]);
        if (m > MOUTH_LOOK) return from;
      }
      return k < 0 || k >= pts.length ? from : k;
    };
    const a = reach(0, 1), b = reach(pts.length - 1, -1);
    if (a === 0 && b === pts.length - 1) { out.push(r); drawn.push(r); continue; }
    const first = a > 0 ? mouth(pts[a], pts[a - 1]) : null, last = b < pts.length - 1 ? mouth(pts[b], pts[b + 1]) : null;
    if (first) open.push([...pts.slice(0, a), first]);
    if (last) open.push([...pts.slice(b + 1).reverse(), last]); // each towards its face
    // A run from its open end (`seq`; `at`: its first covered point, `face`: the mouth).
    const run = (seq: Point2[], at: number, face: Point2): Point2[] => {
      let k = 0, s = 0;
      while (k < at && !(slab && slab(r.level, seq[k][0], seq[k][1]))) k++;
      for (let i = 1; i <= k && i < seq.length; i++) s += Math.hypot(seq[i][0] - seq[i - 1][0], seq[i][1] - seq[i - 1][1]);
      let left = Math.ceil(s / SLEEPERS - 1e-9) * SLEEPERS - s;
      for (; k < at; k++) {
        const [p, q] = [seq[k], seq[k + 1]], len = Math.hypot(q[0] - p[0], q[1] - p[1]);
        if (left <= len) return [[p[0] + (q[0] - p[0]) * left / (len || 1), p[1] + (q[1] - p[1]) * left / (len || 1)], ...seq.slice(k + 1)];
        left -= len;
      }
      return [face, ...seq.slice(at)];
    };
    const mid = first && last ? (a + b) >> 1 : first ? pts.length - 1 : 0;
    if (first) drawn.push({ ...r, pts: run(pts.slice(0, mid + 1), a, first) });
    if (last) drawn.push({ ...r, pts: run(pts.slice(mid).reverse(), pts.length - 1 - b, last) });
    if (b >= a) out.push({ ...r, pts: [...(first ? [first] : []), ...pts.slice(a, b + 1), ...(last ? [last] : [])] });
  }
  return { tracks: out, open, drawn };
}

// The floor either side of an open piece of track (underCover: its last point at the face),
// as short lines across it every half metre for strips 0.5 m wide: each as far as the ground
// stays at the track's height at the face (MOUTH_AT), `half` at most. And for MOUTH_PAST on
// past the track's end, wherever the ground is still the floor's: a face isn't square to
// its track, and the corner beside it was left grass.
const MOUTH_PAST = 1.5; // m
function floorRows(pts: Point2[], half: number, ground: HeightAt | null): Point2[][] {
  const rows: Point2[][] = [];
  const n = pts.length, [ex, ey] = pts[n - 1];
  let k = n - 2;
  while (k > 0 && Math.hypot(ex - pts[k][0], ey - pts[k][1]) < 0.5) k--;
  const dl = Math.hypot(ex - pts[k][0], ey - pts[k][1]) || 1, dx = (ex - pts[k][0]) / dl, dy = (ey - pts[k][1]) / dl;
  const end: Point2 = [ex + dx * MOUTH_PAST, ey + dy * MOUTH_PAST];
  const line = [...along(pts, 0.5), pts[n - 1], ...along([pts[n - 1], end], 0.5).slice(1), end];
  const h = ground ? ground(ex, ey) : 0;
  let past = false;
  for (let i = 0; i < line.length - 1; i++) {
    const [ax, ay] = line[i], [bx, by] = line[i + 1], len = Math.hypot(bx - ax, by - ay);
    if (line[i] === pts[n - 1]) past = true;
    if (len < 1e-6) continue;
    const cx = (ax + bx) / 2, cy = (ay + by) / 2, nx = -(by - ay) / len, ny = (bx - ax) / len;
    const at = (o: number): Point2 => [cx + nx * o, cy + ny * o];
    const floor = (o: number) => !ground || Math.abs(ground(...at(o)) - h) < MOUTH_AT;
    // Runs of floor across: the one under the track, and past its end every one.
    let from: number | null = null;
    for (let o = -half; o <= half + 0.05; o += 0.1) {
      const is = o <= half + 1e-6 && floor(o);
      if (is && from === null) from = o;
      if (!is && from !== null) {
        // Out to a wall only: where the ground runs on level past `half` there is no
        // cutting, and the strip was a gravel pad on the lawn beside Karlín's portal.
        const lo = from <= -half + 0.05 ? Math.max(from, -RAIL_BED / 2) : from, hi = o - 0.1 >= half - 0.05 ? Math.min(o - 0.1, RAIL_BED / 2) : o - 0.1;
        if (hi - lo > 0.05 && (past || (lo <= 0 && hi >= 0))) rows.push([at(lo), at(hi)]);
        from = null;
      }
    }
  }
  return rows;
}

// A track's geometry without what isn't on its floor beside the open pieces of track in
// front of tunnels' faces (`open`, underCover): the triangles within the bed's width of
// one whose ground is MOUTH_AT or more off the ground under the piece there. (Layers are
// cut along the terrain's steps, so a triangle is on one side of a face.)
function onFloor(g: GroundGeometry, open: Point2[][], ground: HeightAt | null): GroundGeometry {
  if (!ground || !open.length) return g;
  const P = g.position, keep: number[] = [];
  let dropped = false;
  for (let t = 0; t < g.index.length; t += 3) {
    const [a, b, c] = [g.index[t] * 3, g.index[t + 1] * 3, g.index[t + 2] * 3];
    const x = (P[a] + P[b] + P[c]) / 3, y = -(P[a + 2] + P[b + 2] + P[c + 2]) / 3;
    let best = RAIL_BED / 2 + 0.1, hx = 0, hy = 0, near = false;
    for (const pts of open) for (let i = 0; i < pts.length - 1; i++) {
      const [p, q] = [pts[i], pts[i + 1]], dx = q[0] - p[0], dy = q[1] - p[1];
      const u = Math.max(0, Math.min(1, ((x - p[0]) * dx + (y - p[1]) * dy) / (dx * dx + dy * dy || 1)));
      const d = Math.hypot(x - p[0] - dx * u, y - p[1] - dy * u);
      if (d < best) { best = d; hx = p[0] + dx * u; hy = p[1] + dy * u; near = true; }
    }
    if (near && !(Math.abs(ground(x, y) - ground(hx, hy)) < MOUTH_AT)) { dropped = true; continue; }
    keep.push(g.index[t], g.index[t + 1], g.index[t + 2]);
  }
  return dropped ? { ...g, index: new Uint32Array(keep) } : g;
}

// A track on a deck is the deck's own track, the same line in the map. One on the ground
// passing under a viaduct's track at a shallow angle is near it and along it by the angle
// (by Libeň, 13 degrees: four metres of it were taken off the ground, and the track either
// side was carried 12 m up to the viaduct; at 7 degrees further on, the same). So a piece a→b
// of track by a deck's `pts` has both ends on them (endsOn), and a track's end runs onto a
// deck only where it's by them RAIL_STAYS on and back (staysOn; pipeline/rail_reach.py has
// the same, STAYS). Past where the deck's own track ends counts: its end is its own too.
const RAIL_SAME = 0.1, RAIL_STAYS = 3, RAIL_STAYS_BY = 0.25;
function byLine(x: number, y: number, pts: Point2[], within: number) {
  let best = Infinity, at = 0;
  for (let i = 0; i < pts.length - 1; i++) { const d = segDist(x, y, pts[i], pts[i + 1]); if (d < best) { best = d; at = i; } }
  if (best <= within) return true;
  return [at === 0 ? pts[0] : null, at === pts.length - 2 ? pts[pts.length - 1] : null]
    .some((end) => !!end && Math.abs(Math.hypot(x - end[0], y - end[1]) - best) < 1e-6);
}
export function endsOn(pts: Point2[], a: Point2, b: Point2) {
  // After inserting the measured joints, even a fragment shorter than
  // the lateral matching tolerance belongs to just one side of the joint.
  // Never let an approach terminating at a deck tip get swallowed by it.
  const beyond = (p: Point2, q: Point2) => {
    if (segDist(...p,a,b) > .25) return false;
    const dx = q[0]-p[0], dy = q[1]-p[1];
    const along = (v: Point2) => (v[0]-p[0])*dx + (v[1]-p[1])*dy;
    return Math.max(along(a),along(b)) <= .01*Math.hypot(dx,dy)
      && Math.min(along(a),along(b)) < 0;
  };
  const last = pts.length-1;
  return !beyond(pts[0],pts[1]) && !beyond(pts[last],pts[last-1])
    && byLine(a[0],a[1],pts,RAIL_SAME) && byLine(b[0],b[1],pts,RAIL_SAME);
}
export function staysOn(pts: Point2[], x: number, y: number, dx: number, dy: number) {
  const len = Math.hypot(dx, dy);
  // At a turnout the next track can diverge immediately from the common
  // endpoint. The caller has already checked the direction of the two rails.
  if (pts.length && [pts[0], pts.at(-1)!].some(([u, v]) => Math.hypot(u - x, v - y) < .05)) return true;
  return !len || [RAIL_STAYS, -RAIL_STAYS].every((o) => byLine(x + (dx / len) * o, y + (dy / len) * o, pts, RAIL_STAYS_BY));
}

// A skew abutment meets one rail before the other. Start the bridge
// assignment where the whole section (including both outer head edges)
// fits. The approach way continues to this joint via railDeckJoints.
// Keep the cut local and never interpret a tile seam as an abutment.
export function fitRailDeckEnds(tracks: NonNullable<GroundTileData['bridgeTracks']>,
  levels: { level: number; polys: Polygons }[], box: Bounds, map?: Bounds) {
  const decks = new Map<number, ReturnType<typeof onPolygons>>();
  const fit = (pts: Point2[], on: ReturnType<typeof onPolygons>) => {
    const [x,y] = pts[0];
    // A neighbouring tile continues an internal seam. At the outer
    // map boundary the last section must fit on this side of the cut.
    const inset = (b: Bounds) => Math.min(x-b[0],y-b[1],b[2]-x,b[3]-y);
    if (inset(box) < .02 && (!map || inset(map) > .02)) return pts;
    // At a shallow angle the track can run along the rim. Allow the
    // carried approach to span it while the centre stays over the slab.
    const limit = on(x,y) ? 16 : 3.5;
    let walked = 0;
    for (let i=1; i<pts.length && walked < limit; i++) {
      const p = pts[i-1], q = pts[i], dx = q[0]-p[0], dy = q[1]-p[1], len = Math.hypot(dx,dy);
      if (len < .001) continue;
      const at = (d: number): Point2 => [p[0]+dx*d/len,p[1]+dy*d/len];
      const nx = -.8*dy/len, ny = .8*dx/len;
      const supported = (d: number) => {
        const [u,v] = at(d);
        // The other tile owns any part of the section beyond the seam.
        // Its outline is clipped here, just like this one.
        const side = (a: number,b: number) => (!map || (a >= map[0] && b >= map[1] && a <= map[2] && b <= map[3])) && on(
          Math.max(box[0]+.001,Math.min(box[2]-.001,a)),
          Math.max(box[1]+.001,Math.min(box[3]-.001,b)));
        return on(u,v) && side(u+nx,v+ny) && side(u-nx,v-ny);
      };
      if (!walked && supported(0)) return pts;
      // Bracket the first supported section. A short span can leave
      // the outline again at its far end, even within one segment.
      const stop = Math.min(limit-walked,len);
      let lo = 0, hi = 0;
      while (!supported(hi)) {
        if (walked+hi >= 3.5 && !on(...at(hi))) return pts;
        if (hi === stop) break;
        lo = hi;
        hi = Math.min(hi+.25,stop);
      }
      if (!supported(hi)) { walked += len; continue; }
      for (let n=0; n<14; n++) {
        const mid = (lo+hi)/2;
        if (supported(mid)) hi = mid;
        else lo = mid;
      }
      if (walked+hi < .02) return pts;
      if (len-hi < .04) return i+1 < pts.length ? pts.slice(i) : pts;
      return [at(hi), ...pts.slice(i)];
    }
    return pts;
  };
  return tracks.map(track => {
    const { level, pts } = track;
    if (level <= 0 || pts.length < 2) return track;
    let on = decks.get(level);
    if (!on) {
      const deck = levels.find(l => l.level === level);
      if (!deck) return track;
      decks.set(level, on = onPolygons(deck.polys));
    }
    const start = fit(pts,on), reverse = [...start].reverse(), end = fit(reverse,on);
    if (end !== reverse) return { level, pts: end.reverse() };
    return start === pts ? track : { level, pts: start };
  });
}

// A track almost parallel to the rim can take many metres to clear
// it. Over that distance an approach following the ground can sink
// through the slab. Where the source way has a long straight leg, move
// its shared vertex slightly inboard and interpolate the deck samples
// along that same leg. Keep both the approach and the deck connected.
export function alignRailDecks(lines: Point2[][], tracks: NonNullable<GroundTileData['bridgeTracks']>,
  levels: { level: number; polys: Polygons }[], box: Bounds, map?: Bounds) {
  const fitted = fitRailDeckEnds(tracks,levels,box,map);
  for (const [k,track] of tracks.entries()) {
    if (track.level < 0 && track.pts.length > 1) {
      const pts = crossoverJoint(track.pts);
      if (pts !== track.pts) {
        const joint = middleFace(pts[0]) ? pts[0] : pts.at(-1)!;
        if (lines.some(line => byLine(...joint, line, .025))) fitted[k] = { ...track, pts };
      }
      continue;
    }
    if (track === fitted[k]) continue;
    for (const end of [0,-1]) {
      const tip = track.pts.at(end)!;
      const distance = ([x,y]: Point2) => Math.hypot(x-tip[0],y-tip[1]);
      const cut = distance(fitted[k].pts.at(end)!);
      if (cut <= 3.5) continue;
      const next = track.pts.at(end ? -2 : 1)!;
      const leg = lines.flatMap(line => line.flatMap((p,i) => distance(p) < .01
        ? line.slice(Math.max(0,i-1),i+2) : [])).find(q => distance(q) > cut && segDist(...next,tip,q) < .025);
      if (!leg) continue;
      const length = distance(leg), nx = (tip[1]-leg[1])/length, ny = (leg[0]-tip[0])/length;
      const on = onPolygons(levels.find(l => l.level === track.level)!.polys);
      // Find the smallest decimetre adjustment that clears both
      // edges. Leave larger survey discrepancies to the map pipeline.
      for (const offset of [-.1,.1,-.2,.2,-.3,.3,-.4,.4,-.5,.5,-.6,.6]) {
        const shift = (p: Point2): Point2 => {
          const d = segDist(...p,tip,leg) < .025 ? offset*(1-distance(p)/length) : 0;
          return [p[0]+nx*d,p[1]+ny*d];
        };
        const pts = track.pts.map(shift);
        const [candidate] = fitRailDeckEnds([{...track,pts}],levels,box,map);
        const [u,v] = candidate.pts.at(end)!;
        if (!on(u+.8*nx,v+.8*ny) || !on(u-.8*nx,v-.8*ny)) continue;
        if (distance(candidate.pts.at(end)!) > 3.5 || !pts.every(([x,y],i) =>
          distance(track.pts[i]) < 1 || distance(track.pts[i]) >= length ||
          (on(x+.8*nx,y+.8*ny) && on(x-.8*nx,y-.8*ny)))) continue;
        lines = lines.map(line => line.map(p => distance(p) < .01 ? shift(p) : p));
        fitted[k] = candidate;
        break;
      }
    }
  }
  return {lines, tracks:fitted};
}

// A deck can start anywhere on a long way. Put the measured joints into
// the line before the four-metre level samples, otherwise a midpoint can
// assign two metres of the approach to a deck that stops short of it.
export function railDeckJoints(lines: Point2[][], tracks: NonNullable<GroundTileData['bridgeTracks']>) {
  const tips = tracks.filter(t => t.pts.length > 1).flatMap(({ pts, level }) =>
    [[pts[0], pts[1]], [pts[pts.length-1], pts[pts.length-2]]].filter(([p]) => level > 0 || middleFace(p)));
  if (!tips.length) return lines;
  return lines.map(line => {
    const out = [line[0]];
    for (let i=1; i<line.length; i++) {
      const a = line[i-1], b = line[i], dx = b[0]-a[0], dy = b[1]-a[1], length = Math.hypot(dx,dy);
      const cuts: { s: number; p: Point2 }[] = [];
      for (const [p,q] of tips) {
        if (length < .1 || segDist(p[0],p[1],a,b) > .025) continue;
        const s = ((p[0]-a[0])*dx + (p[1]-a[1])*dy)/length;
        if (s < .04 || s > length-.04) continue;
        const ex = q[0]-p[0], ey = q[1]-p[1];
        if (Math.abs(dx*ex+dy*ey) > .99*length*Math.hypot(ex,ey)) cuts.push({s,p});
      }
      let last = -Infinity;
      for (const {s,p} of cuts.sort((a,b) => a.s-b.s)) {
        if (s-last < .04) continue;
        out.push(p);
        last = s;
      }
      out.push(b);
    }
    return out;
  });
}

// Lines cut into the stretches on each level (`level(x, y)`: -1 for none).
export function splitByLevel(lines: Point2[][], level: (x: number, y: number, a: Point2, b: Point2) => number) {
  const out = new Map<number, Point2[][]>();
  for (const pts of lines) {
    let cur: Point2[] | null = null, curK = -1;
    const ps = [...along(pts, 4), pts[pts.length - 1]];
    for (let i = 0; i < ps.length - 1; i++) {
      const a = ps[i], b = ps[i + 1], k = level((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, a, b);
      if (k !== curK) {
        if (cur && curK >= 0) out.set(curK, [...(out.get(curK) || []), cur]);
        cur = k >= 0 ? [a] : null;
        curK = k;
      }
      cur?.push(b);
    }
    if (cur && curK >= 0) out.set(curK, [...(out.get(curK) || []), cur]);
  }
  return out;
}

// A rail deck can continue past a mapped track end. Transfer just the
// connected run to the slab, sharing its last point with the approach.
export function railContinuations(lines: Point2[][], tracks: {level: number; pts: Point2[]}[],
  on: (level: number, x: number, y: number) => boolean) {
  const onGround: Point2[][] = [], extensions: {level: number; pts: Point2[]}[] = [];
  for (const line of lines) {
    let run = line;
    for (const reverse of [false, true]) {
      if (run.length < 2) break;
      const pts = reverse ? [...run].reverse() : run;
      const [x,y] = pts[0];
      // The centre can still be on a skew slab after the outer head
      // has left it. Use the same clearance as fitRailDeckEnds.
      const supported = (level: number, i: number, p: Point2) => {
        const dx = pts[i][0] - pts[i-1][0], dy = pts[i][1] - pts[i-1][1];
        const scale = .8 / (Math.hypot(dx, dy) || 1);
        return on(level, ...p) && on(level, p[0]-dy*scale, p[1]+dx*scale)
          && on(level, p[0]+dy*scale, p[1]-dx*scale);
      };
      const link = tracks.find(r => r.level > 0 && r.pts.length >= 2 &&
        [r.pts[0],r.pts.at(-1)!].some(([a,b]) => Math.hypot(x-a,y-b) < .2) &&
        supported(r.level, 1, [x + .1*(pts[1][0]-x), y + .1*(pts[1][1]-y)]));
      if (!link) continue;
      const level = link.level;
      let i = 1;
      while (i < pts.length && supported(level, i, pts[i])) i++;
      const part = pts.slice(0,i);
      if (i < pts.length) {
        let a = pts[i-1], b = pts[i];
        for (let k = 0; k < 10; k++) {
          const mid: Point2 = [(a[0]+b[0])/2,(a[1]+b[1])/2];
          if (supported(level, i, mid)) a = mid;
          else b = mid;
        }
        if (a !== pts[i-1]) part.push(a);
        run = [a,...pts.slice(i)];
        if (reverse) run.reverse();
      } else run = [];
      if (part.length > 1) extensions.push({level,pts:part});
    }
    if (run.length >= 2) onGround.push(run);
  }
  return { onGround, extensions };
}

// The map assigns whole samples (up to 4 m) to a level. At a surveyed tram bed,
// move the shared end of the two runs to the actual edge. Otherwise the last
// ground sample can already be a metre down the slope under the bridge.
export function splitTrams(lines: Point2[][], decks: NonNullable<GroundTileData['deckRails']>,
  levels: Pick<GroundLevel, 'level' | 'deckSurface'>[]) {
  const parts = splitByLevel(lines, (x, y, a, b) => decks.find(({ pts }) => pts.some((p, i) => {
    const q = pts[i + 1];
    if (!q || segDist(x, y, p, q) > 0.5) return false;
    const dot = (b[0] - a[0]) * (q[0] - p[0]) + (b[1] - a[1]) * (q[1] - p[1]);
    return Math.abs(dot) > 0.9 * Math.hypot(b[0] - a[0], b[1] - a[1]) * Math.hypot(q[0] - p[0], q[1] - p[1]);
  }))?.level ?? 0);
  const ground = parts.get(0) ?? [];
  for (const { level, deckSurface } of levels) {
    const bed = deckSurface?.ballast;
    if (!bed?.length) continue;
    for (const run of parts.get(level) ?? []) for (const i of [0, run.length - 1]) {
      const p = run[i], inside = run[i ? i - 1 : 1];
      const approach = ground.find(g => g[0] === p || g[g.length - 1] === p);
      if (!approach) continue;
      const j = approach[0] === p ? 0 : approach.length - 1;
      const outside = approach[j ? j - 1 : 1];
      let best = 2.1;
      for (const rings of bed) for (const ring of rings) for (let k = 0; k < ring.length; k++) {
        const a = ring[k], b = ring[(k + 1) % ring.length];
        const hit = segCross(p, inside, a, b) ?? segCross(p, outside, a, b);
        if (!hit) continue;
        const d = Math.hypot(hit[0] - p[0], hit[1] - p[1]);
        if (d < best) { best = d; run[i] = approach[j] = hit; }
      }
    }
  }
  return parts;
}

// A terrain triangle can already be sloping into the hollow at the end of
// the track. Ease the approach onto the deck, leaving the valley floor alone.
export function tramApproaches(terrain: HeightAt, levels: GroundLevel[], parts: Map<number, Point2[][]>): HeightAt {
  return withTramTips(terrain, tramTips(terrain, levels, parts));
}

export interface TramTip { x: number; y: number; h: number }

// Share control points with the worker so vehicles and tracks meet the same deck.
export function tramTips(terrain: HeightAt, levels: GroundLevel[], parts: Map<number, Point2[][]>): TramTip[] {
  const tips: TramTip[] = [];
  if (!levels.some(l => l.deckSurface?.ballast?.length)) return tips;
  const joins = new Set((parts.get(0) ?? []).flatMap(g => [g[0], g[g.length - 1]]));
  for (const l of levels) {
    if (!l.deckSurface?.ballast?.length) continue;
    const bed = onPolygons(l.deckSurface.ballast);
    for (const run of parts.get(l.level) ?? []) for (const i of [0, run.length - 1]) {
      if (!joins.has(run[i])) continue;
      const [x, y] = run[i], q = run[i ? i - 1 : 1], h = l.height(x, y);
      if (bed((x + q[0]) / 2, (y + q[1]) / 2) && Math.abs(terrain(x, y) - h) < 1)
        tips.push({ x, y, h: h + DECK_FLOAT / 2 });
    }
  }
  return tips;
}

export function withTramTips(terrain: HeightAt, tips?: TramTip[]): HeightAt {
  if (!tips?.length) return terrain;
  return (x, y, side) => {
    const z = terrain(x, y, side);
    if (side) return z;
    let sum = 0, weight = 0, best = 0;
    for (const p of tips) {
      if (Math.abs(x - p.x) > 4 || Math.abs(y - p.y) > 4) continue;
      const w = Math.min(1, (4 - Math.hypot(x - p.x, y - p.y)) / 1.5, 2.5 - Math.abs(p.h - z));
      if (w <= 0) continue;
      best = Math.max(best, w);
      sum += w * p.h;
      weight += w;
    }
    return weight ? z + best * (sum / weight - z) : z;
  };
}

// Twin decks can stop a few decimetres apart down the middle of continuous
// ballast. Join only long facing edges with a tram on each side.
export function ballastJoints(bed: Polygons, trams: Point2[][]): Polygons {
  const joints: Polygons = [];
  if (trams.length < 2 || bed.length < 2) return joints;
  const edges = bed.flatMap(piece => {
    const ring = piece[0], on = onPolygons([piece]);
    return ring.flatMap((a, i) => {
      const b = ring[(i + 1) % ring.length], dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
      if (len < 5) return [];
      const track = trams.find(line => line.some((p, k) => {
        const q = line[k + 1];
        return q && on(...p) && segDist(...p, a, b) < 3 &&
          Math.abs(dx * (q[0] - p[0]) + dy * (q[1] - p[1])) > .98 * len * Math.hypot(q[0] - p[0], q[1] - p[1]);
      }));
      return track ? [{ piece, track, a, b, len }] : [];
    });
  });
  const distance = (a: Point2, b: Point2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  // The two ends can be staggered. Carry the gravel out to the farther end
  // on both sides, or a triangular hole remains beside the shorter deck.
  for (let i = 0; i < edges.length; i++) for (let j = 0; j < i; j++) {
    const [e, f] = edges[i].len < edges[j].len ? [edges[i], edges[j]] : [edges[j], edges[i]];
    if (e.piece === f.piece || e.track === f.track ||
        segDist(...e.a, f.a, f.b) > .9 || segDist(...e.b, f.a, f.b) > .9) continue;
    const [c, d] = distance(e.b, f.a) < distance(e.b, f.b) ? [f.a, f.b] : [f.b, f.a];
    if (distance(e.a, d) > 3 || distance(e.b, c) > 3) continue;
    const extend = (a: Point2, b: Point2, target: Point2): Point2 => {
      const dx = a[0] - b[0], dy = a[1] - b[1];
      const t = Math.max(0, ((target[0] - a[0]) * dx + (target[1] - a[1]) * dy) / (dx * dx + dy * dy));
      return [a[0] + dx * t, a[1] + dy * t];
    };
    joints.push([[extend(e.a, e.b, d), extend(e.b, e.a, c), extend(c, d, e.b), extend(d, c, e.a)]]);
  }
  return joints;
}

export const FASCIA = 1.2; // m: the deck's edge below its surface
const END_FASCIA = 0.6; // m: the same where the deck meets the ground (deckSlab)
const END_AT = 0.03; // m: where outside a deck's end its surface takes the ground's height (endHeight)
const END_UNDER = 0.015; // m: how far under the ground there the end lies (endHeight)
const END_OUT = 0.5, END_TUCK = 0.03; // m: where outside a deck's end the ground is read, and how far under it the face reaches
export const PARAPET = 1.0; // m: the parapet above it
export const PARAPET_W = 0.35;
const CURTAIN_TOP = 0.002, CURTAIN_UNDER = 0.1, CURTAIN_STEP = 0.5; // m: a flush deck end's curtain in the depth, under its surface and past its slab (deckSlab)
const DECK_COVERED = 0.97; // the share of a piece of a deck that its surfaces cover for it to need no paving under them
const DECK_BASE = 0.03; // m: a surveyed deck's paving under its own surfaces (deckLayers)
const DECK_END_SINK = 0.45; // m: a deck's slab under its surface at its ends (surface.ts's GROUND_DEPTH_DROP is 0.3)
const DECK_FLOAT = 0.12, DECK_TAPER = 3; // m: what's on a deck over its slab, and over how far from its ends it comes down to it (builtGround)
const DECK_MATCH = 0.3; // m: the most a deck's end moves to meet the ground outside it
interface DeckEnd { a: Point2; b: Point2; ox: number; oy: number; onBank?: boolean }
const endOffset = (t: number, h: number) => (Number.isFinite(t) && Math.abs(t - h) < DECK_MATCH ? t - h : 0);
// How far the deck's end is to come up or down to the ground just outside, read at the
// line itself (END_AT) when the ground half a metre out (END_OUT) is within DECK_MATCH:
// the ground dips a few centimetres there towards the hollow under the deck, and read
// half a metre out, the deck's road stood 4 cm over the street's, and the sky or the slab
// showed through the lip. And a little under it (END_UNDER): the ground's layers lie a
// centimetre or so off the terrain, and level with it, the tile's bottom paving showed in
// a pale line between the two roads.
function endHeight(T: HeightAt, H: HeightAt, x: number, y: number, ox: number, oy: number) {
  const h = H(x, y);
  if (endOffset(T(x + ox * END_OUT, y + oy * END_OUT), h) === 0) return 0;
  const at = T(x + ox * END_AT, y + oy * END_AT);
  return Number.isFinite(at) && Math.abs(at - h) < DECK_MATCH ? at - END_UNDER - h : 0;
}
// At a point of a deck: [lift, off]. `lift` is 0 on its ends (sides where it meets the
// ground, filled in by deckSlab before the slab's top is made) and rises to 1 DECK_TAPER m
// in from them; `off` is how far the nearest end moves to meet the ground there
// (endHeight), fading out as `lift` rises.
function deckMeet(ends: DeckEnd[], H: HeightAt, T: HeightAt) {
  return (x: number, y: number): [number, number] => {
    let d = DECK_TAPER, near: DeckEnd | null = null;
    for (const e of ends) {
      const { a, b } = e;
      if (Math.min(a[0], b[0]) - d > x || Math.max(a[0], b[0]) + d < x || Math.min(a[1], b[1]) - d > y || Math.max(a[1], b[1]) + d < y) continue;
      const k = segDist(x, y, a, b);
      if (k < d) { d = k; near = e; }
    }
    if (!near) return [1, 0];
    const { a, b, ox, oy } = near, len2 = (b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 || 1;
    const u = Math.max(0, Math.min(1, ((x - a[0]) * (b[0] - a[0]) + (y - a[1]) * (b[1] - a[1])) / len2));
    const px = a[0] + (b[0] - a[0]) * u, py = a[1] + (b[1] - a[1]) * u, lift = d / DECK_TAPER;
    return [lift, near.onBank ? 0 : endHeight(T, H, px, py, ox, oy) * (1 - lift)];
  };
}
const TRAM_BED = 3.5; // m: the bed of a tram track on a deck, for the deck's ends across it (deckSlab)
const TUNNEL_H = 5.5; // m: a tunnel's walls

// Along every open side of a level's outline (not where it meets the ground or
// carries on as another part of the level, nor along the tile's border, where it
// carries on in the next tile), `wall(a, b, ha, hb, out)` with the side's ends, their
// heights and the way out of the level. `meet`: the same where it meets the ground.
function openSides(polys: Polygons, [x0, y0, x1, y1]: Bounds, mask: LevelMask, H: HeightAt, T: HeightAt,
  wall: (a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number) => void,
  fitted?: (x: number, y: number) => boolean,
  meet?: (a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number) => void,
  landings?: { pts: Point2[]; width: number }[]) {
  const cut = (a: Point2, b: Point2) => ([[0, x0], [0, x1], [1, y0], [1, y1]] as [0 | 1, number][]).some(([k, v]) => Math.abs(a[k] - v) < 0.05 && Math.abs(b[k] - v) < 0.05);
  for (const rings of polys) {
    for (const ring of rings) {
      const hole = ring !== rings[0] && fitted;
      const holeNormal = hole && signedArea(ring) > 0 ? -1 : 1;
      for (let r = 0; r < ring.length; r++) {
        const p = ring[r], q = ring[(r + 1) % ring.length];
        const len = Math.hypot(q[0] - p[0], q[1] - p[1]);
        if (len < 0.05 || cut(p, q)) continue;
        const ux = (q[0] - p[0]) / len, uy = (q[1] - p[1]) / len;
        const n = Math.ceil(len / 3);
        const cuts = landings?.length ? landingCuts(p, q, landings) : undefined;
        const at = cuts?.length ? [...cuts, ...Array.from({ length: n + 1 }, (_, i) => i / n)].sort((a, b) => a - b) : null;
        for (let s = 0; s < (at ? at.length - 1 : n); s++) {
          const start = at ? at[s] : s / n, stop = at ? at[s + 1] : (s + 1) / n;
          if (stop - start < 1e-6) continue;
          const a: Point2 = [p[0] + (q[0] - p[0]) * start, p[1] + (q[1] - p[1]) * start];
          const b: Point2 = [p[0] + (q[0] - p[0]) * stop, p[1] + (q[1] - p[1]) * stop];
          const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
          // A surveyed lightwell has a continuous rim even where the coarse
          // terrain beneath a corner rises close to the roof.
          if (hole) {
            const ox = uy * holeNormal, oy = -ux * holeNormal;
            if (hole(mx - .18 * ox, my - .18 * oy)) {
              wall(a, b, H(a[0], a[1]), H(b[0], b[1]), ox, oy);
              continue;
            }
          }
          // Which side is off the level; neither or both: not an open side.
          const left = onMask(mask, mx - uy * 0.8, my + ux * 0.8), right = onMask(mask, mx + uy * 0.8, my - ux * 0.8);
          if (left === right) continue;
          // Where the level runs at the height of the ground there's no side to see.
          if (Math.abs(H(mx, my) - T(mx, my)) < 1.2) {
            meet?.(a, b, H(a[0], a[1]), H(b[0], b[1]), left ? uy : -uy, left ? -ux : ux);
            continue;
          }
          wall(a, b, H(a[0], a[1]), H(b[0], b[1]), left ? uy : -uy, left ? -ux : ux);
        }
      }
    }
  }
}

function quads(facing = false) {
  const pos: number[] = [], nor: number[] = [], idx: number[] = [];
  return {
    pos, nor, idx,
    quad(a: number[], b: number[], c: number[], d: number[], n: number[]) {
      const i = pos.length / 3;
      pos.push(...a, ...b, ...c, ...d);
      for (let k = 0; k < 4; k++) nor.push(...n);
      // With `facing`, wound to face its normal: a double-sided material lights a back
      // face from behind, which reads as dark.
      const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [c[0] - a[0], c[1] - a[1], c[2] - a[2]];
      const f = (u[1] * v[2] - u[2] * v[1]) * n[0] + (u[2] * v[0] - u[0] * v[2]) * n[1] + (u[0] * v[1] - u[1] * v[0]) * n[2];
      if (facing && f < 0) idx.push(i, i + 2, i + 1, i, i + 3, i + 2);
      else idx.push(i, i + 1, i + 2, i, i + 2, i + 3);
    },
  };
}

// A surface (draped by finish) and walls in one geometry.
function joined(top: GroundGeometry, q: ReturnType<typeof quads>): GroundGeometry {
  const base = top.position.length / 3;
  return {
    position: new Float32Array([...top.position, ...q.pos]),
    normal: new Float32Array([...top.normal, ...q.nor]),
    index: new Uint32Array([...top.index, ...q.idx.map((i) => i + base)]),
  };
}

// Bridges whose parapet is a stone balustrade, by the name of the street over them:
// a rail on short balusters between pillars, each pillar with a stone ball on top. From
// above that's the rail with the pillars and balls along it, and a shadow with light
// through it.
const BALUSTRADES = new Set(['most Legií']);
const RAIL_W = 0.42, PLINTH = 0.2, RAIL = 0.8, BALUSTER = 0.3, PILLAR = 3.2, BALL = 0.21;

export function buriedEdge(a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number, ground: HeightAt) {
  return [0, .5, 1].every(t => {
    const x = a[0] + (b[0] - a[0]) * t, y = a[1] + (b[1] - a[1]) * t;
    const z = ha + (hb - ha) * t;
    return ground(x, y) >= z - .35 && ground(x + .4 * ox, y + .4 * oy) >= z - .35 &&
      ground(x + ox, y + oy) >= z - .45;
  });
}

// A bridge level as a solid slab: its surface, the edge below it and a parapet along
// every open side (a balustrade, with `stone`).
// (No parapet across a railway track, `tracks`: the line runs on off the deck's end onto
// its embankment or the next deck, and the outline's end is a side like any other. At
// Libeň every deck's end had a wall a metre high across its tracks. The deck's edge below
// its surface stays.)
function deckSlab(polys: Polygons, box: Bounds, mask: LevelMask, D: HeightAt, T: HeightAt, level: number, stone = false, surveyed?: DeckSurface,
  streets: { pts: Point2[]; width: number; landing?: boolean }[] = [], ends: DeckEnd[] = [], paths: Point2[][] = [], tracks: Point2[][] = [], boxes?: BoxPass[], ref = 0,
  seats?: GroundLevel['bearingSeats']): GroundLayer[] {
  const crossed = (a: Point2, b: Point2) => {
    const sx = b[0] - a[0], sy = b[1] - a[1], sl = Math.hypot(sx, sy);
    if (sl < 1e-6) return false;
    // The side's piece, RAIL_GAP longer either way; the track's, a metre (it may stop at the side).
    const g = RAIL_GAP / sl, ax = a[0] - sx * g, ay = a[1] - sy * g, px = sx * (1 + 2 * g), py = sy * (1 + 2 * g);
    for (const pts of tracks) {
      for (let i = 0; i < pts.length - 1; i++) {
        let [cx, cy] = pts[i]; let wx = pts[i + 1][0] - cx, wy = pts[i + 1][1] - cy; const wl = Math.hypot(wx, wy);
        if (wl < 1e-6) continue;
        cx -= wx / wl; cy -= wy / wl; wx *= 1 + 2 / wl; wy *= 1 + 2 / wl;
        const den = wx * py - wy * px;
        if (Math.abs(den) < 0.5 * (wl + 2) * sl * (1 + 2 * g)) continue;
        const t = ((ax - cx) * py - (ay - cy) * px) / den, u = ((ax - cx) * wy - (ay - cy) * wx) / den;
        if (t >= 0 && t <= 1 && u >= 0 && u <= 1) return true;
      }
    }
    return false;
  };
  const q = quads(true);
  // The wing wall can slope away before the end of a skewed span.
  // Carry the slab down to the actual coping inside their overlap.
  for (const seat of seats ?? []) {
    const sides = seat.map(([x, y, z]) => {
      const top = D(x, y) - .08;
      return { x, y, top, bottom: Math.min(top, z - ref - .12) };
    });
    for (let i = 0; i < sides.length; i++) {
      const a = sides[i], b = sides[(i + 1) % sides.length];
      const dx = b.x - a.x, dy = b.y - a.y, len = Math.hypot(dx, dy);
      if (len < 1e-4 || !Number.isFinite(a.top + b.top) || (a.bottom === a.top && b.bottom === b.top)) continue;
      q.quad([a.x, a.bottom, -a.y], [b.x, b.bottom, -b.y], [b.x, b.top, -b.y], [a.x, a.top, -a.y],
        [dy / len, 0, dx / len]);
    }
  }
  // Where the upper road sits on fill, its pavement is several metres
  // above the soffit. Close the passage at the surveyed abutments, not
  // at the kerbs of the much narrower carriageway.
  for (const { ends: mouths, roof } of surveyed?.abutments ?? []) {
    const at = (i: number, side: number, top: boolean) => {
      const [x, y, z] = mouths[i][side];
      return [x, (top ? roof[i] - END_FASCIA : z - .65) - ref, -y];
    };
    q.quad(at(0,0,true), at(0,1,true), at(1,1,true), at(1,0,true), [0,-1,0]);
    for (const side of [0,1]) {
      const [x, y] = mouths[0][side], [u, v] = mouths[1][side];
      const [a, b] = mouths[0][1-side];
      const dx = u-x, dy = v-y;
      const k = Math.sign((b-y)*dx - (a-x)*dy) / Math.hypot(dx,dy);
      q.quad(at(0,side,false), at(1,side,false), at(1,side,true), at(0,side,true), [-k*dy,0,-k*dx]);
      // Above the soffit the embankment rises to the original road.
      // Follow that profile behind the fascia, closing the two exposed
      // wedges without raising the ceiling of the passage.
      const count = Math.ceil(Math.hypot(dx, dy));
      const section = (i: number) => {
        const t = i/count, px = x+t*dx-.02*k*dy, py = y+t*dy+.02*k*dx;
        const bottom = roof[0]+t*(roof[1]-roof[0])-END_FASCIA-ref;
        const top = D(px,py);
        const h = Number.isFinite(top) ? Math.max(bottom, top-.25) : bottom;
        return [[px,bottom,-py], [px,h,-py]];
      };
      let prev = section(0);
      for (let i=1; i<=count; i++) {
        const next = section(i);
        q.quad(prev[0], next[0], next[1], prev[1], [k*dy,0,k*dx]);
        prev = next;
      }
    }
  }
  // Some deck outlines step inward at each rail track. Span the
  // retaining faces underneath so daylight cannot enter along the joint.
  for (const p of boxes ?? []) {
    if (p.deck !== level || !p.level) continue;
    const on = onPolygons(polys), count = Math.ceil(p.length * 4);
    const at = (s: number, side: number, z: number) =>
      [p.x + s * p.dx - side * p.half * p.dy, z, -p.y - s * p.dy - side * p.half * p.dx];
    for (let i = 0; i < count; i++) {
      const a = i * p.length / count, b = (i + 1) * p.length / count;
      const [x, , y] = at((a + b) / 2, 0, 0);
      if (!on(x, -y)) continue;
      const z = (s: number) => D(p.x + s * p.dx, p.y + s * p.dy) - END_FASCIA;
      const l = z(a), r = z(b);
      if (Number.isFinite(l + r)) q.quad(at(a, -1, l), at(a, 1, l), at(b, 1, r), at(b, -1, r), [0, -1, 0]);
    }
  }
  // Whether a side of the deck runs across a street or a tram track on it, which carries
  // on past it: the deck's end there, whatever the ground under it does. A low lip with
  // rails stood across Poděbradská's carriageways at its deck's end, over the terrain
  // model's hollow. (Across at any angle short of running along it: that deck crosses the
  // Rokytka at 45° to the street.)
  const across = (a: Point2, b: Point2) => {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1, ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len;
    const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
    return streets.some((e) => e.pts.some((p, i) => {
      const r = e.pts[i + 1];
      if (!r) return false;
      const d = Math.hypot(r[0] - p[0], r[1] - p[1]) || 1;
      return segDist(mx, my, p, r) < e.width / 2 && Math.abs((ux * (r[0] - p[0]) + uy * (r[1] - p[1])) / d) < 0.95;
    }));
  };
  // The face reaches down only to the ground just outside: where the street on the ground
  // runs level onto the deck, a face 0.6 m deep showed through the ground's hole for the
  // deck as a band across Poděbradská's carriageways.
  const below = (p: Point2, h: number, ox: number, oy: number) => {
    const t = T(p[0] + ox * END_OUT, p[1] + oy * END_OUT);
    return Number.isFinite(t) ? Math.min(h, Math.max(h - END_FASCIA, t - END_TUCK)) : h - END_FASCIA;
  };
  const levelOut = (a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number) =>
    [[a, ha], [b, hb], [[(a[0] + b[0]) / 2, (a[1] + b[1]) / 2] as Point2, (ha + hb) / 2]].every(([p, h]) => {
      const t = T((p as Point2)[0] + ox * END_OUT, (p as Point2)[1] + oy * END_OUT);
      return Number.isFinite(t) && Math.abs(t - (h as number)) < DECK_MATCH;
    });
  const backfill = surveyed?.backfill && onPolygons(surveyed.backfill);
  const end = (a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number) => {
    // Where the deck's surface comes down to the ground outside, there's no face: one a few
    // centimetres high stood above the road as a pale line.
    const ta = T(a[0] + ox * END_OUT, a[1] + oy * END_OUT), tb = T(b[0] + ox * END_OUT, b[1] + oy * END_OUT);
    const oa = endOffset(ta, ha), ob = endOffset(tb, hb);
    // Soil at the side of a span supports the verge. Lowering the asphalt
    // to it as at a bridge landing would fold the outer traffic lane.
    const onBank = backfill?.((a[0]+b[0])/2 + ox*END_OUT, (a[1]+b[1])/2 + oy*END_OUT);
    if (onBank) ends.push({ a, b, ox, oy, onBank });
    else if (oa !== 0 || ob !== 0 || (ta === ha && tb === hb)) {
      // Only these taper (deckMeet): at an end high over a cutting, the slab's top sank
      // towards it and the surface's float went (Strakonická).
      ends.push({ a, b, ox, oy });
      // But a curtain in the depth alone, from just under the surface down past the slab.
      // The ground's colours keep no depth, and its depth lies GROUND_DEPTH_DROP under it:
      // looking low across the road on the ground, or across the ground between the
      // carriageways, the eye went on under the deck's edge to the slab, sunk there, and it
      // showed as a band across Poděbradská.
      // Up to the deck's surface there, and seen only from outside (from the deck, the eye
      // looking out goes on to the ground past it, which a curtain above that hid). In
      // pieces, each under the surface less the kerb's drop there: one straight across
      // stood above the road by its kerb, and the sky showed through. Where the ground
      // outside is lower than the deck, none: the deck's edge shows there.
      const len = Math.hypot(b[0] - a[0], b[1] - a[1]), n = Math.max(1, Math.ceil(len / CURTAIN_STEP));
      const at = (u: number) => {
        const p: Point2 = [a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u], h = D(p[0], p[1]);
        const t = T(p[0] + ox * END_OUT, p[1] + oy * END_OUT), o = endHeight(T, D, p[0], p[1], ox, oy);
        const top = h + o - CURTAIN_TOP;
        const low = Math.min(top - 0.01, (groundHeight ? groundHeight(p[0], p[1]) : h - DECK_END_SINK) - CURTAIN_UNDER);
        return { p, top, low, flush: o !== 0 || t === h };
      };
      for (let i = 0; i < n; i++) {
        const s0 = at(i / n), s1 = at((i + 1) / n);
        if (s0.flush && s1.flush) curtain.quad([s0.p[0], s0.low, -s0.p[1]], [s1.p[0], s1.low, -s1.p[1]], [s1.p[0], s1.top, -s1.p[1]], [s0.p[0], s0.top, -s0.p[1]], [ox, 0, -oy]);
      }
      return;
    }
    const la = below(a, ha, ox, oy), lb = below(b, hb, ox, oy);
    if (ha - la > 0.005 || hb - lb > 0.005) q.quad([a[0], la, -a[1]], [b[0], lb, -b[1]], [b[0], hb, -b[1]], [a[0], ha, -a[1]], [ox, 0, -oy]);
  };
  const steel = quads(true), curtain = quads(true);
  const fitted = surveyed && onPolygons([...surveyed.road, ...surveyed.pavement, ...(surveyed.ballast ?? []), ...(surveyed.grass ?? [])]);
  // Steel tubes over a low lip around the opening between the carriageways.
  function edgeRail(a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number) {
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len;
    const at = (s: number, d: number, h: number) => [a[0]+s*ux-d*ox, ha+(hb-ha)*s/len+h, -a[1]-s*uy+d*oy];
    function bar(s0: number, s1: number, z0: number, z1: number, width: number) {
      const u = .12, v = u + width, out = [ox,0,-oy], inn = [-ox,0,oy];
      steel.quad(at(s0,u,z0),at(s1,u,z0),at(s1,u,z1),at(s0,u,z1),out);
      steel.quad(at(s1,v,z0),at(s0,v,z0),at(s0,v,z1),at(s1,v,z1),inn);
      steel.quad(at(s0,u,z1),at(s1,u,z1),at(s1,v,z1),at(s0,v,z1),[0,1,0]);
      steel.quad(at(s0,v,z0),at(s1,v,z0),at(s1,u,z0),at(s0,u,z0),[0,-1,0]);
      steel.quad(at(s0,u,z0),at(s0,v,z0),at(s0,v,z1),at(s0,u,z1),[-ux,0,uy]);
      steel.quad(at(s1,v,z0),at(s1,u,z0),at(s1,u,z1),at(s1,v,z1),[ux,0,-uy]);
    }
    bar(0,len,.50,.55,.055);
    bar(0,len,.97,1.03,.065);
    bar(0,Math.min(.065,len),.10,1.02,.065);
  }
  let run = 0; // how far along the parapet, for the pillars
  openSides(polys, box, mask, D, T, (a, b, ha, hb, ox, oy) => {
    const out = [ox, 0, -oy], inn = [-ox, 0, oy];
    if (tracks.length && crossed(a, b)) {
      q.quad([a[0], ha - FASCIA, -a[1]], [b[0], hb - FASCIA, -b[1]], [b[0], hb, -b[1]], [a[0], ha, -a[1]], out);
      return;
    }
    // (And a side of a deck with its street's own surfaces where the ground just outside
    // is level with it: the street runs on onto the ground there, between its carriageways
    // and tracks too.)
    if (across(a, b) || ((surveyed || streets.length && !stone) && levelOut(a, b, ha, hb, ox, oy))) return end(a, b, ha, hb, ox, oy);
    if (!stone) {
      // (Or a little further in: IPR's outline reaches a metre or two past the verges on it.)
      const mx = (a[0]+b[0])/2, my = (a[1]+b[1])/2;
      const besidePath = paths.some(line => line.some((p,i) => {
        const r = line[i+1];
        if (!r || segDist(mx,my,p,r) > 3.6) return false;
        const dx = r[0]-p[0], dy = r[1]-p[1];
        return Math.abs(dx*ox+dy*oy) < .45*Math.hypot(dx,dy);
      }));
      const rail = besidePath || (streets.length > 0 && !stone) || [.18, 1.5, 3].some((d) => fitted?.((a[0]+b[0])/2-d*ox, (a[1]+b[1])/2-d*oy));
      const cap = rail ? .16 : PARAPET;
      const ia = [a[0] - ox * PARAPET_W, a[1] - oy * PARAPET_W], ib = [b[0] - ox * PARAPET_W, b[1] - oy * PARAPET_W];
      q.quad([a[0], ha - FASCIA, -a[1]], [b[0], hb - FASCIA, -b[1]], [b[0], hb + cap, -b[1]], [a[0], ha + cap, -a[1]], out);
      q.quad([ib[0], hb, -ib[1]], [ia[0], ha, -ia[1]], [ia[0], ha + cap, -ia[1]], [ib[0], hb + cap, -ib[1]], inn);
      q.quad([a[0], ha + cap, -a[1]], [b[0], hb + cap, -b[1]], [ib[0], hb + cap, -ib[1]], [ia[0], ha + cap, -ia[1]], [0, 1, 0]);
      if (rail) edgeRail(a,b,ha,hb,ox,oy);
      return;
    }
    q.quad([a[0], ha - FASCIA, -a[1]], [b[0], hb - FASCIA, -b[1]], [b[0], hb, -b[1]], [a[0], ha, -a[1]], out);
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]), ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len;
    // A point `s` along the side and `c` in from its edge, `z` above the deck there.
    const at = (s: number, c: number, z: number) => [a[0] + ux * s - ox * c, ha + ((hb - ha) * s) / len + z, -(a[1] + uy * s - oy * c)];
    const block = (s0: number, s1: number, c0: number, c1: number, z0: number, z1: number) => {
      q.quad(at(s0, c0, z1), at(s1, c0, z1), at(s1, c1, z1), at(s0, c1, z1), [0, 1, 0]);
      q.quad(at(s0, c0, z0), at(s1, c0, z0), at(s1, c0, z1), at(s0, c0, z1), out);
      q.quad(at(s1, c1, z0), at(s0, c1, z0), at(s0, c1, z1), at(s1, c1, z1), inn);
      q.quad(at(s1, c0, z0), at(s1, c1, z0), at(s1, c1, z1), at(s1, c0, z1), [ux, 0, -uy]);
      q.quad(at(s0, c1, z0), at(s0, c0, z0), at(s0, c0, z1), at(s0, c1, z1), [-ux, 0, uy]);
    };
    block(0, len, 0, RAIL_W, 0, PLINTH);
    block(0, len, 0, RAIL_W, RAIL, RAIL + 0.16);
    for (let s = BALUSTER / 2; s < len; s += BALUSTER) block(s - 0.07, s + 0.07, 0.13, RAIL_W - 0.13, PLINTH, RAIL);
    for (let k = Math.ceil(run / PILLAR); k * PILLAR < run + len; k++) {
      const s = k * PILLAR - run, top = RAIL + 0.28;
      block(s - 0.26, s + 0.26, -0.04, RAIL_W + 0.04, 0, top);
      // The ball, on a short neck.
      const [cx, cy, cz] = at(s, RAIL_W / 2, top + 0.06 + BALL);
      block(s - 0.08, s + 0.08, RAIL_W / 2 - 0.08, RAIL_W / 2 + 0.08, top, top + 0.08);
      const ring = (i: number, j: number) => {
        const th = (Math.PI * j) / 4, ph = (Math.PI * 2 * i) / 8;
        const n = [Math.sin(th) * Math.cos(ph), Math.cos(th), Math.sin(th) * Math.sin(ph)];
        return { p: [cx + n[0] * BALL, cy + n[1] * BALL, cz + n[2] * BALL], n };
      };
      for (let i = 0; i < 8; i++) for (let j = 0; j < 4; j++) {
        const p = [ring(i, j), ring(i + 1, j), ring(i + 1, j + 1), ring(i, j + 1)];
        const m = ring(i + 0.5, j + 0.5).n;
        q.quad(p[3].p, p[2].p, p[1].p, p[0].p, m);
      }
    }
    run += len;
  }, fitted, (a, b, ha, hb, ox, oy) => {
    // A mapped road also needs the flush taper and depth curtain where
    // it runs off a slab without surveyed paving.
    if (surveyed || across(a, b)) return end(a, b, ha, hb, ox, oy);
    // Ground writes depth below the visible surface. A buried vertical
    // face would otherwise show as a grey bar across a flush approach.
    // Keep it where the bank drops away and the underside is exposed.
    if (buriedEdge(a, b, ha, hb, ox, oy, T)) return;
    // At the west end of Palackého most the bank drops six metres.
    // Without this face, the river shows through the gap.
    q.quad([a[0], ha - END_FASCIA, -a[1]], [b[0], hb - END_FASCIA, -b[1]], [b[0], hb, -b[1]], [a[0], ha, -a[1]], [ox, 0, -oy]);
  }, streets.filter(e => e.landing));
  const top = polygons(polys), geometry = joined(top, q);
  const layers: GroundLayer[] = geometry.index.length ? [{ order: -600, geometry, color: COLORS.slab, pattern: 'concrete', blend: null, slab: true, level,
    parapetStart: stone ? undefined : top.position.length / 3 }] : [];
  if (curtain.idx.length) layers.push({ order: -600, geometry: joined(polygons([]), curtain), color: COLORS.slab, pattern: 'flat', blend: null, depthOnly: true, level });
  if (steel.idx.length) layers.push({ order: -600, geometry: joined(polygons([]),steel), color: '#81908b', pattern: 'flat', blend: null, slab: true, level });
  return layers;
}

// What's drawn on a bridge level, over its slab: its surface, tram tracks and the
// bridges' road paint. Zebra crossings stay on the ground: they're far more often
// under a flyover than on a bridge. A deck that carries a street is paved, as the
// pavements are, from parapet to parapet, with the carriageway over it between granite
// kerbs (the survey has no pavements on the bridges); one that carries none stays plain,
// or with a railway on it (a railway bridge), ballast with the track on it.
// `roads`: a car road runs on this deck in another tile (TileStructure.roads), so a piece of it
// with none of its streets in this tile is paved like the rest (a corner of the tram ramp up to
// Barrandov, beside K Barrandovu on the same level, was dark asphalt between paved tiles).
// How much of a piece of a deck's outline `covered` takes, sampled a metre apart.
function coveredShare(piece: Polygons[number], covered: (x: number, y: number) => boolean) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of piece[0]) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  const inside = onPolygons([piece]);
  let n = 0, on = 0;
  for (let x = x0 + 0.5; x < x1; x++) for (let y = y0 + 0.5; y < y1; y++) {
    if (!inside(x, y)) continue;
    n++;
    if (covered(x, y)) on++;
  }
  return n ? on / n : 0;
}
export function deckLayers(polys: Polygons, trams: Point2[][], edges: GroundRoadEdge[], level: number, railway: Point2[][] = [],
  surveyed?: DeckSurface, roads = false, railJoints?: Map<string, number>, grade?: RailGrade, bounds?: Bounds,
  replaced?: [string, string][]): GroundLayer[] {
  const out: GroundLayer[] = [];
  let order = -599;
  // `exact`: cut to the deck's outline already, so drawn without the level's mask, whose
  // half-metre cells stopped them up to half a metre short of it: the slab's pale top
  // showed in a band across Poděbradská at the deck's end.
  const add = (geometry: GroundGeometry, color: string, pattern = 'flat', topOnly = false, exact = false) => {
    const o = order++;
    if (geometry.index.length) out.push({ order: o, geometry, color, pattern, blend: null, deck: true, level,
      ...(topOnly ? { topOnly } : {}), ...(exact ? { exact } : {}) });
  };
  const continuation = surveyed?.continuation;
  const through = (e: GroundRoadEdge) => continuation && e.u === continuation[0] && e.v === continuation[1];
  const fork = (!surveyed || continuation || surveyed.paint) && !trams.length && edges.some(e => e.hw.endsWith('_link'))
    ? deckForks(edges,onPolygons(polys)) : undefined;
  if (fork) edges = fork.edges;
  const streets = edges.filter((e) => e.pts.length > 1);
  // Under a deck with its street's own surfaces the paving fills only the pieces of the
  // outline they leave bare (maps built before they covered all of it), a little lower:
  // reaching a few centimetres past their road at the deck's end, it showed as a pale
  // line across Poděbradská, and triangulated differently, it came through their road.
  const base = (color: string, pattern: string) => {
    const at = groundHeight;
    const covered = surveyed && onPolygons([...surveyed.road, ...surveyed.pavement, ...(surveyed.ballast ?? []), ...(surveyed.grass ?? [])]);
    const bare = covered ? polys.filter((piece) => coveredShare(piece, covered) < DECK_COVERED) : polys;
    if (surveyed && at) groundHeight = (x: number, y: number) => at(x, y) - DECK_BASE;
    try { add(polygons(bare), color, pattern, false, !!surveyed); } finally { groundHeight = at; }
  };
  if (streets.length) {
    const divided = streets.some(e => e.divided);
    base(divided ? COLORS.asphalt : COLORS.pavement, 'asphalt');
    const onSlab = onPolygons(polys);
    const sides = streets.map((e) => deckSides(e, trams, onSlab));
    // A divided slab already carries asphalt across its whole width.
    // Avoid overlapping differently triangulated strips at its ends.
    if (!divided && (!surveyed?.paint || continuation)) streets.forEach((e, k) => {
      if (through(e)) return;
      // A straight ribbon has a simple footprint. Clip it against the
      // actual slab so a partial mask cell cannot expose the pale base.
      if (!surveyed && e.pts.length === 2) {
        const right = offsetBy(e.pts, sides[k].map(s => s[0]));
        const left = offsetBy(e.pts, sides[k].map(s => -s[1]));
        const [[x,y],[u,v]] = e.pts, len = Math.hypot(u-x,v-y) || 1;
        for (const pair of [right,left]) for (const i of [0,1]) {
          const along = (i ? .7 : -.7)/len;
          pair[i][0] += (u-x)*along;
          pair[i][1] += (v-y)*along;
        }
        const road = intersection(polys, [[...right, ...left.reverse()]]);
        add(polygons(road.map(p => p.map(r => r.slice(0,-1))) as Polygons), COLORS.asphalt, 'asphalt', false, true);
      } else add(ribbon(e.pts, sides[k]), COLORS.asphalt, 'asphalt');
    });
    for (const strip of fork?.asphalt ?? []) {
      const g = quads(true);
      for (let i=2;i<strip.length;i+=2) {
        const point = (j:number) => [strip[j][0],0,-strip[j][1]];
        g.quad(point(i-2),point(i-1),point(i+1),point(i),[0,1,0]);
      }
      add(finish(g.pos,g.idx),COLORS.asphalt,'asphalt');
    }
    // The kerbs, but not where they'd lie on another street's carriageway: a slip road
    // drawn over the motorway it joins (at Řepy) put its kerbs across the lanes.
    if (!divided && (!surveyed?.paint || continuation)) add(kerbRibbon(streets.flatMap((e, k) => through(e) || fork?.changed.has(e) ? [] : [offsetBy(e.pts, sides[k].map((s) => s[0])), offsetBy(e.pts, sides[k].map((s) => -s[1]))]
      .flatMap((line) => offOtherRoads(line, e, streets))), 0.25), COLORS.kerb, 'graniteKerb');
  } else if (roads) base(COLORS.pavement, 'asphalt');
  else if (railway.length) add(polygons(polys), COLORS.ballast, 'gravel', true);
  else add(polygons(polys), COLORS.bridge, 'asphalt');
  // Finish the surveyed span right up to its approaches before painting its lanes.
  if (surveyed) {
    add(polygons(surveyed.grass ?? []), COLORS.park, 'lawn', false, true);
    const bed = surveyed.ballast ?? [];
    add(polygons([...bed, ...ballastJoints(bed, trams)]), COLORS.ballast, 'gravel', false, true);
    add(polygons(surveyed.pavement), COLORS.pavement, 'asphalt', false, true);
    add(polygons(surveyed.road), COLORS.asphalt, 'asphalt', false, true);
  }
  add(tramRails(trams), COLORS.steel, 'groovedRail', false, !!surveyed?.ballast?.length);
  // A skew abutment meets one rail before the other. The track is
  // already cut to the joint. Mask only the ballast or a half-metre mask
  // cell can punch a gap in one head or cut a sleeper in half.
  if (railway.length) railwayLayers(railway, (g, color, pattern) =>
    add(g, color, pattern, pattern === 'gravel', pattern !== 'gravel'), undefined, railJoints, grade, level);
  if (fork?.bars.length) add(strips(fork.bars,.38,null,true),COLORS.paint,'paint');
  if (surveyed?.paint) {
    if (paintRoads && bounds) {
      const worn = streetWear(edges.map(e => ({ ...e, bridge: false })), bounds, true);
      const geometry = finish(worn.pos, worn.idx, worn.alpha);
      if (geometry.index.length) out.push({ order: order++, geometry, shade: WEAR_SHADE, deck: true, level });
    }
    if (paintRoads) add(strips(surveyed.paint, .13, null, true), COLORS.paint, 'paint', false, true);
    // A tile groups disconnected spans by level. The fitted stripes on
    // one span must not turn off automatic markings on another.
    if (!continuation && !replaced?.length) return out;
    edges = edges.filter(e => !through(e) && !replaced?.some(([u,v]) => u === e.u && v === e.v));
  }
  const { dashed, solid } = roadPaint(edges.map(e => e.divided ? {...e,level} : e), trams);
  add(strips(dashed, 0.13, [3, 6], true), COLORS.paint, 'paint');
  add(strips(solid, 0.13, null, true), COLORS.paint, 'paint');
  return out;
}

// The railway's tracks in a tile (OSM's `railway=rail`, out of tunnels).
const railLines = (d: GroundTileData) => d.rails.filter((r) => r.kind === 'rail' && r.pts.length > 1).map((r) => r.pts);

// A railway climbs gently, so where the ground under a track falls well below the
// grade it runs at, the track is on a bridge (over a street, mostly) that the map
// doesn't have: the terrain model is bare earth, and OSM often maps the street as the
// tunnel instead (Sulická under the tracks by Praha-Krč). As the trains' track does
// (RailProfile in metro.ts), the track's height there is the highest the ground round
// it allows, climbing no steeper than RAIL_GRADE: those stretches, with their heights,
// are `carried`; the rest lies on the ground.
// A stretch is carried where the track is RAIL_LIFT over the ground, and on either way from
// there to where it has come down within RAIL_EASE of it, where it ends on the ground: it
// started 1.2 m up, a step at each end (scripts/check-rails.mjs, 717 of them in praha in
// December 2026). And the tile's pieces of track are joined end to end first: one OSM way
// ending in the middle of a lift left the next one to start on the ground.
// With the railway beyond the tile's edge (`reach`, GroundTileData.railReach), a track is worked
// out over it too, and only the tile's own stretch laid: each tile saw only its own, and two
// tiles laid one track differently where they meet (117 steps in praha). A bridge's end lifts
// the track no further than RAIL_ANCHOR (the railway beyond the edge reaches that far).
const RAIL_GRADE = 0.035, RAIL_REACH = 60, RAIL_SAMPLE = 2, RAIL_LIFT = 1.2, RAIL_EASE = 0.15, RAIL_ANCHOR = 400, RAIL_FADE = 0.1;
interface CarriedRail { pts: Point2[]; h: number[] }
export interface RailReach { pts: [number, number, number][]; deck?: boolean }
// `deckAt`: a bridge deck's height where a track runs onto one (NaN elsewhere). A track's end
// there is that high, and the carried stretch runs onto the deck at its height (81 steps
// between a carried stretch and a deck in praha).
export function carriedRails(lines: Point2[][], height: ((x: number, y: number) => number) | null, deckAt?: (x: number, y: number, dx: number, dy: number) => number,
  reach: RailReach[] = []) {
  if (!height) return { onGround: lines, carried: [] as CarriedRail[] };
  const onGround: Point2[][] = [], carried: CarriedRail[] = [];
  const beyond = (p: Point2) => reach.find((r) => Math.hypot(r.pts[0][0] - p[0], r.pts[0][1] - p[1]) < 0.05);
  const work = (line: Point2[], at0?: number, at1?: number) => {
    const own = easeRailJog([...along(line, RAIL_SAMPLE), line[line.length - 1]]);
    const before = beyond(line[0]), after = beyond(line[line.length - 1]);
    const pre = before ? before.pts.slice(1).reverse() : [], post = after ? after.pts.slice(1) : [];
    const all: Point2[] = [...pre.map(([x, y]): Point2 => [x, y]), ...own, ...post.map(([x, y]): Point2 => [x, y])];
    const i0 = pre.length, i1 = pre.length + own.length - 1, m = all.length;
    const d = [0];
    for (let i = 1; i < m; i++) d.push(d[i - 1] + Math.hypot(all[i][0] - all[i - 1][0], all[i][1] - all[i - 1][1]));
    // (Inside the tile its own ground; beyond its edge what the map gives.)
    const z = [...pre.map((p) => p[2]), ...own.map(([x, y]) => height(x, y)), ...post.map((p) => p[2])];
    const top = z.map(() => -Infinity), from = [...z], anchored = new Set<number>();
    // (A deck's height at a track's end only if the track runs along it: not a viaduct crossing over.)
    const endDeck = (k: number, o: number) => deckAt?.(all[k][0], all[k][1], all[k][0] - all[o][0], all[k][1] - all[o][1]) ?? NaN;
    const startDeck = !before && m > 1 ? endDeck(0, 1) : NaN;
    const finishDeck = !after && m > 1 ? endDeck(m - 1, m - 2) : NaN;
    if (before?.deck) anchored.add(0);
    else if (startDeck - z[0] > RAIL_EASE) { from[0] = startDeck; anchored.add(0); }
    if (after?.deck) anchored.add(m - 1);
    else if (finishDeck - z[m - 1] > RAIL_EASE) { from[m - 1] = finishDeck; anchored.add(m - 1); }
    // (At a switch, as high as the highest track that meets it there: see below.)
    for (const [i, h] of [[i0, at0], [i1, at1]] as [number, number | undefined][]) {
      if (h !== undefined && h - z[i] > RAIL_EASE && h > from[i]) { from[i] = h; anchored.add(i); }
    }
    for (let i = 0; i < m; i++) {
      for (let j = i; j >= 0 && d[i] - d[j] <= RAIL_REACH; j--) top[i] = Math.max(top[i], from[j] - RAIL_GRADE * (d[i] - d[j]));
      for (let j = i + 1; j < m && d[j] - d[i] <= RAIL_REACH; j++) top[i] = Math.max(top[i], from[j] - RAIL_GRADE * (d[j] - d[i]));
    }
    // (A deck's height falls away at the grade within RAIL_REACH and at RAIL_FADE past it, not
    // cut off there: a deck 10 m up left a step of several metres along the track 60 m out. And
    // not as far as the grade alone would take it: a bridge's end hundreds of metres off lifted
    // one branch of a switch by the main station 8 m, and not the other.)
    for (const k of anchored) for (let i = 0; i < m; i++) {
      const far = Math.abs(d[i] - d[k]);
      if (far <= RAIL_ANCHOR) top[i] = Math.max(top[i], from[k] - RAIL_GRADE * Math.min(far, RAIL_REACH) - RAIL_FADE * Math.max(0, far - RAIL_REACH));
    }
    // A neighbouring crest can otherwise hold the approach in the air
    // above the slab. Ease down to the deck without burying the sleepers.
    for (const k of [0, m-1]) {
      if (m < 2 || (k ? after : before)) continue;
      const deck = endDeck(k, k ? m-2 : 1);
      if (!Number.isFinite(deck) || top[k] <= deck || deck < z[k] - .45) continue;
      const excess = top[k] - Math.max(deck,z[k]);
      const reach = Math.min(RAIL_REACH, d[m-1]);
      if (!reach) continue;
      for (let i = 0; i < m; i++) {
        const f = Math.max(0, 1 - Math.abs(d[i]-d[k])/reach);
        top[i] = Math.max(z[i], top[i] - excess*f*f*(3-2*f));
      }
    }
    // When a crest drops out of the 60 m window, ease back to the
    // terrain rather than dropping the carried track in a single step.
    // Keep switch and tile endpoints fixed.
    const easedRun = new Set<number>();
    for (const dir of [1,-1]) {
      const stop = dir > 0 ? i1 : i0;
      for (let j = (dir > 0 ? i0 : i1)+dir; (stop-j)*dir > 0; j += dir) {
        const eased = top[j-dir]-RAIL_FADE*Math.abs(d[j]-d[j-dir]);
        const room = top[stop]+RAIL_FADE*Math.abs(d[stop]-d[j]);
        if (Math.min(eased,room)>top[j]) { top[j] = Math.min(eased,room); easedRun.add(j); }
      }
    }
    // A short bed between decks is sampled every 2 m locally and 4 m beyond
    // the tile edge. One side can miss a shallow dip next to the abutment.
    // Where the bed meets the local deck flush and both grades reach the
    // middle, follow the grade across the seam even for a shallow dip.
    const betweenDecks = d[m - 1] <= 2 * RAIL_REACH &&
      ((before?.deck && (after?.deck || Math.abs(finishDeck - z[m - 1]) <= RAIL_EASE)) ||
       (after?.deck && Math.abs(startDeck - z[0]) <= RAIL_EASE));
    const lift = betweenDecks ? RAIL_EASE : RAIL_LIFT;
    const upAll = top.map((t, i) => t - z[i] > lift || anchored.has(i)), liftedAll = [...upAll];
    for (let i = 0; i < m; i++) {
      if (!upAll[i]) continue;
      for (let j = i - 1; j >= 0 && !liftedAll[j] && top[j] - z[j] > (easedRun.has(j) ? .03 : RAIL_EASE); j--) liftedAll[j] = true;
      for (let j = i + 1; j < m && !upAll[j] && top[j] - z[j] > (easedRun.has(j) ? .03 : RAIL_EASE); j++) liftedAll[j] = true;
    }
    return { own, i0, i1, z, top, liftedAll };
  };
  // Each track worked out on its own; then at a switch, where three or more meet, the lower
  // ones again, from the highest one's height there: one branch of a switch by the main
  // station was carried 8 m up and the other lay on the ground.
  const joined = joinLines(lines), key = railKey;
  let profiles = joined.map((line) => work(line));
  const meet = new Map<string, { count: number; high: number }>();
  joined.forEach((line, k) => {
    const p = profiles[k];
    for (const [end, i] of [[line[0], p.i0], [line[line.length - 1], p.i1]] as [Point2, number][]) {
      const h = p.liftedAll[i] ? p.top[i] : p.z[i], at = meet.get(key(end));
      if (at) { at.count++; at.high = Math.max(at.high, h); } else meet.set(key(end), { count: 1, high: h });
    }
  });
  const switchAt = (p: Point2) => { const at = meet.get(key(p)); return at && at.count >= 3 ? at.high : undefined; };
  profiles = joined.map((line, k) => {
    const a = switchAt(line[0]), b = switchAt(line[line.length - 1]);
    return a === undefined && b === undefined ? profiles[k] : work(line, a, b);
  });
  for (const { own, i0, i1, z, top, liftedAll } of profiles) {
    // Only the tile's own stretch is laid; where it's carried at the tile's edge, at the height
    // worked out over the railway beyond (as the tile next door has it).
    const pts = own, n = own.length, lifted = liftedAll.slice(i0, i1 + 1);
    const zs = z.slice(i0, i1 + 1), tops = top.slice(i0, i1 + 1);
    // Each stretch shares its end points with its neighbours, so the track has no gap: a
    // carried one takes in the ground sample either side, at the ground's height.
    let start = 0;
    for (let i = 1; i <= n; i++) {
      if (i < n && lifted[i] === lifted[start]) continue;
      if (lifted[start]) {
        const a = Math.max(0, start - 1), b = Math.min(i, n - 1), h = tops.slice(a, b + 1);
        if (a < start) h[0] = zs[a];
        if (b === i) h[h.length - 1] = zs[b];
        if (b > a) carried.push({ pts: pts.slice(a, b + 1), h });
      } else {
        const stretch = pts.slice(start, i < n ? i : n);
        if (stretch.length > 1) onGround.push(stretch);
      }
      start = i;
    }
  }
  return { onGround, carried };
}

// A tile's pieces of track joined end to end where two (and only two) of them meet.
function joinLines(input: Point2[][]): Point2[][] {
  const key = (p: Point2) => `${Math.round(p[0] * 100)},${Math.round(p[1] * 100)}`;
  // An OSM way can continue through the toe of a turnout. Split at
  // explicit shared vertices before fitting the three grades together.
  // Never infer a switch just because two segments cross in plan.
  const tips = new Set(input.flatMap(l => [key(l[0]), key(l[l.length-1])]));
  const lines: Point2[][] = [];
  for (const pts of input) {
    let start = 0;
    for (let i=1; i<pts.length-1; i++) {
      if (!tips.has(key(pts[i]))) continue;
      lines.push(pts.slice(start,i+1));
      start = i;
    }
    lines.push(start ? pts.slice(start) : pts);
  }
  const ends = new Map<string, number[]>();
  lines.forEach((l, i) => {
    for (const p of [l[0], l[l.length - 1]]) {
      const k = key(p), list = ends.get(k);
      if (list) list.push(i); else ends.set(k, [i]);
    }
  });
  const used = new Set<number>(), out: Point2[][] = [];
  const next = (p: Point2) => {
    const list = ends.get(key(p));
    if (!list || list.length !== 2 || list[0] === list[1]) return -1;
    const o = used.has(list[0]) ? list[1] : list[0];
    return used.has(o) ? -1 : o;
  };
  lines.forEach((first, i) => {
    if (used.has(i)) return;
    used.add(i);
    let line = [...first];
    for (let o = next(line[line.length - 1]); o >= 0; o = next(line[line.length - 1])) {
      used.add(o);
      const l = lines[o], forward = key(l[0]) === key(line[line.length - 1]);
      line = [...line, ...(forward ? l : [...l].reverse()).slice(1)];
    }
    for (let o = next(line[0]); o >= 0; o = next(line[0])) {
      used.add(o);
      const l = lines[o], backward = key(l[l.length - 1]) === key(line[0]);
      line = [...(backward ? l : [...l].reverse()).slice(0, -1), ...line];
    }
    out.push(line);
  });
  return out;
}

// Carried track (carriedRails) at its own heights: a concrete deck 4.4 m wide with its
// edge a metre down each side, and the ballast, sleepers and rails on it, as on the
// ground. Built with its heights, not draped over the ground under it.
function liftedRailway(carried: CarriedRail[], add: (g: GroundGeometry, color: string, pattern?: string) => void) {
  const deck = quads(true), ballast = quads(true);
  const UP = [0, 1, 0];
  const at = (p: Point2, nx: number, ny: number, off: number, h: number) => [p[0] + nx * off, h, -(p[1] + ny * off)];
  for (const { pts, h } of carried) {
    for (let i = 0; i < pts.length - 1; i++) {
      const a = pts[i], b = pts[i + 1], len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (len < 1e-6) continue;
      const ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len, nx = -uy, ny = ux;
      const ribbon = (q: ReturnType<typeof quads>, w: number, off: number, lift: number) =>
        q.quad(at(a, nx, ny, off - w / 2, h[i] + lift), at(a, nx, ny, off + w / 2, h[i] + lift), at(b, nx, ny, off + w / 2, h[i + 1] + lift), at(b, nx, ny, off - w / 2, h[i + 1] + lift), UP);
      ribbon(deck, 4.4, 0, -0.35);
      for (const side of [-1, 1]) {
        const o = side * 2.2, n = [nx * side, 0, -ny * side];
        deck.quad(at(a, nx, ny, o, h[i] - 0.35), at(b, nx, ny, o, h[i + 1] - 0.35), at(b, nx, ny, o, h[i + 1] - 1.4), at(a, nx, ny, o, h[i] - 1.4), n);
      }
      ribbon(ballast, 3.2, 0, 0);
    }
  }
  add(quadMesh(deck), '#8f8a82', 'concrete');
  add(quadMesh(ballast), '#5d5750', 'gravel');
  railwayLayers(carried.map(r => r.pts), add, carried);
}

// A paired bed is flat across both tracks. Build the sleeper faces and
// rail webs from that centre height, with flush panels through the street.
// `ballast`: its own strip of ballast under it (not where it lies in a tram's bed).
function formedRailway(lines: Point2[][], read: HeightAt, roads: GroundRoadEdge[],
  add: (g: GroundGeometry, color: string, pattern?: string) => void, ballast = true) {
  const ties = quads(true), steel = quads(true), heads = quads(true), panels = quads(true);
  const up = [0,1,0];
  const streets = roads.filter(e => !e.bridge && !e.tunnel && !e.level);
  for (const pts of lines) {
    let next = SLEEPERS / 2;
    for (let i=1;i<pts.length;i++) {
      const [x,y] = pts[i-1], [u,v] = pts[i], len = Math.hypot(u-x,v-y);
      if (len < .001) continue;
      const dx = (u-x)/len, dy = (v-y)/len;
      const h = read(x,y), grade = (read(u,v)-h)/len;
      const at = (s: number,t: number,z: number) => [x+dx*s-dy*t,h+grade*s+z,-y-dy*s-dx*t];
      const strip = (q: ReturnType<typeof quads>, a: number,b: number,l: number,r: number,z: number) =>
        q.quad(at(a,l,z),at(a,r,z),at(b,r,z),at(b,l,z),up);
      for (const t of [-RAIL_OFFSET,RAIL_OFFSET]) {
        strip(steel,-.01,len+.01,t-.08,t+.08,.047);
        for (const side of [-1,1]) {
          const o = t + side*RAIL_HEAD/2;
          steel.quad(at(0,o,0),at(len,o,0),at(len,o,.125),at(0,o,.125),[-dy*side,0,-dx*side]);
        }
        strip(heads,-.01,len+.01,t-RAIL_HEAD/2,t+RAIL_HEAD/2,.125);
      }
      for (;next<len;next+=SLEEPERS) {
        const a = next-.13, b = next+.13;
        const crossing = streets.some(e => e.pts.some((q,j) => j &&
          segDist(x+dx*next,y+dy*next,e.pts[j-1],q) < e.width/2+.24));
        if (crossing) {
          const l = next-SLEEPERS/2, r = next+SLEEPERS/2;
          for (const [low,high] of [[-1.6,-.81],[-.65,.65],[.81,1.6]])
            strip(panels,l,r,low,high,.095);
          continue;
        }
        strip(ties,a,b,-1.25,1.25,.04);
        for (const side of [-1,1]) {
          const s = side<0 ? a : b;
          ties.quad(at(s,-1.25,-.035),at(s,1.25,-.035),at(s,1.25,.04),at(s,-1.25,.04),[dx*side,0,-dy*side]);
          strip(steel,a+.02,b-.02,side*RAIL_OFFSET-.16,side*RAIL_OFFSET+.16,.055);
        }
      }
      next -= len;
    }
  }
  add(strips(ballast ? lines : [],RAIL_BED),'#56534f','gravel');
  add(joined(polygons([]),ties),'#837d76','concrete');
  add(joined(polygons([]),steel),'#493e38');
  add(joined(polygons([]),panels),'#494746','asphalt');
  add(joined(polygons([]),heads),'#aaa9a4','railHead');
}

const railKey = ([x,y]: Point2) => Math.round(x*100) + ',' + Math.round(y*100);
type RailwayAdd = (g: GroundGeometry, color: string, pattern?: string, raised?: boolean) => void;

function quadMesh(q: ReturnType<typeof quads>): GroundGeometry {
  return { position: new Float32Array(q.pos), normal: new Float32Array(q.nor), index: new Uint32Array(q.idx) };
}

// Sample one height per section. Both heads and the whole sleeper stay level
// even when the ballast shoulder runs out onto an embankment.
function railwayLayers(lines: Point2[][], add: RailwayAdd, carried?: CarriedRail[], joints?: Map<string, number>, grade?: RailGrade, level = 0, timbers?: ReturnType<typeof crossoverTimbers>) {
  const ties = quads(true), steel = quads(true), heads = quads(true), bed = quads(true);
  const up = [0,1,0];
  // Ground profiles are already sampled. Deck and tunnel ways can run
  // tens of metres between vertices, spanning a change of grade.
  const layout = trackLayout(carried ? lines : lines.map(pts =>
    pts.some(([x,y],i) => i && Math.hypot(x-pts[i-1][0],y-pts[i-1][1]) > RAIL_SAMPLE+.001)
      ? [...along(pts,RAIL_SAMPLE),pts[pts.length-1]] : pts));
  const heights = new Map<Point2, number>();
  for (const {pts,h} of carried ?? []) pts.forEach((p,i) => heights.set(p,h[i]));
  const height = (p: Point2) => heights.get(p) ?? groundHeight?.(...p) ?? 0;
  const at = (p: Point2, n: Point2, offset: number, z: number) =>
    [p[0]+n[0]*offset, z, -p[1]-n[1]*offset];
  function sleeper(x: number, y: number, h: number, ux: number, uy: number, span: number[]) {
    const corner = (s: number, o: number, lift: number) => [x+ux*s-uy*o, h+lift, -y-uy*s-ux*o];
    const [lo,hi] = span;
    ties.quad(corner(-.13,lo,.06),corner(-.13,hi,.06),corner(.13,hi,.06),corner(.13,lo,.06),up);
    for (const side of [-1,1]) {
      const s = .13*side;
      ties.quad(corner(s,lo,-.02),corner(s,hi,-.02),corner(s,hi,.06),corner(s,lo,.06),[ux*side,0,-uy*side]);
    }
  }
  for (const path of layout.paths) {
    const { pts, distance, normals, ends } = path;
    const raw = pts.map(height);
    const z = grade ? pts.map(([x,y],i) => grade(level,x,y,raw[i])) : raw;
    // Ease out the deck surface lift at a shared rail joint. Apply the
    // same grade to both heads and the sleepers, even on a skew slab.
    if (joints?.size) {
      const last = pts.length-1, span = Math.min(4,path.length);
      const correction = (i: number) => endOffset(joints.get(railKey(pts[i])) ?? NaN, z[i]);
      const start = correction(0), end = correction(last);
      for (let i=0; i<=last; i++) z[i] += start*Math.max(0,1-distance[i]/span)
        + end*Math.max(0,1-(path.length-distance[i])/span);
    }
    // 1435 mm between the inner faces. Taper the blades into the stock rails.
    const width = (s: number) => .0375 * Math.max(.12, Math.min(1,
      ends[0].branch ? s/6 : 1, ends[1].branch ? (path.length-s)/6 : 1));
    let next = .4;
    for (let i=1; i<pts.length; i++) {
      const a = pts[i-1], b = pts[i], len = distance[i]-distance[i-1];
      const ux = (b[0]-a[0])/len, uy = (b[1]-a[1])/len;
      const A = (o: number, h: number) => at(a,normals[i-1],o,z[i-1]+h);
      const B = (o: number, h: number) => at(b,normals[i],o,z[i]+h);
      // Fill the raised bed down to the original surface. Carried
      // track already has a separate structure at its corrected height.
      if (grade && (z[i-1]-raw[i-1]>.02 || z[i]-raw[i]>.02)) {
        const w = RAIL_BED/2;
        bed.quad(A(-w,0),A(w,0),B(w,0),B(-w,0),up);
        for (const side of [-1,1]) {
          const o = w*side;
          bed.quad(A(o,raw[i-1]-z[i-1]-.1),A(o,0),B(o,0),B(o,raw[i]-z[i]-.1),[-uy*side,0,-ux*side]);
        }
      }
      for (const r of [-.755,.755]) {
        const wa = width(distance[i-1]), wb = width(distance[i]);
        heads.quad(A(r-wa,RAIL_TOP), A(r+wa,RAIL_TOP), B(r+wb,RAIL_TOP), B(r-wb,RAIL_TOP), up);
        for (const side of [-1,1]) {
          const oa = r+side*wa, ob = r+side*wb;
          steel.quad(A(oa,.045), A(oa,RAIL_TOP), B(ob,RAIL_TOP), B(ob,.045), [-uy*side,0,-ux*side]);
        }
      }
      timbers?.segment(a, b, z[i-1], z[i]);
      for (; next < distance[i]; next += SLEEPERS) {
        const d = next-distance[i-1], x = a[0]+ux*d, y = a[1]+uy*d;
        if (timbers?.covers([x, y])) continue;
        const span = tieSpan(path,next,x,y,-uy,ux);
        if (!span) continue;
        const h = z[i-1]+(z[i]-z[i-1])*d/len;
        sleeper(x, y, h, ux, uy, span);
      }
    }
  }
  if (timbers) for (const { centre: [x, y], half, z } of timbers.spans())
    sleeper(x, y, z, timbers.dx, timbers.dy, [-half, half]);
  if (!carried) add(strips(lines, RAIL_BED), '#5d5750', 'gravel');
  if (!carried) add(quadMesh(bed), '#5d5750', 'gravel', true);
  add(quadMesh(ties), '#918577');
  if (layout.guards.length && !carried) {
    const guards = strips(layout.guards,.075);
    for (let i=1; i<guards.position.length; i+=3) guards.position[i] += RAIL_TOP-.015;
    add(joined(guards,steel), '#695447');
  } else add(quadMesh(steel), '#695447');
  add(quadMesh(heads), '#c4beb1', 'railHead');
}

function platformLayers(data: Platforms, add: RailwayAdd) {
  const raised = (mesh: GroundGeometry, extra = 0) => {
    for (let i=1; i<mesh.position.length; i+=3) mesh.position[i] += PLATFORM + extra;
    return mesh;
  };
  const walls = quads(true);
  for (const line of data.edges) {
    const pts = [...along(line,2),line[line.length-1]];
    for (let i=1; i<pts.length; i++) {
      const [x,y] = pts[i-1], [u,v] = pts[i], len = Math.hypot(u-x,v-y);
      if (!len) continue;
      const a = groundHeight?.(x,y) ?? 0, b = groundHeight?.(u,v) ?? 0;
      walls.quad([x,a-.15,-y],[u,b-.15,-v],[u,b+PLATFORM,-v],[x,a+PLATFORM,-y],[(v-y)/len,0,(u-x)/len]);
    }
  }
  add(quadMesh(walls), '#736d64');
  add(raised(polygons(data.tops)), '#b5ada0', 'slabs');
  add(raised(strips(data.edges,.24),.012), '#dfd9c9', 'concrete');
  add(raised(strips(data.warning,.18),.018), '#f4c54b', 'tactileStuds');
}

// Tram beds without a height sampler keep the same five batches as formedRailway.
function tramSleeperLayers(lines: Point2[][], add: (g: GroundGeometry, color: string, pattern?: string) => void) {
  const sleepers: Point2[][] = [];
  for (const line of lines) {
    let next = 0.4;
    for (let i = 1; i < line.length; i++) {
      const [x, y] = line[i - 1], [bx, by] = line[i];
      const len = Math.hypot(bx - x, by - y);
      if (len < 1e-6) continue;
      const ux = (bx - x) / len, uy = (by - y) / len;
      for (; next < len; next += SLEEPERS) {
        const cx = x + ux * next, cy = y + uy * next;
        sleepers.push([[cx - uy * 1.2, cy + ux * 1.2], [cx + uy * 1.2, cy - ux * 1.2]]);
      }
      next -= len;
    }
  }
  add(strips([], RAIL_BED), '#5d5750', 'gravel');
  add(strips(sleepers, 0.26), '#81796f', 'concrete');
  add(strips([], 1), '#493e38');
  add(strips([], 1), '#494746', 'asphalt');
  // (The rails' own pattern: snow never lies on their heads.)
  add(strips(lines.flatMap(pts => [offsetLine(pts, RAIL_OFFSET), offsetLine(pts, -RAIL_OFFSET)]), RAIL_HEAD), '#aaa9a4', 'railHead');
}

// The ballast of the trams' own beds: what pipeline/tram_beds.py found in the photographs,
// or on a map from before it, every bed.
function trackBallast(R: Record<string, Polygons | undefined>): Polygons {
  return [...(R.bed_gravel ?? R.trambed ?? []), ...(R.raised_gravel ?? [])];
}

// The lines cut where they go in and out of a shape: [the pieces on it, the pieces off it].
// (Judged every STEP metres or so: the rails are laid as ribbons, and a bed's end a few
// decimetres off doesn't show.)
function splitLines(lines: Point2[][], on: (x: number, y: number) => boolean, STEP = 0.5): [Point2[][], Point2[][]] {
  const inside: Point2[][] = [], outside: Point2[][] = [];
  for (const pts of lines) {
    let cur: Point2[] = [pts[0]], state: boolean | null = null;
    for (let i = 1; i < pts.length; i++) {
      const [x, y] = pts[i - 1], [u, v] = pts[i], n = Math.max(1, Math.ceil(Math.hypot(u - x, v - y) / STEP));
      for (let k = 1; k <= n; k++) {
        const s = on(x + (u - x) * (k - .5) / n, y + (v - y) * (k - .5) / n);
        if (state !== null && s !== state) {
          // (Cut at the start of the step that changed.)
          const cutAt: Point2 = [x + (u - x) * (k - 1) / n, y + (v - y) * (k - 1) / n];
          const last = cur[cur.length - 1];
          if (last[0] !== cutAt[0] || last[1] !== cutAt[1]) cur.push(cutAt);
          if (cur.length > 1) (state ? inside : outside).push(cur);
          cur = [cutAt];
        }
        state = s;
      }
      cur.push(pts[i]);
    }
    if (cur.length > 1) (state ? inside : outside).push(cur);
  }
  return [inside, outside];
}

// A bed's edges that get a granite kerb: not along the tile's border, nor across its tracks
// where the bed ends at a junction or a stop.
function bedEdges(beds: Polygons, cut: (a: Point2, b: Point2) => boolean, trams: Point2[][]): Point2[][] {
  const lines: Point2[][] = [];
  for (const rings of beds) for (const ring of rings) {
    let cur: Point2[] = [];
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i], b = ring[(i + 1) % ring.length];
      const across = trams.some((pts) => pts.some((p, k) => k > 0 && segCross(a, b, pts[k - 1], p)));
      if (cut(a, b) || across || (a[0] === b[0] && a[1] === b[1])) { if (cur.length > 1) lines.push(cur); cur = []; continue; }
      if (!cur.length) cur.push(a);
      cur.push(b);
    }
    if (cur.length > 1) lines.push(cur);
  }
  return lines;
}

// How far a street on a bridge reaches to its [right, left] kerb at each point of its
// line. Where the pipeline gives its kerbs at its two ends (`deck`: as wide as the street
// on the ground it carries on from there), it goes over from one end's to the other's,
// so it meets that street with no deck showing between (the D0 at Řepy was 10.75 m wide
// on its bridge and 14 m on the ground). Otherwise half its carriageway each side.
export function deckSides(e: GroundRoadEdge, trams: Point2[][], onSlab: (x: number, y: number) => boolean): [number, number][] {
  if (e.deckWidths) return e.deckWidths.map(w => [w/2,w/2]);
  const half = carriageway(e, trams) / 2;
  // On divided bridges a single through lane can share the asphalt
  // with a turning lane. The network width counts through lanes only.
  // Use surveyed kerbs when both fit on the slab, preserving the
  // explicit taper where a deck borrows its width from the approaches.
  if (!e.deck && e.oneway && (e.hw === 'trunk' || e.hw === 'motorway') && e.kerb && !trams.length) {
    const [right, left] = e.kerb;
    if (right && left && right + left <= 1.65 * e.width && Math.min(right,left) >= half * .65)
      return e.pts.map(() => [right, left]);
  }
  if (!e.deck && e.oneway && e.lanes === 1 && e.kerb && !trams.length) {
    const [right, left] = e.kerb;
    if (right && left && Math.min(right, left) >= half && right + left <= 2 * e.width) {
      const fits = (d: number) => {
        const points = along(offsetBy(e.pts, e.pts.map(() => d)));
        return points.length > 2 && points.slice(1).every(([x, y]) => onSlab(x, y));
      };
      if (fits(right) && fits(-left)) return e.pts.map(() => [right, left]);
    }
  }
  if (!e.deck || half > e.width / 2) return e.pts.map(() => [half, half]);
  const [[ax, ay, ar, al], [bx, by, br, bl]] = e.deck;
  const dx = bx - ax, dy = by - ay, d2 = dx * dx + dy * dy || 1;
  return e.pts.map(([x, y]) => {
    const t = Math.min(1, Math.max(0, ((x - ax) * dx + (y - ay) * dy) / d2));
    return [ar + (br - ar) * t, al + (bl - al) * t];
  });
}

// A line `d[i]` to the right of each point of `pts` (to the left where negative).
function offsetBy(pts: Point2[], d: number[]): Point2[] {
  return pts.map((p, i) => {
    const a = pts[Math.max(0, i - 1)], b = pts[Math.min(pts.length - 1, i + 1)];
    const len = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    return [p[0] + ((b[1] - a[1]) / len) * d[i], p[1] - ((b[0] - a[0]) / len) * d[i]];
  });
}

// A strip along `pts` out to `sides[i]` = [right, left] at each point.
function ribbon(pts: Point2[], sides: [number, number][]): GroundGeometry {
  const r = offsetBy(pts, sides.map((s) => s[0])), l = offsetBy(pts, sides.map((s) => -s[1]));
  const pos: number[] = [], idx: number[] = [];
  for (let i = 0; i < pts.length; i++) pos.push(r[i][0], 0, -r[i][1], l[i][0], 0, -l[i][1]);
  for (let i = 0; i < pts.length - 1; i++) idx.push(2 * i, 2 * i + 1, 2 * i + 3, 2 * i, 2 * i + 3, 2 * i + 2);
  return finish(pos, idx);
}

// How wide a street on a bridge is from kerb to kerb: as the map has it, or wider where
// tram tracks run along it, to take them and a lane beside them (the map's width leaves
// the tracks out: 7 m on most Legií, kerb to kerb 10 m).
function carriageway(e: GroundRoadEdge, trams: Point2[][]) {
  let off = -1;
  for (let i = 0; i < e.pts.length - 1; i++) {
    const [ax, ay] = e.pts[i], [bx, by] = e.pts[i + 1], len = Math.hypot(bx - ax, by - ay);
    if (len < 0.1) continue;
    const ux = (bx - ax) / len, uy = (by - ay) / len;
    for (const line of trams) for (const [x, y] of line) {
      const along = (x - ax) * ux + (y - ay) * uy, across = Math.abs((x - ax) * uy - (y - ay) * ux);
      if (along >= 0 && along <= len && across < 4) off = Math.max(off, across);
    }
  }
  return off < 0 ? e.width : Math.max(e.width, 2 * (off + 0.75 + 2.6));
}

// The mesh's bank can rise across one rail at a portal. Bring the open
// street and the floor to the same height across the gauge, leaving the
// upper road alone. A track cut by the tile boundary is not a portal.
export function tramPortalHeights(tracks: { level: number; pts: Point2[] }[], box: Bounds, levels: GroundLevel[], ground: HeightAt) {
  const beds = tracks.map(({ level, pts }) => {
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
    return { pts, floor: levels.find(l => l.level === level)?.height,
      x0: Math.min(...xs) - 3, x1: Math.max(...xs) + 3, y0: Math.min(...ys) - 3, y1: Math.max(...ys) + 3 };
  });
  const tips = tracks.flatMap(({ level, pts }) => {
    const floor = levels.find(l => l.level === level)?.height;
    if (!floor || pts.length < 2) return [];
    return [pts[0], pts[pts.length - 1]].flatMap(([x, y]) => {
      if (Math.min(x - box[0], box[2] - x, y - box[1], box[3] - y) < .05) return [];
      const h = ground(x, y);
      return Math.abs(h - floor(x, y)) < 1 ? [{ x, y, h, level }] : [];
    });
  });
  return (base: HeightAt, level = 0): HeightAt => {
    const ends = tips.filter(t => !level || level === t.level);
    if (!ends.length && (level || !beds.length)) return base;
    return (x, y, side) => {
      let h = base(x, y, side);
      // A low mound under a viaduct can bury one groove before the face.
      // Settle only the shallow approach on the bore, leaving its roof intact.
      if (!level) for (const { pts, floor, x0, x1, y0, y1 } of beds) {
        if (!floor || x < x0 || y < y0 || x > x1 || y > y1) continue;
        const z = floor(x, y);
        if (!(Math.abs(h - z) < 1.8)) continue;
        let d = 3;
        for (let i = 1; i < pts.length; i++) d = Math.min(d, segDist(x, y, pts[i - 1], pts[i]));
        h += (z - h) * Math.min(1, (3 - d) / 1.5);
      }
      let total = 0, sum = 0, strength = 0;
      for (const p of ends) {
        if (Math.abs(x - p.x) >= 6 || Math.abs(y - p.y) >= 6) continue;
        const w = Math.min(1, (6 - Math.hypot(x - p.x, y - p.y)) / 3.5);
        if (w <= 0 || Math.abs(h - p.h) > 2) continue;
        total += w;
        sum += w * p.h;
        strength = Math.max(strength, w);
      }
      return total ? h + (sum / total - h) * strength : h;
    };
  };
}

// A fitted cutting can be narrower than the tunnel mask. Carry its
// visible side walls up to the soffit on both approaches, including
// the backs of the terrain steps seen from an oblique entry.
function walkReturns(p: BoxPass, ref: number): GroundLayer {
  const walls = quads(true), uv: number[] = [];
  const top = p.top-ref-END_FASCIA;
  for (const side of [-1,1]) {
    const off = side*(p.half-.02);
    const at = (s: number, h: number) => [p.x+s*p.dx-off*p.dy,h,-p.y-s*p.dy-off*p.dx];
    const bottom = Math.min(...p.profile)-ref-.15;
    walls.quad(at(0,bottom),at(p.length,bottom),at(p.length,top),at(0,top),[side*p.dy,0,side*p.dx]);
    uv.push(0,0,p.length/5,0,p.length/5,(top-bottom)/3,0,(top-bottom)/3);
  }
  return { order: -698, geometry: { ...joined(polygons([]), walls), uv: new Float32Array(uv) },
    color: COLORS.retainingWall, pattern: 'concrete', blend: null, wall: true, tunnel: true, walkLining: true, level: p.level };
}

function pedestrianCover(out: GroundLayer[], polys: Polygons, T: HeightAt, offset = .22) {
  // The coarse depth grid stores the lowest return in a cell. On a
  // shallow subway it can expose the wall tops through the street.
  // Follow the fitted surface over just the bore in the overhead pass.
  const saved = groundHeight, spacing = groundMax;
  try {
    groundHeight = (x, y) => T(x, y) - offset;
    groundMax = .6;
    out.push({ order: -800, geometry: polygons(polys), depthOnly: true, aboveOnly: true });
  } finally { groundHeight = saved; groundMax = spacing; }
}

// A short, straight pedestrian bore can have both portals in one terrain
// triangle. Cut the approaches even from outside, keeping the road overhead.
// Use the same sections for the cut, floor and lining so the seams stay shut.
export function walkBoreProfile(rings: Point2[][], walks: TunnelWay[], traffic: Point2[][], level: number, box: Bounds, H: HeightAt, T: HeightAt) {
  if (rings.length !== 1 || rings[0].length !== 4) return false;
  const ring = rings[0];
  if (ring.some(([x, y]) => Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < .1)) return false;
  const distance = (a: Point2, b: Point2) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const [a, b, c, d] = distance(ring[0], ring[1]) > distance(ring[1], ring[2]) ? ring : ring.slice(1).concat([ring[0]]);
  const length = distance(a, b), width = distance(a, d);
  if (width < 1 || width > 8 || length < 2 * width || length > 64 || Math.abs(distance(c, d) - length) > .1 ||
    Math.abs(distance(b, c) - width) > .1 || Math.abs(distance(a, c) - distance(b, d)) > .1) return false;
  const inside = onPolygons([rings]);
  if (!walks.some(e => e.level === level && e.pts.length > 1 && e.pts.every(p => inside(...p)))) return false;
  if (traffic.some(line => line.some((p, i) => inside(...p) ||
    (i && ring.some((q, j) => segCross(line[i - 1], p, q, ring[(j + 1) % 4])))))) return false;
  const dx = (b[0] - a[0]) / length, dy = (b[1] - a[1]) / length;
  const n = Math.ceil(length);
  const sections = Array.from({ length: n + 1 }, (_, i) => {
    const at = (u: number): Point2 => [a[0] + (b[0] - a[0]) * i / n + (d[0] - a[0]) * u, a[1] + (b[1] - a[1]) * i / n + (d[1] - a[1]) * u];
    const mid = at(.5), h = H(...mid), ground = T(...mid);
    return { at, h, ground, covered: ground - h >= 2.7 };
  });
  const start = sections.findIndex(s => s.covered), end = n - sections.slice().reverse().findIndex(s => s.covered);
  if (start < 1 || end >= n || end - start < 3 || sections.slice(start, end + 1).some(s => !s.covered) ||
    sections.some(s => !Number.isFinite(s.h + s.ground)) || [sections[0], sections[n]].some(s => Math.abs(s.ground - s.h) > 1)) return false;
  return { a, d, dx, dy, length, width, n, sections, start, end };
}

export function walkBore(rings: Point2[][], walks: TunnelWay[], traffic: Point2[][], level: number, box: Bounds, H: HeightAt, T: HeightAt,
  openings: ReturnType<typeof tunnelPrisms>, upper: GroundLayer[], roads?: Polygons) {
  const profile = walkBoreProfile(rings, walks, traffic, level, box, H, T);
  if (!profile) return false;
  const { a, d, dx, dy, length, width, n, sections } = profile;
  let { start, end } = profile;
  // A road can run obliquely over the last shallow metres of a subway.
  // Stop the open cut outside the carriageway wherever the measured
  // cover still allows a walkable opening. Keep both approaches open.
  if (roads?.length) {
    const asphalt = onPolygons(roads);
    const crosses = (i: number) => [0, .25, .5, .75, 1].some(u => asphalt(...sections[i].at(u)));
    const shallow = (i: number) => sections[i].ground - sections[i].h >= 2.1;
    while (start > 1 && shallow(start - 1) && (crosses(start) || crosses(start - 1))) start--;
    while (end < n - 1 && shallow(end + 1) && (crosses(end) || crosses(end + 1))) end++;
  }
  // The corner of a skew road can extend into a section whose centre
  // is already open. Keep that strip's upper surface and trim the
  // parapet below it. An at-grade path across the ramp is not a roof.
  const margins = new Map<number, Polygons>();
  const asphalt = roads?.length ? intersection([rings], roads) : [];
  if (asphalt.length) for (let i = 0; i < n; i++) {
    if (i >= start && i < end) continue;
    const p = sections[i], q = sections[i+1];
    const over = intersection([[[p.at(0), p.at(1), q.at(1), q.at(0)]]], asphalt);
    if (over.some(poly => poly[0].some(xy => T(...xy) - H(...xy) >= 2.05))) margins.set(i, over);
  }
  const wall = (i: number, side: number) => {
    const { at, h } = sections[i];
    const cap = margins.has(i) || margins.has(i-1) ? -.3 : .25;
    return Math.max(h + .15, T(...at(side)) + cap);
  };
  const floor = quads(true), walls = quads(true);
  for (const k of [0, n]) sections[k].h = sections[k].ground;
  const vertex = (i: number, u: number, h: number) => {
    const [x, y] = sections[i].at(u + (.5 - u) * .3 / width);
    return [x, h, -y];
  };
  // Keep the soffit below the road, including the depth offset used by
  // the terrain. Shorten the projecting header if the landing rises into it.
  const lip = (i: number) => Math.min(...(margins.get(i) ?? []).flat(2).map(p => T(...p)));
  const entry = lip(start - 1), exit = lip(end);
  const slab = (i: number) => {
    const { h, ground } = sections[i];
    const above = i === start ? entry : i === end ? exit : Infinity;
    return Math.max(h + 2.05, Math.min(h + 2.8, ground - .46, above - .46));
  };
  const canopy = (i: number) => slab(Math.max(start, Math.min(end, i)));
  let front = Math.max(1, start - 2), back = Math.min(n - 1, end + 2);
  while (front < start && canopy(front) - sections[front].h < 2.05) front++;
  while (back > end && canopy(back) - sections[back].h < 2.05) back--;
  // The portal carries a low parapet above the slab. Its returns also
  // cover the exposed sides of the bank where the road crosses obliquely.
  const lowFront = start < profile.start || margins.has(start - 1);
  const lowBack = end > profile.end || margins.has(end);
  const rim = (i: number) => canopy(i) + (i <= start && lowFront || i >= end && lowBack ? .05 : 1.15);
  for (let i = 0; i < n; i++) {
    const p = sections[i], q = sections[i + 1];
    const outside = (j: number, u: number, h: number) => {
      const [x, y] = sections[j].at(u);
      return [x, h, -y];
    };
    for (const side of [0, 1]) {
      const t = side ? 1 : -1;
      const cap = (j: number) => j >= front && j <= back ? rim(j) : wall(j, side);
      if (i === 0 || i + 1 === n) {
        const j = i === 0 ? 0 : n, normal = j ? 1 : -1;
        const low = sections[j].h - 1;
        walls.quad(outside(j, side + t * .04, low), vertex(j, side, low),
          vertex(j, side, cap(j)), outside(j, side + t * .04, cap(j)), [normal * dx, 0, -normal * dy]);
      }
      if (i < start || i >= end) {
        walls.quad(outside(i, side + t * .04, cap(i)), vertex(i, side, cap(i)), vertex(i + 1, side, cap(i + 1)), outside(i + 1, side + t * .04, cap(i + 1)), [0, 1, 0]);
        walls.quad(outside(i, side + t * .04, cap(i)), outside(i + 1, side + t * .04, cap(i + 1)), outside(i + 1, side + t * .04, q.h - .15), outside(i, side + t * .04, p.h - .15), [t * dy, 0, t * dx]);
        // The curb-side cap can run below the adjoining bank. Face
        // the exposed cut up to the ground along its actual boundary.
        if (margins.size) {
          const crest = (j: number) => Math.max(cap(j), T(...sections[j].at(side)) + .05);
          const lo = cap(i), hi = cap(i + 1);
          if (crest(i) > lo || crest(i + 1) > hi) walls.quad(
            outside(i, side, lo - .05), outside(i + 1, side, hi - .05),
            outside(i + 1, side, crest(i + 1)), outside(i, side, crest(i)), [-t * dy, 0, -t * dx]);
        }
      }
    }
    // Clear the whole open ramp, then only the space beneath the
    // road. Include the 30 cm terrain depth offset in the cut.
    const shape = [[[p.at(0), p.at(1), q.at(1), q.at(0)]]];
    const along = (x: number, y: number) => ((x - a[0]) * dx + (y - a[1]) * dy) * n / length - i;
    if (margins.has(i)) {
      // Clear to head height above the slope, leaving the skew road
      // intact even where the open ramp continues beside its edge.
      const base = (x: number, y: number) => p.h + (q.h - p.h) * along(x, y);
      openings.push(...tunnelPrisms(shape, base, -5, 1.9));
      // Outside the actual road there is no roof. Clear the rest
      // of the bank instead of leaving a floating strip of lawn.
      openings.push(...tunnelPrisms(difference(shape, roads!), base, 1.89, 6));
    } else {
      const ceiling = (x: number, y: number) => canopy(i) + (canopy(i + 1) - canopy(i)) * along(x, y);
      const shallow = i < profile.start || i >= profile.end || i === start && lowFront || i === end-1 && lowBack;
      openings.push(...tunnelPrisms(shape, ceiling, -5, i < start || i >= end ? 3 : shallow ? .01 : .33));
    }
    floor.quad(vertex(i, 0, p.h), vertex(i, 1, p.h), vertex(i + 1, 1, q.h), vertex(i + 1, 0, q.h), [0, 1, 0]);
    for (const side of [0, 1]) {
      const top = (k: number) => k >= front && k <= back ? (k === front || k === back ? rim(k) : canopy(k) + .04) : wall(k, side);
      const sign = side ? -1 : 1;
      walls.quad(vertex(i, side, p.h - .08), vertex(i + 1, side, q.h - .08), vertex(i + 1, side, top(i + 1)), vertex(i, side, top(i)),
        [sign * (d[0] - a[0]) / width, 0, -sign * (d[1] - a[1]) / width]);
    }
    if (i >= front && i < back) {
      walls.quad(vertex(i, 0, canopy(i)), vertex(i, 1, canopy(i)), vertex(i + 1, 1, canopy(i + 1)), vertex(i + 1, 0, canopy(i + 1)), [0, -1, 0]);
      if (i < start || i >= end) {
        const h = rim(i);
        walls.quad(vertex(i, 0, h), vertex(i, 1, h), vertex(i + 1, 1, h), vertex(i + 1, 0, h), [0, 1, 0]);
        for (const side of [0, 1]) {
          const sign = side ? 1 : -1;
          walls.quad(vertex(i, side, canopy(i)), vertex(i + 1, side, canopy(i)), vertex(i + 1, side, h), vertex(i, side, h),
            [sign * (d[0] - a[0]) / width, 0, -sign * (d[1] - a[1]) / width]);
        }
      }
    }
  }
  for (const i of [front, back]) {
    const sign = i === front ? -1 : 1, h = canopy(i);
    walls.quad(vertex(i, 0, h), vertex(i, 1, h), vertex(i, 1, rim(i)), vertex(i, 0, rim(i)), [sign * dx, 0, -sign * dy]);
  }
  for (const i of [start, end]) {
    const sign = i === start ? 1 : -1;
    walls.quad(vertex(i, 0, slab(i)), vertex(i, 1, slab(i)), vertex(i, 1, rim(i)), vertex(i, 0, rim(i)), [sign * dx, 0, -sign * dy]);
    // Close the vertical face left by an open approach below a skew
    // road. Match the upper terrain across the width of the doorway.
    if (i === start ? lowFront : lowBack) {
      // Extend the header to the bank, beyond the inset lining.
      const face = (u: number, h: number) => {
        const [x, y] = sections[i].at(u);
        return [x, h, -y];
      };
      const top = (u: number) => Math.max(rim(i), T(...sections[i].at(u)) + .05);
      for (let j = 0; j < 12; j++) {
        const l = j / 12, r = (j + 1) / 12;
        if (top(l) > rim(i) || top(r) > rim(i)) walls.quad(
          face(l, rim(i)), face(r, rim(i)), face(r, top(r)), face(l, top(l)),
          [-sign * dx, 0, sign * dy]);
      }
    }
  }
  // Close the small vertical offset between pavement and floor across the lip.
  for (const i of [0, n]) {
    const sign = i ? -1 : 1;
    const h = sections[i].h;
    for (let j = 0; j < 12; j++) {
      const l = j / 12, r = (j + 1) / 12;
      const lip = (u: number) => Math.max(h, T(...sections[i].at(u))) + .02;
      walls.quad(vertex(i, l, h - 1), vertex(i, r, h - 1), vertex(i, r, lip(r)), vertex(i, l, lip(l)), [sign * dx, 0, -sign * dy]);
    }
  }
  upper.push({ order: -699, geometry: joined(polygons([]), floor), color: COLORS.tunnel, pattern: 'concrete', blend: null, tunnel: true, walkLining: true, level });
  const uv = [];
  for (let i = 0; i < walls.pos.length; i += 3) {
    const [x, h, z] = walls.pos.slice(i, i + 3);
    const cross = Math.abs(walls.nor[i] * dx - walls.nor[i + 2] * dy) > .5;
    const along = (x - a[0]) * dx - (z + a[1]) * dy, across = (x - a[0]) * dy + (z + a[1]) * dx;
    uv.push((cross ? across : along) / 5, (walls.nor[i + 1] ? across : h) / 3);
  }
  upper.push({ order: -698, geometry: { ...joined(polygons([]), walls), uv: new Float32Array(uv) }, color: COLORS.retainingWall, pattern: 'concrete', blend: null, wall: true, tunnel: true, walkLining: true, level });
  // The shallow slab has less than the usual 22 cm between the lining
  // and asphalt. Keep the extra depth surface just under that asphalt.
  const offset = margins.size ? .08 : .22;
  pedestrianCover(upper, [[[sections[start].at(0), sections[start].at(1), sections[end].at(1), sections[end].at(0)]]], T, offset);
  if (margins.size) pedestrianCover(upper, [...margins.values()].flat(), T, offset);
  return true;
}

type TunnelCap = NonNullable<import('./terrain-banks.ts').TerrainFit['tunnelCaps']>[number];

// Signed distances along the covered road, measured from its headwall.
function capStrip({ start, end, half }: TunnelCap, from: number, to?: number): Point2[][] {
  const length = Math.hypot(end[0]-start[0], end[1]-start[1]);
  const dx = (end[0]-start[0])/length, dy = (end[1]-start[1])/length;
  const corner = (d: number, u: number): Point2 =>
    [start[0]+d*dx+u*dy, start[1]+d*dy-u*dx];
  return [[corner(from,-half), corner(from,half), corner(to ?? length,half), corner(to ?? length,-half)]];
}

// A tunnel level: its floor, the walls along it and its road paint.
// `shared`: where another tunnel level runs at this one's height, with no wall between.
const SHARED_BORE = 1.5; // m
const SHARED_REACH = 1; // m
// `railway`: a railway tunnel's tracks on this level (pipeline/rail_tunnels.py): ballast on
// its floor, the track on it (`laid`: as it is drawn, underCover's `drawn`).
function tunnelLayers(polys: Polygons, box: Bounds, mask: LevelMask, H: HeightAt, T: HeightAt, edges: GroundRoadEdge[], level: number,
  shared?: (x: number, y: number) => boolean, railway: Point2[][] = [], laid: Point2[][] = railway, grade?: RailGrade, trams: Point2[][] = [], fittedTram = false, footways: Point2[][] = [], caps?: TunnelCap[]): GroundLayer[] {
  const out: GroundLayer[] = [];
  const add = (order: number, geometry: GroundGeometry, color: string, pattern = 'flat') => {
    if (geometry.index.length) out.push({ order, geometry, color, pattern, blend: null, tunnel: true, level });
  };
  const floor = polygons(polys);
  const rails = railway.length > 0 && !edges.some((e) => e.pts.length > 1);
  if (caps?.length && !rails) {
    // The tunnel slab starts before the wall. Keep the exposed part
    // in the approach asphalt and start the dark floor under the roof.
    const apron = caps.map(cap => capStrip(cap, -3, .1));
    add(-700, polygons(intersection(polys, apron)), COLORS.asphalt, 'asphalt');
    add(-700, polygons(difference(polys, apron)), COLORS.tunnel, 'asphalt');
  } else add(-700, floor, rails ? COLORS.ballast : COLORS.tunnel, rails ? 'gravel' : 'asphalt');
  // A tram underpass often has a retaining wall on the centre of one
  // track in the terrain, and open air at the outside wall. Carry cover
  // across both tracks so the lining can't end between them.
  const covered = trams.flatMap(pts => along(pts, 1)).filter(([x, y]) => T(x, y) - H(x, y) > 3);
  const besideTrack = (x: number, y: number) => trams.some(pts => pts.some((a, i) =>
    i > 0 && segDist(x, y, pts[i - 1], a) < 3));
  const cover: HeightAt = covered.length ? (x, y) => {
    const h = T(x, y);
    if (!besideTrack(x, y)) return h;
    const floor = H(x, y);
    if (covered.some(([u, v]) => (x - u) ** 2 + (y - v) ** 2 < 30)) return Math.max(h, floor + 4.8);
    return h;
  } : T;
  const pedestrian = !!footways.length && !edges.length && !trams.length && !railway.length;
  if (pedestrian) pedestrianCover(out, polys, T);
  const shell = tunnelInterior(polys, floor, [...edges.map(e => e.pts), ...trams, ...footways],
    box, cover, H, shared, railway, pedestrian, caps);
  for (const [geometry, finish] of [[shell.roof, 'soffit'], [shell.walls, 'wall']] as const) {
    if (geometry.index.length) out.push({ order: -695, geometry, tunnel: true, level, tunnelFinish: finish });
  }
  const q = quads();
  // A wall stops under the ground that lies over it. An underpass 5 m under its street
  // (Divadelní under Národní) had its walls' tops standing half a metre out of the
  // street, across the tram tracks. Half a metre under, not flush: the carriageway is
  // drawn a kerb's height below the terrain and the mesh isn't the terrain to the
  // centimetre, and from inside the lining's soffit (tunnelInterior) is lower still.
  const top = (p: Point2, h: number) => {
    // Keep the fitted portal below the actual ramp, even beside the tracks.
    const t = (fittedTram ? T : cover)(p[0], p[1]);
    // Keep the side faces closed on the last riser, where the roof
    // ends and the cover decreases to zero.
    if (pedestrian) return Math.max(h, t - Math.min(.5, Math.max(.05, t - h - 2.2)));
    if (!fittedTram && besideTrack(...p)) return Math.min(h + TUNNEL_H, Math.max(h + .2, t + .2));
    return Math.max(h, Math.min(h + TUNNEL_H, t - .5));
  };
  const side = (a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number) =>
    q.quad([b[0], hb, -b[1]], [a[0], ha, -a[1]], [a[0], top(a, ha), -a[1]], [b[0], top(b, hb), -b[1]], [-ox, 0, oy]);
  // The mapped way crosses the end face. Interpolating from the two
  // high corners to its sunken centre would leave a V across the portal.
  const openings = footways.length ? [...trams, ...footways] : trams;
  const wall = (a: Point2, b: Point2, ha: number, hb: number, ox: number, oy: number) => {
    if (openings.some(pts => pts.some((p, i) => {
      const q = pts[i + 1];
      if (!q || segDist((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, p, q) > 2.5) return false;
      const dx = q[0] - p[0], dy = q[1] - p[1];
      return Math.abs(dx * ox + dy * oy) > .8 * Math.hypot(dx, dy);
    }))) return;
    if (!shared && !trams.length) return side(a, b, ha, hb, ox, oy);
    // In half-metre pieces: a side piece runs 3 m, and one crossing the edge of another
    // level's floor stood in its passage as a slab.
    const n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.5));
    const at = (k: number): Point2 => [a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n];
    for (let k = 0; k < n; k++) {
      const p = at(k), r = at(k + 1);
      if (shared?.((p[0] + r[0]) / 2, (p[1] + r[1]) / 2)) continue;
      side(p, r, ha + (hb - ha) * k / n, ha + (hb - ha) * (k + 1) / n, ox, oy);
    }
  };
  // Continue the retaining wall down to a kerb in the shallow approach.
  openSides(polys, box, mask, H, cover, wall, undefined, pedestrian ? wall : trams.length ? (a, b, ha, hb, ox, oy) => {
    if (besideTrack((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)) wall(a, b, ha, hb, ox, oy);
  } : undefined);
  add(-699, joined(polygons([]), q), COLORS.tunnelWall, 'concrete');
  const inner = groundHeight;
  groundHeight = (x: number, y: number) => (inner ? inner(x, y) : 0) + 0.05;
  try {
    const { dashed, solid } = roadPaint(edges, []);
    add(-698, strips(dashed, 0.13, [3, 6], true), COLORS.paint, 'paint');
    add(-697, strips(solid, 0.13, null, true), COLORS.paint, 'paint');
    if (trams.length) add(-696, tramRails(trams), COLORS.steel, 'groovedRail');
    let order = -696.9;
    if (laid.length) railwayLayers(laid, (g, color, pattern) => add(order += 0.1, g, color, pattern), undefined, undefined, grade, level);
  } finally { groundHeight = inner; }
  return out;
}

// `railways`: the railway's tracks on the ground (all of them, without levels).
// `trams`: the tram tracks on the ground (all of them, without levels).
// `railDecks`: the decks' heights where the railway runs onto them heading dx, dy (carriedRails).
function layers(d: GroundTileData, { box, junction, formation, edges, buildings, parkingZones, kerbPaint = [], arrows = [], stopCuts = [], boxPaint = [], bridges: withBridges = true, rasterRoads = false, railways = railLines(d),
  trams = d.rails.filter((r) => r.kind === 'tram').map((r) => r.pts), railDecks, railJoints, crossover, mouthFloors = [] }: {
  formation?: boolean; junction?: { x: number; y: number; radius: number }; box: Bounds; edges: GroundRoadEdge[]; buildings: { rings: Point2[][] }[]; arrows?: Polygons; stopCuts?: Polygons; boxPaint?: Polygons;
  parkingZones: (string | null)[]; kerbPaint?: { cat: string; pts: Point2[] }[]; bridges?: boolean; rasterRoads?: boolean;
  railways?: Point2[][]; trams?: Point2[][]; railDecks?: (x: number, y: number, dx: number, dy: number) => number;
  railJoints?: Map<string, number>;
  crossover?: boolean;
  mouthFloors?: Point2[][]; // the railway's track in front of its tunnels' faces (underCover's `open`)
}): GroundLayer[] {
  const out: GroundLayer[] = [];
  const A = d.areas, R = !junction ? d.roads : {
    ...d.roads,
    // Ignore small gaps between the mapped lane polygons inside the painted circle.
    road: d.roads.road?.map(rings => rings.filter((r, i) => !i || r.length > 4 ||
      !r.every(([x, y]) => Math.hypot(x - junction.x, y - junction.y) < junction.radius + 1 && Math.hypot(x - r[0][0], y - r[0][1]) < 3))),
  };
  // Fixed order per layer (whether or not it has anything), so tiles layer consistently.
  let order = -1000;
  const add = (geometry: GroundGeometry, color: string, pattern = 'flat', blend: number | null = null) => {
    const o = order++;
    if (geometry.index.length) out.push({ order: o, geometry, color, pattern, blend });
  };
  const shade = (geometry: GroundGeometry, opacity: number) => {
    const o = order++;
    if (geometry.index.length) out.push({ order: o, geometry, shade: opacity });
  };

  // The dark woodland floor fades out over the grass beside it, as the canopy's shade
  // would, instead of stopping on a line. The edge that shows is not always the wood's
  // own outline: a park or meadow is often drawn over a wood's floor, and then its
  // outline is the edge. So a band is laid along the wood outlines where the floor shows
  // and the neighbour is not wood, and along the grass outlines where wood floor shows on
  // the other side. Only real woods (the photo canopy's small blobs are left out).
  const woodEdges = () => {
    const wood = [...(A.dtm_wood || []), ...(A.wood || [])];
    const real = (polys: Polygons) => polys.filter((rings) => Math.abs(signedArea(rings[0])) > WOOD_EDGE_MIN_AREA);
    const grass = [...(A.park || []), ...(A.meadow || []), ...(A.lawn || []), ...(A.garden || []), ...(A.verge || [])];
    const onWood = onPolygons(wood), onTop = onPolygons(A.wood || []), onGrass = onPolygons(grass);
    const floorAt = (p: Point2) => onTop(p[0], p[1]) || (onWood(p[0], p[1]) && !onGrass(p[0], p[1]));
    const skipUnless = (test: (p: Point2, q: Point2) => boolean) => (a: Point2, b: Point2) => {
      if (cut(a, b)) return true;
      const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
      const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, nx = (-dy / len) * 1.5, ny = (dx / len) * 1.5;
      const p: Point2 = [mx + nx, my + ny], q: Point2 = [mx - nx, my - ny];
      return !(test(p, q) || test(q, p));
    };
    // Wood outline: the floor on one side, no wood on the other. Where the other side is grass
    // that has its own outline right here (the grass has a hole where the wood is), the grass
    // outline lays the band.
    const outer = skipUnless((i, o) => floorAt(i) && !onWood(o[0], o[1]) && !(onGrass(o[0], o[1]) && !onGrass(i[0], i[1])));
    // Grass outline: grass that the wood does not cover on one side, the floor showing on the other.
    const inner = skipUnless((g, f) => onGrass(g[0], g[1]) && !onTop(g[0], g[1]) && floorAt(f) && !onGrass(f[0], f[1]));
    shade(skirts(real(wood), WOOD_EDGE_WIDTH, true, outer), WOOD_EDGE_SHADE);
    shade(skirts(real(grass), WOOD_EDGE_WIDTH, false, inner), WOOD_EDGE_SHADE);
  };

  // Kerbs: a line of granite along the edge of the carriageway (asphalt, setts, parking
  // bays) wherever what lies beside it is not carriageway too: a pavement, a path, a verge,
  // the unmapped ground. Found on a small picture of the carriageway rather than by asking
  // every polygon about every edge. (Where there is no canvas to draw on, in the tests
  // outside a browser, there are none.)
  const kerbs = (): { lines: Point2[][]; right: boolean[]; edged: Polygons; plain: (a: Point2, b: Point2) => boolean } | null => {
    if (typeof OffscreenCanvas === 'undefined') return null;
    const kinds = [R.road || [], R.sett || [], A.parking || []], edged = kinds.flat();
    const fitted = !!kerbField?.coverage;
    const reach = fitted ? KERB_WIDTH : KERB_REACH;
    const res = fitted ? 4 : 2, w = Math.ceil((x1 - x0) * res) + 2, h = Math.ceil((y1 - y0) * res) + 2;
    const canvas = new OffscreenCanvas(w, h), ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx) return null;
    ctx.fillStyle = '#fff';
    for (const polys of [...kinds, R.trambed || [], R.bridge || [], A.bridge || []]) for (const rings of polys) {
      ctx.beginPath();
      for (const ring of rings) {
        ring.forEach(([x, y], i) => (i ? ctx.lineTo((x - x0) * res + 1, (y - y0) * res + 1) : ctx.moveTo((x - x0) * res + 1, (y - y0) * res + 1)));
        ctx.closePath();
      }
      ctx.fill('evenodd');
    }
    const data = ctx.getImageData(0, 0, w, h).data;
    canvas.width = canvas.height = 0;
    // (Past the tile's edge nothing is known: taken as carriageway, so no kerb is made up there.)
    const carriage = (x: number, y: number) => {
      const i = Math.floor((x - x0) * res + 1), j = Math.floor((y - y0) * res + 1);
      return i < 1 || j < 1 || i >= w - 1 || j >= h - 1 || data[(j * w + i) * 4 + 3] > 127;
    };
    // An edge with no kerb: one along the tile's border, or with carriageway on both sides.
    const plain = (a: Point2, b: Point2) => {
      const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
      if (!len || cut(a, b)) return true;
      const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2, nx = (-dy / len) * reach, ny = (dx / len) * reach;
      if (formation && railways.some(line => line.some((p,i) => i &&
        segDist(mx,my,line[i-1],p) < RAIL_BED/2+.5))) return true;
      return carriage(mx + nx, my + ny) === carriage(mx - nx, my - ny);
    };
    // Each line with the side its pavement is on (`right` of the way it runs): a ring may
    // run either way round, and a hole's the other way from its outline's.
    const lines: Point2[][] = [], right: boolean[] = [];
    const pavedRight = ([a, b]: Point2[]) => {
      const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy) || 1;
      return carriage((a[0] + b[0]) / 2 - (dy / len) * reach, (a[1] + b[1]) / 2 + (dx / len) * reach);
    };
    const keep = (cur: Point2[]) => {
      if (cur.length < 2) return;
      // Probe at metre intervals but retain the original straight
      // chords for draping. The face and asphalt then split in sync.
      const line = fitted ? cur.filter((p, i) => {
        if (!i || i === cur.length - 1) return true;
        const a = cur[i-1], b = cur[i+1];
        return (p[0]-a[0])*(b[0]-p[0]) + (p[1]-a[1])*(b[1]-p[1]) <= 0 ||
          Math.abs((p[0]-a[0])*(b[1]-p[1]) - (p[1]-a[1])*(b[0]-p[0])) > 1e-8;
      }) : cur;
      lines.push(line);
      right.push(pavedRight(cur));
    };
    // (The trams' own bed lies as low as the street: its edges get a kerb's face too.)
    const tramBeds = new Set(R.trambed);
    const tracks = d.rails.filter(r => r.kind === 'tram');
    for (const rings of [...edged, ...tramBeds]) for (const outline of rings) {
      const ring = !formation && !fitted ? outline : outline.flatMap(([x,y],i) => {
        const [u,v] = outline[(i+1)%outline.length];
        const n = Math.max(1,Math.ceil(Math.hypot(u-x,v-y)));
        return Array.from({length:n},(_,k): Point2 => [x+(u-x)*k/n,y+(v-y)*k/n]);
      });
      let cur: Point2[] = [];
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length];
        // The clipped ground bed ends across both tracks where the deck takes over.
        // A kerb here would be drawn over the rails.
        const acrossTracks = tramBeds.has(rings) && tracks.some(({ pts }) =>
          pts.some((p, k) => k && segCross(a, b, pts[k - 1], p)));
        if (plain(a, b) || acrossTracks) { keep(cur); cur = []; continue; }
        if (!cur.length) cur.push(a);
        cur.push(b);
      }
      keep(cur);
    }
    return { lines, right, edged, plain };
  };

  // Base: everything unmapped between streets and houses is paved; gardens round
  // family houses come from the pipeline (osm_area.py, _gardens).
  const [x0, y0, x1, y1] = box;
  // Polygons are clipped to the tile: their edges along the tile border aren't real
  // shores or kerbs, so outlines and shading skip them.
  const cut = (a: Point2, b: Point2) => tileCut(a, b, box);
  const outlines = (polys: Polygons, skip?: (a: Point2, b: Point2) => boolean): Point2[][] => {
    const out: Point2[][] = [];
    for (const rings of polys) {
      for (const ring of rings) {
        let cur: Point2[] = [];
        for (let i = 0; i < ring.length; i++) {
          const a = ring[i], b = ring[(i + 1) % ring.length];
          if (tileCut(a, b, box, terraceSides?.measured?.has(rings)) || skip?.(a, b)) { if (cur.length > 1) out.push(cur); cur = []; continue; }
          if (!cur.length) cur.push(a);
          cur.push(b);
        }
        if (cur.length > 1) out.push(cur);
      }
    }
      return out;
    };
    const roadRaster = rasterRoads ? pavingRaster(box, R.road || []) : null;
    add(polygons([[[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]]], roadRaster), COLORS.pavement, 'asphalt');
    out[out.length - 1].base = true;
    for (const [key, pattern] of LAND_USE) add(polygons(A[key] || []), COLORS[key as keyof typeof COLORS], pattern);
    for (const [key, color, pattern] of DTM_LAND) add(polygons(A[key] || []), color, pattern);
    // Roadside verges (pipeline/verges.py): rough grass that nobody waters, drying like a
    // meadow. Under the photographs' ground: past the survey a verge is all the unmapped
    // land, and what the photographs show there goes on top of it.
    add(polygons(A.verge || []), COLORS.park, 'meadow');
    for (const [key, color, pattern] of COVER) add(polygons(A[key] || []), color, pattern);
    add(polygons(A.garden || []), COLORS.garden, 'garden');
    add(polygons(A.lawn || []), COLORS.garden, 'lawn');
    add(polygons(A.park || []), COLORS.park, 'grass');
    add(polygons(A.meadow || []), COLORS.park, 'meadow');
    // The greenery the city tends, surveyed (pipeline/ipr_greenery.py), over what is only
    // guessed there: lawns, meadows, the earth of flower beds and under groups of shrubs.
    // (Under a surveyed group of trees the grass goes on: a park's trees, not a wood.)
    add(polygons([...(A.ipr_lawn || []), ...(A.ipr_grove || [])]), COLORS.park, 'lawn');
    add(polygons(A.ipr_meadow || []), COLORS.park, 'meadow');
    add(polygons(A.ipr_shrubs || []), COLORS.shrubBed, 'garden');
    add(polygons(A.ipr_bed || []), COLORS.bed, 'flowerbed');
    // Each family plot's lawn kept its own way (tiles.ts, withPatches): over some a
    // pale, dry wash, over others a deeper green; from above the plots read apart.
    add(polygons(A.plot_dry || []), '#b8a868', 'flat', 0.2);
    add(polygons(A.plot_lush || []), '#3a5c2a', 'flat', 0.22);
    // Paths people have worn across the grass (worn_paths.py): a faint rim, then the bare earth.
    add(polygons(A.worn_edge || []), COLORS.worn, 'dirt', 0.35);
    add(polygons(A.worn || []), COLORS.worn, 'dirt', 0.9);
    add(polygons(A.orchard || []), COLORS.orchard, 'grass');
    add(polygons(A.wood || []), COLORS.wood, 'wood');
    // Clearings inside a wood (pipeline/young_woods.py): unmown grass instead of the dark floor.
    add(polygons(A.wood_clearing || []), COLORS.park, 'meadow');
    woodEdges();
    for (const [key, color, pattern] of PITCH_LOOKS) add(polygons(A[key] || []), color, pattern);
    add(polygons(A.pitch || []), COLORS.pitch, 'pitch');
    add(strips(d.marks || [], 0.12, null, true), COLORS.paint, 'paint');
    add(polygons(A.square || []), COLORS.square, 'slabs');
    add(polygons(A.square_setts || []), COLORS.squareSetts, 'setts');
    add(polygons(A.square_asphalt || []), COLORS.asphalt, 'asphalt');
    add(polygons(A.square_loose || []), COLORS.dirt, 'gravel');
    add(polygons(A.pool || []), COLORS.pool); // garden pools (tiles.ts, withPatches)
    afloat = true;
    try {
      const { open, quiet } = splitQuietWater(A.water ?? [], box);
      add(polygons(open), COLORS.water, 'water');
      add(polygons(quiet), COLORS.water, 'quietWater');
      shade(skirts(A.water || [], 6, false, cut), 0.35);
    } finally { afloat = false; }
    // Stone edging belongs on a mapped quay. On a sloping stream bank the
    // strip climbs the valley sides and shows through the earth in patches.
    const banks = d.channelBanks;
    const quays = outlines(A.water || [], banks?.length ? (a, b) => {
      const x = (a[0] + b[0]) / 2, y = (a[1] + b[1]) / 2;
      return banks.some(bank => bank.some((p, k) => k && segDist(x, y, bank[k - 1], p) < .2));
    } : undefined);
    add(strips(quays, 0.9), COLORS.quay, 'slabs');
    const wallLines: Point2[][] = [], outlineIds: number[] = [];
    terraceOutlines.forEach((poly, o) => { for (const line of outlines([poly])) { wallLines.push(line); outlineIds.push(o); } });
    const walls = stepWalls(wallLines, outlineIds), before = out.length;
    add(walls.quay, COLORS.quay, 'slabs');
    add(walls.stone, COLORS.quay, 'masonry');
    add(walls.dry, COLORS.retainingWall, 'concrete');
    for (let k = before; k < out.length; k++) out[k].wall = true;
    add(strips(d.weirs || [], 2.4), '#9a978d', 'concrete');
    add(strips((d.weirs || []).map((w) => offsetLine(w, -1.6)), 2.2), '#dfe6e2');

    add(street(() => polygons(A.parking || [], null, true)), COLORS.parking, 'asphalt');
    add(polygons(R.dirt || [], null, true), COLORS.dirt, 'dirt');
    const kerb = kerbs();
    const mosaic = (polys: Polygons, pattern: string) => {
      const g = polygons(polys);
      if (g.index.length) layMosaic(g, outlines(polys), kerb?.lines ?? [], box);
      add(g, COLORS.path, pattern);
    };
    mosaic(R.path ?? [], 'mosaic');
    const lawns = ['park', 'meadow', 'lawn', 'dtm_green', 'cover_grass', 'ipr_lawn', 'ipr_grove', 'ipr_meadow', 'verge'];
    const hard = ['road', 'sett', 'pavement', 'pavement_asphalt', 'dirt'];
    add(pathBorder(R.path ?? [], lawns.flatMap(k => A[k] ?? []), hard.flatMap(k => R[k] ?? []), cut), '#b7afa0', 'pathBorder');
    // Pavements and traffic islands as the technical map surveyed them, kerb to wall
    // (pipeline/pavements.py): asphalt like the unmapped ground, or Prague's mosaic.
    add(polygons(R.pavement_asphalt || [], null, true), COLORS.pavement, 'asphalt');
    mosaic(R.pavement ?? [], 'pavement');
    if (kerbField?.coverage) {
      // At a grass bank, finish the back of the pavement with the same
      // stone and soil course as footpaths. Never run it across asphalt.
      const walks = [...(R.pavement ?? []), ...(R.pavement_asphalt ?? [])];
      const green = [...lawns, 'wood', 'dtm_wood', 'garden'].flatMap(k => A[k] ?? []);
      const blocked = ['road', 'sett', 'dirt', 'path', 'trambed', 'bridge'].flatMap(k => R[k] ?? []);
      add(pathBorder(walks, green, [...blocked, ...(A.parking ?? []), ...(A.bridge ?? [])], cut), '#b7afa0', 'pathBorder');
    }
    if (kerb && kerbField?.coverage) {
      // Narrow contact band at the joint between granite and paving.
      const seam = edgeShade(kerb.lines, kerb.right, KERB_WIDTH, KERB_WIDTH + .16, 1);
      shade(finish(seam.pos, seam.idx, seam.alpha), .26);
    }
    // A tram's bed on a strip the technical map has as pavement (Patočkova): as high as it,
    // inside its kerbs (pipeline/tram_beds.py).
    add(polygons(R.raised_grass ?? []), COLORS.park, 'lawn');
    add(polygons(R.raised_gravel ?? []), COLORS.trackBallast, 'gravel');
    // The zebras (drawn with the road's paint below), and the tactile paving at their kerbs.
    const crossingEnds: CrossingEnd[] = [];
    const zebraBars = zebras(d.crossings || [], edges, [...(R.road || []), ...(R.sett || [])], box, crossingEnds, d.crossingInfo, d.refugeCrossings);
    const core = d.bbox ? historicCore(d.bbox).inCore : () => false;
    const touch = paintRoads ? tactile(crossingEnds, onPolygons([...(R.road ?? []), ...(R.sett ?? []), ...(A.parking ?? []), ...(R.trambed ?? []), ...(A.water ?? []), ...buildings.map((b) => b.rings)]), core) : { studs: [], ribs: [], stoneStuds: [], stoneRibs: [] };
    add(polygons(touch.studs), COLORS.tactile, 'tactileStuds');
    add(polygons(touch.ribs), COLORS.tactile, 'tactileRibs');
    add(polygons(touch.stoneStuds), COLORS.tactileStone, 'tactileStuds');
    add(polygons(touch.stoneRibs), COLORS.tactileStone, 'tactileRibs');
    // Street setts square to the street (laying.ts), from its centre lines and the trams'.
    const middles = [...edges.filter((e) => !e.tunnel && !e.bridge).flatMap((e) => [e.pts, ...(e.centre ?? [])]), ...trams];
    const streetSetts = (polys: Polygons, strip = false) => {
      const g = street(() => polygons(polys, null, strip));
      if (g.index.length) layAlongStreets(g, middles, box);
      return g;
    };
    add(streetSetts(R.sett || [], true), COLORS.sett, 'setts');
    if (rasterRoads) {
      if (roadRaster) {
        const geometry = roadRasterGeometry(out[0].geometry, roadRaster);
        if (geometry.index.length) out.push({ order, geometry, color: COLORS.asphalt, pattern: 'asphalt', raster: roadRaster });
      }
      order++;
    } else add(street(() => polygons(R.road || [], null, true)), COLORS.asphalt, 'asphalt');
    // The gutter: what the rain leaves along the kerb darkens the carriageway's edge; then the kerb.
    // (With it, in the same mesh, what traffic leaves on the asphalt: streetWear.)
    const gutter = kerb && (kerbField?.coverage
      ? edgeShade(kerb.lines, kerb.right, 0, -GUTTER_WIDTH, GUTTER_PEAK)
      : skirtParts(kerb.edged, GUTTER_WIDTH, false, kerb.plain, GUTTER_PEAK));
    const worn = joinShading([...(gutter ? [gutter] : []), ...(paintRoads ? [streetWear(edges, box, d.corridorPaint?.replaced)] : [])]);
    shade(onStreet(() => finish(worn.pos, worn.idx, worn.alpha)), WEAR_SHADE);
    order++; // (the kerb's stones were here; now they go on top of all that lies on the street, below)
    // Where the trams have a bed of their own, what the aerial photographs show it is
    // (pipeline/tram_beds.py): ballast or grass, edged with granite, or the street's own
    // setts or asphalt with the tracks let into it. A map from before them says nothing:
    // ballast, as it was drawn then.
    const bedGravel = R.bed_gravel ?? R.trambed ?? [], bedGreen = R.bed_grass ?? [];
    add(street(() => polygons(R.bed_gravel ? R.trambed ?? [] : [])), COLORS.asphalt, 'asphalt');
    add(streetSetts(R.bed_sett ?? []), COLORS.sett, 'setts');
    add(street(() => polygons(bedGreen)), COLORS.park, 'lawn');
    add(street(() => polygons(bedGravel)), COLORS.trackBallast, 'gravel');
    add(onStreet(() => kerbRibbon(bedEdges([...bedGravel, ...bedGreen], cut, trams), 0.25)), COLORS.kerb, 'graniteKerb');
    // Bay lines as Prague paints them: a solid blue line in residents' zones, white
    // dashes in the mixed (violet) and visitors' (orange) ones, plain white elsewhere.
    // Kerbside rows with no mapped area under them get the zone's line along their
    // traffic side (parking.ts kerbPaint), in the zones only.
    for (const [cat, color, dash] of BAY_PAINT) {
      const rings = (A.parking || []).filter((rs, k) => (parkingZones[k] || null) === cat);
      const rows = kerbPaint.filter((k) => k.cat === cat).map((k) => k.pts);
      add(onStreet(() => strips([...bayLines(rings.map((rs) => rs[0]), edges, cut), ...rows], dash ? 0.25 : 0.15, dash, true)), color, 'paint');
    }

    // Bridges: a soft shadow on the water, then the deck (unless the decks are drawn
    // above the ground, where they cast shadows of their own).
    const bridges = withBridges ? [...(A.bridge || []), ...(R.bridge || [])] : [];
    const shadow = polygons(bridges);
    for (let i = 0; i < shadow.position.length; i += 3) { shadow.position[i] += 3; shadow.position[i + 2] += 3.5; }
    add(shadow, '#000000', 'flat', 0.28);
    add(polygons(bridges), COLORS.bridge, 'asphalt');

    const railSolid: RailwayAdd = (geometry, color, pattern = 'flat') => {
      const o = order++;
      if (geometry.index.length) out.push({ order: o, geometry, color, pattern, solid: true });
    };
    if (d.station) railwayLayers(d.station.rails, railSolid);
    else order += 5;
    const platform = d.platforms ?? (d.station && { seats: [], tops: d.station.platforms, edges: d.station.platformEdges, warning: [] });
    if (platform) {
      const terrain = groundHeight, fine = groundMax, flat = flatMax;
      if (terrain) groundHeight = platformGrade(terrain, box);
      groundMax = 2;
      flatMax = 0;
      try { platformLayers(platform, railSolid); }
      finally { groundHeight = terrain; groundMax = fine; flatMax = flat; }
    } else order += 4;
    // The railway's tracks on the ground: ballast, sleepers and rails (in the station's
    // preview, its own tracks instead); over a dip the map has no bridge for, on a deck
    // of their own at the track's grade (see carriedRails).
    const { onGround: railsDown, carried } = carriedRails(d.station ? [] : railways, groundHeight, railDecks, d.railReach);
    const grade = d.railGrades && gradeSampler(d.railGrades,d.ref ?? 0);
    if (grade) for (const {pts,h} of carried) {
      pts.forEach(([x,y],i) => { h[i] = grade(0,x,y,h[i]); });
    }
    if (railJoints) {
      // Keep the actual approach grade, including any span over a dip.
      const record = (pts: Point2[], h?: number[]) => {
        for (const i of [0,pts.length-1]) {
          const raw = h?.[i] ?? groundHeight?.(...pts[i]) ?? NaN;
          railJoints.set(railKey(pts[i]), grade ? grade(0,...pts[i],raw) : raw);
        }
      };
      for (const pts of railsDown) record(pts);
      for (const r of carried) record(r.pts, r.h);
    }
    // In front of a tunnel's face the cutting's floor is the railway's from wall to wall
    // (pipeline/dtm_heights.py's RAIL_CUT_OUT either side of the track): the map's green
    // on the hill reaches a little past the wall's line, and lay in the corner of Libeň's
    // cutting as a sliver of grass on its floor.
    // Only where the ground is the floor's: across a face that isn't square to the track,
    // or a cutting narrower than that, the strip lay on the hill beside the mouth.
    add(strips(mouthFloors.flatMap((pts) => floorRows(pts, MOUTH_FLOOR, groundHeight)), 0.5), COLORS.ballast, 'gravel');
    // (Its track there only on the floor: a face isn't square to its track, and the bed's
    // corner past a skew face lay on the pavement over Hlavní nádraží's tunnels.)
    if (formation && groundHeight && !mouthFloors.length && !crossover) {
      // The service strip alongside the sleepers shares their ballast.
      add(strips(railsDown,4.7),'#665e55','gravel');
      const read = groundHeight;
      formedRailway(railsDown, grade ? (x,y) => grade(0,x,y,read(x,y)) : read, edges,
        (g, color, pattern) => (pattern === 'gravel' ? add : railSolid)(g, color, pattern));
    } else {
      railwayLayers(railsDown, (g, color, pattern, raised) =>
        (pattern === 'gravel' && !raised ? add : railSolid)(onFloor(g, mouthFloors, groundHeight), color, pattern),
        undefined, undefined, grade, 0, crossover ? crossoverTimbers(box, SLEEPERS) : undefined);
    }
    liftedRailway(carried, railSolid);

    // Tram tracks: two rails at standard gauge, let into whatever the street is paved
    // with there (the survey's asphalt or setts run on between the rails, as they mostly
    // do in Prague); on a bed of their own, into the ballast.
    // In ballast, on sleepers, their whole height showing.
    const [onBallast, inStreet] = splitLines(trams, onPolygons(trackBallast(R)));
    const grime = railGrime(inStreet);
    shade(onStreet(() => finish(grime.pos, grime.idx, grime.alpha)), RAIL_GRIME_SHADE);
    add(onStreet(() => tramRails(inStreet)), COLORS.steel, 'groovedRail');
    if (groundHeight) formedRailway(onBallast, groundHeight, [], add, false);
    else tramSleeperLayers(onBallast, add);
    add(strips(d.rails.filter((r) => r.kind === 'funicular').map((r) => r.pts), 3), COLORS.funicular, 'concrete');

    const markings = junction ? edges.filter(e => !e.oneway ||
      e.pts.some(([x, y]) => Math.hypot(x - junction.x, y - junction.y) > junction.radius + 1.5)) : edges;
    const automatic = d.corridorPaint ? markings.filter(e =>
      !d.corridorPaint!.replaced.some(([u,v]) => u === e.u && v === e.v)) : markings;
    const { dashed, solid, hatching } = roadPaint(automatic, trams, R.road, box, zebraBars, R.trambed ?? []);
    add(onStreet(() => strips(hatching, 0.32, null, true)), COLORS.paint, 'paint');
    if (junction && paintRoads) {
      const ring = (x: number, y: number, r: number, n = 60): Point2[] => Array.from({ length: n + 1 },
        (_, i) => [x + r * Math.cos(i * 2 * Math.PI / n), y + r * Math.sin(i * 2 * Math.PI / n)]);
      const { x, y, radius } = junction;
      add(onStreet(() => strips([ring(x, y, radius)], .16, [.93, 1.05], true)), COLORS.paint, 'paint');
      add(onStreet(() => strips([ring(x, y, radius / 3)], .17, null, true)), COLORS.paint, 'paint');
      const studs = [[x, y], ...ring(x, y, radius / 8, 6).slice(1), ...ring(x, y, radius / 4, 12).slice(1)];
      add(onStreet(() => polygons(studs.map(([u, v]) => [ring(u, v, .16, 10).slice(1)]))), '#e9c547', 'paint');
    } else order += 3;
    const split = medianGuides(markings, dashed, R.road ?? [], box, zebraBars, trams, A.parking ?? [], arrows, solid);
    const keep = (l: Point2[]) => !split.replace.has(l);
    const lines = cutOut([...finishLines(dashed.filter(keep), solid.filter(keep), zebraBars, trams), ...split.guides], stopCuts);
    if (paintRoads && d.corridorPaint) lines.push(...d.corridorPaint.lines);
    const bays = bayTapers(R.road ?? [], paintRoads ? A.parking ?? [] : [], zebraBars, trams, arrows, lines, box);
    const cycles = cyclePaint(paintRoads ? markings : [], R.road ?? [], A.parking ?? [], zebraBars, trams, arrows, lines, bays.areas, box);
    add(onStreet(() => strips(bays.bars, .3, null, true)), COLORS.paint, 'paint');
    add(onStreet(() => strips([...lines, ...bays.borders, ...cycles.dividers], 0.13, null, true)), COLORS.paint, 'paint');
    add(onStreet(() => strips(cycles.symbols, 0.078, null, true)), COLORS.paint, 'paint');
    if (paintRoads && boxPaint.length) add(onStreet(() => polygons(boxPaint)), COLORS.cycleBox, 'paint');
    if (paintRoads && arrows.length) add(onStreet(() => polygons(arrows)), COLORS.paint, 'paint');
    add(onStreet(() => strips(zebraBars, 0.5, null, true)), COLORS.paint, 'paint');
    // Manhole covers and storm drains: all of the tile's in one mesh.
    const street0 = groundHeight;
    add(coverGeometry(d.utility || [], edges.map((e) => e.pts), street0 ? (x, y) => street0(x, y) - kerbDepth(x, y, ON_STREET) : () => 0), COLORS.iron);
    if (groundHeight && (d.stairs?.length || (d.flights?.length && d.ref != null))) {
      const blocked = onPolygons([...(R.road ?? []), ...(R.sett ?? []), ...(A.water ?? []), ...buildings.map((b) => b.rings)]);
      let stairs = stairGeometry(d.stairs ?? [], box, groundHeight, blocked);
      if (d.flights?.length && d.ref != null) {
        // A tile can contain ordinary steps and stairs built into the
        // masonry of a quay. Match each flight to its adjoining wall.
        const groups = d.flights.some(f => f.masonry)
          ? [d.flights.filter(f => !f.masonry), d.flights.filter(f => f.masonry)] : [d.flights];
        for (const flights of groups) {
          if (!flights.length) continue;
          const surveyed = surveyedStairGeometry(flights, d.ref, groundHeight);
          if (surveyed.walls.index.length) out.push({ order: -1000, geometry: surveyed.walls,
            color: COLORS.retainingWall, pattern: flights[0].masonry ? 'masonry' : 'concrete', blend: null, wall: true });
          stairs = { body: joinArrays(stairs.body, surveyed.body), edges: joinArrays(stairs.edges, surveyed.edges) };
        }
      }
      const first = out.length;
      add(stairs.body, COLORS.stairStone, 'stairStone');
      add(stairs.edges, COLORS.stairNose, 'concrete');
      for (let i = first; i < out.length; i++) out[i].stair = true;
    } else order += 2;
    // The kerb's stones, over everything that lies on the street: seen from the pavement
    // the kerb hides the gutter behind it, with whatever is painted or let into it.
    if (kerb) { add(kerbStones(kerb.lines, kerb.right), COLORS.granite, 'graniteKerb'); out[out.length - 1].oneSided = true; }

    // Soft contact shadow where each wall meets the ground. The wider, fainter one that
    // used to darken courtyards and lanes is the sky view now (map/skyView.ts), which
    // dims only the ambient light and not the sun's.
    const rings = buildings.map((b) => b.rings);
    shade(skirts(rings, 1.8, true), 0.5);
  return out;
}

// The painted edges of parking areas. Along a street the line runs only on the
// street side of the bays, with short ones across at each end, and none along the
// pavement: a side that runs with the street and faces away from it is left bare.
// Car parks away from the streets keep their whole outline. `cut` = along the tile's
// border (not a real edge).
const BAY_REACH = 8, ALONG = 0.85;
function bayLines(rings: Point2[][], edges: GroundRoadEdge[], cut: (a: Point2, b: Point2) => boolean): Point2[][] {
  const out: Point2[][] = [];
  const inside = (x: number, y: number, ring: Point2[]) => {
    let hit = false;
    for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
      const [xi, yi] = ring[i], [xj, yj] = ring[j];
      if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) hit = !hit;
    }
    return hit;
  };
  const street = edges.filter((e) => !e.tunnel);
  for (const ring of rings) {
    const turn = signedArea(ring) > 0 ? 1 : -1; // outward normal of a→b is turn · (dy, −dx)
    const painted = (a: Point2, b: Point2) => {
      if (cut(a, b)) return false;
      const dx = b[0] - a[0], dy = b[1] - a[1], len = Math.hypot(dx, dy);
      if (len < 0.05) return false;
      const mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
      // The nearest street centre line.
      let best = Infinity, px = 0, py = 0, rx = 0, ry = 0;
      for (const e of street) {
        for (let j = 1; j < e.pts.length; j++) {
          const p = e.pts[j - 1], q = e.pts[j], ex = q[0] - p[0], ey = q[1] - p[1], l2 = ex * ex + ey * ey || 1;
          const t = Math.max(0, Math.min(1, ((mx - p[0]) * ex + (my - p[1]) * ey) / l2));
          const cx = p[0] + ex * t, cy = p[1] + ey * t, d = Math.hypot(mx - cx, my - cy);
          if (d < best && d < e.width / 2 + BAY_REACH) { best = d; px = cx; py = cy; rx = ex; ry = ey; }
        }
      }
      if (best === Infinity) return true; // a car park off the street
      if (Math.abs(dx * rx + dy * ry) / (len * Math.hypot(rx, ry)) < ALONG) return true; // an end, across the street
      // Along the street: painted on the side that faces it (or where the centre line
      // runs through the bays, as down the middle of a wide street).
      return turn * (dy * (px - mx) - dx * (py - my)) > 0 || inside(px, py, ring);
    };
    let cur: Point2[] = [];
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i], b = ring[(i + 1) % ring.length];
      if (!painted(a, b)) { if (cur.length > 1) out.push(cur); cur = []; continue; }
      if (!cur.length) cur.push(a);
      cur.push(b);
    }
    if (cur.length > 1) out.push(cur);
  }
  return out;
}

// Road paint from OSM lanes: dashed lane dividers, a centre line (double solid on
// roads of four lanes or more) and edge lines on the main roads, on every slip road
// and on the one-way carriageways of divided roads that are fast or have no street
// name (the connecting roads of an interchange are often mapped as plain main roads). An edge line stops where it
// would run over another road's lanes (where a slip road leaves or joins, across a side
// street's mouth, through a junction). Cobbled streets and the middle of tram streets
// stay unpainted.
const COBBLED = new Set(['sett', 'cobblestone', 'unhewn_cobblestone', 'paving_stones']);
const MAJOR = new Set(['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'motorway_link', 'trunk_link', 'primary_link', 'secondary_link', 'tertiary_link']);
const EDGE_LINES = new Set(['motorway', 'trunk', 'primary', 'motorway_link', 'trunk_link']);
const FAST = 70; // km/h: a one-way main road at least this fast is a carriageway, not a street
const PAINT_STEP = 2; // m: an edge line is kept or dropped in pieces this long
// A reconstructed span and its ground approaches use one stripe layout.
// Align the through lanes from the median. An added exit lane belongs on
// the outside and must not shift all the other lane dividers sideways.
export function alignDividedPaint(edges: GroundRoadEdge[], joints: {x:number;y:number}[]) {
  const close = (e: GroundRoadEdge) => joints.some(j => e.pts.some((q,i) =>
    i && segDist(j.x,j.y,e.pts[i-1],q) < 18));
  return edges.map(e => {
    if (!e.oneway || e.tunnel || (e.hw !== 'trunk' && e.hw !== 'motorway') ||
        !e.lanes || e.lanes < 2 || !close(e)) return e;
    const width = 3.5*e.lanes;
    if (Math.abs(width-e.width) > 1) return e;
    const centre = offsetLine(e.pts,width/2-5);
    // Keep the far end of a long approach on its surveyed alignment.
    const survey = e.centre?.length === 1 ? e.centre[0] : undefined;
    if (survey?.length) for (let i=0;i<centre.length;i++) {
      const p = centre[i];
      const d = Math.min(...joints.map(j => Math.hypot(j.x-p[0],j.y-p[1])));
      if (d < 15) continue;
      const nearest = survey.reduce((best,q) => Math.hypot(q[0]-p[0],q[1]-p[1]) <
        Math.hypot(best[0]-p[0],best[1]-p[1]) ? q : best);
      if (Math.hypot(nearest[0]-p[0],nearest[1]-p[1]) > 4) continue;
      const f = Math.min(1,(d-15)/25);
      centre[i] = [p[0]+(nearest[0]-p[0])*f,p[1]+(nearest[1]-p[1])*f];
    }
    return {...e,divided:true,centre:[centre],carriageway:{width,middle:0}};
  });
}

let paintRoads = true;
// Each surveyed way stops measuring short of its ends. At a split in a continuous
// carriageway the two estimates can miss by metres (Poděbradská). Ease both onto
// one point before offsetting the stripes, so they share a tangent and dash phase.
function joinedPaintEdges(edges: GroundRoadEdge[]) {
  const starts = new Map<string, GroundRoadEdge | null>(), ends = new Map<string, GroundRoadEdge | null>();
  for (const e of edges) {
    if (!e.oneway || (e.lanes ?? 0) < 2 || e.centre?.length !== 1 || e.centre[0].length < 2) continue;
    starts.set(e.u, starts.has(e.u) ? null : e);
    ends.set(e.v, ends.has(e.v) ? null : e);
  }
  const next = new Map<GroundRoadEdge, GroundRoadEdge>(), following = new Set<GroundRoadEdge>();
  for (const [node, a] of ends) {
    const b = starts.get(node);
    if (!a || !b || a === b || a.hw !== b.hw || a.lanes !== b.lanes || a.level !== b.level ||
        a.tags?.divider !== b.tags?.divider ||
        COBBLED.has(a.surface ?? '') || COBBLED.has(b.surface ?? '') || Math.abs(carriagewayWidth(a) - carriagewayWidth(b)) > 0.1) continue;
    const p = a.centre![0], q = b.centre![0], end = p.at(-1)!;
    // Clipped pieces may share a node outside this tile. Leave turns and forks alone.
    if (Math.hypot(end[0] - q[0][0], end[1] - q[0][1]) > 3) continue;
    const ax = end[0] - p.at(-2)![0], ay = end[1] - p.at(-2)![1], bx = q[1][0] - q[0][0], by = q[1][1] - q[0][1];
    if (ax * bx + ay * by <= 0.94 * Math.hypot(ax, ay) * Math.hypot(bx, by)) continue;
    next.set(a, b);
    following.add(b);
  }
  if (!next.size) return edges;
  const joined = new Map<GroundRoadEdge, GroundRoadEdge>(), used = new Set<GroundRoadEdge>();
  for (const first of next.keys()) {
    if (following.has(first)) continue;
    const centre = first.centre![0].slice(), pts = first.pts.slice();
    let last = first;
    while (next.has(last)) {
      last = next.get(last)!;
      used.add(last);
      const tail = last.centre![0], join = centre.length - 1, a = centre[join], b = tail[0];
      centre[join] = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2];
      centre.push(...tail.slice(1));
      // Smooth the bend over four survey samples either way (about 16 m).
      // Keep the outer points fixed so the transition meets the road gradually.
      const lo = Math.max(1, join - 4), hi = Math.min(centre.length - 2, join + 4);
      for (let pass = 0; pass < 7; pass++) {
        let prev = centre[lo - 1];
        for (let i = lo; i <= hi; i++) {
          const p = centre[i], q = centre[i + 1];
          centre[i] = [(prev[0] + 2 * p[0] + q[0]) / 4, (prev[1] + 2 * p[1] + q[1]) / 4];
          prev = p;
        }
      }
      pts.push(...last.pts.slice(1));
    }
    joined.set(first, { ...first, v: last.v, centre: [centre], pts });
  }
  return edges.filter(e => !used.has(e)).map(e => joined.get(e) ?? e);
}

// A lane can begin before the street has widened to its full width. Keep the
// stripe 40 cm inside the actual kerb through the taper (Starý Hloubětín).
// Use the original offset wherever the roadway opens out, e.g. at a junction.
function insetEdge(pts: Point2[], offset: number, survey: Survey, box: Bounds) {
  const line = offsetLine(pts, offset);
  const hits: [number, number, number][] = [];
  const reach = Math.abs(offset) + .4;
  for (let i = 0; i < line.length; i++) {
    const [x, y] = pts[i], dx = line[i][0] - x, dy = line[i][1] - y;
    const length = Math.hypot(dx, dy);
    if (!length) continue;
    const ux = dx / length, uy = dy / length;
    survey.roads.across(x, y, ux, uy, 0, reach, hits);
    // Only the edge of the road carrying this line. Never pull it across
    // an island or onto a neighbouring carriageway.
    if (!hits.length || hits[0][1] !== -1) continue;
    const d = hits[0][0], ex = x + d * ux, ey = y + d * uy;
    if (d < 1 || Math.min(ex - box[0], ey - box[1], box[2] - ex, box[3] - ey) < .05) continue;
    line[i] = [ex - .4 * ux, ey - .4 * uy];
  }
  return line;
}

// At U Továren two one-way approaches change lane count and converge on a
// routing node inside the junction. Their short tails aren't separate lanes.
function junctionTail(e: GroundRoadEdge, edges: GroundRoadEdge[], box: Bounds) {
  if (!e.oneway || e.bridge || e.tunnel || e.pts.length < 2) return false;
  let length = 0;
  for (let i = 1; i < e.pts.length; i++) {
    const [x, y] = e.pts[i], a = e.pts[i - 1];
    length += Math.hypot(x - a[0], y - a[1]);
    if (length > 12) return false;
  }
  // A clipped approach may be much longer outside the tile.
  for (const [x, y] of [e.pts[0], e.pts.at(-1)!]) {
    if (Math.min(x - box[0], y - box[1], box[2] - x, box[3] - y) < .05) return false;
  }
  return edges.some(o => o.v === e.u && o.oneway && o.lanes && e.lanes && o.lanes !== e.lanes && !o.bridge && !o.tunnel)
    && edges.some(o => o.v === e.v && o.u !== e.u && o.oneway && !o.bridge && !o.tunnel);
}

export function roadPaint(edges: GroundRoadEdge[], trams: Point2[][], road?: Polygons, box?: Bounds, zebraBars: Point2[][] = [], beds: Polygons = []) {
  if (!paintRoads) return { dashed: [] as Point2[][], solid: [] as Point2[][], hatching: [] as Point2[][] };
  edges = joinedPaintEdges(edges);
  const junctions = road?.length && box ? junctionPaint(edges, road, box, [...trams, ...zebraBars]) : null;
  const near = (p: Point2) => trams.some((pts) => pts.some((q, i) => i > 0 && segDistPts(p, pts[i - 1], q) < 3));
  const dashed: Point2[][] = [], solid: Point2[][] = [], twin = twinsOf(edges);
  // (Offsets from OSM's centre line, positive to the right, or from the street's surveyed
  // middle line where it has one. The lanes lie round the carriageway's middle, as the
  // traffic drives them: laneMiddle.ts.)
  let survey: Survey | undefined, onBed: ((x: number, y: number) => boolean) | false | undefined, onAsphalt: ((x: number, y: number) => boolean) | null | undefined;
  const edgeLines = (e: GroundRoadEdge, pts: Point2[], right: number, left: number) => {
    const sides: Point2[][] = [];
    for (const offset of [right - .4, left + .4]) {
      const line = e.deckWidths ? offsetLine(pts,e.deckWidths.map(w => Math.sign(offset)*(w/2-.4)))
        : road?.length && box && e.centre && !e.divided
        ? insetEdge(pts, offset, survey ??= new Survey(road, []), box) : offsetLine(pts, offset);
      const parts = offOtherRoads(line, e, edges);
      solid.push(...parts);
      sides.push(parts[0] ?? []);
    }
    if (e.oneway) junctions?.sides.set(e, sides);
  };
  for (const e of edges) {
    const n = e.split ? e.split[0] + e.split[1] : e.lanes || 0;
    if (COBBLED.has(e.surface ?? '') || omitDivider(e) || (!MAJOR.has(e.hw) && n < 2 && !e.tags?.divider)) continue;
    if (!e.oneway && e.u > e.v) continue; // a two-way street has an edge each way: paint it once
    if (box && junctionTail(e, edges, box)) continue;
    const W = carriagewayWidth(e), mid = e.carriageway ? 0 : carriagewayMiddle(e, twin(e));
    for (const pts of e.centre ?? [e.pts]) {
      if (pts.length < 2) continue;
      if (e.oneway) {
        // The lanes from the right edge leftwards (on a street of several lanes, the right
        // kerb as the survey has it).
        const lanes = Math.max(1, n || 1), lw = W / lanes;
        const right = mid + W / 2, left = e.centre ? right - W : Math.max(right - W, -(e.kerb?.[1] ?? Infinity));
        for (let k = 1; k < lanes; k++) dashed.push(offsetLine(pts, right - k * lw));
        if (EDGE_LINES.has(e.hw) || lanes > 1 || e.hw.endsWith('_link') || (MAJOR.has(e.hw) && ((e.maxspeed ?? 0) >= FAST || e.named === false))) edgeLines(e, pts, right, left);
        continue;
      }
      // (Each way's lanes from its own kerb in; with more lanes one way than the other,
      // the line between the two directions lies off the middle: laneMiddle.ts, divide.)
      const [mine, other] = lanesEachWay(e), lw = W / (mine + other), centre = mid + divide(e, W);
      // (With the tram on its own bed down the middle, each way's lanes between the bed and its kerb.)
      const sides = !e.carriageway && !e.centre ? besideBeds(e, pts, onBed ??= beds.length ? onPolygons(beds) : false, onAsphalt ??= road?.length ? onPolygons(road) : null) : null;
      if (sides) {
        for (const side of sides) if (side) for (let k = 1; k < side.lanes; k++)
          dashed.push(offsetLine(side.pts, side.left.map((l, j) => l + k * (side.right[j] - l) / side.lanes)));
        if (EDGE_LINES.has(e.hw)) edgeLines(e, pts, mid + W / 2, mid - W / 2);
        continue;
      }
      if (![pts[0], pts[Math.floor(pts.length / 2)], pts[pts.length - 1]].some(near)) {
        if (mine >= 2 && other >= 2) solid.push(offsetLine(pts, centre + 0.15), offsetLine(pts, centre - 0.15));
        else {
          const line = centre ? offsetLine(pts, centre) : pts;
          // (Three lanes, two one way: a solid line between the directions.)
          if (mine + other >= 3) solid.push(line);
          else {
            if (n === 2 && ['primary', 'secondary', 'tertiary'].includes(e.hw)) junctions?.centres.set(e, dashed.length);
            dashed.push(line);
          }
        }
      }
      for (let k = 1; k < mine; k++) dashed.push(offsetLine(pts, centre + k * lw));
      for (let k = 1; k < other; k++) dashed.push(offsetLine(pts, centre - k * lw));
      if (EDGE_LINES.has(e.hw)) edgeLines(e, pts, mid + W / 2, mid - W / 2);
    }
  }
  junctions?.approaches(dashed, solid);
  return { dashed, solid, hatching: junctions?.hatching() ?? [] };
}

// The parts of an edge line of road `own` that lie on no other road's lanes: off every
// other edge at the same level by more than its half width less the line's own inset.
// (The other direction of a two-way road, and the other pieces of a clipped edge, are
// the same road.)
function offOtherRoads(line: Point2[], own: GroundRoadEdge, edges: GroundRoadEdge[]) {
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (const [x, y] of line) { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
  const others = edges.filter((o) => {
    if (o === own || (o.u === own.u && o.v === own.v) || (o.u === own.v && o.v === own.u)) return false;
    if (!!o.bridge !== !!own.bridge || !!o.tunnel !== !!own.tunnel) return false;
    const r = o.width / 2;
    return o.pts.some(([x, y]) => x > x0 - r - 30 && x < x1 + r + 30 && y > y0 - r - 30 && y < y1 + r + 30);
  });
  if (!others.length) return [line];
  const covered = (p: Point2) => others.some((o) => {
    const r = o.width / 2 - 0.6;
    for (let i = 1; i < o.pts.length; i++) if (segDistPts(p, o.pts[i - 1], o.pts[i]) < r) return true;
    return false;
  });
  const out: Point2[][] = [];
  let run: Point2[] = [], straight = false;
  for (let i = 1; i < line.length; i++) {
    const a = line[i - 1], b = line[i], n = Math.max(1, Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / PAINT_STEP));
    for (let k = 0; k < n; k++) {
      const p: Point2 = [a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n];
      const q: Point2 = [a[0] + (b[0] - a[0]) * (k + 1) / n, a[1] + (b[1] - a[1]) * (k + 1) / n];
      if (covered([(p[0] + q[0]) / 2, (p[1] + q[1]) / 2])) {
        if (run.length > 1) out.push(run);
        run = [];
      } else if (!run.length) {
        run.push(p, q);
        straight = true;
      } else if (straight && k > 0) {
        run[run.length - 1] = q; // the same straight piece, a little longer
      } else {
        run.push(q);
        straight = true;
      }
    }
  }
  if (run.length > 1) out.push(run);
  return out;
}

// Zebra crossings: bars along the road, one every metre across it, from kerb to kerb.
// OSM's crossing lines only say roughly where a crossing is: they often stop short of
// the kerb or run on over the pavement, and bend. So each crossing is laid out afresh
// where it meets a street's centre line: straight across the street (unless it's
// mapped 30° to 60° off square, as some are: then along the way it's mapped), as
// far as the road surface goes on each side, with the bars evened out between them.
const BAR = 0.5, PITCH = 1, BAR_LEN = 3, KERB_GAP = 0.3, REACH_SLACK = 2, SQUARE = Math.cos(Math.PI / 6);

// Tactile paving at a zebra, as the rules (vyhláška 398/2009) have it on the pavement each
// side: a warning strip of studs along the kerb the zebra's width (varovný pás, 0.4 m deep,
// behind the kerb stone), and a guide strip of ribs (signální pás, 0.8 m wide) from it
// straight back across the pavement, to the house front or TACTILE_REACH. None where there's
// no pavement behind the kerb (a house or another road there), nor where OSM says the
// crossing has none. In the historic core (`core`) it's laid in stone the colour of the
// pavement, which the rules allow there, and where OSM doesn't say, an older crossing there
// is taken to have only the warning strip. Rings for `studs` and `ribs`, red or stone.
const KERB_STONE = 0.25, WARN = 0.4, GUIDE = 0.8, TACTILE_REACH = 3;
function tactile(ends: CrossingEnd[], blocked: (x: number, y: number) => boolean, core: (x: number, y: number) => boolean = () => false) {
  const red = { studs: [] as Polygons, ribs: [] as Polygons }, stone = { studs: [] as Polygons, ribs: [] as Polygons };
  const rect = (cx: number, cy: number, ux: number, uy: number, len: number, wid: number): Point2[] => {
    const vx = -uy, vy = ux, a = len / 2, b = wid / 2;
    return [[cx - ux * a - vx * b, cy - uy * a - vy * b], [cx + ux * a - vx * b, cy + uy * a - vy * b], [cx + ux * a + vx * b, cy + uy * a + vy * b], [cx - ux * a + vx * b, cy - uy * a + vy * b], [cx - ux * a - vx * b, cy - uy * a - vy * b]];
  };
  for (const { at: [kx, ky], out: [ox, oy], along: [rx, ry], width, tactile: mapped } of ends) {
    if (mapped === 0) continue;
    const old = core(kx, ky), { studs, ribs } = old ? stone : red;
    const at = (d: number, s = 0): Point2 => [kx + ox * d + rx * s, ky + oy * d + ry * s];
    // Past a parking lane or bay mapped across the crossing's end, to where the pavement
    // begins (its kerb); the warning strip's whole length must lie on the pavement.
    let kerb = 0;
    while (kerb < 3 && blocked(...at(kerb + 0.05))) kerb += 0.1;
    const w0 = kerb + KERB_STONE, w1 = w0 + WARN;
    // At a corner the kerb curves away: each end of the strip comes in as far as the pavement does.
    const clear = (s: number) => !blocked(...at(w0 + 0.05, s)) && !blocked(...at(w1 - 0.05, s));
    let left = width / 2, right = width / 2;
    while (left > 0 && !clear(-left)) left -= 0.1;
    while (right > 0 && !clear(right)) right -= 0.1;
    if (left + right < 1.2 || !clear(0)) continue;
    studs.push([rect(...at((w0 + w1) / 2, (right - left) / 2), rx, ry, left + right, WARN)]);
    if (old && mapped == null) continue;
    let reach = w1;
    while (reach < TACTILE_REACH && !blocked(...at(reach + 0.25)) && !blocked(...at(reach + 0.25, GUIDE / 2)) && !blocked(...at(reach + 0.25, -GUIDE / 2))) reach += 0.25;
    if (reach - w1 >= 0.75) ribs.push([rect(...at((w1 + reach) / 2), ox, oy, reach - w1, GUIDE)]);
  }
  return { studs: red.studs, ribs: red.ribs, stoneStuds: stone.studs, stoneRibs: stone.ribs };
}
// Where a zebra meets each kerb: the point on the road's edge, the way out onto the
// pavement, the street's direction and the zebra's width (for the tactile paving).
// (`hw`: the class of the street it crosses.)
// `tactile` and `kerb`: what OSM says about this end (crossingInfo.ts), undefined where it says nothing.
export interface CrossingEnd { at: Point2; out: Point2; along: Point2; width: number; hw: string; tactile?: 0 | 1 | null; kerb?: 0 | 1 | 2 | null }
// The measured legs replace just these indices into the original crossing
// paths. Each leg runs from kerb to kerb, with the heading and class of the
// street it crosses. Adjacent tiles share the complete section.
export interface RefugeCrossings {
  skip: number[];
  legs: [start: Point2, end: Point2, road: Point2, hw: string][];
}
// (Exported for the railings beside a zebra, map/railings.ts, which want only the `ends`.)
export function zebras(crossings: Point2[][], edges: GroundRoadEdge[], road: Polygons, box: Bounds, ends: CrossingEnd[] = [], info?: CrossingRecord[], survey?: RefugeCrossings): Point2[][] {
  const bars: Point2[][] = [];
  const done: Point2[] = [];
  // The zebras laid so far: a hit on one of them is the same crossing over another line
  // mapped within the street (a bus lane, a tram way), drawn a second time at its angle.
  const laid: { p: Point2; a: Point2; r: Point2; lo: number; hi: number }[] = [];
  const inRoad = onPolygons(road);
  // Process the complete measured legs before deduplicating inferred hits.
  const runs: { pts: Point2[]; measured?: boolean; hits: ReturnType<typeof crossingHits> }[] = [];
  for (const [a, b, [x, y], hw] of survey?.legs ?? []) {
    const norm = Math.hypot(x, y) || 1, direction: Point2 = [x / norm, y / norm];
    const dx = b[0] - a[0], dy = b[1] - a[1], length = Math.hypot(dx, dy);
    const width = Math.abs(dx * direction[1] - dy * direction[0]);
    if (width < BAR) continue;
    runs.push({ pts: [a, b], measured: true, hits: [{
      at: [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2], road: direction, hw, width, along: [dx / length, dy / length],
    }] });
  }
  for (const [i, pts] of crossings.entries()) {
    if (!survey?.skip.includes(i)) runs.push({ pts, hits: crossingHits(pts, edges) });
  }
  for (const { pts, hits, measured } of runs) {
    // At a lane change both ways meet the crossing. Prefer the wider
    // approach, independently of the order the tile loaded its edges.
    hits.sort((a, b) => b.width - a.width || a.road[0] - b.road[0] || a.road[1] - b.road[1]);
    for (const hit of hits) {
      if (done.some((q) => Math.hypot(q[0] - hit.at[0], q[1] - hit.at[1]) < 2.5)) continue; // a two-way street's other edge
      if (!measured && laid.some(({ p, a, r, lo, hi }) => {
        const dx = hit.at[0] - p[0], dy = hit.at[1] - p[1], u = dx * a[0] + dy * a[1];
        return u > lo - 0.5 && u < hi + 0.5 && Math.abs(dx * r[0] + dy * r[1]) < BAR_LEN / 2 + 1;
      })) continue;
      done.push(hit.at);
      const [px, py] = hit.at, [rx, ry] = hit.road, nx = -ry, ny = rx;
      // Across the street, or along the crossing where it's mapped well off square.
      let [ax, ay] = hit.along;
      const reverse = ax * nx + ay * ny < 0;
      if (reverse) { ax = -ax; ay = -ay; }
      const square = ax * nx + ay * ny;
      if (!measured && (square > SQUARE || square < 0.5)) { ax = nx; ay = ny; } // (or so far off it's a mapping slip)
      const k = ax * nx + ay * ny; // metres across the street per metre along the crossing
      // As far as the road surface reaches each way; where it runs off the tile, or
      // there's no mapped surface, half the street's width.
      const half = hit.width / 2 / k;
      const span = measured ? [-half, half] : roadSpan(road, px, py, ax, ay) ?? [-half, half];
      const [x0, y0, x1, y1] = box;
      const offTile = (t: number) => { const x = px + ax * t, y = py + ay * t; return x < x0 + 0.5 || x > x1 - 0.5 || y < y0 + 0.5 || y > y1 - 0.5; };
      let lo = offTile(span[0]) ? Math.min(span[0], -half) : span[0];
      let hi = offTile(span[1]) ? Math.max(span[1], half) : span[1];
      // At a junction the surface of the side street and the main street run together,
      // so the span can be many street widths. A crossing never reaches further than
      // about one street width past the centre line of the street it crosses.
      // A flared mouth can be wider than the lanes approaching it. Use
      // the full survey only when both crossing ends corroborate the kerbs.
      const along = ([x, y]: Point2) => (x - px) * ax + (y - py) * ay;
      const from = along(pts[0]), to = along(pts.at(-1)!);
      const confirmed = !offTile(lo) && !offTile(hi) &&
        Math.min(from, to) <= lo + REACH_SLACK && Math.min(from, to) >= lo - TACTILE_REACH &&
        Math.max(from, to) >= hi - REACH_SLACK && Math.max(from, to) <= hi + TACTILE_REACH;
      const reach = confirmed ? Math.max(-lo, hi) : (hit.width / 2 + REACH_SLACK) / k;
      lo = Math.max(lo, -reach); hi = Math.min(hi, reach);
      laid.push({ p: hit.at, a: [ax, ay], r: [rx, ry], lo, hi });
      // Bars evened out between the kerbs, a little in from each.
      const width = (hi - lo) * k - 2 * KERB_GAP;
      if (width < BAR || width > 40) continue;
      // Each kerb: on from the zebra's end to where the road's surface stops, within 4 m
      // (not where that runs off the tile).
      for (const [t0, sx] of [[lo, -1], [hi, 1]] as const) {
        let t = t0 * k;
        while (!measured && t * sx < t0 * k * sx + 4 && inRoad(px + ax * t / k, py + ay * t / k)) t += sx * 0.1;
        const [ex, ey] = measured ? pts[(sx < 0) !== reverse ? 0 : 1] : [px + ax * t / k, py + ay * t / k];
        const said = crossingAt(info, ex, ey);
        // A measured end is a real kerb even at the edge of a tile.
        const owns = measured ? ex >= x0 && ex < x1 && ey >= y0 && ey < y1 : !offTile(t / k);
        if (owns && (measured || !inRoad(ex, ey))) ends.push({ at: [ex, ey], out: [sx * ax, sx * ay], along: [rx, ry], width: BAR_LEN, hw: hit.hw, tactile: said?.[2], kerb: said?.[3] });
      }
      const n = Math.floor((width - BAR) / PITCH) + 1;
      const first = lo * k + KERB_GAP + (width - (BAR + (n - 1) * PITCH)) / 2 + BAR / 2;
      for (let i = 0; i < n; i++) {
        const t = (first + i * PITCH) / k, cx = px + ax * t, cy = py + ay * t;
        if (measured) {
          // Space the stripes across the full leg, then cut each stripe at
          // this tile and the actual kerb, including angled island noses.
          const [cut] = clipLine([[cx - rx * BAR_LEN / 2, cy - ry * BAR_LEN / 2], [cx + rx * BAR_LEN / 2, cy + ry * BAR_LEN / 2]], box);
          if (!cut) continue;
          const [from, to] = cut.map(([x, y]) => (x - cx) * rx + (y - cy) * ry);
          const origin = Math.min(to, Math.max(from, 0));
          const edge = roadSpan(road, cx + rx * origin, cy + ry * origin, rx, ry, 1e-6);
          if (!edge) continue;
          const a = Math.max(from, origin + edge[0]), b = Math.min(to, origin + edge[1]);
          if (b - a > .001) bars.push([[cx + rx * a, cy + ry * a], [cx + rx * b, cy + ry * b]]);
          continue;
        }
        if (confirmed && Math.abs(t) > half) {
          // The kerb turns away at a corner. Keep outer stripes on asphalt.
          const ends: Point2[] = [];
          for (const sign of [-1, 1]) {
            let d = 0;
            while (d + .1 <= BAR_LEN / 2 + 1e-6 && inRoad(cx + rx * sign * (d + .1), cy + ry * sign * (d + .1))) d += .1;
            ends.push([cx + rx * sign * d, cy + ry * sign * d]);
          }
          if (Math.hypot(ends[1][0] - ends[0][0], ends[1][1] - ends[0][1]) >= BAR) bars.push(ends);
          continue;
        }
        bars.push([[cx - rx * BAR_LEN / 2, cy - ry * BAR_LEN / 2], [cx + rx * BAR_LEN / 2, cy + ry * BAR_LEN / 2]]);
      }
    }
  }
  return bars;
}

// Where a crossing meets the centre lines of the streets (not bridges or tunnels):
// the point, the street's heading there, the crossing's, and the street's width.
// A crossing that stops short of the centre line meets the nearest street it reaches.
function crossingHits(pts: Point2[], edges: GroundRoadEdge[]) {
  const hits: { at: Point2; road: Point2; along: Point2; width: number; hw: string }[] = [];
  const unit = (a: Point2, b: Point2): Point2 => { const l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
  for (const e of edges) {
    if (e.bridge || e.tunnel) continue;
    for (let i = 1; i < pts.length; i++) {
      for (let j = 1; j < e.pts.length; j++) {
        const at = segCross(pts[i - 1], pts[i], e.pts[j - 1], e.pts[j]);
        if (at) hits.push({ at, road: unit(e.pts[j - 1], e.pts[j]), along: unit(pts[i - 1], pts[i]), width: e.width, hw: e.hw });
      }
    }
  }
  if (hits.length || pts.length < 2) return hits;
  const mid = pts[Math.floor((pts.length - 1) / 2)], next = pts[Math.floor((pts.length - 1) / 2) + 1];
  let best: { at: Point2; road: Point2; along: Point2; width: number; hw: string } | null = null, bestD = Infinity;
  for (const e of edges) {
    if (e.bridge || e.tunnel) continue;
    for (let j = 1; j < e.pts.length; j++) {
      const a = e.pts[j - 1], b = e.pts[j], d = segDistPts(mid, a, b);
      if (d >= bestD || d > e.width / 2 + 3) continue;
      const dx = b[0] - a[0], dy = b[1] - a[1], t = Math.max(0, Math.min(1, ((mid[0] - a[0]) * dx + (mid[1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
      bestD = d;
      best = { at: [a[0] + dx * t, a[1] + dy * t], road: unit(a, b), along: unit(mid, next), width: e.width, hw: e.hw };
    }
  }
  return best ? [best] : [];
}

// How far the road surface reaches from (px, py) along (ax, ay), both ways, as
// [back, ahead] in metres (back negative); null if (px, py) isn't on it. Pieces of
// surface that touch (separate polygons for each street, say) count as one.
function roadSpan(road: Polygons, px: number, py: number, ax: number, ay: number, gap = 0.3): [number, number] | null {
  const spans: [number, number][] = [];
  for (const rings of road) {
    const ts: number[] = [];
    for (const ring of rings) {
      for (let i = 0; i < ring.length; i++) {
        const a = ring[i], b = ring[(i + 1) % ring.length];
        const ex = b[0] - a[0], ey = b[1] - a[1], den = ax * ey - ay * ex;
        if (Math.abs(den) < 1e-9) continue;
        const u = ((a[0] - px) * ay - (a[1] - py) * ax) / den; // along the ring's edge
        if (u < 0 || u >= 1) continue;
        ts.push(((a[0] - px) * ey - (a[1] - py) * ex) / den);
      }
    }
    ts.sort((p, q) => p - q);
    for (let i = 0; i + 1 < ts.length; i += 2) spans.push([ts[i], ts[i + 1]]);
  }
  spans.sort((p, q) => p[0] - q[0]);
  const merged: [number, number][] = [];
  for (const sp of spans) {
    const last = merged[merged.length - 1];
    if (last && sp[0] <= last[1] + gap) last[1] = Math.max(last[1], sp[1]);
    else merged.push([...sp]);
  }
  return merged.find(([lo, hi]) => lo <= gap && hi >= -gap) ?? null;
}

function segDistPts(p: Point2, a: Point2, b: Point2) {
  const dx = b[0] - a[0], dy = b[1] - a[1];
  const t = Math.max(0, Math.min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy || 1)));
  return Math.hypot(p[0] - a[0] - dx * t, p[1] - a[1] - dy * t);
}
