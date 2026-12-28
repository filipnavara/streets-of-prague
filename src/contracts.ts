import type { RailProfile } from './map/railGrades.ts';
import type { RoadSurface } from './roadSurfaces.ts';
import type { RoadProfile } from './roadProfiles.ts';
import type { Bounds, GeoData, Point2, Polygons } from './map/geo.ts';
import type { RawStreetEdge } from './network.ts';
import type { Ramp, StepLine, Terrace } from './terrain.ts';
import type { DeckSurface, GroundLevel, GroundResult, GroundRoadEdge, GroundTileData, LevelMask, RefugeCrossings, TunnelWay } from './ground.ts';
import type { TreeSpot, CanopyCells } from './map/vegetation.ts';
import type { FenceBuffers, FenceTile } from './map/fences.ts';
import type { Shed, ShedBuffers } from './map/sheds.ts';
import type { SurveyedStair } from './map/stairs.ts';
import type { WallBuffers } from './map/wallPanels.ts';
import type { BuildingTile } from './map/buildings.ts';
import type { StopLine } from './map/stopShelters.ts';
import type { Footprint } from './facades.ts';
import type { SkyJob, SkyResult } from './map/skyView.ts';
import type { FurnitureData, FurnitureInstances } from './map/furniture.ts';
import type { Crosser } from './stepEdges.ts';
import type { UtilityMark } from './map/utility.ts';
import type { SolvedFloor } from './solvedTerrain.ts';

export interface TerrainMetadata {
  n: number;
  step: number;
  // Metres per unit of the heights (a prototype's centimetres); left out, decimetres.
  unit?: number;
  bare?: string[];
  // Tiles with bridges or tunnels of their own (pipeline/structures.py).
  structures?: string[];
}

// A landmark cut out of IPR's photorealistic mesh (pipeline/landmarks.py): its model,
// the footprint it takes over, the tile it's drawn with and the tiles it reaches into.
// `plain`: it has no tiled roofs, so it's drawn as photographed throughout.
// `solid`: not a building on the map (a monument), so its footprint is what stands in the way.
// App-supplied landmarks can use ordinary map buildings as their fallback.
export interface Landmark {
  name: string;
  file?: string;
  polygons: Point2[][][];
  home: string;
  tiles: string[];
  plain?: boolean;
  solid?: boolean;
  mapPassages?: boolean;
  // Only the drawn wall gives way. The full mapped line still blocks movement.
  cityWall?: Point2[];
  stairGround?: RoadSurface;
  // A tunnel portal's foot and floor (x, y, height): drawn only on a map with a face (a
  // step) there to stand on.
  face?: [number, number, number];
}

// Pavement and ground-level supports in a custom landmark's covered arcade.
export interface LandmarkFloor {
  pavement: Polygons;
  walls: Polygons;
  // The model draws these mapped wall segments; their collision lines stay active.
  replacedWalls?: Point2[][];
}

export type TileIndexEntry = [number, number, number] | [number, number, number, number];

export interface MapIndex extends GeoData {
  power?: boolean;
  format?: number;
  built?: string;
  area: string;
  bbox_wgs84: Bounds;
  tile: number;
  cols: number;
  rows: number;
  tiles: TileIndexEntry[];
  rails: { kind: string; pts: Point2[] }[];
  railProfile?: RailProfile;
  graphs?: boolean;
  parkingInTiles?: boolean;
  parkingBuilt?: string; // parking-only refresh; built remains the geometry/road-fit version
  leaving?: boolean; // leaving.json lists the streets that run on past the map's edge
  ipr?: boolean;
  iprRef?: number;
  terrain?: TerrainMetadata;
  gzip?: boolean;
  // The tiles with a stretch of ground solved apart (tiles/<k>.solved.bin.gz, pipeline/terrain3).
  solved?: string[];
  // The tiles whose ground is a mesh (tiles/<k>.tin.bin.gz, pipeline/tin_tiles.py).
  tin?: { format: number; tol: number; loose: number; lidar: boolean; tiles: string[] };
}

