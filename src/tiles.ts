import { trainDeck } from './railProfile.ts';
import { stairPortals } from './map/stairPortal.ts';
import { walkLanding, viaductWalk } from './map/walkBore.ts';
import { stairBoxes, stairClearance, stairSeeds } from './map/stairFit.ts';
import { clearLawnKerb } from './map/lawnPavement.ts';
import { gradeSampler, railData } from './map/railGrades.ts';
import { isShed, openPlatforms, stationAt, depotTurntables, bufferStops, stationSheds, STATION_ROOF } from './map/stationSheds.ts';
import { PLATFORM, platformFloor, platformGrade } from './map/railway.ts';
import { railFootprint } from './map/railBed.ts';
import { jointAprons } from './map/deckJoints.ts';
import { vitkovTerrace } from './vitkovTerrace.ts';
import { gradeBoxes, withDeckProfile, withStreetProfile, type RoadGrade } from './magistrala.ts';
import { deckEnds, withDeckEnds, landingCanopy, motolFootbridge, pathLandings, landingCrossers, withLandings } from './map/pathBridges.ts';
import { fitCycleBridge } from './map/rokytkaBridge.ts';
import { bridgeWalk, charlesDeckRamp, withBridgeWalk } from './map/bridgeWalk.ts';
import { footSurfaces, frontagePaving, type Footing } from './map/footing.ts';
import { enclosedWalkways, type ShellLift } from './map/enclosedWalkway.ts';
import { liningMesh, passageView } from './passageMaterial.ts';
import { reachPassages, type OpenPassage } from './map/passageOpenings.ts';
import { StreetFacades } from './streetFacades.ts';
import { roofLookup, ROOFTOP } from './roofSurface.ts';
import { dataUrl } from './data.ts';
import { ambrozovaGarden, customLandmark, hasCustomFloor, hasFace, landmarkFloors, landmarkGrades, libenEntranceGarden, rangherkaGarden, withCastleLandmarks, withEntranceSteps } from './customLandmark.ts';
import { isStationStairwell, stationStairwells, STAIRWELL_GLASS } from './map/stationStairwells.ts';
import * as telemetry from './telemetry.ts';
import * as THREE from 'three';
import { STREET_QUALITY } from './streetQuality.ts';
import { mirrored } from './mirror.ts';
import { streetOf } from './map/roofRules.ts';
import { invalidovnaGarden } from './map/invalidovna.ts';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { difference } from 'polyclip-ts';
import { onPolygons, Geo, Grid, rng, hash, clipLine, centroid } from './map/geo.ts';
import { wallMesh } from './map/buildings.ts';
import { TreePool } from './trees.ts';
import { bridgeStairRails, deckStairs, groundStairs, notSurveyed, stairLandings } from './map/stairs.ts';
import { powerMesh, readPowerGrid, type PowerGrid } from './map/powerGrid.ts';
import { Surfaces, tunnelDepthMesh, disposeTileMaterial } from './surface.ts';
import { bankGrid, bankMount, fitTerrain, fittedHeight, quayBoxes, repairWallGaps, portalRoads, shadeFit, tunnelApron } from './terrain-banks.ts';
import { buildTin, decodeTin, tinGrid, tinNearSteps, tinSampler, TIN_FORMAT, type TinFile, type TinMesh } from './tin.ts';
import { shadeBuildings, shadeLandmark, cutAway, broad, ROOF_CLUTTER, roadRasterEnabled, SEASON, WINDOWS } from './shading.ts';
import { christmasLights, showChristmasLights } from './christmasLights.ts';
import { christmasTree, placeChristmasTrees, showChristmasTrees, stampChristmasTree, type ChristmasTree } from './christmasTree.ts';
import { loadFacadeAtlas } from './facades.ts';
import type { Footprint } from './facades.ts';
import { Zones, parkCarsSteps, inRing, inPoly, kerbPaint, parkingSigns, technicalParking } from './parking.ts';
import { signIndex } from './map/signs.ts';
import type { TramHaltPoint, TramStopLane } from './tramStopPaint.ts';
import { coveredWalks, finish, parkingAisles, parkingRailings, tramIslands } from './parkingClearance.ts';
import { openWater } from './river.ts';
import { readRoadProfile, withRoadProfile } from './roadProfiles.ts';
import { readRoadSurfaces, withRoadSurfaces } from './roadSurfaces.ts';
import { withKerbs } from './kerbDrop.ts';
import { loadCrossingInfo, type CrossingInfo } from './crossingInfo.ts';
import { bridgeSurfaceBuffers, bridgeSurfaceTile, readBridgeSurfacePreview } from './bridgeSurfacePreview.ts';
import { readStationTracks } from './stationTracks.ts';
import { coarseGround, decodeHeights, decodeLevels, flatTerraces, heightSampler, lineReach, pointLabels, stepLineIndex, terraceAt, fetchBinary } from './terrain.ts';
import type { StepLine, Terrace } from './terrain.ts';
import { SKY_STEP, SKY_MARGIN } from './map/skyView.ts';
import type { Shadower } from './map/skyView.ts';
import type { Point2, Bounds, Polygons } from './map/geo.ts';
import { DriveGraph, segDist } from './network.ts';
import type { DriveEdge, WalkEdge, WalkGraph } from './network.ts';
import { tramStreets, type BesideTrams } from './tramLanes.ts';
import { type BedSide, type Carriageway, bedStreets, measureStreets } from './laneMiddle.ts';
import type { Car } from './car.ts';
import type { Landmark, TileJSON, MapIndex, TilePassage, BuildingArrays, HeightGrid, LevelInput, LandResult, TreeTrunk, WorkerJobs, WorkerResults } from './contracts.ts';
import type { LevelMask, TunnelWay } from './ground.ts';
import { turnArrows } from './laneArrows.ts';
import { walkBoreProfile, splitTrams, tramTips, withTramTips, PARAPET, PARAPET_W, FASCIA } from './ground.ts';
import type { Rim } from './physicalHandling.ts';
import { isTileJSON } from './contracts.ts';
import { PACKED_TERRAIN_FORMAT, unpackGrades, unpackHeights } from './map/terrainPacking.ts';
import { TileWorkers } from './tileWorkers.ts';
import { SkyRefresh } from './skyRefresh.ts';
import { inBoxPass } from './deck-approach.ts';
import { validateTileBinary, type TileBinaryKind } from './tileBinary.ts';
import { overheadWires } from './wires.ts';
import { shelterOf, stopLines } from './map/stopShelters.ts';
import { posts, type Post } from './posts.ts';
import { looseFurniture } from './looseFurniture.ts';
import { signFalls } from './signFalls.ts';
import { treeFalls } from './treeFalls.ts';
import { shelterGlass } from './shelterGlass.ts';
import { fences, type FenceSection } from './fences.ts';
import { stepEdges, shortenInto, INTO_TUNNEL, RAIL_GAP, type Crosser, type StepEdge } from './stepEdges.ts';
import { byLevel, bridgeApproaches, spanLevel } from './roadLevels.ts';
import type { RoadHint } from './roadLevels.ts';
import { fenceCamera, fenceMeshes } from './map/fences.ts';
import { streetHedges } from './streetHedges.ts';
import { shedMesh } from './map/sheds.ts';
import { furnitureMeshes, furnitureView, disposeFurniture } from './furniture.ts';
import { placeBridge, clipDecks, bridgeMesh, inPedestal, Nepomuk, NO_BRIDGE, type Bridge } from './statues.ts';
import { finishBridgeStone, type RailSegment } from './bridgeStone.ts';
import { BridgeArches } from './bridgeArches.ts';
import { riverBanks } from './riverReflection.ts';
import { chimneySmoke, dropChimneySmoke } from './chimneySmoke.ts';
import { furnitureSurvey } from './furnitureSurvey.ts';
import { shelterPrintMesh } from './streetPrints.ts';
import { KIND, type FurnitureSpot } from './map/furniture.ts';
import { placePublicSeating } from './map/publicSeating.ts';
import { placeNewsstands } from './map/newsstands.ts';
import { furniturePoints, readStreetFurniture } from './mappedFurniture.ts';
import { loadTrafficSigns, signMesh, lightSigns, directionMesh, mountOnWalls } from './signs.ts';
import type { TrafficSigns } from './signs.ts';
// A tile's direction signs have a material and canvas of their own.
const disposeDirections = (m: THREE.Mesh) => { m.geometry.dispose(); (m.material as THREE.MeshStandardMaterial).map?.dispose(); (m.material as THREE.Material).dispose(); };
import { CountrysideTiles } from './countrysideTiles.ts';
import { loadSolved, type Outline, type SolvedFloor, type SolvedTile } from './solvedTerrain.ts';
import { blendHeights, edgeGrid } from './countrysideJoin.ts';

interface TileFiles { t: TileJSON; height: ArrayBuffer | null; bare: ArrayBuffer | null; ipr: ArrayBuffer | null; levels: ArrayBuffer | null }
// A bridge (1, 2, …) or tunnel (-1, -2, …) level in a tile: where it is and how high.
interface TileLevel { level: number; grid: Grid; sample: (x: number, y: number) => number }
// What a tile's meshes are made from, kept for as long as the tile is loaded.
interface TileSource {
  t: TileJSON; size: Point2; origin: Point2; bounds: Bounds;
  ground: HeightGrid | null; levels: LevelInput[] | null; masks: LevelMask[];
  floor?: SolvedFloor; // the solved ground in the passages through its buildings
  marks: Landmark[]; hide: Point2[][][];
  // IPR's buildings as fetched, until a worker has taken them (then they're fetched again).
  lifts?: ShellLift[];
  withIpr: boolean; ipr: ArrayBuffer | null;
  extrude: (TileJSON['buildings'][number] & { base: number })[];
  crossingInfo?: import('./crossingInfo.ts').CrossingRecord[];
  clipped: WorkerJobs['ground']['edges']; tunnelWays: TunnelWay[]; parkingZones: (string | null)[]; kerbPaint: { cat: string; pts: Point2[] }[];
  arrows: Polygons; // the lanes' arrows (laneArrows.ts)
  stopCuts: Polygons; // beyond each stop line, where the lines between its lanes end
  boxPaint: Polygons; // the cyclists' boxes' red (laneArrows.ts)
  standing: { rings: Point2[][] }[]; // the buildings that stand on the ground
  footprints: Footprint[]; // the same and those round the tile, not their parts, for the party walls
  shapes: Shadower[]; trees: LandResult['trees'];
}
type MeshJobs = Promise<[WorkerResults['ground'], BuildingArrays | null, BuildingArrays | null]>;
// TileWorld.picks: one view's tiles, and everything they were worked out from.
// Which way a street-level view looks: its heading (radians, 0 east, anticlockwise)
// and how far either side of it the tiles to draw may lie.
export interface View { h: number; spread: number }
interface Picks {
  x: number; y: number; r: number; drawn: number; T: number; ox: number; oy: number; view: View | null;
  available: Set<string>; revision: number; country: CountrysideTiles | null; box: Bounds | null;
  around: string[]; show: string[]; shown: Set<string>; keep: Set<string>; keepDrawn: Set<string> | null;
}
// A tile's meshes while it's near the view: the ground, the buildings and what was
// made with them (own), all in one group in the scene.
interface TileMeshes { shelterPrints: THREE.Mesh | null; group: THREE.Group; surfaces: Surfaces; own: THREE.Mesh[]; smoke: THREE.Object3D | null }
interface Tile {
  k: string; i: number; j: number; box: Bounds; passages: TilePassage[]; raised: Point2[][][];
  authoredPassages?: Polygons;
  grid: Grid; trunkCells: LandResult['trunkCells']; levels: TileLevel[];
  solved?: SolvedTile;
  onStairs?: ReturnType<typeof stairClearance>;
  railDecks: { level: number; pts: Point2[] }[]; // (the railway's tracks on bridges: railDeckAt)
  cars: Car[]; ms: Record<string, number>;
  // Drawn only near the view (see TileWorld.update): `shown` says it should be,
  // `dressing` that its meshes are on the way, `drawn` holds them once they're in the scene.
  source: TileSource; shown: boolean; dressing: Promise<void> | null; drawn: TileMeshes | null;
  drawMs: Record<string, number>; drawAfter: number;
  // The ground's triangles (the plain ground and the walls at its steps), when drawn.
  roofSurfaces?: ((x: number, y: number) => number)[];
  footing?: ReturnType<typeof footSurfaces>;
  groundTriangles?: { ground: number; walls: number };
  // Where its buildings' walls cross the passages (BuildingArrays.facades), once drawn.
  facades?: Float32Array;
  // The walls, fences and wires: made with the tile (cars knock the fences and poles
  // down wherever they are) and put in the scene with the rest.
  fixtures: THREE.Mesh[];
  roads: Polygons; // the carriageways (asphalt, setts, dirt)
  crossers: Crosser[]; // what may cross a step in the ground (stepEdges.ts)
  poles: Post[]; // the wires' poles, among the posts a car can hit
  fences: FenceSection[];
  furniture: THREE.InstancedMesh[];
  ticketMachines: FurnitureSpot[];
  signs: THREE.Mesh | null; // the traffic signs on their posts (signs.ts)
  directions: THREE.Mesh | null; // the direction plates and boards (signs.ts directionMesh), with a material and canvas of their own
  relief: { texture: THREE.DataTexture; box: number[]; sample: (x: number, y: number, side?: number | boolean) => number; hm: Float32Array; labels: Uint8Array | null; edges: () => void } | null;
  sample?: (x: number, y: number, side?: number | boolean) => number;
  // The tile's water (the river and ponds), each polygon with its bounding box.
  water: { rings: Point2[][]; box: Bounds }[];
  weirs: Point2[][];
  base?: { files: TileFiles; marks: Landmark[]; ready: boolean };
  // Which bridge or tunnel level the tram track at a point is on (deckRailLevel), on a map that says.
  railLevel?: (x: number, y: number) => number;
}
export interface Tracked {
  onFoot?: boolean;
  x: number; y: number; _tx?: number; _ty?: number; level?: number; gz?: number;
  // Where it's put on a street: on a bridge, in a tunnel or on the ground (see track).
  hint?: RoadHint;
  // An AI driver's current named route span, for as long as it follows that lane.
  roadLevel?: number;
  // What was loaded when its height was last asked for (TileWorld.terrainRevision).
  _terrainRevision?: number;
  // Kept on the ground, whatever is under it or over it (a car in traffic on a street
  // at ground level, see Traffic.update).
  grounded?: boolean;
  // Gone over a bridge's parapet and falling (a car in the physical handling): the
  // deck it came off and its height there. Its parapet still stands in the way, and
  // the water below is open to it. It keeps to the deck's level (the deck still under
  // the part of it that isn't over the edge) until it's `down` below the deck.
  overboard?: { level: number; z: number; down?: boolean };
  s?: number; e?: { bridge?: boolean; tunnel?: boolean; level?: number; levels?: [number, number][] }; _view?: TrackedGrid;
}

interface TrackedGrid {
  res: number;
  height: (x: number, y: number) => number;
  at: (x: number, y: number) => number;
  trunkAt: (x: number, y: number) => TreeTrunk | undefined;
  rim: (x: number, y: number) => Rim;
  water: (x: number, y: number) => number;
}

// Streams the map in square tiles (pipeline/build_tiles.py) around the camera. Each
// loaded tile has its own collision grid, heights, bridges and tunnels, fences, posts
// and parked cars, which the city's traffic and people need well beyond the screen;
// tiles far behind are dropped again. The street graphs stay global. A tile's ground,
// buildings and trees are made only when it comes near the view (dress) and taken
// away again when it's left behind (undress), while the rest of it stays loaded. The
// heavy part of both runs in workers (tileWorker.ts); the main thread fetches the
// tile's files, joins up the street graphs and makes the meshes and parked cars.

const RES = 2; // collision grid cells per metre
// How the streets are painted: a game built on this city may turn off the lane lines and
// zebra crossings (Praha 1945's streets have none). On by default.
export const TILE_LOOK = { roadPaint: true };
// Experiment (performance log, 22 November): at street level the ground of tiles this
// far (m) from the camera is left out, as the buildings hide it almost everywhere.
// 0: off. ?farground=250 sets it.
export const FAR_GROUND = { value: typeof location === 'undefined' ? 0 : Number(new URLSearchParams(location.search).get('farground')) || 0 };
// ?flatkerbs: the ground as it was, street and pavement level with each other (to compare).
const KERBS = typeof location === 'undefined' || !location.search.includes('flatkerbs');
// ?raisedcrossings: no kerbs lowered at the zebras (to compare).
const LOWERED = typeof location === 'undefined' || !location.search.includes('raisedcrossings');
const RAISED = 3; // a building whose underside is this high (m) or more doesn't block the way under it
// Metres a car or a walker can go up or down between the ground and a bridge or a
// tunnel, or between two levels: where a bridge is that close to the ground (at its
// ends), they drive onto it; further apart, it's overhead, or the ground is below the
// parapet.
const CLIMB = 1.5;
// A drawn tile keeps its meshes until it's this much (m) further from the view than
// where it would be drawn, so one at the edge isn't made and taken away over and over.
// The streets within this far (m) of a police car, a fire engine or the like stay in
// the graphs however far from you it is: as far as such a car looks for its way.
const ANCHOR_REACH = 400;
const DRAWN_KEEP = 40;

// Which bridge level the tram track at a point is on (0: none), from the stretches the
// map lists (TileJSON.deckRails): that of the stretch within 2 m, the nearest.
function deckRailLevel(stretches: { level: number; pts: Point2[] }[]) {
  return (x: number, y: number) => {
    let level = 0, best = 2;
    for (const { level: l, pts } of stretches) {
      for (let i = 0; i < pts.length - 1; i++) {
        const [ax, ay] = pts[i], [bx, by] = pts[i + 1], dx = bx - ax, dy = by - ay;
        const k = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy || 1)));
        const d = Math.hypot(x - ax - dx * k, y - ay - dy * k);
        if (d < best) { best = d; level = l; }
      }
    }
    return level;
  };
}

// Hill shading for a tile from its terrain heights (pipeline/ipr_terrain.py), lit from
// the same north-west as the sun: 1 = unchanged, darker on slopes facing away. The
// ground's broad variation (broad) is multiplied in, sparing the shader its noise.
// `around(di, dj)`: the neighbouring tile's heights (hm) if it is loaded and shares this
// tile's edge points, for the slope at the edge; `edges()` shades the edges again once
// a neighbour has come.
function relief(buffer: ArrayBuffer, bareBuffer: ArrayBuffer | null, box: Bounds, n: number, step: number, ref: number,
  around: ((di: number, dj: number) => Float32Array | null) | null, terraces: Terrace[] | undefined, unit = 0.1, stepLines?: StepLine[]) {
  // Heights in metres above `ref` (the game's y = 0), bilinear and clamped to the tile.
  const hm = decodeHeights(buffer, n, ref, unit), labels = pointLabels(buffer, n);
  // Hill shading uses the bare ground where bridges were raised (see ipr_terrain.py).
  const hs = new Uint16Array(bareBuffer || buffer, 0, n * n);
  const L = [-110, 80, 190], ll = Math.hypot(...L);
  const lx = L[0] / ll, ly = L[1] / ll, lz = L[2] / ll;
  const px = new Uint16Array(n * n);
  // Height (m above 100 m a.s.l.) at a grid point; one past the edge, from the
  // neighbour's second row (its first is this tile's edge); NaN where there's none.
  const at = (i: number, j: number) => {
    if (i >= 0 && i < n && j >= 0 && j < n) return hs[j * n + i] * unit;
    const o = around?.(i < 0 ? -1 : i >= n ? 1 : 0, j < 0 ? -1 : j >= n ? 1 : 0);
    return o ? o[(j < 0 ? n - 2 : j >= n ? 1 : j) * n + (i < 0 ? n - 2 : i >= n ? 1 : i)] + ref - 100 : NaN;
  };
  // Each texel's middle sits on its grid point: the box reaches half a step past the
  // outer points. (Since 2026-09-29 the outer points lie on the tile's edges, shared
  // with the neighbours; older data stops a little short, see ipr_terrain.py.)
  const [x0, y0] = box, half = step / 2;
  // The slope across the neighbouring points, or at an edge with no neighbour between
  // the edge point and the next one in (halving it there by leaving out the missing
  // side would draw a line along the tile edge).
  const slope = (a: number, c: number, b: number) =>
    Number.isNaN(a) ? (Number.isNaN(b) ? 0 : (b - c) / step) : Number.isNaN(b) ? (c - a) / step : (b - a) / (2 * step);
  // A bank or a retaining wall is a step, not a slope (terrain.ts, pointLabels): the
  // ground on each side of it is shaded by its own slope.
  const side = (i: number, j: number) => (labels && i >= 0 && i < n && j >= 0 && j < n ? labels[j * n + i] : -1);
  const beside = (i: number, j: number, s: number) => { const o = side(i, j); return o >= 0 && s >= 0 && o !== s ? NaN : at(i, j); };
  const paint = (i: number, j: number) => {
    const c = at(i, j), s = side(i, j);
    const dx = slope(beside(i - 1, j, s), c, beside(i + 1, j, s)), dy = slope(beside(i, j - 1, s), c, beside(i, j + 1, s));
    const nl = Math.hypot(dx, dy, 1);
    const lit = (-dx * lx - dy * ly + lz) / nl / lz; // 1 on flat ground
    const shade = Math.round(128 * Math.max(0.55, Math.min(1.35, 1 + 1.1 * (lit - 1)))) / 127.5;
    px[j * n + i] = THREE.DataUtils.toHalfFloat(shade * broad(x0 + i * step, y0 + j * step));
  };
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) paint(i, j);
  const tex = new THREE.DataTexture(px, n, n, THREE.RedFormat, THREE.HalfFloatType);
  tex.magFilter = tex.minFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  const edges = () => {
    for (let k = 0; k < n; k++) { paint(k, 0); paint(k, n - 1); paint(0, k); paint(n - 1, k); }
    tex.needsUpdate = true;
  };
  return { texture: tex, box: [x0 - half, y0 - half, x0 + (n - 1) * step + half, y0 + (n - 1) * step + half], sample: heightSampler(hm, box, n, step, labels, terraceAt(terraces), flatTerraces(terraces, ref), stepLineIndex(stepLines, ref, lineReach(step), unit)), hm, labels, edges };
}