export type TileBuilding = BuildingTile['buildings'][number] & {
  own?: boolean;
  part?: boolean; // an OSM building:part
  noIpr?: boolean;
  base?: number;
};

export interface TileSection {
  code: string;
  category: string;
  spaces: number;
  occDay?: number;
  occNight?: number;
  share: number;
  polys: Polygons;
  bays?: Polygons; // public IPR/TSK technical strips; polys remain occupancy coverage
}

export interface TilePassage { hw?: string; pts: Point2[]; w: number }

// A level of bridges (1, 2, …) or tunnels (-1, -2, …) in a tile: its outline here;
// its heights come in the tile's .levels.bin.
// `ramps`: the level's stairs, each with its own profile (terrain.ts, withRamps).
// roads: a car road runs on this deck, here or in a tile next door (pipeline/layers.py,
// deck_roads): the deck is paved as one that carries streets, whichever tile it's in.
export interface TileStructure {
  level: number; kind: 'bridge' | 'tunnel'; polys: Polygons; ramps?: Ramp[]; deckSurface?: DeckSurface; roads?: boolean;
  bearingSeats?: GroundLevel['bearingSeats'];
}

export interface TileJSON extends GroundTileData {
  roadGrades?: import('./magistrala.ts').RoadGrade[];
  kerbJoins?: Polygons;
  kerbHalo?: Polygons;
  magistrala?: import('./magistrala.ts').RoadGrade[];
  i: number;
  j: number;
  box: Bounds;
  buildings: TileBuilding[];
  walls: { kind: string; h?: number; pts: Point2[] }[];
  fences?: { kind: string; h?: number; pts: Point2[] }[]; // fences and hedges (not in older tiles)
  drives?: { b: number; x: number; y: number; h: number; g?: 1 }[]; // where a car could stand on a house's drive: the middle, and the way it faces; g: a second place, in front of the garage (not in older tiles)
  // What stands on the plots of family houses (pipeline/plots.py; not in older tiles):
  // each plot's outline with its house's id, its gate (x, y, the way in) and whether a
  // paved strip leads from it; the paving, vegetable beds and pools, drawn over the
  // garden; the sheds.
  plots?: { b: number; ring: Point2[]; gate?: [number, number, number]; strip?: 1 }[];
  patches?: { paving?: Polygons; bed?: Polygons; pool?: Polygons };
  sheds?: Shed[];
  flights?: SurveyedStair[]; // the technical map's outdoor stairs, tread by tread (pipeline/dtm_stairs.py; not in older tiles)
  trees: TreeSpot[];
  shrubs?: Point2[]; // surveyed single shrubs (pipeline/ipr_greenery.py)
  canopy?: CanopyCells; // what grows where (pipeline/tree_sizes.py), for the trees made up
  utility?: UtilityMark[]; // surveyed covers, drains, hydrants and phone boxes, which the game leaves out (pipeline/ipr_utility.py)
  lots?: { o: 'parallel' | 'diagonal' | 'perpendicular' | null; rings: Point2[][] }[];
  sections?: TileSection[];
  passages?: TilePassage[];
  drive?: RawStreetEdge[];
  walk?: RawStreetEdge[];
  ipr?: object;
  // Superseded IPR shells on open railway sites confirmed by the newer photo survey.
  railClearance?: Point2[][][];
  // The ground IPR's buildings stand on (pipeline/ipr_buildings.py, solid_ground): polygons
  // as rings. Where IPR's houses are drawn the collision grid takes these, not OSM's footprints.
  solid?: Point2[][][];
  structures?: TileStructure[];
  // Its terraces at the foot of retaining walls (pipeline/dtm_heights.py).
  terraces?: Terrace[];
  // Its steps as lines with the ground's height either side (pipeline/step_lines.py, a trial).
  stepLines?: StepLine[];
}