// Trial (tin.ts): the hill shading from the TIN, a texel a metre, each texel's slope on
// its own side of a step.
// The hill shade of a tile drawn from its mesh: each texel lit by the slope across it,
// the heights half a texel either side of its middle, across and along, read on the side
// its middle lies on. Those points make three grids, which tinGrid fills in one pass
// over the triangles each. Where a texel's points don't all lie in triangles of its
// side, or near a wall or the water's edge, where the sampler reads the step's line
// rather than the triangles (and past the tile's edge), it reads them from the sampler,
// as every texel did before (`fast` false: all of them, for checking).
export function tinRelief(mesh: TinMesh, sample: (x: number, y: number, side?: number | boolean) => number, labelAt: (x: number, y: number) => number, box: Bounds, res = 1, fast = true, grid?: ReturnType<typeof bankGrid>, landings?: RoadGrade[]) {
  const [x0, y0, x1] = box, m = Math.round((x1 - x0) / res) + 1, d = res / 2;
  const L = [-110, 80, 190], ll = Math.hypot(...L), lx = L[0] / ll, ly = L[1] / ll, lz = L[2] / ll;
  const px = new Uint16Array(m * m);
  // The deck uses broad colour variation without terrain lighting.
  // Fade the raw survey slope away over the same fitted approach.
  const blend = landings?.length ? new Float32Array(m*m) : null;
  if (blend) for (const [level, width, ax, ay, , , bx, by, , , start, end] of landings!) {
    if (level || width < 3 || start == null || end == null) continue;
    const dx = bx-ax, dy = by-ay, radius = width+3;
    const first = (v: number, origin: number) => Math.max(0, Math.floor((v-radius-origin)/res));
    const last = (v: number, origin: number) => Math.min(m-1, Math.ceil((v+radius-origin)/res));
    for (let j = first(Math.min(ay,by), y0); j <= last(Math.max(ay,by), y0); j++) {
      for (let i = first(Math.min(ax,bx), x0); i <= last(Math.max(ax,bx), x0); i++) {
        const x = x0+i*res-ax, y = y0+j*res-ay;
        const u = Math.max(0, Math.min(1, (x*dx+y*dy)/(dx*dx+dy*dy || 1)));
        const side = Math.max(0, Math.min(1, (radius-Math.hypot(x-u*dx,y-u*dy))/3));
        blend[j*m+i] = Math.max(blend[j*m+i], side*(start+u*(end-start))*.01);
      }
    }
  }
  const mid = fast ? grid ?? tinGrid(mesh, 0, 0, m, m, res) : null;
  const across = fast ? tinGrid(mesh, -d, 0, m + 1, m, res) : null; // (i - ½, j): texel i has i and i + 1
  const along = fast ? tinGrid(mesh, 0, -d, m, m + 1, res) : null; // (i, j - ½): texel j has j and j + 1
  const lab = mesh.labels, walls = fast ? grid?.near ?? tinNearSteps(mesh, m, res, 0.3 + d) : null;
  for (let j = 0; j < m; j++) for (let i = 0; i < m; i++) {
    const x = x0 + i * res, y = y0 + j * res;
    let dx = NaN, dy = NaN;
    const c = mid ? mid.tri[j * m + i] : -1, s = c >= 0 ? lab[c] : -1;
    if (c >= 0 && across && along && !walls![j * m + i]) {
      const w = j * (m + 1) + i, e = w + 1, n0 = j * m + i, n1 = n0 + m;
      const tw = across.tri[w], te = across.tri[e], ts = along.tri[n0], tn = along.tri[n1];
      if (tw >= 0 && te >= 0 && ts >= 0 && tn >= 0 && lab[tw] === s && lab[te] === s && lab[ts] === s && lab[tn] === s) {
        dx = (across.h[e] - across.h[w]) / (2 * d);
        dy = (along.h[n1] - along.h[n0]) / (2 * d);
      }
    }
    if (!(Number.isFinite(dx) && Number.isFinite(dy))) {
      const s = labelAt(x, y), side = s >= 0 ? s : false;
      dx = (sample(x + d, y, side) - sample(x - d, y, side)) / (2 * d);
      dy = (sample(x, y + d, side) - sample(x, y - d, side)) / (2 * d);
    }
    const ok = Number.isFinite(dx) && Number.isFinite(dy);
    const nl = Math.hypot(ok ? dx : 0, ok ? dy : 0, 1);
    const lit = ok ? (-dx * lx - dy * ly + lz) / nl / lz : 1;
    const shade = Math.round(128 * Math.max(0.55, Math.min(1.35, 1 + 1.1 * (lit - 1)))) / 127.5;
    px[j * m + i] = THREE.DataUtils.toHalfFloat((shade + (1-shade)*(blend?.[j*m+i] ?? 0)) * broad(x, y));
  }
  const tex = new THREE.DataTexture(px, m, m, THREE.RedFormat, THREE.HalfFloatType);
  tex.magFilter = tex.minFilter = THREE.LinearFilter;
  tex.needsUpdate = true;
  return { texture: tex, box: [x0 - res / 2, y0 - res / 2, x0 + (m - 1) * res + res / 2, y0 + (m - 1) * res + res / 2] };
}

const shadowerBox = new WeakMap<Shadower, Bounds>();
const buildingMaterial = () => shadeBuildings(new THREE.MeshLambertMaterial({ vertexColors: true }));

// A landmark's model (pipeline/landmarks.py), already in the game's coordinates. Its
// photographs have the day's light in them, so it's lit as if every face looked up:
// evenly, dimming at night and taking the street lamps' light like the rest. Baked
// models are one-sided; a raw piece of the mesh (--raw) says it's two-sided.
// The photographs are paler and yellower than Prague's roofs are to the eye: warm
// colours (roofs, plaster, brick) go a touch redder and a little more saturated; greys and
// blues stay as they are.
function warmUp(map: THREE.Texture) {
  const img = map.image as ImageBitmap;
  const canvas = document.createElement('canvas');
  canvas.width = img.width; canvas.height = img.height;
  const ctx = canvas.getContext('2d', { willReadFrequently: true })!;
  ctx.drawImage(img, 0, 0);
  const data = ctx.getImageData(0, 0, canvas.width, canvas.height);
  const px = data.data;
  for (let i = 0; i < px.length; i += 4) {
    let r = px[i] / 255, g = px[i + 1] / 255, b = px[i + 2] / 255;
    const mx = Math.max(r, g, b), mn = Math.min(r, g, b), d = mx - mn;
    if (d < 0.04 || mx !== r || g < b) continue;
    let h = ((g - b) / d) / 6;
    if (h > 0.17) continue;
    const w = 1 - Math.max(0, h - 0.11) / 0.06;
    h = Math.max(0, h - 0.018 * w);
    const s = Math.min(1, (d / mx) * (1 + 0.08 * w));
    const k = h * 6;
    g = mx * (1 - s * (1 - k)); b = mx * (1 - s); r = mx;
    px[i] = r * 255; px[i + 1] = g * 255; px[i + 2] = b * 255;
  }
  ctx.putImageData(data, 0, 0);
  map.image = canvas;
  map.needsUpdate = true;
}

export async function landmarkModel(url: string, plain = false) {
  const gltf = await new GLTFLoader().loadAsync(url);
  const model = gltf.scene;
  const colourVersion = model.userData.landmarkColourVersion;
  if (colourVersion !== undefined && colourVersion !== 1) {
    throw new Error(`Unsupported landmark colour version ${String(colourVersion)} in ${url}`);
  }
  const legacyMaps = new Set<THREE.Texture>();
  model.updateMatrixWorld(true);
  model.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const { map, side } = o.material as THREE.MeshStandardMaterial;
    if (map) {
      map.anisotropy = 4;
      if (colourVersion === undefined && !legacyMaps.has(map)) {
        warmUp(map);
        legacyMaps.add(map);
      }
    }
    // Without tiled roofs (`plain`), nothing is redrawn as tiles: dark glass on a slope would be.
    const material = new THREE.MeshLambertMaterial({ map, side });
    o.material = plain ? cutAway(material, 'landmark-plain') : shadeLandmark(material);
    // Up in the world, in the mesh's own axes (in case the file turns it).
    const up = new THREE.Vector3(0, 1, 0).applyMatrix3(new THREE.Matrix3().getNormalMatrix(o.matrixWorld).invert()).normalize();
    const n = o.geometry.attributes.position.count;
    o.geometry.setAttribute('normal', new THREE.BufferAttribute(new Float32Array(n * 3).map((_, i) => up.getComponent(i % 3)), 3));
    o.castShadow = true;
  });
  return model;
}

// The ground of a tile as depth alone, a little below the ground itself: drawn after
// the ground's layers (which have no depth) and before the tunnels, so what's under
// the ground is hidden but for the hole round you. Where roads or stairs lower the ground
// (`patched`, in `boxes`), each point goes under the lowest of the surface round it, or
// the cars on the road would be hidden too.
function depthOnlyGround(hm: Float32Array, box: Bounds, n: number, step: number,
  patched?: { sample: (x: number, y: number) => number; boxes: Bounds[] }) {
  const { position, index } = coarseGround(hm, box, n, step, patched);
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(position, 3));
  g.setIndex(index);
  const mesh = new THREE.Mesh(g, cutAway(new THREE.MeshBasicMaterial({ colorWrite: false, side: THREE.DoubleSide }), 'depth-ground'));
  mesh.renderOrder = -800;
  tunnelDepthMesh(mesh);
  return mesh;
}

// Buildings from a worker's arrays: IPR's or extruded from OSM footprints, with their
// facade coordinates (facades.ts).
function buildingMesh(arrays: BuildingArrays, sky: Float32Array | null) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(arrays.position, 3));
  g.setAttribute('normal', new THREE.BufferAttribute(arrays.normal, 3));
  g.setAttribute('color', new THREE.BufferAttribute(arrays.color, 3));
  if (arrays.drapeUv) g.setAttribute('drapeUv', new THREE.BufferAttribute(arrays.drapeUv, 2));
  g.setAttribute('facade', new THREE.BufferAttribute(arrays.facade, 4));
  g.setAttribute('sky', new THREE.BufferAttribute(sky ?? new Float32Array(arrays.position.length / 3).fill(1), 1));
  if (arrays.parts) g.userData.parts = { ...arrays.parts, end: arrays.position.length / 3 };
  const mesh = mirrored(new THREE.Mesh(g, buildingMaterial()));
  mesh.renderOrder = .8; // after street ground depth, before grass
  mesh.castShadow = true;
  mesh.receiveShadow = true;
  return mesh;
}

// The mapped park around Hus has a hole for the stone steps. The pavement
// survey and planting-bed survey both overlap this lawn in the existing maps.
function memorialLawn(t: TileJSON, monument: Landmark): TileJSON {
  const [x, y] = centroid(monument.polygons[0][0]);
  const parks = t.areas.park ?? [];
  const lawn = parks.find(rings => rings.slice(1).some(hole => inRing(x, y, hole)));
  if (!lawn) return t;
  const xs = lawn[0].map(p => p[0]), ys = lawn[0].map(p => p[1]);
  const west = Math.min(...xs), east = Math.max(...xs), south = Math.min(...ys), north = Math.max(...ys);
  const outside = (polys?: Polygons) => polys?.flatMap(rings => {
    const edge = rings[0];
    if (edge.every(p => p[0] < west) || edge.every(p => p[0] > east) ||
        edge.every(p => p[1] < south) || edge.every(p => p[1] > north)) return [rings];
    return difference(rings, lawn);
  });
  return { ...t,
    areas: { ...t.areas, park: parks.filter(p => p !== lawn), no_trees: [...(t.areas.no_trees ?? []), lawn],
      ipr_lawn: [...(t.areas.ipr_lawn ?? []), lawn], ipr_bed: outside(t.areas.ipr_bed) },
    roads: { ...t.roads, pavement: outside(t.roads.pavement) } };
}

// Whether (x, y) is within `pad` metres of a passage through a building.
// The tile's areas with what stands on the plots of family houses laid over the garden
// (pipeline/plots.py): the paving joins the paved squares and the vegetable beds the
// worn earth, which look the same and so cost no draw of their own; pools get a layer.
// Each plot's lawn is kept a little differently (`plot_dry`, `plot_lush`, see
// ground.ts), and most houses have a paved terrace on the garden side (patios()).
function withPatches(t: TileJSON): TileJSON['areas'] {
  const p = t.patches ?? {};
  const dry: Polygons = [], lush: Polygons = [];
  for (const plot of t.plots ?? []) {
    const h = hash(`${plot.b}/lawn`);
    if (h < PLOT_DRY) dry.push([plot.ring]);
    else if (h > 1 - PLOT_LUSH) lush.push([plot.ring]);
  }
  const paving = [...(p.paving || []), ...patios(t)];
  if (!paving.length && !p.bed && !p.pool && !dry.length && !lush.length) return t.areas;
  return {
    ...t.areas,
    ...(paving.length ? { square: [...(t.areas.square || []), ...paving] } : {}),
    ...(p.bed ? { worn: [...(t.areas.worn || []), ...p.bed] } : {}),
    ...(p.pool ? { pool: p.pool } : {}),
    ...(dry.length ? { plot_dry: dry } : {}),
    ...(lush.length ? { plot_lush: lush } : {}),
  };
}

// The shares of plots whose lawn is drier and paler, and greener and thicker, than the rest.
const PLOT_DRY = 0.3, PLOT_LUSH = 0.25;
// A terrace: how often a house has one, how deep it is (m), and its longest.
const PATIO = 0.65, PATIO_DEPTH = 3, PATIO_LONGEST = 8;

// Paved terraces against the houses on family plots, on the side of the house away
// from the gate (the garden side), along the middle of that wall: only where all of it
// lies in the house's plot and in no other building.
function patios(t: TileJSON): Polygons {
  if (!t.plots?.length) return [];
  const byId = new Map<string, Point2[]>();
  for (const b of t.buildings) if (b.id && b.rings?.[0]) byId.set(String(b.id), b.rings[0]);
  const out: Polygons = [];
  for (const plot of t.plots) {
    const ring = byId.get(String(plot.b));
    if (!plot.gate || !ring || ring.length < 3 || hash(`${plot.b}/patio`) > PATIO) continue;
    let cx = 0, cy = 0;
    for (const [x, y] of ring) { cx += x; cy += y; }
    cx /= ring.length; cy /= ring.length;
    // The wall facing furthest from the gate.
    const gx = plot.gate[0] - cx, gy = plot.gate[1] - cy, gl = Math.hypot(gx, gy) || 1;
    let best: [Point2, Point2, number, number] | null = null, bestDot = 0.3;
    for (let i = 0; i < ring.length; i++) {
      const a = ring[i], b = ring[(i + 1) % ring.length], len = Math.hypot(b[0] - a[0], b[1] - a[1]);
      if (len < 4) continue;
      let nx = (b[1] - a[1]) / len, ny = -(b[0] - a[0]) / len;
      if (nx * ((a[0] + b[0]) / 2 - cx) + ny * ((a[1] + b[1]) / 2 - cy) < 0) { nx = -nx; ny = -ny; }
      const away = -(nx * gx + ny * gy) / gl;
      if (away > bestDot) { bestDot = away; best = [a, b, nx, ny]; }
    }
    if (!best) continue;
    const [a, b, nx, ny] = best, len = Math.hypot(b[0] - a[0], b[1] - a[1]);
    const half = Math.min(len * 0.7, PATIO_LONGEST) / 2, ux = (b[0] - a[0]) / len, uy = (b[1] - a[1]) / len;
    const mx = (a[0] + b[0]) / 2 + nx * 0.05, my = (a[1] + b[1]) / 2 + ny * 0.05;
    const quad: Point2[] = [
      [mx - ux * half, my - uy * half], [mx + ux * half, my + uy * half],
      [mx + ux * half + nx * PATIO_DEPTH, my + uy * half + ny * PATIO_DEPTH], [mx - ux * half + nx * PATIO_DEPTH, my - uy * half + ny * PATIO_DEPTH],
    ];
    const probes: Point2[] = [...quad, [mx + nx * PATIO_DEPTH / 2, my + ny * PATIO_DEPTH / 2]];
    if (!probes.every(([x, y]) => inRing(x, y, plot.ring))) continue;
    if (t.buildings.some((o) => o.rings?.[0] && o.rings[0] !== ring && probes.some(([x, y]) => inRing(x, y, o.rings[0])))) continue;
    out.push([quad]);
  }
  return out;
}

// The passages a tile's buildings open for and line, carried on to the façades
// (map/passageOpenings.ts), worked out once per tile.
const openings = new WeakMap<TileJSON, OpenPassage[]>();
function tileOpenings(t: TileJSON) {
  let out = openings.get(t);
  if (!out) {
    out = t.passages?.length ? reachPassages(t.passages, t.buildings.filter((b) => !(b.minh >= RAISED) && b.h >= 3.25), t.box) : [];
    openings.set(t, out);
  }
  return out;
}

function inPassage(passages: TilePassage[], x: number, y: number, pad = 0) {
  for (const p of passages) {
    const r = p.w / 2 + pad;
    for (let i = 0; i < p.pts.length - 1; i++) {
      const [ax, ay] = p.pts[i], [bx, by] = p.pts[i + 1];
      const dx = bx - ax, dy = by - ay, l2 = dx * dx + dy * dy || 1;
      const u = Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / l2));
      if (Math.hypot(ax + dx * u - x, ay + dy * u - y) < r) return true;
    }
  }
  return false;
}

interface PassageRoom { cancel: () => void; mesh?: THREE.Mesh; retryAt?: number }
interface TileSky { shapes: Shadower[]; texture: THREE.DataTexture | null; tileBox: Bounds; ground: { hm: Float32Array; box: Bounds; n: number; step: number } | null; refresh: SkyRefresh<Uint8Array> | null }

// What these tiles survey of their streets, for measuring across them (laneMiddle.ts):
// the carriageway (asphalt and setts) and the bays of the parking sections, each tile's
// own piece of them.
const surveyOf = (tiles: TileJSON[]) => ({
  roads: tiles.flatMap((tile) => [...(tile.roads.road ?? []), ...(tile.roads.sett ?? [])]),
  beds: tiles.flatMap((tile) => tile.roads.trambed ?? []),
  trams: tiles.flatMap((tile) => tile.rails.filter((r) => r.kind === 'tram').map((r) => r.pts as Point2[])),
  bays: tiles.flatMap((tile) => (tile.sections ?? []).flatMap((s) => s.bays ?? [])),
  box: [Math.min(...tiles.map((t) => t.box[0])), Math.min(...tiles.map((t) => t.box[1])),
    Math.max(...tiles.map((t) => t.box[2])), Math.max(...tiles.map((t) => t.box[3]))] as [number, number, number, number],
});

export class TileWorld {
  osmBuildings: boolean;
  // Prototype (ground_cover.py): `ortho`, the painted
  // photograph itself under everything mapped (?ortho).
  ortho: boolean; photos: Map<string, Promise<THREE.Texture | null>>;
  area: string;
  index: MapIndex;
  scene: THREE.Scene;
  trees: TreePool;
  facades: StreetFacades;
  private streetFurniture = false;
  private nepomuk = new Nepomuk();
  private arches?: BridgeArches;
  furnitureCamera(street: boolean, x: number, z: number) {
    this.nepomuk.view(street, x, z);
    this.arches?.view(street, x, z);
    if (this.streetFurniture === street) return;
    this.streetFurniture = street;
    for (const tile of this.loaded.values()) {
      furnitureView(tile.furniture, street);
      // (The traffic signs are too small to read from above: drawn in the street views only.)
      if (tile.signs) tile.signs.visible = street;
      if (tile.directions) tile.directions.visible = street;
      tile.drawn?.surfaces.bridgeView(street);
      const panel = tile.fences.find(section => section.kind === 'fence');
      if (panel) fenceCamera(panel.mesh, street);
    }
  }

  private passageRooms = new Map<Tile, PassageRoom>();
  onBridgeRails?: (key: string, rails: RailSegment[]) => void;
  private nextPassageRetry = Infinity;
  private lastPassage = new THREE.Vector3(Infinity, Infinity, -1);
  private dropPassage(tile: Tile) {
    const room = this.passageRooms.get(tile);
    if (!room) return;
    this.passageRooms.delete(tile); room.cancel();
    if (room.mesh) {
      room.mesh.removeFromParent();
      room.mesh.traverse(o => { if (o instanceof THREE.Mesh) { o.dispose(); o.geometry.dispose(); } });
      room.mesh.clear();
    }
  }

  // The façades crossing passages in a tile and round it (a house and the passage
  // through it may be in different tiles).
  private facadesNear(tile: Tile) {
    const out: number[] = [];
    for (let i = tile.i - 1; i <= tile.i + 1; i++) for (let j = tile.j - 1; j <= tile.j + 1; j++) {
      const f = this.byIndex.get(i * 65536 + j)?.facades;
      if (f) for (const v of f) out.push(v);
    }
    return Float32Array.from(out);
  }

  // Only the nearest passage tiles need their interior. Required map jobs keep
  // priority, and a late worker reply cannot bring back a room left behind.
  passageCamera(street: boolean, x: number, y: number) {
    if (!street && !this.passageRooms.size && this.lastPassage.z < 0) return;
    const now = performance.now();
    if (street && this.lastPassage.z === this.joined && now < this.nextPassageRetry && Math.hypot(this.lastPassage.x - x, this.lastPassage.y - y) < 5) return;
    this.lastPassage.set(x, y, street ? this.joined : -1);
    const want = new Set<Tile>(), here = street ? this.tileAt(x, y) : undefined;
    if (here) for (let i = here.i - 1; i <= here.i + 1; i++) for (let j = here.j - 1; j <= here.j + 1; j++) {
      const tile = this.byIndex.get(i * 65536 + j);
      if (!tile?.drawn || tile.base || !tile.passages.length) continue;
      const near = tile.passages.some(p => p.pts.some((a, k) => k > 0 && segDist(x, y, p.pts[k - 1], a) < 65));
      if (near) want.add(tile);
    }
    this.nextPassageRetry = Infinity;
    for (const [tile, room] of this.passageRooms) {
      if (!want.has(tile) || (room.retryAt && room.retryAt <= now)) this.dropPassage(tile);
      else if (room.retryAt) this.nextPassageRetry = Math.min(this.nextPassageRetry, room.retryAt);
    }
    passageView(want.size > 0);
    for (const tile of want) if (!this.passageRooms.has(tile)) {
      const job = this.workers.submit('passage', () => ({
        paths: tileOpenings(tile.source.t), houses: tile.source.t.buildings.filter(b => !(b.minh >= RAISED) && b.h >= 3.25),
        landmarks: tile.source.hide.filter(rings => !tile.source.marks.some(l => l.mapPassages && l.polygons.includes(rings)))
          .concat(tile.authoredPassages ?? []),
        box: tile.box, ground: tile.source.ground, floor: tile.source.floor, facades: this.facadesNear(tile),
      }), [], 'optional');
      const room: PassageRoom = { cancel: job.cancel };
      this.passageRooms.set(tile, room);
      void job.promise.then(data => {
        if (!data || this.passageRooms.get(tile) !== room) return;
        room.mesh = liningMesh(data); room.mesh.matrixAutoUpdate = false;
        this.scene.add(room.mesh); room.mesh.updateMatrixWorld(true);
      }).catch(error => {
        if (this.passageRooms.get(tile) !== room) return;
        console.warn('Could not draw passage interior', error);
        room.retryAt = performance.now() + 10000;
        this.nextPassageRetry = Math.min(this.nextPassageRetry, room.retryAt);
      });
    }
  }