// labels, terraces: the steps in the ground (terrain.ts, pointLabels), where the tile has any.
// ramps: on a bridge level's grid, its stairs (terrain.ts, withRamps).
export interface HeightGrid {
  deckEnds?: import('./map/pathBridges.ts').DeckEnd[];
  tramTips?: import('./ground.ts').TramTip[]; landings?: import('./map/pathBridges.ts').Landing[]; magistrala?: import('./magistrala.ts').RoadGrade[]; roadLevel?: number; hm: Float32Array; box: Bounds; n: number; step: number; labels?: Uint8Array | null; terraces?: Terrace[]; stepLines?: StepLine[]; unit?: number; ref?: number; ramps?: Ramp[]; roadProfile?: RoadProfile; roadSurfaces?: RoadSurface[]; underpass?: import('./map/bridgeWalk.ts').BridgeWalk; tin?: import('./tin.ts').TinMesh; kerbs?: import('./kerbDrop.ts').KerbDrop | null }
// A level with its heights, for the tile workers.
export interface LevelInput extends TileStructure { heights: HeightGrid }

export interface BuildingArrays {
  lightboxes?: Float32Array; // Stop shelter print placements (streetPrints.ts).
  streetWalls?: Uint32Array;
  position: Float32Array;
  normal: Float32Array;
  color: Float32Array;
  facade: Float32Array;
  drapeUv?: Float32Array;
  // IPR's buildings: the vertex where the chimneys and roof windows start, and where the
  // roof clutter after them does (to the end), for counting and for leaving them out.
  parts?: { extras: number; clutter: number };
  // IPR's buildings: the tops of the chimneys that smoke in the cold (x, height, z each).
  chimneys?: Float32Array;
  // Where the walls cross the passages through them (x, y and the wall's normal in plan
  // for each, map/passageOpenings.ts), for the passages' linings to end there.
  facades?: Float32Array;
}

export interface TreeTrunk {
  x: number; y: number; radius: number;
  // Actual stem before rounding out to whole cells for vehicle clearance.
  stem?: { x: number; y: number; radius: number };
}

export interface LandResult {
  furniture: FurnitureInstances;
  // The tile's traffic signs on their posts as one geometry (map/signs.ts), or none.
  signs: import('./map/signs.ts').SignArrays | null;
  directions: import('./map/directions.ts').DirectionArrays | null; // the direction plates and boards
  trees: { perennials?: Float32Array; matrices: Float32Array; colours: Float32Array; yearly: Float32Array; outlines: Float32Array; count: number; big: number; shrubs: number; conifers: number };
  walls: WallBuffers;
  fences: FenceBuffers;
  sheds: ShedBuffers;
  cells: Uint8Array;
  wallCells?: import('./map/geo.ts').WallCells;
  trunkCells: Map<number, TreeTrunk>;
  // Cells only knockable pieces of furniture made solid: cell → [the cell's value without
  // them, their spot indices…] (src/looseFurniture.ts frees one once they've all come loose).
  looseCells: Map<number, number[]>;
  // The cells furniture, posts and trunks stand in, where the tile has ground solved apart
  // (solvedTerrain.ts: its own walls and steps go with its ground, these don't).
  standing?: Set<number>;
  // The sign posts a car can knock over (src/signFalls.ts): x, y, the ground, the mesh (0 the
  // signs, 1 the direction plates) and the part of it the post holds up (-1: a gantry's,
  // fixed). The k-th's cells are in looseCells as POST_OWNER + k.
  signPosts: Float32Array;
  // The trees a car can snap and the shrubs it flattens (src/treeFalls.ts): [index in
  // trees, ground, tough, give, reach, 0 falls over / 1 flattened] each. Their trunks' cells are in looseCells as TREE_OWNER + index.
  breakableTrees: Float32Array;
  masks: LevelMask[];
}