  time: { value: number };
  night: boolean;
  // Where nobody parks besides what the map says: the kerb at a bus stop (src/busstops.ts).
  noParking: ((x: number, y: number) => boolean) | null = null;
  terrace: ((x: number, y: number) => boolean) | null = null;
  T: number; ox: number; oy: number;
  available: Set<string>; iprTiles: Map<string, boolean>;
  private readonly powerGrid: Promise<PowerGrid | null> | null;
  // Goes up whenever `available` changes, so update() looks again at which tiles are
  // round the camera. (Nothing changes it once the world is made, but whatever does
  // must bump this.)
  availableRevision = 0;
  // Tiles past the built map, made in the browser (?countryside), and the heights of
  // the built map's outermost tiles, which they carry on from.
  country: CountrysideTiles | null; edgeHeights: Map<string, Promise<Uint16Array>>;
  bare: Set<string>; leveled: boolean; structures: Set<string>;
  // Charles Bridge's piers and statues (statues.ts).
  charles: Bridge;
  // The Christmas trees on the squares (christmasTree.ts).
  christmasTrees: ChristmasTree[] = [];
  loaded: Map<string, Tile>; byIndex: Map<number, Tile>;
  // Goes up whenever a tile's heights or levels come or go (see insert and drop), so a
  // height worked out from the loaded tiles can be kept until then (CarPool.render).
  terrainRevision = 0;
  last: { i: number; j: number; tile: Tile | undefined };
  pending: Map<string, Promise<TileFiles>>;
  jsons: Map<string, Promise<TileJSON>>;
  // Each street's carriageway as surveyed along it (laneMiddle.ts), by edge id: measured
  // once, for the street graph and the parked cars' graphs alike.
  measured = new Map<string, Carriageway | null>();
  // Each two-way street's lanes this way beside a tram bed down its middle, by edge id (laneMiddle.ts, bedStreets).
  beside = new Map<string, BedSide | null>();
  // Each two-way street's lane beside the trams on the tracks in it, by edge id (tramLanes.ts).
  besideTrams = new Map<string, BesideTrams | null>();
  jsonRange: { i: number; j: number; reach: number } | null;
  // Each loaded tile's buildings as shadow casters, and its sky-view texture (see map/skyView.ts).
  sky: Map<number, TileSky>;
  drive: DriveGraph; walk: WalkGraph;
  driveBy: Map<string, DriveEdge[]>; walkBy: Map<string, WalkEdge[]>;
  // The share of each countryside tile's ground that buildings stand on (for how busy it is).
  builtUp = new Map<string, number>();
  // Fresh walk edges are for the crowd's index; lamps also need the complete tile's
  // paths when a previously forgotten tile rejoins the graphs.
  onEdges: (drive: DriveEdge[], walk: WalkEdge[], buildings: Point2[][], key: string, paths: WalkEdge[], tracks: Point2[][]) => void;
  // The street graphs keep the tiles within this far (m) beyond the loading radius, and
  // those round each of `anchors` (whatever still drives a route out there: a police
  // car, a fire engine, a taxi on a job). Further off a tile's streets are forgotten
  // (onForget: the edges and tile keys that left) and joined again when the tile next loads.
  graphBeyond = 500;
  anchors: () => { x: number; y: number }[] = () => [];
  onForget: (drive: DriveEdge[], walk: WalkEdge[], keys: string[]) => void = () => {};
  private trimmed = 0;
  onCars: (cars: Car[], tile: Tile) => void;
  onDrop: (tile: Tile) => void;
  building: number; inFlight: Set<string>; builds: Map<string, Promise<Tile>>;
  // Mesh work belongs to a tile object: an older dropped tile and its replacement
  // can still be waiting for different workers under the same key.
  shown: Set<string>; dressing: Set<Tile>; drawTimes: number[];
  // The last update's tiles round the camera (see picks), for as long as the very same
  // view comes again: only the latest, not every view ever seen.
  private picked: Picks | null = null;
  // How far beyond the edge of the view (m) tiles are drawn: far enough for a tile's
  // meshes to be ready before it comes on screen, and for the shadows a low sun casts
  // across the edge.
  drawBeyond = 100;
  retry: Map<string, number>; workers: TileWorkers; ref: number;
  // Main-thread work too long for one frame (a tile's parked cars: up to 180 ms on a
  // Pixel 5), run from update() for at most `sliceMs` a frame, oldest first. While
  // loadNow runs (the start, a jump, the tests), which the game waits for, it is done
  // at once instead, so it never waits for frames that may not come.
  private jobs: { steps: Generator<void, unknown>; busy: number; done: (r: { value: unknown; busy: number }) => void; fail: (e: unknown) => void }[] = [];
  private urgent = 0;
  // Tiles whose meshes are ready wait their turn to join the scene, one a frame (update()
  // lets the next in): the frame a tile is first drawn its buffers go to the GPU and its
  // shaders are built, and several in one frame stalled the game.
  private turns: (() => void)[] = [];
  // At street level a tile joins in view, so even one tile's buffers at once stalled a
  // frame: there, its meshes start hidden and show a few a frame (far off, in the haze).
  private street = false;
  private reveal: THREE.Object3D[] = [];
  sliceMs = 8;
  // Tiles that have joined the scene so far (the frame after draws them for the first time).
  joined = 0;
  buildTimes: number[];
  skyTotals: { coalesced: number; cancelled: number };
  landmarks: Promise<Landmark[]>; landmarkModels: Map<string, Promise<THREE.Group | null>>;
  private landmarkResults = new Map<string, THREE.Group | null>();
  private upgrading = false;
  furnitureReserved: Promise<Float32Array | null>;
  // OSM's street furniture (mappedFurniture.ts): [kind, x, y, angle] per item, or none.
  furnitureMapped: Promise<Float32Array | null>;
  private furnitureSizes = new Map<number, Point2>();
  // The traffic signs (signs.ts), or none.
  trafficSigns: Promise<TrafficSigns | null>;
  crossingInfo: Promise<CrossingInfo | null>; // what OSM says about the crossings' ends (crossingInfo.ts)
  // By street id, how far short of its end the cars stop for the lights (signals.json): its stop line.
  signalStops: Promise<{ stops: Map<string, number>; boxes: Map<string, number> }>;
  // Where the trams halt (main.ts gives them from lines.json), for the paint at the stops.
  tramHalts: Promise<TramHaltPoint[]> = Promise.resolve([]);
  // The stop lanes of the tiles loaded so far (tramStopPaint.ts), by halt.
  readonly tramLanes = new Map<string, TramStopLane>();
  private roadSurfaces: Promise<ReturnType<typeof readRoadSurfaces>> | null;
  private roadProfiles: Promise<ReturnType<typeof readRoadProfile>> | null;
  private stationTracks: Promise<ReturnType<typeof readStationTracks>> | null;
  private stepLines: boolean;
  private tins: Promise<Set<string>> | null;
  private tinJson: boolean;
  private bridgeSurfacePreview: Promise<ReturnType<typeof readBridgeSurfacePreview>> | null;
  grid: {
    res: number; height: (x: number, y: number) => number; at: (x: number, y: number) => number;
    view: (who: Tracked) => TrackedGrid;
  };

  constructor({ area, index, scene, drive, walk, time, night, osmBuildings = false, ortho = false, countryside = false as boolean | 'live' }: {
    area: string; index: MapIndex; scene: THREE.Scene; drive: DriveGraph; walk: WalkGraph;
    time: { value: number }; night: boolean; osmBuildings?: boolean; ortho?: boolean; countryside?: boolean | 'live';
  }) {
    this.osmBuildings = osmBuildings;
    this.ortho = ortho;
    this.photos = new Map();
    this.area = area;
    this.index = index;
    const query = new URLSearchParams(location.search);
    this.powerGrid = index.power && !query.has('nopower') ? fetch(dataUrl(area, 'power.json'))
      .then(async (r) => r.ok ? readPowerGrid(await r.json(), area, index.built) : null)
      .catch(() => null) : null;
    const station = area === 'praha' && query.has('stationtracks');
    // ?lines=off: a map's step lines (pipeline/step_lines.py, a trial) left out, to compare.
    this.stepLines = query.get('lines') !== 'off';
    // The tiles whose ground is a mesh (tin.ts): those index.json lists, or the trial copy's
    // (?area=walls-tin). ?tin=off: the lattice everywhere, to compare.
    this.tinJson = !index.tin && area.startsWith('walls-tin');
    this.tins = query.get('tin') === 'off' ? null : index.tin?.format === TIN_FORMAT ? Promise.resolve(new Set(index.tin.tiles))
      : this.tinJson ? fetch(dataUrl(area, 'tin/index.json')).then((r) => (r.ok ? r.json() as Promise<string[]> : [])).then((k) => new Set(k)).catch(() => new Set<string>()) : null;
    this.bridgeSurfacePreview = (query.has('bridgesurfaces') || station) ? fetch(dataUrl(area, 'bridge-surfaces.json'))
      .then(async (r) => r.ok ? readBridgeSurfacePreview(await r.json(), area, index.built) : null)
      .catch(() => null) : null;
    this.stationTracks = station && this.bridgeSurfacePreview ? this.bridgeSurfacePreview.then((bridges) =>
      bridges ? fetch(dataUrl(area, 'station-tracks.json'))
        .then(async (r) => r.ok ? readStationTracks(await r.json(), area, index.built) : null)
        .catch(() => null) : null) : null;
    const loadRoadSurfaces = (file: string) => fetch(dataUrl(area, file))
      .then(async (r) => r.ok ? readRoadSurfaces(await r.json(), area, index.built) : null)
      .catch(() => null);
    this.roadSurfaces = query.has('roadsurfaces') ? (async () => {
      // Pilot: one smooth surface over an area's streets (pipeline/road_fit.py).
      if (query.has('roadfit')) {
        const fits = await loadRoadSurfaces('road-fit.json');
        if (fits) return fits;
      }
      if (query.has('roadshelves')) {
        const fits = await loadRoadSurfaces('road-shelves.json');
        if (fits) return fits;
      }
      if (query.has('roadcorridors')) {
        const file = query.get('roadcorridors') === 'trial' ? 'road-corridors-trial.json' : 'road-corridors.json';
        const fits = await loadRoadSurfaces(file);
        if (fits) return fits;
      }
      if (query.has('roadcorridor')) {
        const fits = await loadRoadSurfaces('road-corridor.json');
        if (fits) return fits;
      }
      if (query.has('roadjunctions')) {
        const fits = await loadRoadSurfaces('road-junctions.json');
        if (fits) return fits;
      }
      return loadRoadSurfaces('road-surfaces.json');
    })() : null;
    this.roadProfiles = !this.roadSurfaces && query.has('roadprofiles') ? fetch(dataUrl(area, 'road-profile.json'))
      .then(async (r) => r.ok ? readRoadProfile(await r.json(), area, index.built) : null)
      .catch(() => null) : null;
    loadFacadeAtlas();
    this.scene = scene;
    this.trees = new TreePool(scene);
    treeFalls.pool = this.trees;
    this.time = time;
    this.night = night;
    this.T = index.tile;
    [this.ox, this.oy] = index.origin;
    this.available = new Set(index.tiles.map(([i, j]) => `${i}_${j}`));
    this.country = countryside ? new CountrysideTiles(index, area, countryside === 'live') : null;
    this.edgeHeights = new Map();
    // Which tiles have IPR buildings, where index.json says (else the tile JSON does).
    this.iprTiles = new Map(index.tiles.filter((t) => t.length > 3).map(([i, j, , ipr]) => [`${i}_${j}`, !!ipr]));
    this.bare = new Set(index.terrain?.bare || []);
    // Bridges and tunnels with levels of their own (ipr_terrain.py); older data raised
    // bridges into the ground and had no tunnels.
    this.leveled = !!index.terrain?.structures;
    // Charles Bridge's piers and statues (?nostatues: the deck as the map has it, to compare).
    this.charles = query.has('nostatues') ? NO_BRIDGE : placeBridge(index.bbox_wgs84);
    this.christmasTrees = placeChristmasTrees(index.bbox_wgs84);
    if (this.charles.bounds && this.charles.archFrame) {
      this.arches = new BridgeArches(scene, this.charles.bounds, this.charles.archFrame, index.iprRef ?? 180);
    }
    this.structures = new Set(index.terrain?.structures || []);
    this.loaded = new Map(); // key → tile
    this.byIndex = new Map(); // i * 65536 + j → tile, for lookups by position
    this.last = { i: NaN, j: NaN, tile: undefined };
    this.pending = new Map(); // key → Promise of the tile's files
    this.jsons = new Map(); // JSON only: parking needs neighbours without their meshes/heights
    this.jsonRange = null;
    this.sky = new Map();
    this.drive = drive;
    this.walk = walk;
    // Each tile's street graph edges, joined into drive/walk as tiles load.
    this.driveBy = new Map();
    this.walkBy = new Map();
    this.onEdges = () => {};
    this.onCars = () => {};
    this.onDrop = () => {};
    this.building = 0;
    this.inFlight = new Set();
    this.builds = new Map(); // key → Promise of the tile, while it's being built
    this.shown = new Set();
    this.dressing = new Set();
    this.drawTimes = [];
    this.retry = new Map(); // key → when to try a tile that failed again
    const furnitureFile = readStreetFurniture(dataUrl(area, 'street-furniture.json'));
    this.furnitureMapped = furnitureFile.then(file => furniturePoints(file, this.furnitureSizes));
    this.workers = new TileWorkers();
    this.facades = new StreetFacades(this.scene, this.workers, file => dataUrl(area, file), (x, y) => this.tileAt(x, y)?.sample?.(x, y) ?? NaN, (x, y) => {
      const tile = this.tileAt(x, y);
      if (!tile || tile.grid.at(x, y) !== 0 || this.onRoad(x, y)) return false;
      const { roads, areas } = tile.source.t;
      return [roads.pavement, roads.pavement_asphalt, roads.path, areas.square, areas.square_setts, areas.square_asphalt, areas.cover_paving]
        .some(polys => polys?.some(poly => inPoly(x, y, poly)));
    }, furnitureFile);
    this.buildTimes = [];
    this.skyTotals = { coalesced: 0, cancelled: 0 };
    // Landmarks from IPR's photorealistic mesh, where the area has any (?osm: none).
    this.landmarks = osmBuildings ? Promise.resolve([]) : fetch(dataUrl(area, 'landmarks.json'))
      .then((r) => (r.ok ? r.json() as Promise<Landmark[]> : [])).catch(() => [])
      .then(survey => withCastleLandmarks(survey, index));
    this.landmarkModels = new Map();
    // A stable survey source, independent of the live post index and load order.
    this.furnitureReserved = furnitureSurvey(dataUrl(area, 'lamps.bin.gz'));
    this.trafficSigns = loadTrafficSigns(dataUrl(area, 'traffic-signs.json'));
    this.crossingInfo = loadCrossingInfo(dataUrl(area, 'crossings.json'));
    this.signalStops = fetch(dataUrl(area, 'signals.json')).then((r) => (r.ok ? r.json() as Promise<{ edges: Record<string, number[]>; boxes?: Record<string, number> }> : null))
      .then((d) => ({ stops: new Map(Object.entries(d?.edges ?? {}).map(([id, [stop]]) => [id, stop])), boxes: new Map(Object.entries(d?.boxes ?? {})) }))
      .catch(() => ({ stops: new Map<string, number>(), boxes: new Map<string, number>() }));
    // Collision lookups across tiles; anywhere not loaded counts as solid.
    // Game y = 0 is this height above sea level (IPR buildings are stored against it).
    this.ref = index.iprRef ?? 180;
    riverBanks.area(index.bbox_wgs84, this.ref);
    // Anything on the ground or on a bridge, for what doesn't keep track of which;
    // `view` gives a car or the walker the grid as it meets it.
    this.grid = {
      res: RES,
      view: (who) => this.view(who),
      height: (x, y) => this.heightAt(x, y),
      at: (x, y) => {
        const t = this.tileAt(x, y);
        if (!t) return 255;
        const g = t.grid.at(x, y);
        if (g) for (const l of t.levels) if (l.level > 0 && l.grid.at(x, y)) return 0;
        return g;
      },
    };
  }

  // The loaded tile at a point. Lookups come by the thousand every frame and mostly
  // in the tile of the one before, so that one is kept at hand.
  tileAt(x: number, y: number) {
    const i = Math.floor((x + this.ox) / this.T), j = Math.floor((y + this.oy) / this.T), last = this.last;
    if (i !== last.i || j !== last.j) {
      last.i = i;
      last.j = j;
      last.tile = this.byIndex.get(i * 65536 + j);
    }
    return last.tile;
  }

  // Within arm's reach of the controls. At a tile edge the machine may stand in
  // the next tile; only consult the small lists made from accepted placements.
  atTicketMachine(x: number, y: number) {
    const reach = 1.8;
    const i0 = Math.floor((x + this.ox - reach) / this.T), i1 = Math.floor((x + this.ox + reach) / this.T);
    const j0 = Math.floor((y + this.oy - reach) / this.T), j1 = Math.floor((y + this.oy + reach) / this.T);
    for (let i = i0; i <= i1; i++) for (let j = j0; j <= j1; j++) {
      const tile = this.byIndex.get(i * 65536 + j);
      if (!tile) continue;
      for (const p of tile.ticketMachines) {
        const dx = x - p.x, dy = y - p.y;
        if (dx * dx + dy * dy > reach * reach) continue;
        const c = Math.cos(p.angle), s = Math.sin(p.angle);
        if (dx * s - dy * c > .15 && Math.abs(dx * c + dy * s) < 1.05) return true;
      }
    }
    return false;
  }

  // Whether a point is on a carriageway (not a pavement): false too where nothing is loaded.
  onRoad(x: number, y: number) {
    const t = this.tileAt(x, y);
    return !!t && t.roads.some((rings) => inPoly(x, y, rings));
  }

  onStairs(x: number, y: number) {
    return this.tileAt(x, y)?.onStairs?.(x, y) ?? false;
  }

  // The short off-network approach to a picked walking destination, checked
  // only while planning a route. Test at the actual level, including fences and
  // the walker's shoulder clearance, so the line never finishes through a wall.
  walkAccess([ax, ay]: Point2, [bx, by]: Point2, level: number) {
    const dx = bx - ax, dy = by - ay, distance = Math.hypot(dx, dy);
    const steps = Math.max(1, Math.ceil(distance / .4));
    const nx = -.25 * dy / (distance || 1), ny = .25 * dx / (distance || 1);
    let previous = this.surfaceAt(ax, ay, level);
    for (let i = 1; i <= steps; i++) {
      const x = ax + dx * i / steps, y = ay + dy * i / steps, z = this.levelAt(x, y, level);
      if (!Number.isFinite(z) || Math.abs(z - previous) > .75 || this.cellAt(x, y, level, z) ||
          this.cellAt(x + nx, y + ny, level, z) || this.cellAt(x - nx, y - ny, level, z) || fences.blocks(x, y, .15, 0, z)) return false;
      previous = z;
    }
    return true;
  }

  footSurface(x: number, y: number, level = 0): Footing {
    const tile = this.tileAt(x,y);
    if (!tile || level || this.passageAt(x,y)) return 'hard';
    const caps = tile.source.ground?.tin?.fit?.tunnelCaps;
    if (caps && tile.sample && tunnelApron(caps, x, y, tile.sample)) return 'hard';
    tile.footing ??= footSurfaces(withPatches(tile.source.t), tile.source.t.roads, tile.source.withIpr ? tile.source.t.solid : undefined);
    return tile.footing(x,y);
  }

  // Whether a point is on open water: true or false, null where nothing is loaded.
  waterAt(x: number, y: number): boolean | null {
    const t = this.tileAt(x, y);
    if (!t) return null;
    return openWater(t, x, y);
  }

  // Ground height (m above this.ref) at a point, 0 where nothing is loaded.
  // `onWater`: by a bank, the water's level, not the quay's (see heightSampler).
  terrainAt(x: number, y: number, onWater = false) {
    const t = this.tileAt(x, y);
    return t?.sample ? t.sample(x, y, onWater) : 0;
  }

  wallMount(x: number, y: number) {
    return bankMount(this.tileAt(x, y)?.source.ground?.tin?.fit?.banks, x, y, this.ref);
  }

  // The edges at the tops of the steps in the ground within r of a point, as the
  // collision grid has them, and where ways cross a step (stepEdges.ts; worked out
  // again here, for the checks).
  stepEdgesNear(x: number, y: number, r: number) {
    const edges: StepEdge[] = [], crossings: { x: number; y: number; dx: number; dy: number; drop: number; hw: string }[] = [];
    for (const t of this.loaded.values()) {
      const [x0, y0, x1, y1] = t.box;
      if (x < x0 - r || x > x1 + r || y < y0 - r || y > y1 + r || !t.sample) continue;
      for (const e of stepEdges(t.source.t.terraces, t.source.t.areas.water ?? [], t.sample, t.box, t.crossers,
        (w, cx, cy, drop, dx, dy) => { if (Math.hypot(cx - x, cy - y) <= r) crossings.push({ x: cx, y: cy, dx, dy, drop, hw: w.hw ?? '' }); },
        t.source.ground?.tin?.fit?.stairPortals, t.source.ground?.tin?.fit?.tunnelCaps)) {
        if (Math.hypot((e.a[0] + e.b[0]) / 2 - x, (e.a[1] + e.b[1]) / 2 - y) <= r) edges.push(e);
      }
    }
    return { edges, crossings };
  }

  // Charles Bridge's piers and statues in a tile: their mesh (if any), and the statues'
  // pedestals made solid on the deck (out of its level, as the parapet is).
  statueFixtures(levels: TileLevel[], box: Bounds): THREE.Mesh[] {
    const [x0, y0, x1, y1] = box;
    const here = this.charles.statues.filter((s) => s.x >= x0 && s.x < x1 && s.y >= y0 && s.y < y1);
    if (!here.length && !this.charles.piers.some((p) => p.base.some(([x, y]) => x >= x0 && x < x1 && y >= y0 && y < y1))) return [];
    const decks = levels.filter((l) => l.level > 0);
    const inBox = (x: number, y: number) => x >= x0 && x < x1 && y >= y0 && y < y1;
    // The deck at a statue, or the nearest bit of one within a few metres (it may stand
    // just off the deck's outline, on the pier).
    const deck = (x: number, y: number) => {
      for (let r = 0; r <= 6; r += 1) {
        for (let a = 0; a < (r ? 12 : 1); a++) {
          const px = x + Math.cos((a * Math.PI) / 6) * r, py = y + Math.sin((a * Math.PI) / 6) * r;
          if (!inBox(px, py)) continue;
          for (const l of decks) {
            if (!l.grid.at(px, py)) continue;
            const h = l.sample(px, py);
            if (!Number.isNaN(h)) return h;
          }
        }
      }
      return null;
    };
    const mesh = bridgeMesh(this.charles, box, deck, this.nepomuk);
    for (const l of decks) {
      // (Its own copy of the cells: the mask is also what the deck is drawn by.)
      l.grid.cells = l.grid.cells.slice();
      const step = 1 / RES;
      for (const s of here) {
        const reach = Math.hypot(s.half[0], s.half[1]) + step;
        for (let x = s.x - reach; x <= s.x + reach; x += step / 2) {
          for (let y = s.y - reach; y <= s.y + reach; y += step / 2) {
            if (!inBox(x, y) || !inPedestal(s, x, y, 0.1)) continue;
            const g = l.grid, i = Math.floor((x + g.ox) * g.res), j = Math.floor((g.H - (y + g.oy)) * g.res);
            if (i >= 0 && j >= 0 && i < g.w && j < g.h) g.cells[j * g.w + i] = 0;
          }
        }
      }
    }
    return mesh ? [mesh] : [];
  }

  rooftopAt(x: number, y: number) {
    const tile = this.tileAt(x, y);
    let h = -Infinity;
    if (tile) {
      // Whole buildings may be owned by the adjoining tile.
      for (let i = tile.i - 1; i <= tile.i + 1; i++) for (let j = tile.j - 1; j <= tile.j + 1; j++) {
        const roofs = this.byIndex.get(i * 65536 + j)?.roofSurfaces;
        if (roofs) for (const roof of roofs) h = Math.max(h, roof(x, y));
      }
    }
    return h;
  }

  landingAt(x: number, y: number, z: number) {
    const below = this.below(x, y, z), top = this.rooftopAt(x, y);
    if (top > below.h && top <= z + 0.6) return { ...below, h: top, level: ROOFTOP };
    return below;
  }

  // Height of a level at a point: of the ground at level 0, of a bridge or tunnel
  // level where it is (NaN elsewhere).
  levelAt(x: number, y: number, level: number, fallback = true) {
    if (level === ROOFTOP) return this.rooftopAt(x, y);
    if (level === 0) return this.terrainAt(x, y);
    const t = this.tileAt(x, y);
    if (t) for (const l of t.levels) {
      if (l.level !== level || !l.grid.at(x, y)) continue;
      const h = l.sample(x, y);
      return Number.isFinite(h) || !fallback ? h : this.terrainAt(x, y);
    }
    return NaN;
  }