export interface WorkerJobs {
  // floor: the solved ground in the passages, where there is any (solvedTerrain.ts passageFloor).
  passage: { floor?: SolvedFloor; paths: TilePassage[]; houses: { rings: Point2[][] }[]; landmarks: Point2[][][]; box: Bounds; ground: HeightGrid | null; facades?: Float32Array };
  streetFacade: Pick<BuildingArrays, 'position' | 'color' | 'facade'> & { sky: Float32Array; shops?: Float32Array };
  // water: the tile's water polygons, so what stands on them is built as a boat (map/buildings.ts).
  roofs: { floor?: SolvedFloor; buildings: TileBuilding[]; size: Point2; origin: Point2; ground: HeightGrid | null; bbox: Bounds; water: Point2[][][]; passages?: TilePassage[]; stops?: StopLine[] };
  // hide: landmarks' footprints (rings of each), where IPR's buildings give way to them.
  ipr: { floor?: SolvedFloor; buffer: ArrayBuffer; box: Bounds; absolute: boolean; ground: HeightGrid | null; bbox: Bounds; passages?: TilePassage[]; hide: Point2[][][]; clutter: boolean; footprints: Footprint[] };
  ground: {
    d: GroundTileData; box: Bounds; edges: GroundRoadEdge[];
    tunnelWays?: TunnelWay[]; // the footways and paths in tunnels (ground.ts tunnelDoors: their mouths open too)
    buildings: { rings: Point2[][] }[]; parkingZones: (string | null)[];
    kerbPaint?: { cat: string; pts: Point2[] }[]; // the zone lines along kerbside parking rows (parking.ts kerbPaint)
    arrows?: Polygons; // the lanes' arrows (laneArrows.ts)
    stopCuts?: Polygons; // beyond each stop line, where the lines between its lanes end
    boxPaint?: Polygons; // the cyclists' boxes' red
    ground: HeightGrid | null; levels: LevelInput[] | null; paint?: boolean; rasterRoads?: boolean;
    fine?: number; // maximum ground triangle edge; step cuts and road refinement stay finer
    flat?: number; // draping by error: longer edges, split down to `fine` only where the ground bends (0: off)
  };
  sky: SkyJob;
  // The tile's raised kerbs (kerbDrop.ts): its carriageway, and its bridges and tunnels.
  kerbs: { box: Bounds; low: Point2[][][]; joins: Point2[][][]; align?: boolean; halo?: Polygons;
    // For the kerbs lowered at the zebras: the tile's crossings, what OSM says about their ends, its streets and carriageway.
    crossings?: Point2[][]; refugeCrossings?: RefugeCrossings; info?: import('./crossingInfo.ts').CrossingRecord[]; edges?: import('./ground.ts').GroundRoadEdge[]; road?: Point2[][][] };
  // A tile's tram stop paint (tramIslands.ts, tramStopPaint.ts): its own streets, and for
  // the halts near it those of the tiles round about too.
  tramPaint: { box: Bounds; pavements: Point2[][][]; roads: Point2[][][]; trams: Point2[][]; crossings: Point2[][];
    halts: import('./tramStopPaint.ts').TramHaltPoint[]; bays: Point2[][][]; around: { pavements: Point2[][][]; roads: Point2[][][]; trams: Point2[][]; crossings: Point2[][]; bays: Point2[][][] } };
  baseLand: Pick<WorkerJobs['land'], 'seeds' | 'ground' | 'box' | 'structures'> & {
    data: Pick<WorkerJobs['land']['data'], 'size' | 'origin' | 'areas' | 'roads' | 'buildings' | 'walls' | 'sheds' | 'passages' | 'levels' | 'stepEdges' | 'crossers'>;
  };
  land: {
    landmarkFloor?: LandmarkFloor;
    solved?: Bounds[]; // where the ground is solved apart (solvedTerrain.ts)
    data: FurnitureData & { levels: boolean; utility?: UtilityMark[]; mapped?: Float32Array; mappedSizes?: Map<number, Point2>; plannedFurniture?: import('./map/furniture.ts').FurnitureSpot[]; signs?: { names: string[]; cols: number; points: Float32Array }; directions?: import('./map/directions.ts').DirectionSign[]; crossers: Crosser[]; stepEdges: boolean; fences: FenceTile['fences']; crossings: Point2[][]; refugeCrossings?: RefugeCrossings; roadEdges: GroundRoadEdge[]; bbox: Bounds; sheds: Shed[]; furnitureBuildings: { rings: Point2[][] }[]; furnitureEnabled: boolean };
    replacedCityWalls?: Point2[][]; // Custom landmark wall faces. The map still supplies collisions.
    seeds: Float64Array; ground: HeightGrid | null; bridges: HeightGrid[];
    // Every bridge and tunnel level's heights, for what stands on a level (a crash barrier on a deck).
    levelHeights?: { level: number; heights: HeightGrid }[];
    // The bridges and tunnels to rasterise, each a level to get about on (ground.ts).
    box: Bounds; structures: TileStructure[];
  };
}

export interface WorkerResults {
  passage: import('./map/passageLining.ts').PassageLining | null;
  streetFacade: import('./map/streetFacade.ts').FacadeGeometry | null;
  roofs: BuildingArrays;
  ipr: BuildingArrays;
  ground: GroundResult;
  baseLand: Pick<LandResult, 'cells' | 'masks' | 'wallCells'>;
  land: LandResult;
  sky: SkyResult;
  kerbs: import('./kerbDrop.ts').KerbDrop | null;
  tramPaint: { islands: import('./tramIslands.ts').IslandNose[]; stopLanes: import('./tramStopPaint.ts').TramStopPaint };
}

export type WorkerKind = keyof WorkerJobs;
export type WorkerRequest = { [K in WorkerKind]: { id: number; type: K; data: WorkerJobs[K] } }[WorkerKind];
export type WorkerResponse = { id: number; result: unknown; error?: never } | { id: number; error: string; result?: never };

const record = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value);
const numericTuple = (value: unknown, length: number): value is number[] =>
  Array.isArray(value) && value.length === length && value.every((part) => typeof part === 'number');

// Check the fields used to construct a tile. Individual OSM features stay owned by
// the map writer; this migration does not validate every nested geometry.
export function isTileJSON(value: unknown, requireGraphs = false): value is TileJSON {
  if (!record(value)) return false;
  return typeof value.i === 'number' && typeof value.j === 'number' && numericTuple(value.box, 4)
    && record(value.areas) && record(value.roads)
    && Array.isArray(value.buildings) && Array.isArray(value.walls) && Array.isArray(value.trees)
    && Array.isArray(value.rails)
    && (!requireGraphs || (Array.isArray(value.drive) && Array.isArray(value.walk)))
    && (value.drive === undefined || (Array.isArray(value.drive) && Array.isArray(value.walk)))
    && (value.sections === undefined || Array.isArray(value.sections));
}

export function isMapIndex(value: unknown): value is MapIndex {
  if (!record(value)) return false;
  return (value.format === undefined || typeof value.format === 'number')
    && (value.built === undefined || typeof value.built === 'string')
    && typeof value.area === 'string' && numericTuple(value.size, 2) && numericTuple(value.origin, 2)
    && numericTuple(value.bbox_wgs84, 4) && typeof value.tile === 'number'
    && Array.isArray(value.tiles) && value.tiles.every((entry) => Array.isArray(entry)
      && (entry.length === 3 || entry.length === 4) && entry.every((part) => typeof part === 'number'))
    && Array.isArray(value.rails)
    && (value.terrain === undefined || (record(value.terrain)
      && typeof value.terrain.n === 'number' && typeof value.terrain.step === 'number'));
}