  // The bridge closest above the ground at a point, where it's a guess which one
  // something is on: the level and its height, or null.
  lowestBridge(x: number, y: number) {
    const t = this.tileAt(x, y);
    let best: { level: number; h: number } | null = null;
    if (t) for (const l of t.levels) {
      if (l.level <= 0 || !l.grid.at(x, y) || (best && l.level > best.level)) continue;
      best = { level: l.level, h: this.levelAt(x, y, l.level) };
    }
    return best;
  }

  // Whether a bridge level at a point is the railway's deck: one of its tracks within `by` m.
  // (A track's own bridge is 4.4 m wide, and the map has them as decks since November 2026.)
  railDeckAt(x: number, y: number, level: number, by = 5) {
    const t = this.tileAt(x, y);
    return !!t && t.railDecks.some((r) => r.level === level
      && r.pts.some((p, i) => i + 1 < r.pts.length && segDist(x, y, p, r.pts[i + 1]) <= by));
  }

  // Height of what's underfoot at a point on a level: the ground (0), a bridge or a
  // tunnel. Without a level, a guess: a bridge, unless it's high over open ground (a
  // street under a flyover).
  surfaceAt(x: number, y: number, level?: number, nearZ?: number) {
    if (level !== undefined) {
      const h = this.levelAt(x, y, level);
      if (level && Number.isFinite(h)) return h;
      const ground = level ? this.terrainAt(x, y) : h;
      // A front wheel can already be in the bore while the vehicle
      // centre is still outside. The interpolated headwall may itself
      // be within climbing reach. Prefer a closer tunnel floor there.
      if (level !== ROOFTOP && nearZ !== undefined) {
        const delta = Math.abs(ground - nearZ);
        // A bore can change negative grids just before the exit. For
        // wheels still in the preceding section, compare that floor
        // with the hillside even when the latter is within reach.
        if (delta <= CLIMB && (level > 0 || (level === 0 && ground <= nearZ))) return ground;
        let best = ground, distance = Math.min(delta, CLIMB);
        for (const l of this.tileAt(x, y)?.levels ?? []) {
          if (l.level === level || (delta <= CLIMB && l.level >= 0) || !l.grid.at(x, y)) continue;
          const z = l.sample(x, y), d = Math.abs(z - nearZ);
          if (d < distance) { distance = d; best = z; }
        }
        return best;
      }
      return ground;
    }
    return this.guess(x, y).h;
  }

  guess(x: number, y: number) {
    const g = this.terrainAt(x, y), b = this.lowestBridge(x, y);
    return b && (b.h - g < CLIMB || this.tileAt(x, y)?.grid.at(x, y)) ? b : { level: 0, h: g };
  }

  heightAt(x: number, y: number) { return this.surfaceAt(x, y); }

  // The bridge level the tram track at a point is on, as the map lists its stretches over
  // decks (0: the ground; undefined on a map that doesn't say, or off the loaded tiles).
  railLevelAt(x: number, y: number) { return this.tileAt(x, y)?.railLevel?.(x, y); }

  // What something in the air at height z has under it and over it at a point: the
  // bridge deck or the ground it would come down on (`level`, `h`), and the lowest
  // deck above it (`roof`, Infinity under the open sky).
  below(x: number, y: number, z: number) {
    const t = this.tileAt(x, y);
    let level = 0, h = this.terrainAt(x, y), roof = Infinity;
    if (t) for (const l of t.levels) {
      if (l.level <= 0 || !l.grid.at(x, y)) continue;
      const d = this.levelAt(x, y, l.level);
      if (d > z + CLIMB) roof = Math.min(roof, d);
      else if (d > h) { level = l.level; h = d; }
    }
    return { level, h, roof };
  }

  // Keep track of whether someone or something (anything with x and y) is on the
  // ground, a bridge or in a tunnel: onto a bridge or into a tunnel where it meets the
  // ground (or the level it's on), off it where it ends. Sets `level` and `gz` (the
  // height underfoot) on it; returns the level.
  track(who: Tracked) {
    const numericHint = typeof who.hint === 'number' ? who.hint : undefined;
    const roadLevel = who.roadLevel ?? numericHint ?? (who.s !== undefined ? spanLevel(who.e?.levels, who.s) : undefined);
    // (Asked again when tiles have come or gone, even of someone who hasn't moved: the ground
    // under them can be another now. Solved ground lets nobody move who isn't at its height.)
    if (who._tx === who.x && who._ty === who.y && who.level !== undefined && numericHint === undefined
      && who._terrainRevision === this.terrainRevision && (roadLevel === undefined || roadLevel === who.level)
      && (!who.grounded || who.level === 0)) return who.level;
    // Moved far since last time (put somewhere else): where it was says nothing.
    if (who._tx !== undefined && who._ty !== undefined && Math.abs(who.x - who._tx) + Math.abs(who.y - who._ty) > 12) who.level = undefined;
    who._tx = who.x;
    who._ty = who.y;
    who._terrainRevision = this.terrainRevision;
    const { x, y } = who, t = this.tileAt(x, y);
    // (Nothing is loaded here yet: what it's on isn't known, so once it is that's worked out
    // as for someone just put here.)
    if (!t) who._tx = Infinity;
    if (who.overboard) {
      // Fallen below the deck, what's under it then (not the deck it fell past).
      const level = who.overboard.down ? this.below(x, y, who.overboard.z - FASCIA - CLIMB).level : who.level ?? who.overboard.level;
      who.level = level;
      who.gz = this.surfaceAt(x, y, level);
      return level;
    }
    if (who.level === ROOFTOP) {
      const top = this.rooftopAt(x, y);
      if (Number.isFinite(top)) { who.gz = top; return ROOFTOP; }
      who.level = undefined;
    }
    if (roadLevel !== undefined) {
      who.hint = undefined;
      // A named level is useful only where its own deck or tunnel actually
      // exists. If missing, don't put the car on an unrelated crossing level.
      if (roadLevel && t) for (const l of t.levels) {
        if (l.level !== roadLevel || !l.grid.at(x, y)) continue;
        const h = l.sample(x, y);
        if (Number.isFinite(h)) { who.level = roadLevel; who.gz = h; return roadLevel; }
      }
      who.level = 0;
      who.gz = this.terrainAt(x, y);
      return 0;
    }
    if (!t?.levels.length || who.grounded) {
      who.level = 0;
      who.gz = this.terrainAt(x, y);
      return 0;
    }
    if (who.level === undefined) {
      // Someone on a street knows whether it's a bridge or a tunnel; anyone else, a guess.
      const hint = who.hint ?? (who.e ? (who.e.tunnel ? 'tunnel' : who.e.bridge ? 'bridge' : 'ground') : undefined);
      who.hint = undefined;
      let level = hint === 'ground' ? 0 : hint === undefined ? this.guess(x, y).level : NaN;
      // Its street's own level where the map gives one (and the level is here).
      const named = who.e?.level;
      if (Number.isNaN(level) && named !== undefined && t.levels.some((l) => l.level === named && l.grid.at(x, y))) level = named;
      if (Number.isNaN(level)) {
        // The level of that kind nearest the ground here.
        level = 0;
        for (const l of t.levels) {
          if ((hint === 'bridge') !== (l.level > 0) || !l.grid.at(x, y)) continue;
          if (!level || Math.abs(l.level) < Math.abs(level)) level = l.level;
        }
      }
      who.level = level;
    } else {
      const z = who.gz ?? this.terrainAt(x, y), here = this.levelAt(x, y, who.level);
      // What there is to be on here, and how far up or down from where it was.
      let reach: number | undefined, reachD = CLIMB, near = 0, nearD = Infinity;
      const g = this.terrainAt(x, y);
      const consider = (level: number, h: number) => {
        const d = Math.abs(h - z);
        // Within reach of where it was, or where the level meets the ground here (a
        // tunnel's portal, a bridge's end), for something on the ground.
        const at = who.level === 0 ? Math.min(d, Math.abs(h - g)) : d;
        if (at < reachD && level !== 0) { reach = level; reachD = at; }
        if (d < nearD) { near = level; nearD = d; }
      };
      consider(0, g);
      for (const l of t.levels) if (l.grid.at(x, y)) consider(l.level, this.levelAt(x, y, l.level));
      if (who.level === 0) {
        // Onto a bridge or into a tunnel at its end; or, over a river, back onto the
        // bridge (a tram that came in from beyond the loaded tiles, say).
        if (reach !== undefined) who.level = reach;
        else if ((who.onFoot ? this.walkCell(t, x, y, z) : t.grid.at(x, y)) === 255) {
          const b = this.lowestBridge(x, y);
          if (b) who.level = b.level;
        }
      } else if (Number.isNaN(here) || Math.abs(here - z) > 2 * CLIMB) {
        // Off the end of this level: onto whatever is within reach (another level, or
        // the ground), else the nearest.
        who.level = reach ?? (Math.abs(this.terrainAt(x, y) - z) < CLIMB ? 0 : near);
      }
    }
    who.gz = this.surfaceAt(x, y, who.level);
    return who.level;
  }

  // Use the fitted railway bed for the train's bogies, without raising
  // a road or footpath passing beneath a carried approach.
  railGroundFor(who: Tracked, x: number, y: number, angle: number) {
    const tile = this.tileAt(x, y);
    if (tile?.railDecks.length) {
      // A freshly loaded probe can start in midair over a street. Give it
      // the surveyed track's deck before asking the generic level tracker.
      const level = trainDeck(tile.railDecks, x, y, angle, k =>
        tile.levels.some(l => l.level === k && l.grid.at(x, y) && Number.isFinite(l.sample(x, y))));
      if (level !== undefined) who.hint = level;
    }
    const raw = this.groundFor(who,x,y);
    if (tile?.solved?.covers(x, y)) return raw;
    const runs = railData(this.index,this.keyAt(x,y)).grades;
    return runs ? gradeSampler(runs,this.ref)(who.level ?? 0,x,y,raw) : raw;
  }

  // Height at (x, y) for someone at `who` (as track): a car's wheels, a tram's bogies.
  groundFor(who: Tracked, x: number, y: number) {
    return this.surfaceAt(x, y, this.track(who), who.grounded ? undefined : who.gz);
  }

  // Cut away surveyed earth inside a bore, except where the bridge
  // already has an open passage with its own continuous walls.
  needsTunnelCut(who: Tracked) {
    let level = who.level ?? 0;
    // At a tram portal the street and the floor coincide. A pedestrian
    // can still be on level zero looking into the bore. Keep the terrain
    // cut there too, but never when looking down from the road above.
    if (level === 0) {
      const rail = this.railLevelAt(who.x, who.y) ?? 0;
      if (rail < 0 && Math.abs(this.levelAt(who.x, who.y, rail, false) - this.terrainAt(who.x, who.y)) < 1) level = rail;
    }
    return level < 0 && !this.tileAt(who.x, who.y)?.source.ground?.tin?.fit?.boxes
      ?.some(p => inBoxPass(p, who.x, who.y, level));
  }

  // Whether `who` (as track) is in a tunnel with the ground over it: not in the open
  // cutting before its portal, where the tunnel's level already runs (from where it
  // meets the ground) but the ground beside is barely above it.
  buried(who: Tracked) {
    return this.track(who) < 0 && this.terrainAt(who.x, who.y) - (who.gz ?? 0) > CLIMB;
  }

  // Whether something is over `who` (as track): a bridge above it, or the ground above
  // a tunnel. There a round hole opens so it stays in view.
  covered(who: Tracked) {
    const level = this.track(who), z = who.gz ?? 0, t = this.tileAt(who.x, who.y);
    if (this.buried(who)) return true;
    if (t) for (const l of t.levels) {
      if (l.level <= level || !l.grid.at(who.x, who.y)) continue;
      if (this.levelAt(who.x, who.y, l.level) - z > CLIMB) return true;
    }
    return false;
  }

  // Use the same footprint during motion and level selection. Otherwise
  // a clear margin below a bridge triggers recovery onto the deck above.
  private walkCell(t: Tile, x: number, y: number, z: number) {
    let g = t.grid.at(x, y);
    if (g === 255) {
      // Only a sole trunk owner or a partial wall can release a probe.
      // Keep other fixtures, enclosed courtyards and sharp drops solid.
      const stem = t.trunkCells.get(t.grid.indexAt(x, y))?.stem;
      const clear = stem ? Math.hypot(x - stem.x, y - stem.y) > stem.radius : !t.grid.at(x, y, true);
      if (clear && Math.abs(this.terrainAt(x, y) - z) <= .35) g = 0;
    }
    return g;
  }

  // Collision cell at (x, y) for someone at height z on `level`: on a bridge, its
  // parapets are solid wherever the ground beside is well below or above it; in a
  // tunnel, its walls; on the ground, a bridge overhead or a tunnel below is no wall,
  // and one at its height is open.
  cellAt(x: number, y: number, level: number, z: number, walking = false) {
    const t = this.tileAt(x, y);
    if (!t) return 255;
    if (level === ROOFTOP) return Math.abs(this.rooftopAt(x, y) - z) <= CLIMB ? 0 : 255;
    if (t.solved?.covers(x, y)) {
      const cell = t.grid.indexAt(x, y), stem = walking ? t.trunkCells.get(cell)?.stem : undefined;
      // (Beside a trunk one walks right up to it, as in `walkCell`.)
      const held = t.solved.held(t.grid, cell) && !(stem && Math.hypot(x - stem.x, y - stem.y) > stem.radius);
      return t.solved.open(x, y, z, cell, CLIMB, held) && !(level === 0 && this.facades.stepAt(x, y)) ? 0 : 255;
    }
    const g = walking && !level ? this.walkCell(t, x, y, z) : t.grid.at(x, y);
    // (The steps up to a doorway are too small for the grid: the close-up walls have them.)
    if (level === 0 && g === 0) return this.facades.stepAt(x, y) ? 255 : 0;
    for (const l of t.levels) {
      if (!l.grid.at(x, y)) continue;
      if (Math.abs(this.levelAt(x, y, l.level) - z) < CLIMB) return 0;
    }
    if (level !== 0) return g === 0 && Math.abs(this.terrainAt(x, y) - z) < CLIMB ? 0 : 255;
    return g;
  }

  // The collision grid and ground as `who` meets them (a car, the walker): with the
  // bridge or tunnel it's on or under. Same shape as this.grid.
  view(who: Tracked) {
    this.track(who);
    return (who._view ||= {
      res: RES,
      height: (x, y) => this.surfaceAt(x, y, who.level, who.grounded ? undefined : who.gz),
      at: (x, y) => this.cellAt(x, y, who.level ?? 0, who.gz ?? 0, who.onFoot),
      trunkAt: (x, y) => {
        if (who.level !== 0) return;
        const tile = this.tileAt(x, y);
        return tile?.trunkCells.get(tile.grid.indexAt(x, y));
      },
      rim: (x, y) => {
        const level = who.level ?? 0, over = who.overboard;
        if (over) return this.rimAt(x, y, over.level, over.z) ?? (this.waterAt(x, y) ? 'air' : null);
        return level > 0 ? this.rimAt(x, y, level, who.gz ?? 0) : null;
      },
      water: (x, y) => this.waterAt(x, y) ? this.terrainAt(x, y, true) : NaN,
    });
  }

  // A bridge's edge as a body moving in all three dimensions meets it (a car in the
  // physical handling, physicalHandling.ts), at a point by deck `level` (at height z):
  // the parapet, along the deck's outline PARAPET_W in from it and PARAPET high, as
  // its top, its foot (the deck's edge, FASCIA under it) and the way out of it, back
  // onto the deck from the deck's side, out into the air past it from the outside; the open air past it ('air'), where the
  // deck stands high over the ground or the water; null elsewhere on the deck, or
  // where the collision grid's wall goes all the way up (a building, a statue's pedestal).
  rimAt(x: number, y: number, level: number, z: number): Rim {
    if (level <= 0) return null;
    const stamp = this.terrainRevision * 1024 + this.loaded.size;
    if (stamp !== this.rimStamp || this.rims.size > 100000) { this.rims.clear(); this.rimStamp = stamp; }
    const key = ((level + 64) * 1e6 + Math.floor(x * 8) + 5e5) * 1e6 + Math.floor(y * 8) + 5e5;
    const known = this.rims.get(key);
    if (known !== undefined) return known;
    // Off the deck and high over what's below, with nothing built up to it.
    const drop = (px: number, py: number) => {
      if (Number.isFinite(this.levelAt(px, py, level)) || this.cellAt(px, py, level, z) === 0) return false;
      const below = this.below(px, py, z), roof = this.rooftopAt(px, py);
      return below.h < z - CLIMB && roof < z + PARAPET && roof < below.h + 1;
    };
    let rim: Rim = null, nx = 0, ny = 0, n = 0;
    const here = this.levelAt(x, y, level);
    if (Number.isFinite(here) && this.cellAt(x, y, level, z) === 0) {
      // On the deck within the parapet: away from the drops beside it.
      for (let k = 0; k < 8; k++) {
        const a = (k * Math.PI) / 4, c = Math.cos(a), s = Math.sin(a);
        if (drop(x + c * PARAPET_W, y + s * PARAPET_W)) { nx -= c; ny -= s; n++; }
      }
      const l = Math.hypot(nx, ny);
      if (n && l > 1e-6) rim = { top: here + PARAPET, foot: here - FASCIA, nx: nx / l, ny: ny / l };
    } else if (drop(x, y)) {
      // Just off the deck (the grid's cells are half a metre): still the parapet; past it, air.
      let top = -Infinity;
      for (let k = 0; k < 8; k++) {
        const a = (k * Math.PI) / 4, c = Math.cos(a), s = Math.sin(a), h = this.levelAt(x + c * 0.3, y + s * 0.3, level);
        if (!Number.isFinite(h) || Math.abs(h - z) > CLIMB) continue;
        nx += c; ny += s; top = Math.max(top, h);
      }
      const l = Math.hypot(nx, ny);
      rim = top === -Infinity ? 'air' : l > 1e-6 ? { top: top + PARAPET, foot: top - FASCIA, nx: -nx / l, ny: -ny / l } : null;
    }
    this.rims.set(key, rim);
    return rim;
  }
  // Whether anything stands between two points, for a camera looking at a car: a
  // building over the line, the ground (a slope, a retaining wall), a wall of the
  // collision grid (2.5 m high where there's no roof to say), a fence or hedge, a tree,
  // or another bridge's deck or the parapet of `level`, the deck the car is on (whose
  // surface the line runs along).
  sightBlocked(ax: number, ay: number, az: number, bx: number, by: number, bz: number, level = 0) {
    const n = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / 0.4));
    for (let i = 1; i <= n; i++) {
      const k = i / n, x = ax + (bx - ax) * k, y = ay + (by - ay) * k, z = az + (bz - az) * k;
      const t = this.tileAt(x, y);
      if (!t) return true;
      if (this.rooftopAt(x, y) > z) return true;
      const g = this.terrainAt(x, y), water = this.waterAt(x, y);
      if (g > z - 0.2 && !water) return true;
      if (!water && this.cellAt(x, y, 0, g) && g + 2.5 > z) return true;
      if (fences.blocks(x, y, 0.15, z - g)) return true;
      if (t.trunkCells.has(t.grid.indexAt(x, y)) && z < g + 8) return true;
      for (const l of t.levels) {
        if (l.level === 0 || !l.grid.at(x, y)) continue;
        const h = this.levelAt(x, y, l.level);
        if (l.level !== level && z > h - FASCIA - 0.2 && z < h + PARAPET) return true;
      }
      const rim = level > 0 ? this.rimAt(x, y, level, az) : null;
      if (rim && rim !== 'air' && z < rim.top) return true;
    }
    return false;
  }

  private rims = new Map<number, Rim>();
  private rimStamp = -1;

  // Whether (x, y) is in a passage through a building (under its upper floors), or
  // under a building raised off the ground (see RAISED).
  passageAt(x: number, y: number) {
    const t = this.tileAt(x, y);
    return !!t && (inPassage(t.passages, x, y, 0.5)
      || t.raised.some((rings) => inRing(x, y, rings[0]) && !rings.slice(1).some((h) => inRing(x, y, h))));
  }

  keyAt(x: number, y: number) { return `${Math.floor((x + this.ox) / this.T)}_${Math.floor((y + this.oy) / this.T)}`; }

  // Whether there is a tile (i, j): one of the built map's, or one to make past it.
  has(i: number, j: number) { return this.available.has(`${i}_${j}`) || !!this.country?.covers(i, j); }
  hasAt(x: number, y: number) { return this.has(Math.floor((x + this.ox) / this.T), Math.floor((y + this.oy) / this.T)); }

  // The ground of a tile past the built map: flat outwards from the nearest point of
  // the built map's edge, so it meets the built ground and its own neighbours without
  // a step (the pipeline's outer ring does the same past IPR's terrain).
  edgeHeight(i: number, j: number): Promise<ArrayBuffer> {
    const { cols, rows, terrain } = this.index, n = terrain!.n;
    // No built map (?at=): the hills alone, or flat at the game's level without them.
    if (!cols || !rows) {
      return (this.country?.heights(i, j) ?? Promise.resolve(null))
        .then((hills) => (hills ?? new Uint16Array(n * n).fill(Math.round((this.ref - 100) * 10))).buffer as ArrayBuffer);
    }
    const k = `${Math.max(0, Math.min(cols - 1, i))}_${Math.max(0, Math.min(rows - 1, j))}`;
    if (!this.edgeHeights.has(k)) {
      const url = dataUrl(this.area, `tiles/${k}.height.bin${this.index.gzip ? '.gz' : ''}`);
      const heights = fetchBinary(url, !!this.index.gzip).then((buffer) => {
        if (!buffer || buffer.byteLength < n * n * 2) throw new Error(`Tile ${k}: height data could not be loaded (${url})`);
        if (this.index.format === PACKED_TERRAIN_FORMAT) buffer = unpackHeights(new Uint8Array(buffer), n);
        return new Uint16Array(buffer, 0, n * n);
      });
      heights.catch(() => { if (this.edgeHeights.get(k) === heights) this.edgeHeights.delete(k); });
      this.edgeHeights.set(k, heights);
    }
    // …and from there out to the hills, where the countryside has them.
    return Promise.all([this.edgeHeights.get(k)!, this.country?.heights(i, j) ?? null]).then(([from, hills]) => {
      const flat = edgeGrid(from, n, i, j, cols, rows);
      return (hills ? blendHeights(flat, hills, n, this.T, i, j, cols, rows) : flat).buffer as ArrayBuffer;
    });
  }

  // Tile keys within r metres of (x, y), nearest first (or in no particular order, for
  // a set to look things up in).
  around(x: number, y: number, r: number, sorted = true): string[] {
    const T = this.T, out: [number, string][] = [], keys: string[] = [];
    const i0 = Math.floor((x - r + this.ox) / T), i1 = Math.floor((x + r + this.ox) / T);
    const j0 = Math.floor((y - r + this.oy) / T), j1 = Math.floor((y + r + this.oy) / T);
    for (let i = i0; i <= i1; i++) {
      for (let j = j0; j <= j1; j++) {
        const k = `${i}_${j}`;
        if (!this.has(i, j)) continue;
        const cx = (i + 0.5) * T - this.ox, cy = (j + 0.5) * T - this.oy;
        const d = Math.max(0, Math.hypot(cx - x, cy - y) - T * 0.71);
        if (d <= r) { if (sorted) out.push([d, k]); else keys.push(k); }
      }
    }
    return sorted ? out.sort((a, b) => a[0] - b[0]).map((p) => p[1]) : keys;
  }

  // Shared by rendering and the parking halo. A failed neighbour is retried;
  // missing road evidence must never silently count as an empty street.
  fetchJSON(k: string): Promise<TileJSON> {
    if (!this.jsons.has(k)) {
      const base = dataUrl(this.area, `tiles/${k}`);

      const [i, j] = k.split('_').map(Number);
      const json: Promise<TileJSON> = (this.available.has(k) ? fetch(`${base}.json`).then(async (r): Promise<unknown> => {
        if (!r.ok) throw new Error(`Tile ${k} could not be loaded (${r.status})`);
        return r.json();
      }) : this.country!.tile(i, j)).then((value: unknown) => {
        if (!isTileJSON(value, !!this.index.graphs)) throw new Error(`Tile ${k} has invalid map data`);
        if (this.index.format === PACKED_TERRAIN_FORMAT && this.available.has(k)) unpackGrades(value);
        // (The built map's last tiles end where the map does: the countryside fills the rest.)
        if (this.available.has(k) && this.country?.partial(i, j)) return this.country.whole(value);
        return value;
      });
      json.catch(() => { if (this.jsons.get(k) === json) this.jsons.delete(k); });
      this.jsons.set(k, json);
    }
    return this.jsons.get(k)!;
  }

  // Complete before any cars are published: no removal/repopulation when a
  // neighbour finishes building, and no dependence on the global graph's history.
  async parkingEdges(t: TileJSON): Promise<DriveEdge[]> {
    if (!this.index.graphs) return this.drive.edges; // old maps load a complete graph separately
    const keys: string[] = [];
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
      const key = `${t.i + di}_${t.j + dj}`;
      if (this.has(t.i + di, t.j + dj)) keys.push(key);
    }
    const tiles = await Promise.all(keys.map((key) => this.fetchJSON(key)));
    const graph = new DriveGraph();
    graph.add(tiles.flatMap((tile) => tile.drive || []).sort((a, b) => a.id.localeCompare(b.id)), this.measured, this.beside, this.besideTrams);
    return graph.edges;
  }

  // The surveyed carriageway and parking bays in a tile and its neighbours, for the lane
  // rule (laneMiddle.ts). Each tile has them cut at its edge, so a street's come whole
  // only with the tiles round it.
  async nearSurvey(t: TileJSON) {
    const keys: string[] = [];
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) if (this.has(t.i + di, t.j + dj)) keys.push(`${t.i + di}_${t.j + dj}`);
    const tiles = await Promise.all(keys.map((key) => this.fetchJSON(key)));
    // A companion track may be clipped out of the tile (Poděbradská).
    // Only the first few metres beyond its edge can affect a span.
    const [x0, y0, x1, y1] = t.box;
    const halo: Bounds = [x0 - 10, y0 - 10, x1 + 10, y1 + 10];
    const nearbyTrams = t.rails.some(r => r.kind === 'tram')
      ? tiles.flatMap(other => other.i === t.i && other.j === t.j ? [] : other.rails.flatMap(r => r.kind === 'tram' ? clipLine(r.pts, halo) : []))
      : [];
    return { ...surveyOf(tiles), nearbyTrams };
  }

  // The buildings in a tile and its neighbours that people park for, from the same tiles
  // in the same order whenever the tile is built: how full the cars outside the paid zones
  // are doesn't depend on which neighbour happened to arrive first.
  async parkingBuildings(t: TileJSON) {
    const keys: string[] = [];
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) if (this.has(t.i + di, t.j + dj)) keys.push(`${t.i + di}_${t.j + dj}`);
    const tiles = await Promise.all(keys.map((key) => this.fetchJSON(key)));
    return tiles.flatMap((tile) => tile.buildings.filter((b) => (b.minh ?? 0) < RAISED).map((b) => ({ id: b.id, rings: b.rings, kind: b.kind, h: b.h })));
  }

  // Keys of the tiles that reach within r metres of (x, y), nearest first (or unsorted).
  near(x: number, y: number, r: number, sorted = true): string[] {
    const T = this.T, out: [number, string][] = [], keys: string[] = [];
    const i0 = Math.floor((x - r + this.ox) / T), i1 = Math.floor((x + r + this.ox) / T);
    const j0 = Math.floor((y - r + this.oy) / T), j1 = Math.floor((y + r + this.oy) / T);
    for (let i = i0; i <= i1; i++) {
      for (let j = j0; j <= j1; j++) {
        const k = `${i}_${j}`;
        if (!this.has(i, j)) continue;
        const ax = i * T - this.ox, ay = j * T - this.oy;
        const d = Math.hypot(Math.max(ax - x, 0, x - ax - T), Math.max(ay - y, 0, y - ay - T));
        if (d <= r) { if (sorted) out.push([d, k]); else keys.push(k); }
      }
    }
    return sorted ? out.sort((a, b) => a[0] - b[0]).map((p) => p[1]) : keys;
  }

  binaryUrl(k: string, name: TileBinaryKind) { return `${dataUrl(this.area, `tiles/${k}`)}.${name}.bin${this.index.gzip ? '.gz' : ''}`; }

  // One of a tile's binary files. They are required by the tile's metadata: failure
  // must retry rather than publish flat terrain or absent bridge/building geometry.
  async binary(k: string, name: TileBinaryKind) {
    const url = this.binaryUrl(k, name);
    const buffer = await fetchBinary(url, !!this.index.gzip);
    if (!buffer) throw new Error(`Tile ${k}: required ${name} data could not be loaded (${url})`);
    if (name === 'height' && this.index.format === PACKED_TERRAIN_FORMAT) {
      return unpackHeights(new Uint8Array(buffer), this.index.terrain!.n);
    }
    return buffer;
  }

  // The tiles to draw: those within `drawn` of the point, or everything loaded (within
  // r) when that's no less.
  reach(x: number, y: number, r: number, drawn: number) { return drawn < r ? this.near(x, y, drawn) : this.around(x, y, r); }

  // All of a tile's files at once: its JSON, terrain heights, its bridges' and tunnels'
  // heights (or, from before those, the bare ground where bridges were raised) and
  // IPR's buildings.
  fetchTile(k: string): Promise<TileFiles> {
    if (!this.pending.has(k)) {
      const bin = (name: TileBinaryKind) => this.binary(k, name);
      const json = this.fetchJSON(k);
      if (this.ortho && !this.photos.has(k)) {
        this.photos.set(k, new THREE.TextureLoader().loadAsync(dataUrl(this.area, `cover/ortho/${k}.jpg`)).then((tex) => {
          tex.colorSpace = THREE.SRGBColorSpace;
          tex.anisotropy = 4;
          return tex;
        }).catch(() => null));
      }
      const [i, j] = k.split('_').map(Number);
      const height = !this.index.terrain ? null : this.available.has(k) ? bin('height') : this.edgeHeight(i, j);
      const bare = this.index.terrain && this.bare.has(k) ? bin('bare') : null;
      const levels = this.structures.has(k) ? bin('levels') : null;
      const known = this.iprTiles.get(k);
      const ipr = this.osmBuildings || known === false ? null : known ? bin('ipr') : json.then((t) => (t.ipr ? bin('ipr') : null));
      const files = Promise.all([json, height, bare, ipr, levels]).then(([t, height, bare, ipr, levels]) => {
        for (const [kind, buffer] of [['height', height], ['bare', bare], ['ipr', ipr], ['levels', levels]] as const) {
          if (buffer !== null) validateTileBinary(kind, buffer, { key: k, url: this.binaryUrl(k, kind), n: this.index.terrain?.n, tile: t });
        }
        return { t, height, bare, ipr, levels };
      });
      files.catch(() => { if (this.pending.get(k) === files) this.failed(k); });
      this.pending.set(k, files);
    }
    return this.pending.get(k)!;
  }

  // A tile whose files or build failed is fetched afresh, after a pause (a file that
  // keeps failing would otherwise be asked for every frame).
  failed(k: string) {
    telemetry.count('tileFailures');
    this.pending.delete(k);
    this.jsons.delete(k);
    this.retry.set(k, performance.now() + 2000);
  }

  // Load everything within r now (used at start); returns when done, with the tiles
  // within `drawn` of the point in the scene. A tile that fails (a dropped or cut-short
  // download on a busy machine) is tried again a couple of times, then left for update()
  // to load later, so one bad file never stops the start.
  // (`progress` hears how many of the tiles are in so far, for the loading screen.)
  async loadNow(x: number, y: number, r: number, drawn = r, progress?: (done: number, total: number) => void) {
    this.urgent++;
    try { await this.loadAround(x, y, r, drawn, progress); } finally { this.urgent--; }
  }

  private async loadAround(x: number, y: number, r: number, drawn: number, progress?: (done: number, total: number) => void) {
    this.runJobs(Infinity);
    this.shown = new Set(this.reach(x, y, r, drawn));
    const keys = this.around(x, y, r);
    let done = 0;
    progress?.(0, keys.length);
    await Promise.all(keys.map(async (k) => {
      for (let tries = 1; !this.loaded.has(k); tries++) {
        try {
          await this.build(k, await this.fetchTile(k));
        } catch (e) {
          // fetchTile and build have already called failed(k), so the next try fetches afresh.
          if (tries >= 3) {
            console.warn(`Tile ${k} failed to load at start; it will be tried again shortly`, e);
            this.failed(k);
            return;
          }
          await new Promise((done) => setTimeout(done, 300 * tries));
        }
      }
      const tile = this.loaded.get(k);
      if (tile && this.shown.has(k)) await this.dress(tile);
      progress?.(++done, keys.length);
    }));
  }

  // Which tiles update() works from: those within r, nearest first; those to draw, in
  // the order they are drawn; and those to keep loaded and drawn. They depend only on
  // the view and on which tiles there are, so exactly the same view as last time (as
  // when standing still) gets the same lists back. What has failed, finished or is due
  // is up to update(), every frame.
  private picks(x: number, y: number, r: number, drawn: number, view: View | null = null): Picks {
    const p = this.picked, box = this.country?.box ?? null;
    if (p && p.x === x && p.y === y && p.r === r && p.drawn === drawn && p.view?.h === view?.h && p.view?.spread === view?.spread && p.T === this.T && p.ox === this.ox && p.oy === this.oy
      && p.available === this.available && p.revision === this.availableRevision && p.country === this.country
      && (p.box === null ? box === null : !!box && p.box.every((v, n) => v === box[n]))) return p;
    const around = this.around(x, y, r), near = drawn < r ? this.near(x, y, drawn) : around;
    // Looking along the street, only the tiles in view are drawn (and those round you).
    // Ones already drawn stay drawn when you turn away, so looking back costs nothing.
    const show = view ? near.filter((k) => this.inView(k, x, y, view)) : near;
    // (The countryside's box is copied: it is its contents that decide what it covers.)
    return this.picked = {
      x, y, r, drawn, T: this.T, ox: this.ox, oy: this.oy, view: view && { ...view }, available: this.available, revision: this.availableRevision,
      country: this.country, box: box && [box[0], box[1], box[2], box[3]], around, show, shown: new Set(show),
      keep: new Set(this.around(x, y, r + this.T * 0.5, false)),
      keepDrawn: drawn < r ? new Set(this.near(x, y, drawn + DRAWN_KEEP, false)) : null,
    };
  }

  // Whether tile k lies (partly) within the view's wedge from (x, y), or right by you.
  private inView(k: string, x: number, y: number, view: View) {
    const [i, j] = k.split('_').map(Number), T = this.T;
    const cx = (i + 0.5) * T - this.ox - x, cy = (j + 0.5) * T - this.oy - y, d = Math.hypot(cx, cy);
    if (d < T) return true;
    const off = Math.abs(Math.atan2(Math.sin(Math.atan2(cy, cx) - view.h), Math.cos(Math.atan2(cy, cx) - view.h)));
    return off <= view.spread + Math.asin(Math.min(1, (T * Math.SQRT1_2) / d));
  }

  // Called every frame: starts building the nearest missing tiles within r and drops
  // far ones; of those loaded, the ones within `drawn` of the point get their meshes
  // (with a `view`, only the ones it looks towards).
  update(x: number, y: number, r: number, drawn = r, view: View | null = null, retain?: ReadonlySet<string>) {
    const now = performance.now();
    this.turns.shift()?.();
    this.street = !!view;
    showChristmasLights(SEASON.value.w > .5, WINDOWS.value);
    showChristmasTrees(SEASON.value.w > .5, WINDOWS.value);
    lightSigns(WINDOWS.value);
    for (let n = 0; n < 6 && this.reveal.length; n++) this.reveal.shift()!.visible = true;
    const far = view ? FAR_GROUND.value : 0;
    for (const tile of this.loaded.values()) {
      const g = tile.drawn?.surfaces.group;
      if (!g) continue;
      const [x0, y0, x1, y1] = tile.box;
      g.visible = !far || Math.hypot(Math.max(x0 - x, 0, x - x1), Math.max(y0 - y, 0, y - y1)) <= far;
    }
    const { around, show, shown, keep, keepDrawn } = this.picks(x, y, r, drawn, view);
    const want = around.filter((k) => !((this.retry.get(k) ?? 0) > now));
    for (const k of want.slice(0, 12)) this.fetchTile(k);
    this.shown = shown;
    // One build per worker at a time: first the meshes of tiles coming into view, then
    // the tiles further out.
    for (const k of show) {
      if (this.building + this.dressing.size >= this.workers.size) break;
      const tile = this.loaded.get(k);
      if (tile && !tile.drawn && !tile.dressing && tile.drawAfter <= now) void this.dress(tile);
    }
    while (this.building + this.dressing.size < this.workers.size) {
      const next = want.find((k) => !this.loaded.has(k) && !this.inFlight.has(k));
      if (!next) break;
      this.building++;
      this.inFlight.add(next);
      this.fetchTile(next).then((files) => this.build(next, files, true)).catch((e) => console.error(e)).finally(() => {
        this.building--;
        this.inFlight.delete(next);
      });
    }
    if (!this.upgrading && this.building + this.dressing.size < this.workers.size) this.upgradeVisible(show, now);
    for (const k of [...this.loaded.keys()]) if (!keep.has(k) && !retain?.has(k)) this.drop(k);
    if (now - this.trimmed > 1000) { this.trimmed = now; this.forget(x, y, r); }
    if (keepDrawn) for (const tile of this.loaded.values()) if (tile.shown && !keepDrawn.has(tile.k) && !retain?.has(tile.k)) this.undress(tile);
    // Files fetched ahead for tiles that are now far behind aren't needed any more.
    for (const k of [...this.pending.keys()]) if (!keep.has(k) && !this.loaded.has(k) && !this.inFlight.has(k)) this.pending.delete(k);
    // Photos start with prefetching too: a failed or never-built tile has no drop()
    // call to retire its image. Keep any photo still needed by a live build.
    for (const k of this.photos.keys()) {
      if (!keep.has(k) && !this.loaded.has(k) && !this.inFlight.has(k) && !this.builds.has(k)) this.dropPhoto(k);
    }
    // JSON-only halo, including diagonal neighbours, is slightly larger than the
    // rendered set. Prune by tile coordinates without constructing a new index.
    const ci = Math.floor((x + this.ox) / this.T), cj = Math.floor((y + this.oy) / this.T);
    const reach = Math.ceil(r / this.T) + 3;
    if (ci !== this.jsonRange?.i || cj !== this.jsonRange?.j || reach !== this.jsonRange?.reach) {
      this.jsonRange = { i: ci, j: cj, reach };
      for (const k of this.jsons.keys()) {
        const [i, j] = k.split('_').map(Number);
        if (Math.abs(i - ci) > reach || Math.abs(j - cj) > reach) this.jsons.delete(k);
      }
    }
    this.runJobs(this.sliceMs);
  }

  private sliced<T>(steps: Generator<void, T>): Promise<{ value: T; busy: number }> {
    return new Promise((done, fail) => {
      this.jobs.push({ steps, busy: 0, done: done as (r: { value: unknown; busy: number }) => void, fail });
      if (this.urgent) this.runJobs(Infinity);
    });
  }

  private runJobs(budget: number) {
    const t0 = performance.now();
    while (this.jobs.length && performance.now() - t0 < budget) {
      const job = this.jobs[0], s0 = performance.now();
      try {
        let s;
        do s = job.steps.next(); while (!s.done && performance.now() - t0 < budget);
        job.busy += performance.now() - s0;
        if (!s.done) return;
        this.jobs.shift();
        job.done({ value: s.value, busy: job.busy });
      } catch (e) {
        this.jobs.shift();
        job.fail(e);
      }
    }
  }

  // Forgets the streets of tiles far from (x, y) and from every anchor: without this
  // the graphs, and everything indexed from them, held every tile ever visited.
  forget(x: number, y: number, r: number) {
    if (this.driveBy.size <= this.loaded.size) return;
    const keep = new Set(this.around(x, y, r + this.graphBeyond, false));
    for (const a of this.anchors()) for (const k of this.around(a.x, a.y, ANCHOR_REACH, false)) keep.add(k);
    const drive: DriveEdge[] = [], walk: WalkEdge[] = [], keys: string[] = [];
    for (const k of [...this.driveBy.keys()]) {
      if (keep.has(k) || this.loaded.has(k) || this.builds.has(k)) continue;
      for (const e of this.driveBy.get(k)!) drive.push(e);
      for (const e of this.walkBy.get(k) || []) walk.push(e);
      this.driveBy.delete(k);
      this.walkBy.delete(k);
      keys.push(k);
    }
    if (!keys.length) return;
    this.onForget(this.drive.remove(drive), this.walk.remove(walk), keys);
  }

  // Whether tiles or their meshes are being made.
  get busy() { return this.upgrading === true || this.inFlight.size > 0 || this.dressing.size > 0; }

  // Build a tile (once, however many ask: loadNow and update may both want it).
  // (`sliced`: its parked cars a few milliseconds a frame, see `jobs`.)
  build(k: string, files: TileFiles, sliced = false): Promise<Tile> {
    if (this.loaded.has(k)) return Promise.resolve(this.loaded.get(k)!);
    if (!this.builds.has(k)) {
      const started = performance.now();
      const made = this.buildWithLandmarks(k, files, sliced)
        .then((tile) => { this.retry.delete(k); this.buildTimes.push(performance.now() - started); if (this.buildTimes.length > 256) this.buildTimes.shift(); return tile; })
        .catch((e) => { this.failed(k); throw e; })
        .finally(() => this.builds.delete(k));
      this.builds.set(k, made);
    }
    return this.builds.get(k)!;
  }

  private async buildWithLandmarks(k: string, files: TileFiles, sliced: boolean) {
    const marks = this.landmarks ? (await this.landmarks).filter(l => l.tiles.includes(k)) : [];
    // A cold hospital release calls nearestWalkable before the first draw.
    // The base tiles still have a solid gate at Krč and no terrace at Motol.
    if (marks.some(l => l.name === 'motol' || l.name === 'thomayerova')) {
      await Promise.all(marks.map(l => this.loadLandmark(l)));
      return this.make(k, files, sliced, marks);
    }
    if (marks.every(l => this.landmarkResults.has(l.name) &&
      !l.tiles.some(key => this.loaded.get(key)?.base))) return this.make(k, files, sliced, marks);
    const base = { files, marks, ready: false };
    void Promise.all(marks.map(l => this.loadLandmark(l))).then(() => { base.ready = true; });
    return this.make(k, files, sliced, [], base);
  }

  private upgradeVisible(show: string[], now: number) {
    const ready = (tile: Tile) => tile.base!.ready && tile.drawn && tile.drawAfter <= now;
    for (const k of show) {
      const tile = this.loaded.get(k);
      if (!tile?.base || !ready(tile)) continue;
      // A building can remove ordinary geometry and change collision in adjacent
      // tiles. Publish the connected visible tiles together.
      const group = new Set([tile]);
      for (const member of group) for (const mark of member.base!.marks) for (const key of mark.tiles) {
        const other = this.shown.has(key) ? this.loaded.get(key) : undefined;
        if (other?.base) group.add(other);
      }
      if (![...group].every(ready)) continue;
      this.upgrading = true;
      let arrive!: (ready: boolean) => void;
      const together = new Promise<boolean>(resolve => {
        let left = group.size;
        arrive = ok => {
          if (!ok) resolve(false);
          else if (--left === 0) resolve([...group].every(member =>
            this.loaded.get(member.k) === member && member.shown && this.shown.has(member.k)));
        };
      });
      void Promise.all([...group].map(async member => {
        const base = member.base!;
        let arrived = false;
        try {
          await this.make(member.k, base.files, true, base.marks, undefined, {
            tile: member,
            prepare: () => { arrived = true; arrive(true); return together; },
          });
        } catch (error) {
          console.warn(`Tile ${member.k} could not replace its base meshes`, error);
          member.drawAfter = performance.now() + 2000;
        } finally {
          if (!arrived) arrive(false);
        }
      })).finally(() => { this.upgrading = false; });
      break;
    }
  }

  // A tile without its meshes: what the traffic, the people and the parked cars need.
  async make(k: string, { t, height, bare, ipr, levels }: TileFiles, sliced = false,
    candidates: Landmark[] = [], base?: Tile['base'], replacing?: { tile: Tile; prepare: () => Promise<boolean> }): Promise<Tile> {
    const preview = this.bridgeSurfacePreview ? await this.bridgeSurfacePreview : null;
    t = bridgeSurfaceTile(t, k, preview);
    ({ height, levels } = bridgeSurfaceBuffers(t, k, this.index.terrain?.n, height, levels, preview));
    // Fetch only the adjacent JSON, before any render resources/leases are created.
    // Each street measured once, from the survey round the tile it first comes in, for
    // the street graph and the parked cars' graphs alike. A landmark's placeholder too:
    // measured from its own tile alone, the streets near its edge were kept unmeasured,
    // and the street graph built with them stays when the tile is built again in full.
    const survey = t.drive || t.rails.some(r => r.kind === 'tram') ? await this.nearSurvey(t) : null;
    // Each way's lanes on a two-way street that has more one way than the other, for the
    // traffic and the lane paint alike (laneMiddle.ts, lanesEachWay). (Before the
    // streets are measured: a one-way street's lanes lie from its right kerb.)
    if (t.drive) {
      const signs = await this.trafficSigns;
      if (signs) for (const e of t.drive) {
        if (!e.oneway && e.split === undefined) e.split = signs.paint(e.u, e.v)?.split ?? null;
        // (A one-way street OSM gives no lane count but turn lanes has that many.)
        else if (e.oneway && !e.lanes) e.lanes = signs.paint(e.u, e.v)?.split?.[0] || e.lanes;
      }
    }
    if (t.drive && survey) measureStreets(t.drive, survey, this.measured);
    // (After the split: the lanes beside a tram bed are counted each way.)
    if (t.drive && survey) bedStreets(t.drive, survey, this.measured, this.beside);
    if (t.drive && survey && !location.search.includes('nobesidetrams')) tramStreets(t.drive, survey.trams, this.measured, this.besideTrams);
    const clearanceEdges = base ? [] : await this.parkingEdges(t);
    const nearBuildings = base ? [] : await this.parkingBuildings(t);
    // (A tunnel portal only with its face in this tile: on a map without, it would be buried.)
    const marks = candidates.filter(l => this.landmarkResults.get(l.name) && (!l.face || hasFace(t.stepLines, l.face)));
    // Both Terminal 1 canopies are mapped as buildings with zero clearance.
    // Their replacements supply the roofs. Dropping these two shells also
    // keeps the passage renderer from enclosing the open waiting island.
    const terminal = marks.find(l => l.name === 'prg-terminal-1');
    if (terminal) {
      const roofs = t.buildings.filter(b => b.id === 'way/893795901' || b.id === 'way/900798517');
      if (roofs.length) {
        t = { ...t, buildings: t.buildings.filter(b => !roofs.includes(b)) };
      }
    }
    const invalidovna = marks.find(l => l.name === 'invalidovna');
    if (invalidovna) t = invalidovnaGarden(t, invalidovna);
    const hus = marks.find(l => l.name === 'hus');
    if (hus) t = memorialLawn(t, hus);
    if (marks.some(l => l.name === 'libensky-zamek')) t = libenEntranceGarden(t, this.index);
    if (marks.some(l => l.name === 'ambrozova' && l.home === k)) t = ambrozovaGarden(t, this.index);
    if (marks.some(l => l.name === 'rangherka' && l.home === k)) t = rangherkaGarden(t, this.index);
    // Broad paid sections supply demand; technical strips determine the parking areas.
    const zones = new Zones({ sections: (t.sections || []).map((z) => ({ ...z, inside: z.share })) });
    t = technicalParking(t, zones);
    const canopyBases = new Map<string, Point2>();
    const paths = t.pathBridges;
    if (paths && t.buildings.some(b => b.kind === 'roof')) {
      t = { ...t, buildings: t.buildings.map(b => {
        if (b.kind !== 'roof' || b.minh || b.h < RAISED + .3 || b.shelter) return b;
        const at = landingCanopy(b.rings, paths, t.walk ?? []);
        if (!at) return b;
        canopyBases.set(b.id, at);
        return { ...b, minh: b.h - .3 };
      }) };
    }
    const [x0, y0, x1, y1] = t.box;
    const data = { ...t, size: [x1 - x0, y1 - y0] as Point2, origin: [-x0, -y0] as Point2 };
    const geo = new Geo(data);
    const { platforms, stops: bufferSites, turntables } = stationAt(this.area, this.index.origin, this.index.tile, k);
    const own = t.buildings.filter((b) => b.own);
    // What stands on the ground: not the parts raised well above it (a covered bridge
    // between two buildings, an overhang on pillars), which you walk and drive under.
    const grounded = (b: { id?: string; minh?: number }) => !((b.minh ?? 0) >= RAISED)
      && !(platforms && isShed(b.id))
      && !(b.id === 'way/1175378494' && marks.some(l => l.name === 'royal-palace'));
    if (!this.available.has(k) || this.country?.partial(t.i, t.j)) {
      const ring = (r: Point2[]) => Math.abs(r.reduce((sum, p, n) => sum + p[0] * r[(n + 1) % r.length][1] - r[(n + 1) % r.length][0] * p[1], 0)) / 2;
      this.builtUp.set(k, t.buildings.reduce((sum, b) => sum + (b.own ? ring(b.rings[0]) : 0), 0) / (this.T * this.T));
    }
    if (t.drive && !this.driveBy.has(k)) {
      this.driveBy.set(k, this.drive.add(t.drive, this.measured, this.beside, this.besideTrams));
      this.walkBy.set(k, this.walk.add(t.walk ?? []));
      this.onEdges(this.driveBy.get(k)!, this.walk.fresh, t.buildings.filter(grounded).map((b) => b.rings[0]), k, this.walkBy.get(k)!,
        t.rails.filter((r) => r.kind === 'tram').map((r) => r.pts));
    }
    const ms: Record<string, number> = {};
    let t0 = performance.now();
    const lap = (name: string) => { const t1 = performance.now(); ms[name] = Math.round(t1 - t0); t0 = t1; };
    // Terrain first: everything in the tile stands on it.
    const terrain = this.index.terrain;
    if ((height || levels) && !terrain) throw new Error(`Terrain metadata missing for tile ${k}`);
    // Data from 2026-09-29 on shares the grid points along tile edges with the neighbours.
    const shared = !!terrain && Math.abs((terrain.n - 1) * terrain.step - (x1 - x0)) < 0.01;
    const around = shared ? (di: number, dj: number) => this.byIndex.get((t.i + di) * 65536 + t.j + dj)?.relief?.hm ?? null : null;
    const shade = height && terrain ? relief(height, bare, t.box, terrain.n, terrain.step, this.ref, around, t.terraces, terrain.unit, this.stepLines ? t.stepLines : undefined) : null;
    const heights = levels && terrain ? decodeLevels(levels, terrain.n, t.structures?.length ?? 0, this.ref) : [];
    let lifts: ShellLift[] | undefined;
    if (ipr && shade && this.index.iprRef != null && heights.length) {
      ({ tile: t, lifts } = enclosedWalkways(t, heights, ipr, shade.sample));
    }
    let tin: TinMesh | null = null;
    if (shade && this.tins && (await this.tins).has(k)) {
      const file = this.tinJson ? await fetch(dataUrl(this.area, `tin/${k}.json`)).then((r) => (r.ok ? r.json() as Promise<TinFile> : null))
        : await fetchBinary(dataUrl(this.area, `tiles/${k}.tin.bin.gz`), true).then((b) => (b ? decodeTin(b, t.box) : null));
      if (file) {
        const t1 = performance.now();
        tin = buildTin(file);
        const { sample, labelAt } = tinSampler(tin, this.ref, shade.sample);
        repairWallGaps(tin, t, sample, this.ref);
        // Fitting can replace individual slab outlines. Keep the cached
        // survey intact for the next detail level or visit to this tile.
        if (t.structures?.length) t = { ...t, structures: t.structures.map(s => ({ ...s, polys: s.polys.slice() })) };
        const stairs = stairPortals(t, tin, heights, sample, this.ref);
        t = stairs.tile;
        const grid = bankGrid(tin);
        tin.fit = fitTerrain(tin, t, sample, this.ref, grid, heights, shade.sample);
        if (stairs.portals.length) tin.fit.stairPortals = stairs.portals;
        if (tin.fit.sections) t = { ...t, trees: clearLawnKerb(t, tin.fit.sections) };
        if (tin.fit.banks) t = { ...t, terraces: [...(t.terraces ?? []), tin.fit.banks.terrace] };
        if (tin.fit.cutting) t = { ...t, terraces: [tin.fit.cutting, ...(t.terraces ?? [])] };
        if (tin.fit.portals.length || tin.fit.deckJoints?.length) {
          const road = [...(t.roads.road ?? []), ...portalRoads(tin.fit.portals), ...jointAprons(tin.fit.deckJoints ?? [], t.box, t.drive)];
          t = { ...t, roads: { ...t.roads, road } };
        }
        shade.sample = fittedHeight(sample, tin.fit, this.ref);
        shade.texture.dispose();
        const side = shadeFit(tin.fit, grid, t.box, labelAt);
        Object.assign(shade, tinRelief(tin, shade.sample, side, t.box, 1, true, grid, t.roadGrades ? t.magistrala : undefined), { edges: () => {} });
        ((globalThis as unknown as { __tin?: unknown[] }).__tin ??= []).push({ k, triangles: tin.tri.length / 3, kept: tin.kept, lost: tin.lost, ms: Math.round(performance.now() - t1), texture: (shade.texture.image as { width: number }).width });
        console.info(`tin ${k}: ${tin.tri.length / 3} triangles, steps kept ${tin.kept}, lost ${tin.lost}, ${Math.round(performance.now() - t1)} ms`);
      }
    }
    const pilot = this.roadProfiles && this.available.has(k) && shade ? await this.roadProfiles : null;
    const roadProfile = pilot?.tiles.includes(k) ? pilot.profile : undefined;
    if (shade && roadProfile) shade.sample = withRoadProfile(shade.sample, roadProfile, this.ref);
    const barrandov = marks.find(l => l.name === 'barrandovske-terasy');
    if (barrandov) {
      // The canopy raster predates the restored decks. Keep trees on the cliff below them.
      const onDeck = (x: number, y: number) => barrandov.polygons.some(rings => inPoly(x, y, rings));
      t = { ...t, areas: { ...t.areas, no_trees: [...(t.areas.no_trees ?? []), ...barrandov.polygons] },
        trees: t.trees.filter(([x, y]) => !onDeck(x, y)), shrubs: t.shrubs?.filter(([x, y]) => !onDeck(x, y)) };
    }
    const trial = this.roadSurfaces && this.available.has(k) && shade ? (await this.roadSurfaces)?.get(k) : undefined;
    const lower = preview?.ground.get(k);
    const fits = lower ? [...lower, ...(trial ?? [])] : trial;
    const stairGround = marks.find(l => l.stairGround)?.stairGround;
    const floorModels = marks.filter(hasCustomFloor).map(l => this.landmarkResults.get(l.name)!);
    const grades = floorModels.flatMap(model => landmarkGrades.get(model) ?? []);
    const surfaces = stairGround || grades.length ? [...grades, ...(stairGround ? [stairGround] : []), ...(fits ?? [])] : fits;
    if (shade && surfaces) shade.sample = withRoadSurfaces(shade.sample, surfaces, this.ref, terraceAt(t.terraces));
    if (shade && t.magistrala) shade.sample = withStreetProfile(shade.sample, t.magistrala, 0, this.ref, tin?.fit?.stairs);
    const cycleBridge = fitCycleBridge(t.structures, t.box);
    if (cycleBridge) t = {
      ...t, fences: t.fences?.filter(cycleBridge.keepFence), trees: t.trees.map(cycleBridge.trimCrown),
      areas: { ...t.areas, no_trees: [...(t.areas.no_trees ?? []), cycleBridge.clearance] },
      roads: { ...t.roads, pavement_asphalt: [...(t.roads.pavement_asphalt ?? []), cycleBridge.apron] },
    };
    const underpass = cycleBridge?.walk ?? (shade && t.structures?.some(s => s.kind === 'bridge') ? bridgeWalk(t.walk) : undefined);
    if (shade && underpass) shade.sample = withBridgeWalk(shade.sample, underpass, this.ref, tin?.fit?.stairs);
    // Ground solved apart, where the map lists any for this tile: the last word on heights.
    const solved = shade && this.index.solved?.includes(k) && !location.search.includes('nosolved')
      ? await loadSolved(dataUrl(this.area, `tiles/${k}.solved.bin.gz`), this.ref) : null;
    const edges = this.driveBy.get(k) || [];
    // (An edge that changes level along itself is painted stretch by stretch.)
    // (Paint follows a surveyed street's middle line, cut to the tile and carried by the
    // edge's first piece.)
    const clipped = edges.flatMap((e) => byLevel(e).flatMap((part) => clipLine(part.pts, t.box).map((pts, n) => (
      { pts, u: e.u, v: e.v, hw: e.hw, lanes: e.lanes, split: e.split, oneway: e.oneway, width: e.width, surface: e.surface, bridge: e.bridge, tunnel: e.tunnel, maxspeed: e.maxspeed, named: !!e.name, name: e.bridge ? e.name ?? undefined : undefined, level: part.level, kerb: e.kerb, park: e.park, deck: e.deck,
        ...(e.carriageway?.pts ? { carriageway: { width: e.carriageway.width, middle: 0 }, centre: n ? [] : clipLine(e.carriageway.pts, t.box) } : {}) }))));
    const crossingInfo = (await this.crossingInfo)?.within(t.box, 10);
    // Raised kerbs: the carriageway a kerb's height below the terrain (kerbDrop.ts), for
    // all that stands on the ground here and, in the workers, for the ground itself; lowered
    // at the zebras.
    const kerbs = shade && KERBS ? await this.workers.run('kerbs', {
      crossings: LOWERED ? t.crossings ?? [] : [], refugeCrossings: LOWERED ? t.refugeCrossings : undefined, info: crossingInfo, edges: clipped, road: [...(t.roads.road ?? []), ...(t.roads.sett ?? [])],
      align: !!t.roadGrades, halo: t.kerbHalo,
      box: t.box, low: [...(t.roads.road ?? []), ...(t.roads.sett ?? []), ...(withPatches(t).parking ?? []), ...(t.roads.trambed ?? [])],
      joins: [...railFootprint(tin?.fit?.railBed), ...(t.kerbJoins ?? []), ...(t.structures ?? []).flatMap((s) => s.polys), ...(t.roads.bridge ?? []), ...(t.areas.bridge ?? [])],
    }) : null;
    if (shade && kerbs) shade.sample = withKerbs(shade.sample, kerbs);
    // (The solved ground is the last word, over the kerbs' drop too: it has kerbs of its own,
    // and a deck that is the ground there, an embankment's top, is the ground's height.)
    if (solved && shade) shade.sample = solved.sample(shade.sample);
    const ground: HeightGrid | null = shade && terrain ? { magistrala: t.magistrala, hm: shade.hm, box: t.box, n: terrain.n, step: terrain.step, labels: shade.labels,
      terraces: t.terraces, ...(underpass ? { underpass } : {}), stepLines: this.stepLines ? t.stepLines : undefined, unit: terrain.unit, ref: this.ref, ...(roadProfile ? { roadProfile } : {}), ...(surfaces ? { roadSurfaces: surfaces } : {}), ...(tin ? { tin } : {}), ...(kerbs ? { kerbs } : {}) } : null;
    // Bridges above the ground and tunnels below it, each level with its own heights.
    // (Charles Bridge's cutwaters come off its deck.)
    const structures = clipDecks(cycleBridge?.fitted ?? t.structures ?? [], this.charles.piers, t.box).slice();
    const tileLevels: LevelInput[] | null = this.leveled && terrain ? structures.map((s, i) => {
      const hm = heights[i] ?? new Float32Array(terrain.n * terrain.n).fill(NaN);
      const join = underpass?.charlesJoin?.level === s.level
        ? charlesDeckRamp(underpass, s.level, heightSampler(hm, t.box, terrain.n, terrain.step), this.ref) : undefined;
      const profile = join ?? motolFootbridge(paths, s.level);
      const ramps = profile ? [...(s.ramps ?? []), profile] : s.ramps;
      return { ...s, ramps, heights: { magistrala: t.magistrala, roadLevel: s.level, hm, box: t.box, n: terrain.n, step: terrain.step, ramps, ref: this.ref } };
    }) : null;
    // Path and tram aprons must land on the same fitted deck the car
    // uses. Reading the old lattice here can pull down the outer lane.
    const deckHeight = (l: LevelInput, profile = !!t.roadGrades) => {
      const raw = heightSampler(l.heights.hm, t.box, l.heights.n, l.heights.step);
      const street = withDeckProfile(raw, l.ramps, profile ? t.magistrala : undefined, l.level, this.ref);
      return withDeckEnds(withLandings(street, l.heights.landings), l.heights.deckEnds);
    };
    const landings = t.pathBridges && tileLevels && ground && shade && !underpass ? pathLandings(t.pathBridges,
      tileLevels.map(l => ({ ...l, height: deckHeight(l) })),
      t.terraces ?? [], shade.sample, t.box, this.ref) : [];
    if (ground && shade && landings.length) {
      ground.landings = landings;
      shade.sample = withLandings(shade.sample, landings, tin?.fit?.stairs);
      // A skew slab can continue over a surveyed bank for a few cells.
      // Both walkable levels must agree while the walker changes floors.
      for (const l of tileLevels ?? []) {
        const shared = landings.filter(p => p.level === l.level && p.surveyed && p.length);
        if (shared.length) l.heights.landings = shared;
      }
    }
    if (t.pathBridges?.length && tileLevels && ground?.tin && shade && !underpass) {
      for (const l of tileLevels) {
        const ends = deckEnds(t.pathBridges, { ...l, height: deckHeight(l, true) }, shade.sample,
          t.box, t.walk ?? [], t.drive ?? []);
        if (ends.length) l.heights.deckEnds = ends;
      }
    }
    if (ground && shade && t.deckRails?.length && tileLevels?.some(l => l.deckSurface?.ballast?.length)) {
      const levels = tileLevels.map(l => ({ ...l,
        height: deckHeight(l) }));
      const tracks = t.rails.filter(r => r.kind === 'tram').map(r => r.pts);
      const decks = t.deckRails.filter(r => levels.some(l => l.level === r.level));
      ground.tramTips = tramTips(shade.sample, levels, splitTrams(tracks, decks, levels));
      shade.sample = withTramTips(shade.sample, ground.tramTips);
    }
    let stationGround = shade?.sample;
    if (platforms) {
      const inside = onPolygons(platforms.tops);
      t = { ...t, platforms, areas: { ...t.areas, no_trees: [...(t.areas.no_trees ?? []), ...platforms.tops] },
        trees: t.trees.filter(([x,y]) => !inside(x,y)), shrubs: t.shrubs?.filter(([x,y]) => !inside(x,y)) };
      if (shade) {
        const own = shade.sample, raised = platformFloor(platforms, own, t.box);
        shade.sample = raised;
        if (solved) {
          // (Ground solved apart has its platforms; what stands on them asks for the bed.)
          shade.sample = (x, y, side) => (solved.covers(x, y) ? own : raised)(x, y, side);
          stationGround = (x, y, side) => own(x, y, side) - (!side && solved.covers(x, y) && inside(x, y) ? PLATFORM : 0);
        }
      }
    }
    const hAt = shade ? shade.sample : () => 0;
    lap('terrain');

    // Landmarks reaching into the tile: its buildings in their footprints give way.
    const hide = marks.flatMap((l) => l.polygons);
    if (platforms?.masks) hide.push(...platforms.masks);
    for (const b of t.buildings) if (isStationStairwell(b) || (platforms && isShed(b.id))) hide.push(b.rings);
    // Older theatre footprints stop at the main wall. Its carriage porch on the
    // embankment also has an OSM building, which would fill the three open arches.
    if (marks.some((l) => l.name === 'divadlo')) {
      const porch = t.buildings.find((b) => b.id === 'way/379386266');
      if (porch) hide.push(porch.rings);
    }
    const givesWay = (rings: Point2[][]) => {
      const cx = rings[0].reduce((a, p) => a + p[0], 0) / rings[0].length, cy = rings[0].reduce((a, p) => a + p[1], 0) / rings[0].length;
      return hide.some((r) => inRing(cx, cy, r[0]) && !r.slice(1).some((h) => inRing(cx, cy, h)));
    };

    // Real 3D buildings from IPR where the area has them (unless ?osm), else OSM
    // footprints extruded with roofs on their straight skeletons, each set on the lowest ground
    // under its footprint. In a tile with IPR buildings, the OSM ones IPR doesn't have
    // (noIpr, see ipr_buildings.py) are still extruded.
    const withIpr = !!(!base && t.ipr && !this.osmBuildings && ipr);
    const arrowAxes = t.corridorPaint?.arrowAxes;
    const arrowEdges = arrowAxes ? edges.map(e =>
      arrowAxes[e.id] ? { ...e, carriageway: arrowAxes[e.id] } : e) : edges;
    // Paid-parking colour of each parking area's bay lines.
    // (And the line along each kerbside row in a paid zone: kerbPaint, at the job below.)
    const parkingZones = (t.areas.parking || []).map((rs) => {
      const r = rs[0], cx = r.reduce((a, p) => a + p[0], 0) / r.length, cy = r.reduce((a, p) => a + p[1], 0) / r.length;
      return zones.at(cx, cy)?.category || null;
    });
    // Seeds for the collision grid: points along every street and path in the tile.
    const seeds = stairSeeds(tin?.fit?.stairs);
    if (barrandov) {
      // The garden crosses a tile edge. Its street entrance seeds only the east tile.
      const restaurant = this.landmarkResults.get(barrandov.name);
      const westWalk = restaurant?.localToWorld(new THREE.Vector3(-29, 0, 55));
      if (westWalk) seeds.push(westWalk.x, -westWalk.z);
    }
    for (const e of [...edges, ...(this.walkBy.get(k) || [])]) {
      for (const pts of clipLine(e.pts, t.box)) {
        for (let i = 0; i < pts.length - 1; i++) {
          const [ax, ay] = pts[i], [bx, by] = pts[i + 1], n = Math.ceil(Math.hypot(bx - ax, by - ay) / 3);
          for (let s = 0; s <= n; s++) seeds.push(ax + ((bx - ax) * s) / n, ay + ((by - ay) * s) / n);
        }
      }
    }
    const seedArray = new Float64Array(seeds);
    // The streets, paths and stairs on the ground: where one crosses a step in the
    // terrain, the step's edge is open (stepEdges.ts).
    // (And a bridge's ends: the last metres of the street before it are a flat terrace,
    // pipeline/structures.py's pads, a step over the ground under the bridge, which the
    // street goes on across onto the deck.)
    // (Not the last INTO_TUNNEL m of a way that goes on into a tunnel: it passes under
    // the step there, through the opening in its wall, and the parapet above stays.
    // Divadelní's mouths under Národní; the tunnel's level lets you through below.)
    const walks = this.walkBy.get(k) || [];
    // The lining replaces the bank on the open approaches. Do not leave
    // the bank's parapet, collision or ironwork suspended across them.
    const mouths: Crosser[] = [];
    const tunnelWays = walks.filter(e => e.tunnel && e.pts.length > 1).map(e => ({pts:e.pts,tunnel:true,level:e.level ?? undefined}));
    if (tunnelWays.length && tileLevels) for (const [i, l] of tileLevels.entries()) {
      if (l.kind !== 'tunnel') continue;
      const traffic = [...clipped, ...t.bridgeTracks ?? [], ...t.deckRails ?? []].filter(e => e.level === l.level).map(e => e.pts);
      const floor = deckHeight(l, true);
      if (tin?.fit && !traffic.length && !l.ramps?.length && tileLevels.some(s => s.kind === 'bridge')) {
        const ways = walks.filter(w => w.level === l.level);
        const passage = ways.every(w => w.tunnel && w.hw === 'footway') &&
          viaductWalk(l.polys, ways.map(w => ({ pts: w.pts })), t.box, floor, hAt,
            tileLevels.filter(s => s.kind === 'bridge').map(s => ({ on: onPolygons(s.polys), height: deckHeight(s) })), this.ref);
        if (passage) {
          l.polys = [passage.rings];
          l.heights.ramps = l.ramps = [passage.ramp];
          structures[i] = { ...structures[i], polys: l.polys, ramps: l.ramps };
          for (const end of [passage.ramp.pts.slice(0,3), passage.ramp.pts.slice(-3)]) {
            mouths.push({ pts: end.map(([x,y]) => [x,y]), half: passage.ramp.w/2, hw: 'footway' });
          }
          continue;
        }
      }
      for (const [index, rings] of l.polys.entries()) {
        const landing = tin?.fit && walkLanding(rings, tunnelWays, traffic, l.level, t.box, floor, hAt, this.ref);
        if (landing) {
          // Render the same footprint and grade that the collision mask
          // and level tracker use. Leave the source survey untouched.
          l.polys = l.polys.slice();
          l.polys[index] = landing.rings;
          l.heights.ramps = l.ramps = [...l.ramps ?? [], landing.ramp];
          structures[i] = { ...structures[i], polys: l.polys, ramps: l.ramps };
        }
        const profile = landing?.profile ?? walkBoreProfile(rings, tunnelWays, traffic, l.level, t.box, floor, hAt);
        if (!profile) continue;
        const {sections, width, n, start, end} = profile;
        for (const [i,j] of [[0,start],[n,end]]) mouths.push({
          pts: [sections[i].at(.5), sections[j].at(.5)], half: width / 2, hw: 'footway',
        });
      }
    }
    if (mouths.length && t.utility) t = { ...t, utility: t.utility.filter(([x,y]) =>
      !mouths.some(m => segDist(x,y,m.pts[0],m.pts[1]) < m.half)) };
    const tunnelEnds = [...clipped, ...walks].filter((e) => e.tunnel && e.pts.length > 1).flatMap((e) => [e.pts[0], e.pts[e.pts.length - 1]]);
    const short = (pts: Point2[]) => tunnelEnds.length ? shortenInto(pts, tunnelEnds, INTO_TUNNEL) : [pts];
    const railMouths = (t.bridgeTracks ?? []).filter((r) => r.level < 0 && r.pts.length > 1).flatMap((r) => [r.pts[0], r.pts[r.pts.length - 1]]);
    const crossers = [
      ...mouths,
      ...landingCrossers(landings),
      ...(cycleBridge?.crossers ?? []),
      ...clipped.filter((e) => !e.bridge && !e.tunnel).flatMap((e) => short(e.pts).map((pts) => ({ pts, half: e.width / 2 + 2.5, hw: 'drive' }))),
      ...edges.flatMap((e) => bridgeApproaches(e).map((pts) => ({ pts, half: e.width / 2 + 2.5, hw: 'drive' }))),
      ...walks.filter((e) => !e.bridge && !e.tunnel).flatMap((e) => clipLine(e.pts, t.box).flatMap(short).map((pts) => ({ pts, half: Math.max(1.5, e.width / 2 + 0.5), hw: e.hw }))),
      // The railway's tracks, on the ground and on its decks: a line runs on across a
      // step (the end of a deck's embankment, a wall's terrace under the formation), and
      // at Libeň parapets stood across the tracks in half a dozen places. Not into its
      // tunnels: the parapet over a mouth stays.
      ...[...t.rails.filter((r) => r.kind === 'rail'), ...(t.bridgeTracks ?? []).filter((r) => r.level >= 0)].filter((r) => r.pts.length > 1)
        .flatMap((r) => (railMouths.length ? shortenInto(r.pts, railMouths, INTO_TUNNEL) : [r.pts]).map((pts) => ({ pts, half: RAIL_GAP, hw: 'rail' }))),
    ];
    // What stands in the way: the houses as drawn. With IPR's, the ground they stand on
    // (TileJSON.solid) and the OSM buildings IPR doesn't have; else OSM's footprints. (A
    // monument that is no building on the map stands in the way like one.)
    const iprSolid = withIpr && t.solid
      ? (platforms?.sheds ? openPlatforms(t.solid, platforms) : t.solid) : null;
    // (`shelter`: the stop shelters, as the roofs job draws them and shelterGlass.ts has them.)
    const lines = stopLines(t), marked = t.buildings.some((b) => b.shelter);
    const outlines: Outline[] = [...t.buildings.filter((b) => grounded(b) && (!iprSolid || b.noIpr)).map((b) => ({ rings: b.rings, unsurveyed: !!b.noIpr, shelter: !!shelterOf(b, lines, marked) })),
      ...(iprSolid ?? []).map((rings) => ({ rings })), ...marks.filter((l) => l.solid).flatMap((l) => l.polygons.map((rings) => ({ rings })))];
    if (tileLevels) for (const s of structures) for (const r of s.ramps ?? []) {
      if (r.pier) outlines.push(...r.pier.map(rings => ({ rings })));
    }
    if (iprSolid) {
      const strips = frontagePaving(iprSolid, t.roads, t.box);
      if (strips.length) t = { ...t, areas: { ...t.areas, square: [...(t.areas.square ?? []), ...strips] } };
    }
    const reservedAll = base ? null : await this.furnitureReserved, reserved: number[] = [];
    for (let n = 0; reservedAll && n < reservedAll.length; n += 2) {
      const x = reservedAll[n], y = reservedAll[n + 1];
      if (x > x0 - 4 && x < x1 + 4 && y > y0 - 4 && y < y1 + 4) reserved.push(x, y);
    }
    const tramPaint = this.tramPaint(t, [x0, y0, x1, y1]);
    tramPaint.catch(() => {}); // awaited below
    // Each item belongs to the one tile its point is in; so does each traffic sign.
    const mappedAll = base ? null : await this.furnitureMapped, mapped: number[] = [], kioskSites: number[] = [];
    const mappedSizes = new Map<number, Point2>();
    const signsAll = await this.trafficSigns, signPoints: number[] = [], { stops, boxes } = await this.signalStops, stopCuts: Polygons = [], boxPaint: Polygons = [];
    if (TILE_LOOK.roadPaint && signsAll) for (const e of clipped) {
      const tags = signsAll.paint(e.u, e.v);
      if (tags) Object.assign(e, { tags });
      if (signsAll.turns.has(e.v) || signsAll.turns.has(e.u)) Object.assign(e, { turnLane: true });
    }
    for (let n = 0; signsAll && n < signsAll.points.length; n += 4) {
      const x = signsAll.points[n + 1], y = signsAll.points[n + 2];
      if (x >= x0 && x < x1 && y >= y0 && y < y1) signPoints.push(signsAll.points[n], x, y, signsAll.points[n + 3]);
    }
    // The paid zones' signs, put up from TSK's sections as the tile loads.
    if (signsAll && !location.search.includes('noparkingsigns')) signPoints.push(...parkingSigns(edges, zones, [x0, y0, x1, y1], t.crossings ?? [], (name) => signIndex(signsAll, name)));
    // Tram stop islands: the keep-right board on the nose the cars come up to, and the
    // hatched wedge in front of it (tramIslands.ts); at a stop without an island, the lane
    // the passengers step into (tramStopPaint.ts). Worked out by a tile worker.
    const { islands, stopLanes } = await tramPaint;
    if (signsAll && !location.search.includes('noislandboards')) for (const n of islands) {
      const sign = signIndex(signsAll, 'keep right board');
      if (sign >= 0) signPoints.push(sign, n.x, n.y, n.ang - Math.PI / 2);
    }
    if (TILE_LOOK.roadPaint) stopCuts.push(...islands.flatMap((n) => n.area), ...stopLanes.area);
    for (const l of stopLanes.lanes) this.tramLanes.set(`${Math.round(l.x)},${Math.round(l.y)},${Math.round(l.ang * 10)}`, l);
    const directionsHere = (signsAll?.directions ?? []).filter(s => s.x >= x0 && s.x < x1 && s.y >= y0 && s.y < y1);
    for (let n = 0; mappedAll && n < mappedAll.length; n += 4) {
      const x = mappedAll[n + 1], y = mappedAll[n + 2];
      if (x < x0 || x >= x1 || y < y0 || y >= y1) continue;
      if (mappedAll[n] === KIND.newsstand) kioskSites.push(x, y, mappedAll[n + 3]);
      else {
        const size = this.furnitureSizes.get(n);
        if (size) mappedSizes.set(mapped.length, size);
        mapped.push(mappedAll[n], x, y, mappedAll[n + 3]);
      }
    }
    const furnitureEnabled = reservedAll !== null && !location.search.includes('nofurniture');
    const newsstands = placeNewsstands(t, ground && furnitureEnabled ? kioskSites : [], mapped, reserved, hide, withIpr, hAt);
    const publicSeats = furnitureEnabled && ground && this.available.has(k)
      ? placePublicSeating(this.index, t, hAt, mapped, reserved, newsstands.spots) : [];
    outlines.push(...newsstands.footprints); // keep generated trees and parking clear of the kiosk body
    // The Municipal House canopy has its own OSM roof outside the hall's footprint.
    // Extruding it in front of the landmark puts a solid wall across its balcony.
    const canopy = marks.some(l => l.name === 'obecni') ? 'way/482524693' : null;
    const extrude = own.filter((b) => (!withIpr || b.noIpr) && b.id !== canopy && !newsstands.replaced.has(b.id) && !givesWay(b.rings))
      .map((b) => ({ ...b, base: canopyBases.has(b.id) ? hAt(...canopyBases.get(b.id)!) : Math.min(...b.rings[0].map(([x, y]) => hAt(x, y))), street: streetOf(b.rings[0], edges) }));
    const shapes: Shadower[] = t.buildings.filter(b => grounded(b) && !isStationStairwell(b)).map((b) => ({ rings: b.rings, h: b.h }));
    const bounds: Bounds = [geo.minX, geo.minY, geo.maxX, geo.maxY];
    const source: TileSource = {
      t, size: data.size, origin: data.origin, bounds, ground, levels: tileLevels, masks: [], floor: solved?.passageFloor(tileOpenings(t)), marks, hide,
      lifts, withIpr, ipr: withIpr ? (replacing ? ipr!.slice(0) : ipr) : null, extrude, clipped, crossingInfo, parkingZones,
      tunnelWays, kerbPaint: TILE_LOOK.roadPaint ? kerbPaint(edges, zones, t.box, t.areas.parking, t.crossings) : [],
      arrows: TILE_LOOK.roadPaint && signsAll ? turnArrows(arrowEdges, signsAll.turns, t.box, { road: [...(t.roads.road ?? []), ...(t.roads.sett ?? []), ...(t.roads.trambed ?? [])], bays: withPatches(t).parking ?? [], crossings: t.crossings ?? [], stops, boxes, tramBed: t.roads.trambed ?? [], cuts: stopCuts, red: boxPaint }).concat(islands.flatMap((n) => n.hatch), stopLanes.paint) : [], stopCuts, boxPaint, standing: own.filter(grounded).map((b) => ({ rings: b.rings })),
      shapes, footprints: t.buildings.filter((b) => grounded(b) && !b.part).map((b) => ({ rings: b.rings, h: b.h })), trees: { matrices: new Float32Array(0), colours: new Float32Array(0), yearly: new Float32Array(0), outlines: new Float32Array(0), count: 0, big: 0, shrubs: 0, conifers: 0 },
    };
    // A tile that's in view as soon as it's loaded: its meshes' jobs go to the workers
    // along with this one.
    const early = this.shown.has(k) ? this.meshJobs(k, source) : null;
    early?.catch(() => {});
    const floors = floorModels.flatMap(model => landmarkFloors.get(model) ?? []);
    const landmarkFloor = floors.length ? {
      pavement: floors.flatMap(floor => floor.pavement),
      walls: floors.flatMap(floor => floor.walls),
      replacedWalls: floors.flatMap(floor => floor.replacedWalls ?? []),
    } : undefined;
    const collisionData = { size: data.size, origin: data.origin, areas: withPatches(t), roads: t.roads,
      buildings: outlines, walls: base ? [] : t.walls, sheds: base ? [] : t.sheds ?? [],
      passages: t.passages || [], levels: !!tileLevels, crossers, stepEdges: !location.search.includes('nostepedges') };
    const collisionJob = { data: collisionData, seeds: seedArray, ground, box: bounds,
      structures: tileLevels ? structures : [] };
    const transfer = [seedArray.buffer];
    lap('send');
    const land = base ? null : await this.workers.run('land', {
      ...collisionJob, landmarkFloor, solved: solved?.rects,
      replacedCityWalls: marks.flatMap(l => l.cityWall ? [l.cityWall] : []),
      data: { ...collisionData, fences: t.fences, crossings: t.crossings ?? [], refugeCrossings: t.refugeCrossings, roadEdges: clipped,
        bbox: this.index.bbox_wgs84, trees: t.trees, shrubs: t.shrubs, canopy: t.canopy, tracks: t.rails, utility: t.utility, walk: t.walk ?? [],
        mapped: new Float32Array(mapped), mappedSizes: mappedSizes.size ? mappedSizes : undefined,
        signs: signsAll && !location.search.includes('nosigns') ? { names: signsAll.names, cols: signsAll.cols, points: new Float32Array(signPoints) } : undefined,
        directions: signsAll && !location.search.includes('nosigns') ? directionsHere : undefined,
        reserved: new Float32Array(reserved), structures: structures.flatMap(l => l.polys),
        furnitureBuildings: [...t.buildings.map(b => ({ rings: b.rings })), ...hide.map(rings => ({ rings })), ...newsstands.footprints],
        furnitureEnabled, plannedFurniture: newsstands.spots.concat(publicSeats) },
      bridges: (tileLevels || []).filter(l => l.level > 0).map(l => l.heights),
      levelHeights: (tileLevels || []).map(l => ({ level: l.level, heights: l.heights })),
    }, transfer);
    const collision = land ?? await this.workers.run('baseLand', collisionJob, transfer);
    if (!replacing && this.loaded.has(k)) return this.loaded.get(k)!;
    lap('workers');
    source.masks = collision.masks;
    if (land) source.trees = land.trees;
    const onLevels: TileLevel[] = collision.masks.map(mask => {
      const input = tileLevels?.find((l) => l.level === mask.level);
      return {
        level: mask.level, grid: new Grid(geo, RES, null, mask.cells),
        sample: input ? deckHeight(input, true) : () => NaN,
      };
    });
    const roads = [...(t.roads.road || []), ...(t.roads.sett || []), ...(t.roads.dirt || [])];
    const grid = new Grid(geo, RES, null, collision.cells);
    grid.wallCells = collision.wallCells;
    if (solved) {
      solved.levels(onLevels, cells => new Grid(geo, RES, null, cells), grid.w * grid.h, CLIMB);
      solved.block(grid, CLIMB, solved.building(outlines, (t.fences ?? []).filter(f => f.kind === 'hedge')), land?.standing);
    }
    const tile: Tile = {
      solved: solved ?? undefined,
      onStairs: stairClearance(tin?.fit?.stairs),
      // The pavement can extend into a courtyard hole in the building mask.
      // Leave that space open even when the older OSM passage ends inside it.
      authoredPassages: landmarkFloor && [...landmarkFloor.pavement, ...landmarkFloor.walls],
      k, i: t.i, j: t.j, box: t.box, passages: t.passages || [], raised: t.buildings.filter((b) => !grounded(b)).map((b) => b.rings), grid, trunkCells: new Map(), levels: onLevels, railDecks: (t.bridgeTracks ?? []).filter((r) => r.level > 0), cars: [], ms,
      source, shown: false, dressing: null, drawn: null, drawMs: {}, drawAfter: 0, fixtures: [], ticketMachines: [],
      roads, crossers, poles: [], fences: [], furniture: [], signs: null, directions: null,
      relief: shade, sample: floorModels.reduce((sample, model) => withEntranceSteps(model, sample), shade?.sample),
      water: (t.areas.water || []).map((rings) => {
        const xs = rings[0].map((p) => p[0]), ys = rings[0].map((p) => p[1]);
        return { rings, box: [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)] as Bounds };
      }),
      weirs: t.weirs || [], base, railLevel: t.deckRails ? deckRailLevel(t.deckRails) : undefined,
    };
    const key = t.i * 65536 + t.j;
    if (!land) {
      this.loaded.set(k, tile);
      this.byIndex.set(key, tile);
      this.last.i = NaN;
      this.terrainRevision++;
      if (this.shown.has(k)) void this.dress(tile, early ?? undefined);
      return tile;
    }
    const vitkov = marks.some(l => l.name === 'vitkov') && this.landmarkResults.get('vitkov');
    if (vitkov) {
      const terrace = vitkovTerrace(vitkov, geo, RES);
      if (terrace) onLevels.push(terrace);
    }
    const walls = wallMesh(land.walls);
    const fenceRows = fenceMeshes(land.fences, this.streetFurniture);
    // Keep the bridge cutaway clear of its overhead crash barriers.
    if (onLevels.some(l => l.level > 0) && land.fences.rail.position.length)
      cutAway(fenceRows.rail.material, 'bridge-rail');
    const sheds = shedMesh(land.sheds);
    const furniture = furnitureMeshes(land.furniture, this.streetFurniture);
    const signs = land.signs && signsAll ? signMesh(land.signs, signsAll) : null;
    const directions = land.directions ? directionMesh(land.directions, directionsHere) : null;
    for (const m of [signs, directions]) if (m) m.visible = this.streetFurniture;
    const statues = this.statueFixtures(onLevels, t.box);
    const allSections = fences.sections(k, land.fences.sections, fenceRows);
    const fenceSections = solved ? solved.foldSections(allSections) : allSections;
    // The overhead wires over the tram tracks, at the height of the bridge deck a track
    // is on (as ground.ts lays the tracks) or of the ground: the deck the map names for
    // that stretch (deckRails), or with an older map the lowest one there.
    const decks = onLevels.filter((l) => l.level > 0).sort((a, b) => a.level - b.level);
    const railLevel = t.deckRails ? deckRailLevel(t.deckRails) : null;
    const trackAt = (x: number, y: number) => {
      const named = railLevel?.(x, y);
      for (const l of decks) {
        if ((railLevel && l.level !== named) || !l.grid.at(x, y)) continue;
        const h = l.sample(x, y);
        if (!Number.isNaN(h)) return h;
      }
      return hAt(x, y);
    };
    const { meshes: wires, posts: poles } = overheadWires(t.rails.filter((r) => r.kind === 'tram' && !r.tunnel).map((r) => r.pts), outlines.map((b) => b.rings[0]), trackAt, hAt, (x, y) => roads.some((rings) => inPoly(x, y, rings)),
      (x, y) => x >= x0 && x < x1 && y >= y0 && y < y1, survey?.nearbyTrams, decks.length ? (x, y, z) => {
        let roof = Infinity;
        for (const l of decks) if (l.grid.at(x, y)) {
          const h = l.sample(x, y);
          if (h > z + CLIMB) roof = Math.min(roof, h - FASCIA);
        }
        return roof;
      } : undefined);
    // Garlands across the shopping streets in Advent (christmasLights.ts).
    const lights = christmasLights([...(t.drive ?? []), ...(t.walk ?? [])], outlines.map((b) => b.rings[0]), hAt,
      (x, y) => x >= x0 && x < x1 && y >= y0 && y < y1);
    lap('meshes');

    const inside = (x: number, y: number) => x >= x0 && x < x1 && y >= y0 && y < y1;
    const parking = parkCarsSteps({
      data, edges, clearanceEdges, zones, buildings: location.search.includes('oldparking') ? null : nearBuildings, r: rng(Math.floor(hash(`${this.area}/${k}`) * 1e9)), night: this.night,
      shares: new Map((t.sections ?? []).map((s) => [s.code, s.share])), inside, height: shade?.sample,
      terrace: (x, y) => !!this.terrace?.(x, y),
      obstacles: (function* () {
        yield* land.trunkCells.values();
        yield* parkingRailings(fenceSections, hAt);
        yield* tramIslands(t.roads.trambed ?? [], roads, (t.sections ?? []).flatMap(s => s.bays ?? []));
        const stairs = tin?.fit?.stairs;
        yield* stairLandings(notSurveyed(groundStairs(t.walk), t.flights, stairs), stairs);
        if (tin?.fit?.surfacePaths) yield* coveredWalks(tin.fit.surfacePaths);
        yield* parkingAisles(t.walk ?? [], t.drive ?? [], t.lots?.map((lot) => lot.rings) ?? t.areas.parking ?? []);
      })(),
      // No parking inside passages, or at a bus stop.
      solid: (x, y) => (inside(x, y) ? grid.at(x, y) !== 0 || inPassage(t.passages || [], x, y, 1) || !!this.noParking?.(x, y) : false),
    });
    // A tile that update() asked for parks its cars a few milliseconds a frame (`jobs`);
    // the same cars as at once, only later. (`parking`: the time it took on the main
    // thread, `parkingWait`: the time between.)
    const { value: { cars }, busy } = sliced ? await this.sliced(parking) : { value: finish(parking), busy: 0 };
    lap('parking');
    if (sliced) { ms.parkingWait = ms.parking - Math.round(busy); ms.parking = Math.round(busy); }
    for (const c of cars) c.level = 0; // (nobody parks on a bridge or in a tunnel)
    const handrails = underpass ? bridgeStairRails(underpass, this.ref) : null;
    // A Christmas tree on this tile's square: solid if the tile is built in the weeks it stands.
    const firs = this.christmasTrees.filter((c) => inside(c.x, c.y)).flatMap((c) => {
      if (SEASON.value.w > .5) stampChristmasTree(c, grid, land.trunkCells);
      return christmasTree(c, hAt, land.trees);
    });
    const canopies = platforms && stationGround ? stationSheds(own, platforms, platformGrade(stationGround, t.box)) : [];
    if (turntables?.length && stationGround) canopies.push(...depotTurntables(turntables,
      t.rails.filter(r => r.kind === 'rail').map(r => r.pts), stationGround));
    const terminals = railData(this.index,k).stops;
    const railStops = terminals ? [...terminals, ...(bufferSites ?? []).filter(([x,y]) =>
      !terminals.some(([a,b]) => Math.hypot(a-x,b-y)<1))] : bufferSites;
    if (railStops && stationGround) canopies.push(...bufferStops(railStops, stationGround, this.ref));
    const stairwells = stationStairwells(own, shade?.sample, this.ref);
    Object.assign(tile, {
      trunkCells: land.trunkCells, cars,
      fixtures: [walls, ...(handrails ? [handrails] : []), fenceRows.fence, fenceRows.hedge, fenceRows.rail, fenceRows.railing, fenceRows.chain, ...(sheds ? [sheds] : []), ...wires, ...lights, ...firs, ...statues, ...stairwells, ...canopies],
      ticketMachines: land.furniture.spots.filter(p => p.kind === KIND.ticketMachine || p.kind === KIND.touchTicketMachine),
      poles, fences: fenceSections, furniture, signs, directions,
    } satisfies Partial<Tile>);
    const skyEntry: TileSky = { shapes, texture: null, tileBox: t.box, ground, refresh: null };
    solved?.fold(walls);
    const publish = () => {
      for (const p of poles) posts.add(p);
      fences.add(fenceSections);
      streetHedges.add(k, fenceSections);
      this.loaded.set(k, tile);
      this.byIndex.set(key, tile);
      // The bins, benches and the rest a car can knock loose (looseFurniture.ts).
      looseFurniture.addTile(k, land.furniture.spots, furniture, land.looseCells, grid);
      // The sign posts a car can knock over (signFalls.ts).
      signFalls.addTile(k, land.signPosts, [signs, directions], grid);
      // The young and small trees a car can snap (treeFalls.ts).
      treeFalls.addTile(k, land.breakableTrees, land.trees, grid);
      // The stop shelters' glass a car shatters (shelterGlass.ts).
      shelterGlass.addTile(k, t, grid, tile.sample);
      // The tile's buildings as shadow casters, for its own sky view and its neighbours':
      // their ground next to these buildings is worked out again.
      this.sky.set(key, skyEntry);
      for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) if (di || dj) this.refreshSky(t.i + di, t.j + dj);
      // The neighbours' hill shading along the shared edges, now that this side is known.
      if (shared) for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) this.byIndex.get((t.i + di) * 65536 + t.j + dj)?.relief?.edges();
      this.last.i = NaN;
      this.terrainRevision++;
      if (replacing) {
        // Parking is generated for the detail tile after the street is already in use.
        const occupied = this.anchors();
        for (let i = cars.length - 1; i >= 0; i--) {
          const car = cars[i];
          if (occupied.some(p => Math.hypot(car.x - p.x, car.y - p.y) < car.spec.L / 2 + 3)) cars.splice(i, 1);
        }
      }
      this.onCars(cars, tile);
    };
    if (replacing) {
      const current = () => this.loaded.get(k) === replacing.tile && replacing.tile.shown && this.shown.has(k);
      tile.shown = true;
      let installed = false;
      try {
        await this.assemble(tile, early ?? this.meshJobs(k, source), {
          current, sky: skyEntry, prepare: replacing.prepare,
          publish: () => {
            this.undress(replacing.tile);
            publish();
            replacing.tile.base!.files.ipr = null;
            installed = true;
          },
        });
      } finally {
        if (!installed) this.disposeTileFixtures(tile);
      }
      return tile;
    }
    try {
      publish();
    } catch (error) {
      looseFurniture.removeTile(k);
      signFalls.removeTile(k);
      treeFalls.removeTile(k);
      shelterGlass.removeTile(k);
      for (const p of poles) posts.remove(p);
      fences.remove(fenceSections);
      streetHedges.remove(k);
      this.disposeTileFixtures(tile);
      this.loaded.delete(k);
      this.byIndex.delete(key);
      this.last.i = NaN;
      this.terrainRevision++;
      this.sky.delete(key);
      throw error;
    }
    if (this.shown.has(k)) void this.dress(tile, early ?? undefined);
    return tile;
  }

  // The worker jobs for a tile's meshes: the ground's layers and the buildings.
  private async meshJobs(k: string, s: TileSource): MeshJobs {
    const w = this.workers, { t } = s;
    let buffer = s.ipr;
    s.ipr = null; // (handed over to a worker, so it can't be used twice)
    if (s.withIpr && !buffer) {
      buffer = await this.binary(k, 'ipr');
      validateTileBinary('ipr', buffer, { key: k, url: this.binaryUrl(k, 'ipr'), n: this.index.terrain?.n, tile: t });
    }
    if (buffer && s.lifts?.length) {
      const positions = new Int16Array(buffer, 8, new DataView(buffer).getUint32(0, true)*9);
      for (const { feet, height } of s.lifts) for (const i of feet) positions[i] = height;
    }
    const station = this.stationTracks ? (await this.stationTracks)?.[k] : undefined;
    const hide = t.railClearance ? s.hide.concat(t.railClearance) : s.hide;
    return Promise.all([
      w.run('ground', {
        d: { areas: withPatches(t), roads: t.roads, rails: t.rails, platforms: t.platforms, pathBridges: t.pathBridges, deckRails: t.deckRails, bridgeTracks: t.bridgeTracks,
          railGrades: station ? undefined : railData(this.index,k).grades,
          mapBounds: [-this.ox,-this.oy,this.index.size[0]-this.ox,this.index.size[1]-this.oy],
          railReach: t.railReach?.map((r) => ({ ...r, pts: r.pts.map(([x, y, z]): [number, number, number] => [x, y, z - this.ref]) })), station, weirs: t.weirs, crossings: TILE_LOOK.roadPaint ? t.crossings : [], refugeCrossings: TILE_LOOK.roadPaint ? t.refugeCrossings : undefined, crossingInfo: s.crossingInfo, bbox: this.index.bbox_wgs84, marks: t.marks, utility: t.utility,
          deckStairs: deckStairs(t.walk),
          stairs: notSurveyed(groundStairs(t.walk), t.flights, s.ground?.tin?.fit?.stairs).map(({ pts, width }) => ({ pts, width })), flights: t.flights, ref: this.ref },
        paint: TILE_LOOK.roadPaint, fine: STREET_QUALITY.groundFine, flat: STREET_QUALITY.groundFlat, rasterRoads: !this.ortho && !!s.ground && roadRasterEnabled(), box: s.bounds, edges: s.clipped, tunnelWays: s.tunnelWays, buildings: s.standing, parkingZones: s.parkingZones, kerbPaint: s.kerbPaint, arrows: s.arrows, stopCuts: s.stopCuts, boxPaint: s.boxPaint, ground: s.ground, levels: s.levels,
      }),
      buffer ? w.run('ipr', { buffer, box: t.box, absolute: this.index.iprRef != null, passages: tileOpenings(t), ground: s.ground, floor: s.floor, bbox: this.index.bbox_wgs84, hide, clutter: ROOF_CLUTTER.value > 0.5, footprints: s.footprints }, [buffer]) : null,
      !s.withIpr || s.extrude.length ? w.run('roofs', { buildings: s.extrude, size: s.size, origin: s.origin, ground: s.ground, floor: s.floor, bbox: this.index.bbox_wgs84, water: t.areas?.water ?? [], passages: tileOpenings(t), stops: stopLines(t) }) : null,
    ]);
  }

  // A tile's tram stop paint, from a tile worker: the island noses (their boards and
  // wedges) and the stop lanes. A lane runs on into the tiles round about, so where a halt
  // is near, their streets go too.
  private async tramPaint(t: TileJSON, box: Bounds): Promise<WorkerResults['tramPaint']> {
    const pavementsOf = (a: TileJSON) => [...(a.roads.pavement ?? []), ...(a.roads.pavement_asphalt ?? [])];
    const roadsOf = (a: TileJSON) => [...(a.roads.road ?? []), ...(a.roads.sett ?? [])];
    const tramsOf = (a: TileJSON) => (a.rails ?? []).filter((r) => r.kind === 'tram').map((r) => r.pts);
    const trams = tramsOf(t), [x0, y0, x1, y1] = box;
    const halts = TILE_LOOK.roadPaint ? (await this.tramHalts).filter((h) => h.x > x0 - 60 && h.y > y0 - 60 && h.x < x1 + 60 && h.y < y1 + 60) : [];
    if (!trams.length && !halts.length) return { islands: [], stopLanes: { paint: [], area: [], lanes: [] } };
    const around: TileJSON[] = [];
    if (halts.length) for (const r of await Promise.allSettled([-1, 0, 1].flatMap((di) => [-1, 0, 1].map((dj) => [t.i + di, t.j + dj]))
      .filter(([i, j]) => (i !== t.i || j !== t.j) && this.has(i, j)).map(([i, j]) => this.fetchJSON(`${i}_${j}`)))) if (r.status === 'fulfilled') around.push(r.value);
    // Of the tiles round about, only what lies by these halts (tramStopPaint looks no further).
    const reach = 75, hx0 = Math.min(...halts.map((h) => h.x)) - reach, hy0 = Math.min(...halts.map((h) => h.y)) - reach;
    const hx1 = Math.max(...halts.map((h) => h.x)) + reach, hy1 = Math.max(...halts.map((h) => h.y)) + reach;
    const byHalts = <T,>(lines: T[], ring: (l: T) => Point2[]) => lines.filter((l) => ring(l).some(([x, y]) => x > hx0 && y > hy0 && x < hx1 && y < hy1));
    return this.workers.run('tramPaint', {
      box, pavements: pavementsOf(t), roads: roadsOf(t), trams, crossings: t.crossings ?? [], halts, bays: halts.length ? t.areas?.parking ?? [] : [],
      around: { pavements: byHalts(around.flatMap(pavementsOf), (p) => p[0]), roads: byHalts(around.flatMap(roadsOf), (p) => p[0]),
        trams: byHalts(around.flatMap(tramsOf), (l) => l), crossings: byHalts(around.flatMap((a) => a.crossings ?? []), (l) => l),
        bays: byHalts(around.flatMap((a) => a.areas?.parking ?? []), (p) => p[0]) },
    });
  }

  // Give a loaded tile its meshes (once, however many ask). If the tile has been left
  // behind or dropped by the time they're ready, they're thrown away.
  dress(tile: Tile, jobs?: MeshJobs): Promise<void> {
    tile.shown = true;
    if (tile.drawn) return Promise.resolve();
    if (!tile.dressing) {
      const started = performance.now(), k = tile.k;
      this.dressing.add(tile);
      tile.dressing = this.assemble(tile, jobs ?? this.meshJobs(k, tile.source))
        .then(() => { this.drawTimes.push(performance.now() - started); if (this.drawTimes.length > 256) this.drawTimes.shift(); })
        .catch((e) => {
          // Tried again after a pause, like a tile that failed to load.
          console.warn(`Tile ${k} could not be drawn`, e);
          telemetry.count('tileFailures');
          tile.drawAfter = performance.now() + 2000;
        })
        .finally(() => { this.dressing.delete(tile); tile.dressing = null; });
    }
    return tile.dressing;
  }

  private loadLandmark(l: Landmark): Promise<THREE.Group | null> {
    let pending = this.landmarkModels.get(l.name);
    if (!pending) {
      const survey = () => l.file ? landmarkModel(dataUrl(this.area, l.file), l.plain) : Promise.resolve(null);
      const custom = customLandmark(l.name, this.index);
      pending = (custom ? custom.catch(error => {
        console.warn(`Custom landmark ${l.name} could not be loaded`, error);
        return survey();
      }) : survey()).catch(error => {
        console.warn(`Survey landmark ${l.name} could not be loaded`, error);
        return null;
      });
      pending = pending.then(model => {
        this.landmarkResults.set(l.name, model);
        return model;
      });
      this.landmarkModels.set(l.name, pending);
    }
    return pending;
  }

  private async assemble(tile: Tile, jobs: MeshJobs, replacement?: {
    current: () => boolean;
    sky: TileSky;
    prepare: () => Promise<boolean>;
    publish: () => void;
  }) {
    const { k, source: s } = tile, { t } = s, [x0, y0, x1, y1] = t.box, key = t.i * 65536 + t.j;
    const ms: Record<string, number> = tile.drawMs = {};
    let t0 = performance.now();
    const lap = (name: string) => { const t1 = performance.now(); ms[name] = Math.round(t1 - t0); t0 = t1; };
    const gone = () => replacement ? !replacement.current() : !tile.shown || this.loaded.get(k) !== tile;
    // The landmarks drawn with this tile (each with one tile only, where it mostly is).
    const [{ layers: ownLayers, ms: groundMs, triangles }, iprArrays, roofArrays] = await jobs;
    const layers = tile.solved ? tile.solved.clip(ownLayers) : ownLayers;
    const landmarks = s.marks.filter(l => l.home === k)
      .map(l => this.landmarkResults.get(l.name)).filter((m): m is THREE.Group => !!m);
    const power = tile.base ? null : await this.powerGrid;
    if (gone()) return;
    lap('workers');
    if (groundMs !== undefined) ms.ground = Math.round(groundMs);
    tile.groundTriangles = triangles;
    const crossings = [iprArrays?.facades, roofArrays?.facades].filter((f): f is Float32Array => !!f?.length);
    tile.facades = crossings.length > 1 ? Float32Array.from([...crossings[0], ...crossings[1]]) : crossings[0];
    if (iprArrays) delete iprArrays.facades;
    if (roofArrays) delete roofArrays.facades;
    // How much sky the ground and the walls see: the ground's texture, and a value for each wall vertex.
    const arraysOf = [iprArrays, roofArrays].filter((arrays): arrays is BuildingArrays => arrays !== null);
    const skyBox = [x0, y0, x0 + Math.ceil(Math.max(x1 - x0, y1 - y0) / SKY_STEP) * SKY_STEP, y0 + Math.ceil(Math.max(x1 - x0, y1 - y0) / SKY_STEP) * SKY_STEP];
    const neighboursThen = this.neighbourCount(t.i, t.j);
    const skyResult = tile.base ? null : await this.workers.run('sky', {
      box: t.box, ground: s.ground, shapes: this.shadowersFor(t.i, t.j, s.shapes),
      // postMessage clones these read-only inputs; keep the originals for the meshes below.
      meshes: arraysOf.map((a) => ({ position: a.position, normal: a.normal, facade: a.facade })),
    }).catch((e) => { console.warn(`Sky view of tile ${k} failed`, e); return null; });
    const photo = !tile.base && this.ortho ? await this.photos.get(k) : null;
    const entry = replacement?.sky ?? this.sky.get(key);
    if (gone() || (!tile.base && !entry)) return;
    if (replacement && (!(await replacement.prepare()) || gone())) return;
    let skyTexture: THREE.DataTexture | null = null;
    // `&nosky` in the address leaves the sky view out, to compare with and without it.
    if (skyResult && !location.search.includes('nosky')) {
      skyTexture = new THREE.DataTexture(skyResult.texels, skyResult.n, skyResult.n, THREE.RedFormat, THREE.UnsignedByteType);
      skyTexture.unpackAlignment = 1;
      skyTexture.magFilter = skyTexture.minFilter = THREE.LinearFilter;
      skyTexture.needsUpdate = true;
    }
    if (entry) entry.texture = skyTexture;
    lap('sky');

    const group = new THREE.Group();
    // Where each level is, for drawing what's on it.
    const levelMasks = new Map<number, { texture: THREE.DataTexture; box: number[] }>();
    for (const mask of s.masks) {
      const texture = new THREE.DataTexture(mask.cells, mask.w, mask.h, THREE.RedFormat, THREE.UnsignedByteType);
      texture.unpackAlignment = 1;
      texture.magFilter = texture.minFilter = THREE.LinearFilter;
      texture.needsUpdate = true;
      levelMasks.set(mask.level, { texture, box: [x0, y1, x0 + mask.w / RES, y1 - mask.h / RES] });
    }
    // (A level only the solved ground has, a deck the map's own drawing has as ground: its
    // mask is where the solved floor is, as `SolvedTile.levels` made it.)
    if (tile.solved) for (const l of tile.levels) {
      if (levelMasks.has(l.level)) continue;
      const texture = new THREE.DataTexture(l.grid.cells, l.grid.w, l.grid.h, THREE.RedFormat, THREE.UnsignedByteType);
      texture.unpackAlignment = 1;
      texture.magFilter = texture.minFilter = THREE.LinearFilter;
      texture.needsUpdate = true;
      levelMasks.set(l.level, { texture, box: [x0, y1, x0 + l.grid.w / RES, y1 - l.grid.h / RES] });
    }
    const shade = tile.relief, terrain = this.index.terrain;
    const rails = finishBridgeStone(layers, this.charles, tile.box, tile.source.ground?.underpass?.charlesJoin);
    const surfaces = new Surfaces(layers, { time: this.time, relief: shade ? { texture: shade.texture, box: shade.box, sky: skyTexture ? { texture: skyTexture, box: skyBox } : null } : null, masks: levelMasks, photo: photo ? { texture: photo, box: [x0, y0, x1, y1] } : null });
    if (this.streetFurniture) surfaces.bridgeView(true);
    // Under a tunnel, the ground hides what's below it (the tunnel, the cars in it)
    // except round you (CUTAWAY): the ground's own layers are drawn without depth.
    const boxes = [...(s.ground?.roadSurfaces?.map(p => p.box) ?? []), ...gradeBoxes(t.magistrala),
      ...gradeBoxes(t.roadGrades), ...stairBoxes(s.ground?.tin?.fit?.stairs), ...quayBoxes(s.ground?.tin?.fit)];
    const hidden = shade && terrain && tile.levels.some((l) => l.level < 0) ? depthOnlyGround(shade.hm, t.box, terrain.n, terrain.step,
      boxes.length ? { sample: shade.sample, boxes } : undefined) : null;
    if (hidden && tile.solved) tile.solved.fold(hidden);
    if (hidden) group.add(hidden);
    const buildings = arraysOf.map((arrays, n) => buildingMesh(arrays, (skyResult && !location.search.includes('nosky') ? skyResult.walls[n] : null)));
    tile.roofSurfaces = buildings.map((mesh, i) => roofLookup(mesh, arraysOf[i].parts?.extras));
    for (const mesh of tile.fixtures) if (mesh.name === STAIRWELL_GLASS || mesh.name === STATION_ROOF) tile.roofSurfaces.push(roofLookup(mesh));
    for (const model of landmarks) model.traverse((o) => {
      if (o instanceof THREE.Mesh) tile.roofSurfaces!.push(roofLookup(o));
    });
    const transmission = power ? powerMesh(power, k, this.ref, tile.sample) : null;
    const own = [...buildings, ...(hidden ? [hidden] : []), ...(transmission ? [transmission] : [])];
    // The built Prague map carries local campaigns. A live map elsewhere has its own streets.
    const shelterPrints = this.available.has(k) && roofArrays?.lightboxes ? shelterPrintMesh(roofArrays.lightboxes) : null;
    if (shelterPrints) group.add(shelterPrints);
    // (With the chimneys, the stove pipes of a Christmas market's stalls, in the weeks it stands.)
    const flues = SEASON.value.w > .5 ? this.christmasTrees.flatMap((c) => c.flues && tile.grid.indexAt(c.x, c.y) >= 0 ? [...c.flues] : []) : [];
    const smoking = flues.length ? Float32Array.of(...(iprArrays?.chimneys ?? []), ...flues) : iprArrays?.chimneys;
    const smoke = smoking ? chimneySmoke(smoking, this.scene, flues.length / 3) : null;
    group.add(surfaces.group, ...buildings, ...tile.fixtures, ...landmarks, ...tile.furniture);
    // The signs on house fronts, moved onto the walls as drawn.
    for (const m of [tile.signs, tile.directions]) if (m) mountOnWalls(m, arraysOf);
    if (tile.signs) group.add(tile.signs);
    if (tile.directions) group.add(tile.directions);
    if (transmission) group.add(transmission);
    if (smoke) group.add(smoke);
    // Nothing in a tile ever moves: its matrices are worked out once, not every frame,
    // and the renderer's walk through the scene each frame skips the tile's objects.
    group.traverse((o) => { o.matrixAutoUpdate = false; o.updateMatrix(); });
    group.updateMatrixWorld(true);
    group.updateMatrixWorld = () => {};
    // Its turn to join the scene (at once while loading at the start or after a jump).
    if (!this.urgent && !replacement) {
      await new Promise<void>((go) => this.turns.push(go));
      // Left behind meanwhile: thrown away the way it would have been once drawn.
      if (gone()) { tile.drawn = { group, surfaces, own, smoke, shelterPrints }; this.undress(tile); return; }
    }
    // The tree pages are leased last: if they can't be, nothing is left half done.
    // Publish the replacement collision and meshes in the same frame.
    replacement?.publish();
    if (rails.length) this.onBridgeRails?.(tile.k, rails);
    if (entry && this.neighbourCount(t.i, t.j) !== neighboursThen) this.refreshSky(t.i, t.j);
    if (tile.facades || replacement) {
      for (const [other] of this.passageRooms) if (Math.abs(other.i - tile.i) <= 1 && Math.abs(other.j - tile.j) <= 1) this.dropPassage(other);
      this.lastPassage.z = -2;
    }
    if (!tile.base) this.trees.add(k, s.trees);
    if (this.street && !this.urgent && !replacement && !tile.base) group.traverse((o) => { if (o !== group && o.visible && (o as THREE.Mesh).geometry) { o.visible = false; this.reveal.push(o); } });
    this.scene.add(group);
    buildings.forEach((m, i) => this.facades.register(m, arraysOf[i].streetWalls, tile.box));
    this.joined++;
    tile.drawn = { group, surfaces, own, smoke, shelterPrints };
    lap('meshes');
  }

  // Take a tile's meshes away again; the tile stays loaded.
  undress(tile: Tile) {
    this.dropPassage(tile);
    tile.shown = false;
    const drawn = tile.drawn;
    if (!drawn) return;
    tile.drawn = null;
    tile.roofSurfaces = undefined;
    this.trees.remove(tile.k);
    this.scene.remove(drawn.group);
    // (The landmarks and what stays with the tile go into a new group next time.)
    drawn.group.clear();
    drawn.shelterPrints?.dispose();
    drawn.shelterPrints?.geometry.dispose();
    drawn.surfaces.dispose();
    if (drawn.smoke) dropChimneySmoke(drawn.smoke);
    const sky = this.sky.get(tile.i * 65536 + tile.j);
    if (sky) {
      sky.refresh?.drop();
      this.skyTotals.coalesced += sky.refresh?.coalesced ?? 0;
      this.skyTotals.cancelled += sky.refresh?.cancelled ?? 0;
      sky.refresh = null;
      sky.texture?.dispose();
      sky.texture = null;
    }
    for (const m of drawn.own) {
      this.facades.drop(m);
      m.dispose();
      m.geometry.dispose();
      if (Array.isArray(m.material)) m.material.forEach(disposeTileMaterial);
      else disposeTileMaterial(m.material);
    }
    // What stays with the tile gives up its copy on the graphics card until it's drawn again.
    for (const m of tile.fixtures) { m.dispose(); m.geometry.dispose(); }
    tile.relief?.texture.dispose();
  }

  // The buildings of a tile and the tiles round it that can shade its ground: the outlines
  // reach only so far, so a building across the street in the next tile has to come from there.
  // Of the neighbours' buildings only those within the sky view's reach of this tile go along:
  // the rest were copied to the worker and filled into its height field for nothing (eight
  // tiles' worth for every job). Each building's box is worked out once.
  shadowersFor(i: number, j: number, own: Shadower[]): Shadower[] {
    const out = own.slice(), box = this.sky.get(i * 65536 + j)?.tileBox;
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) {
      if (!di && !dj) continue;
      for (const s of this.sky.get((i + di) * 65536 + j + dj)?.shapes ?? []) {
        if (!box) { out.push(s); continue; }
        let b = shadowerBox.get(s);
        if (!b) {
          b = [Infinity, Infinity, -Infinity, -Infinity];
          for (const [x, y] of s.rings[0]) { b[0] = Math.min(b[0], x); b[1] = Math.min(b[1], y); b[2] = Math.max(b[2], x); b[3] = Math.max(b[3], y); }
          shadowerBox.set(s, b);
        }
        if (b[2] > box[0] - SKY_MARGIN && b[0] < box[2] + SKY_MARGIN && b[3] > box[1] - SKY_MARGIN && b[1] < box[3] + SKY_MARGIN) out.push(s);
      }
    }
    return out;
  }

  neighbourCount(i: number, j: number) {
    let n = 0;
    for (let di = -1; di <= 1; di++) for (let dj = -1; dj <= 1; dj++) if ((di || dj) && this.sky.has((i + di) * 65536 + j + dj)) n++;
    return n;
  }

  // A tile's sky-view texture again, once a neighbour whose buildings it lacked has come.
  refreshSky(i: number, j: number) {
    const key = i * 65536 + j;
    const entry = this.sky.get(key);
    if (!entry?.texture) return;
    entry.refresh ??= new SkyRefresh<Uint8Array>((started) => {
      const job = this.workers.submit('sky', () => {
        started();
        return { box: entry.tileBox, ground: entry.ground, shapes: this.shadowersFor(i, j, entry.shapes), meshes: [] };
      }, [], 'optional');
      return { promise: job.promise.then((result) => result.texels), cancel: job.cancel };
    }, (texels) => {
      if (this.sky.get(key) !== entry || !entry.texture) return;
      (entry.texture.image.data as Uint8Array).set(texels);
      entry.texture.needsUpdate = true;
    });
    entry.refresh.request();
  }

  get streamingStats() {
    let coalesced = this.skyTotals.coalesced, cancelled = this.skyTotals.cancelled;
    for (const entry of this.sky.values()) {
      coalesced += entry.refresh?.coalesced ?? 0;
      cancelled += entry.refresh?.cancelled ?? 0;
    }
    return { ...this.workers.counts, coalesced, cancelled, buildTimes: this.buildTimes, drawTimes: this.drawTimes, drawn: [...this.loaded.values()].filter((t) => t.drawn).length };
  }

  private dropPhoto(k: string) {
    this.photos.get(k)?.then((tex) => tex?.dispose());
    this.photos.delete(k);
  }

  private disposeTileFixtures(t: Tile) {
    disposeFurniture(t.furniture);
    t.signs?.geometry.dispose();
    if (t.directions) disposeDirections(t.directions);
    for (const m of t.fixtures) {
      this.nepomuk.drop(m);
      m.geometry.dispose();
      if (Array.isArray(m.material)) m.material.forEach(disposeTileMaterial);
      else disposeTileMaterial(m.material);
    }
    t.relief?.texture.dispose();
  }

  drop(k: string) {
    const t = this.loaded.get(k);
    if (!t) return;
    this.undress(t);
    this.disposeTileFixtures(t);
    this.sky.delete(t.i * 65536 + t.j);
    this.dropPhoto(k);
    for (const p of t.poles) { posts.remove(p); if (p.loose) looseFurniture.dropBodies(p.loose); }
    looseFurniture.removeTile(k);
    signFalls.removeTile(k);
    treeFalls.removeTile(k);
    shelterGlass.removeTile(k);
    fences.remove(t.fences);
    streetHedges.remove(k);
    this.loaded.delete(k);
    this.byIndex.delete(t.i * 65536 + t.j);
    this.last.i = NaN;
    this.terrainRevision++;
    this.pending.delete(k);
    this.onDrop(t);
  }
}
