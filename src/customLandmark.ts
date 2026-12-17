import * as THREE from 'three';
import proj4 from 'proj4';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { registerTowerClock } from './streetClockHands.ts';
import castle from '../assets/prague-castle/placement.json' with { type: 'json' };
import city from '../assets/city-landmarks/placement.json' with { type: 'json' };
import monuments from '../assets/square-monuments/placement.json' with { type: 'json' };
import westFrontage from '../assets/old-town-square/west/placement.json' with { type: 'json' };
import northFrontage from '../assets/old-town-square/north/placement.json' with { type: 'json' };
import eastFrontage from '../assets/old-town-square/east/placement.json' with { type: 'json' };
import southFrontage from '../assets/old-town-square/south/placement.json' with { type: 'json' };
import letenska from '../assets/letenska/placement.json' with { type: 'json' };
import petrin from '../assets/petrin-tower/placement.json' with { type: 'json' };
import manes from '../assets/manes/placement.json' with { type: 'json' };
import pool from '../assets/podoli-pool/placement.json' with { type: 'json' };
import smetanovo from '../assets/smetanovo/placement.json' with { type: 'json' };
import semmering from '../assets/semmering-viaduct/placement.json' with { type: 'json' };
import rudolfinum from '../assets/jana-palacha/rudolfinum.json' with { type: 'json' };
import faculty from '../assets/jana-palacha/faculty.json' with { type: 'json' };
import oldTownTower from '../assets/bridge-towers/east.json' with { type: 'json' };
import lesserTownTowers from '../assets/bridge-towers/west.json' with { type: 'json' };
import { onPolygons, type Point2 } from './map/geo.ts';
import type { Landmark, LandmarkFloor, MapIndex, TileJSON } from './contracts.ts';
import type { StepLine } from './terrain.ts';
import { stairWallSurface, walkwaySurface } from './roadSurfaces.ts';
import { finishLandmark, landmarkFinish } from './landmarkFinish.ts';
import { cutAway, SUN_DIR } from './shading.ts';
import { landmarkGlass } from './landmarkGlass.ts';
import { landmarkTube } from './surface.ts';

// Geographic origin, a point 100 m along local +X, and base elevation in metres.
const models = new Map([
  ['muzeum', { file: 'national-museum.glb', elevation: 214.51,
    origin: [14.43086879356392, 50.078947082015034], axis: [14.431905863580441, 50.07954948286903] }],
  ['obecni', { file: 'municipal-house.glb', elevation: 194.6,
    origin: [14.42776076308817, 50.087244182307764], axis: [14.429158075815133, 50.087244629309474] }],
  ['tancici', { file: 'dancing-house.glb', elevation: 195,
    origin: [14.414191529952326, 50.07541668304302], axis: [14.415588498675383, 50.07541729325374] }],
  ['okamura', { file: 'okamura.glb', elevation: 351,
    origin: [14.37324780169, 50.08193629614], axis: [14.37464495864, 50.08193739915] }],
  ['divadlo', { file: 'national-theatre.glb', elevation: 190,
    origin: [14.41348669212441, 50.081278066926764], axis: [14.414883831157802, 50.08127868567036] }],
  ['fantova', { file: 'fantova.glb', elevation: 209.9,
    origin: [14.43529471573, 50.08317749706], axis: [14.43470698854, 50.08236187463] }],
  ['hus', { file: 'jan-hus.glb', elevation: 192.12,
    origin: [14.4211398634, 50.0877093323], axis: [14.4224351617, 50.0880465985] }],
  ['radnice', { file: 'old-town-radnice.glb', elevation: 192,
    origin: [14.42067656461, 50.08705286057], axis: [14.42193634864, 50.08744180013] }],
  ['tyn', { file: 'old-town-tyn.glb', elevation: 192,
    origin: [14.42256235754, 50.08769188768], axis: [14.42297981213, 50.08683391475] }],
  ['mikulas', { file: 'old-town-mikulas.glb', elevation: 192,
    origin: [14.41990722522, 50.08791563107], axis: [14.42127965138, 50.08808462488] }],
  ['mikulas-ms', { file: 'mala-strana-nicholas.glb', elevation: 197,
    origin: [14.40327891847233, 50.08795284763178], axis: [14.40467625129220, 50.08795358928965] }],
  ['sloup', { file: 'old-town-sloup.glb', elevation: 192,
    origin: [14.42130505449, 50.08737675359], axis: [14.42260032244, 50.08771402386] }],
]);

const squareHouses = [...northFrontage, ...eastFrontage, ...southFrontage, ...westFrontage];
for (const site of squareHouses) models.set(site.name, { ...site, file: `old-town-square/${site.name}.glb` });

// Žižkovský tunel's north portal at the end of Thámova (assets/zizkov-portal): the
// origin is the foot of the arch on the face of the step the pipeline puts across the
// tunnel's way (dtm_heights._faces), the forecourt's height. It stands just in front
// of that wall and covers it; it replaces no building, so it has no footprint.
const portals = [{ name: 'zizkov-portal', file: 'zizkov-portal.glb', elevation: 186.41,
  origin: [14.453397854, 50.090431381], axis: [14.454715539, 50.09072999],
  extent: [-8, -15, 8, 7], // metres along the face, and out of it (tube, forecourt)
  tube: -0.6 }]; // what lies further in than this is the tube, in the hill
for (const p of portals) models.set(p.name, p);
for (const site of castle) models.set(site.name, { ...site, file: `prague-castle/${site.name}.glb` });
for (const site of city) models.set(site.name, { ...site, file: `city-landmarks/${site.name}.glb` });
for (const site of monuments) models.set(site.name, { ...site, file: `square-monuments/${site.name}.glb` });
// The Pražský Semmering's lower viaduct (assets/semmering-viaduct): the stone and steel
// under the map's deck, its piers solid on the ground.
for (const site of [letenska, petrin, manes, pool, smetanovo, rudolfinum, faculty, semmering]) {
  models.set(site.name, { ...site, file: `${site.name}.glb` });
}
type PlacedSite = (typeof castle)[number] & { walkway?: typeof smetanovo.walkway; solid?: boolean };
models.set(oldTownTower.name, { ...oldTownTower, file: 'old-town-bridge-tower.glb' });
models.set(lesserTownTowers.name, { ...lesserTownTowers, file: 'lesser-town-bridge-towers.glb' });
const placedSites: PlacedSite[] = [...castle, ...city, ...monuments, ...squareHouses, letenska, petrin, pool, smetanovo, faculty, lesserTownTowers, semmering];

// These meshes supply the walls and open pavement at street level.
const customFloors = new Set([
  'jindrisska-vez',
  'thomayerova', 'motol',
  'muzeum',
  'congress-centre',
  'letohradek-kinskych',
  'branicky-pivovar', 'national-technical-library', 'rangherka', 'invalidovna', 'vitkov', 'trojsky-zamek', 'chodovska-tvrz', 'dablice-observatory', 'obecni', 'tancici', 'hvezda', letenska.name, petrin.name, smetanovo.name, faculty.name,
  'barrandovske-terasy', 'zbraslavsky-zamek', oldTownTower.name, lesserTownTowers.name, 'ludmila', 'karlin-church', 'svaty-prokop', 'o2-arena', 'veletrzni-palac', 'jinonicky-zamek', 'hvezda-rink']);
export const hasCustomFloor = (site: { name: string }) => customFloors.has(site.name);

function placement(model: { origin: number[]; axis: number[] }, index: MapIndex) {
  const [w, s, e, n] = index.bbox_wgs84;
  const crs = `+proj=tmerc +lat_0=${(s + n) / 2} +lon_0=${(w + e) / 2} +ellps=WGS84 +units=m`;
  const [x, y] = proj4('EPSG:4326', crs, model.origin);
  const [ex, ey] = proj4('EPSG:4326', crs, model.axis);
  return { x, y, turn: Math.atan2(ey - y, ex - x) };
}

// Whether the map has a portal's face at its foot: a step at least FACE_DROP high within
// FACE_NEAR of it, its foot within FACE_FLOOR of the portal's floor (map heights). Maps
// built before dtm_heights put faces across tunnels' ways have a paved ramp up the
// hillside there (the deployed map of 19 November 2026 at Žižkov), and the portal would
// stand half buried in it.
const FACE_NEAR = 1.5, FACE_DROP = 5, FACE_FLOOR = 0.5; // m
export function hasFace(lines: StepLine[] | undefined, [x, y, floor]: [number, number, number]) {
  return !!lines?.some(({ pts }) => pts.some(([px, py, a, b], i) => {
    if (a === null || b === null || Math.abs(a - b) < FACE_DROP || i === pts.length - 1) return false;
    if (Math.abs(Math.min(a, b) - floor) > FACE_FLOOR) return false;
    const [qx, qy] = pts[i + 1], dx = qx - px, dy = qy - py, len2 = dx * dx + dy * dy;
    const f = len2 ? Math.max(0, Math.min(1, ((x - px) * dx + (y - py) * dy) / len2)) : 0;
    return Math.hypot(px + dx * f - x, py + dy * f - y) < FACE_NEAR;
  }));
}

// Metres along the Ambrožova façade and back from its door. The fence is at
// -3.72 and its gate is centred on zero. Heights follow the street photograph.
type GardenPlant = [along: number, back: number, kind: 1 | 3 | 4, height: number, radius: number];
const frontGarden: GardenPlant[] = [
  // A silver birch on the left and two conifers below the upper-storey sills.
  [-4.8, -1.9, 4, 15.8, 2.65], [4.85, -1.65, 1, 4.15, 1.50], [9.6, -0.75, 1, 6.05, 1.78],
  // Stagger the shrubs behind the pickets, either side of the entrance path.
  [-6.6, -1.8, 3, 2.7, 1.52], [-3.6, -2.05, 3, 3.25, 1.55], [-2.15, -1.5, 3, 2.85, 1.05],
  [2.4, -1.7, 3, 3.05, 1.18], [3.65, -1.9, 3, 3.35, 1.30], [6.45, -1.8, 3, 2.70, 1.45],
  [7.95, -2.1, 3, 2.35, 1.18], [11.25, -1.4, 3, 2.6, 1.30],
];

export function ambrozovaGarden(tile: TileJSON, index: MapIndex): TileJSON {
  const { x, y, turn } = placement(models.get('ambrozova')!, index);
  const c = Math.cos(turn), s = Math.sin(turn);
  const point = (u: number, v: number): Point2 => [x + u * c - v * s, y + u * s + v * c];
  const bed = [point(-7.9, -3.72), point(12.55, -3.72), point(12.55, 0), point(-7.9, 0)];
  // Replace scattered planting in this narrow strip. Ordinary city tree instances
  // supply the seasonal crowns, terrain heights, shadows and trunk collisions.
  const inside = (px: number, py: number) => {
    const u = (px - x) * c + (py - y) * s, v = (py - y) * c - (px - x) * s;
    return u >= -7.9 && u <= 12.55 && v >= -3.72 && v <= 0;
  };
  // The mapped broadleaf on the verge opposite the right-hand windows has no
  // counterpart in the street photo. Also keep canopy scatter off its planting pit.
  const [tx, ty] = point(4.54, -7.39);
  const pit = [point(3.54, -8.39), point(5.54, -8.39), point(5.54, -6.39), point(3.54, -6.39)];
  const planting = frontGarden.map(([u, v, kind, height, radius]): TileJSON['trees'][number] =>
    [...point(u, v), kind, height, radius]);
  return { ...tile, areas: { ...tile.areas, no_trees: [...(tile.areas.no_trees ?? []), [bed], [pit]] },
    trees: [...tile.trees.filter(([px, py]) => !inside(px, py) && Math.hypot(px - tx, py - ty) > 1), ...planting],
    shrubs: tile.shrubs?.filter(([px, py]) => !inside(px, py)) };
}

// The clipped lawn below Rangherka is planted with low shrubs. The canopy
// raster otherwise puts full-size crowns up the middle of the public stair.
export function rangherkaGarden(tile: TileJSON, index: MapIndex): TileJSON {
  const { x, y, turn } = placement(models.get('rangherka')!, index);
  const c = Math.cos(turn), s = Math.sin(turn);
  const point = (u: number, v: number): Point2 => [x + c*u - s*v, y + s*u + c*v];
  const lawn = [point(-31, -18), point(31, -37.5), point(31, -12), point(-31, -12)];
  const promenade = [point(-31, -12.15), point(31, -12.15), point(32, -0.5), point(-32, -0.5)];
  const shrubs = [...(tile.shrubs ?? [])];
  for (const side of [-1, 1]) {
    for (const [u, v] of [[3.8, -24.2], [4.5, -22.7], [5.7, -21.7], [6.9, -21.5],
      [5.4, -18.9], [6.8, -18.5], [8.2, -18], [9.5, -17.9], [11, -17.7],
      [12.4, -16.3], [13.8, -16.0], [15.2, -15.7], [16.4, -15.3], [17.6, -15.0]]) {
      shrubs.push(point(side*u, v));
    }
  }
  return { ...tile, shrubs, areas: { ...tile.areas,
    no_trees: [...(tile.areas.no_trees ?? []), [lawn]],
    square_setts: [...(tile.areas.square_setts ?? []), [promenade]] } };
}

// The formal approach on Zenklova crosses a tile edge. Positions in château
// metres from the IPR orthophoto, with clipped crowns either side of the path.
const libenLawn: Point2[] = [[-11, -1], [-13, -39], [8, -39], [11, -1]];
const libenShrubs: Point2[] = [[7.9, -6.2], [-8.3, -5.4], [2.8, -12.8], [-3.6, -12.6],
  [1.9, -24.2], [-4.6, -24.1], [1.2, -35.3], [-5.1, -34.7]];

export function libenEntranceGarden(tile: TileJSON, index: MapIndex): TileJSON {
  const { x, y, turn } = placement(models.get('libensky-zamek')!, index);
  const c = Math.cos(turn), s = Math.sin(turn);
  const project = ([u, v]: Point2): Point2 => [x + c*u - s*v, y + s*u + c*v];
  const bed = [libenLawn.map(project)], inside = onPolygons([bed]);
  const [west, south, east, north] = tile.box;
  const trees = tile.trees.filter(([px, py]) => !inside(px, py));
  const courtyard = tile.buildings.find(building => building.id === 'relation/966307')?.rings[1];
  for (const spot of libenShrubs) {
    const [px, py] = project(spot);
    if (px >= west && px < east && py >= south && py < north) {
      trees.push([px, py, 3, 2.8, 1.65, 100, 100, 100, 100, 100, 100, 100, 100, 69, 87, 47]);
    }
  }
  return { ...tile, trees, shrubs: tile.shrubs?.filter(([px, py]) => !inside(px, py)),
    areas: { ...tile.areas, no_trees: [...(tile.areas.no_trees ?? []), bed],
      square_setts: [...(tile.areas.square_setts ?? []), ...(courtyard ? [[courtyard]] : [])] } };
}

// Place app-bundled landmarks even on maps that predate them. Keep courtyard
// holes when projecting their footprints into the active map's grid.
export function withCastleLandmarks(survey: Landmark[], index: MapIndex): Landmark[] {
  const result = [...survey];
  const [west, south, east, north] = index.bbox_wgs84;
  const [ox, oy] = index.origin, size = index.tile;
  const tileOf = ([px, py]: number[]) => [Math.floor((px + ox) / size), Math.floor((py + oy) / size)];
  for (const p of portals) {
    const [lon, lat] = p.origin;
    if (lon < west || lon > east || lat < south || lat > north || survey.some(l => l.name === p.name)) continue;
    const { x, y, turn } = placement(p, index), c = Math.cos(turn), s = Math.sin(turn);
    const [u0, v0, u1, v1] = p.extent;
    const corners = [[u0, v0], [u1, v0], [u1, v1], [u0, v1]].map(([u, v]) => tileOf([x + u * c - v * s, y + u * s + v * c]));
    const tiles = new Set<string>();
    for (let i = Math.min(...corners.map(t => t[0])); i <= Math.max(...corners.map(t => t[0])); i++)
      for (let j = Math.min(...corners.map(t => t[1])); j <= Math.max(...corners.map(t => t[1])); j++) tiles.add(`${i}_${j}`);
    result.push({ name: p.name, home: tileOf([x, y]).join('_'), tiles: [...tiles], polygons: [], face: [x, y, p.elevation] });
  }
  for (const site of placedSites) {
    const [lon, lat] = site.origin;
    if (lon < west || lon > east || lat < south || lat > north || survey.some(l => l.name === site.name)) continue;
    const { x, y, turn } = placement(site, index), c = Math.cos(turn), s = Math.sin(turn);
    const project = ([u, v]: number[]): Point2 => [x + u * c - v * s, y + u * s + v * c];
    const polygons = site.polygons.map(poly => poly.map(ring => ring.map(project)));
    const cityWall = site.cityWall?.map(project);
    const stairGround = site.walkway ? walkwaySurface(site.walkway.edge.map(project), site.walkway.grade, site.name)
      : cityWall && site.stairGrade ? stairWallSurface(cityWall, site.stairGrade) : undefined;
    const home = `${Math.floor((x + ox) / size)}_${Math.floor((y + oy) / size)}`;
    const tiles = new Set([home]);
    const outlines = polygons.map(poly => poly[0]);
    if (site.name === 'libensky-zamek') outlines.push(libenLawn.map(project));
    if (cityWall) outlines.push(cityWall);
    if (stairGround) {
      const [x0, y0, x1, y1] = stairGround.box;
      outlines.push([[x0, y0], [x1, y1]]);
    }
    for (const outline of outlines) {
      const is = outline.map(([px]) => Math.floor((px + ox) / size));
      const js = outline.map(([, py]) => Math.floor((py + oy) / size));
      for (let i = Math.min(...is); i <= Math.max(...is); i++)
        for (let j = Math.min(...js); j <= Math.max(...js); j++) tiles.add(`${i}_${j}`);
    }
    result.push({ name: site.name, home, tiles: [...tiles], polygons, cityWall, stairGround, solid: site.solid,
      mapPassages: !hasCustomFloor(site) && site.name !== 'vit' && site.name !== 'st-george' });
  }
  return result;
}

export function customLandmark(name: string, index: MapIndex) {
  const model = models.get(name);
  return model && load(model, index).then(scene => { loadedLandmarks.set(name, scene); return scene; });
}

// The custom models loaded so far, by name: one object each, put into the scene with its
// tile and taken out again, so whether it's drawn can be read from its parents
// (zizkovTower.ts shows a stand-in for the TV tower while it isn't).
export const loadedLandmarks = new Map<string, THREE.Group>();

// Set only on a successfully loaded custom model. A failed download falls
// back to the survey mesh and its original mapped passages.
export const landmarkFloors = new WeakMap<THREE.Group, LandmarkFloor>();
export const landmarkGrades = new WeakMap<THREE.Group, ReturnType<typeof walkwaySurface>[]>();

// Use the same treads the model draws, including the flat landing at the door.
// The terrain sampler still supplies the square around the steps and the water level.
type GroundHeight = (x: number, y: number, side?: number | boolean) => number;
export function withEntranceSteps(model: THREE.Group | null | undefined, ground?: GroundHeight): GroundHeight | undefined {
  const steps = model?.children[0]?.userData.entranceSteps as
    { start: number; end: number; halfWidth: number; base: number; tread: number; rise: number; count: number } | undefined;
  if (!model || !ground) return ground;
  const { x, y: elevation, z } = model.position, c = Math.cos(model.rotation.y), s = Math.sin(model.rotation.y);
  // Curved flights use the same polygons and heights as the visible tread tops.
  const treads = model.children[0]?.userData.landmarkTreads as [number, Point2[]][] | undefined;
  if (treads?.length) {
    const floor = model.children[0].userData.walkingFloor as LandmarkFloor;
    const onSteps = onPolygons(floor.pavement);
    const tops = treads.map(([height, ring]) => ({ top: elevation + height, contains: onPolygons([[ring]]) }))
      .sort((a, b) => b.top - a.top);
    return (east, north, side) => {
      const base = ground(east, north, side);
      if (side) return base;
      const dx = east - x, dy = north + z, u = c * dx + s * dy, v = c * dy - s * dx;
      if (!onSteps(u, v)) return base;
      return Math.max(base, tops.find(tread => tread.contains(u, v))?.top ?? base);
    };
  }
  if (!steps) return ground;
  return (east, north, side) => {
    const height = ground(east, north, side);
    const dx = east - x, dy = north + z, along = c * dx + s * dy;
    if (side || along < steps.start || along > steps.end || Math.abs(c * dy - s * dx) > steps.halfWidth) return height;
    const tread = Math.min(steps.count, 1 + Math.floor((along - steps.start) / steps.tread));
    return Math.max(height, elevation + steps.base + tread * steps.rise);
  };
}

// A portal stands where the tiles' coarse depth (depthOnlyGround in tiles.ts, the lattice
// without its steps) slopes from the forecourt up over the face, and anything drawn after
// it behind that slope is hidden: a triangle of sky in the headwall from above and in
// third person. The front is drawn before it, as the ground's own walls are (the ground's
// layers, drawn after, still cover it where they are nearer); the tube in the hill keeps
// its order, so the coarse depth still hides it from above.
const FRONT_FIRST = -3002;
// The tube's black end, its last few centimetres: shown only from above (landmarkTube).
const END = 0.1; // m
function splitTube(scene: THREE.Group, behind: number) {
  const mesh = scene.children[0] as THREE.Mesh, g = mesh.geometry, pos = g.attributes.position;
  const index = g.index!.array, front: number[] = [], tube: number[] = [], end: number[] = [];
  // glTF looks south along +Z: out of the face is -Z, in the mesh's own (scaled) units.
  const zOf = (i: number) => (pos.getZ(index[i]) + pos.getZ(index[i + 1]) + pos.getZ(index[i + 2])) / 3 * mesh.scale.z;
  let deepest = -Infinity;
  for (let i = 0; i < index.length; i += 3) deepest = Math.max(deepest, zOf(i));
  for (let i = 0; i < index.length; i += 3) {
    const z = zOf(i);
    (-z < behind ? (z > deepest - END ? end : tube) : front).push(index[i], index[i + 1], index[i + 2]);
  }
  const part = (ids: number[]) => {
    const m = mesh.clone();
    m.geometry = g.clone();
    m.geometry.setIndex(ids);
    scene.add(m);
    return m;
  };
  const inHill = part(tube), black = part(end);
  g.setIndex(front);
  mesh.renderOrder = FRONT_FIRST;
  // (They share the front's material, drawn from both sides inside the tunnel, where they're hidden.)
  landmarkTube(inHill, black, mesh);
}

async function load(model: { file: string; elevation: number; origin: number[]; axis: number[]; tube?: number }, index: MapIndex) {
  const { scene, parser } = await new GLTFLoader().loadAsync(import.meta.env.BASE_URL + model.file);
  const { x, y, turn } = placement(model, index);
  scene.position.set(x, model.elevation - (index.iprRef ?? 180), -y);
  scene.rotation.y = turn;
  const root = scene.children[0];
  const view = parser.json.meshes[0].extras?.finishView;
  const finish = view === undefined ? undefined : new Uint8Array(await parser.getDependency('bufferView', view));
  if (root instanceof THREE.Mesh && root.userData.clockHands) {
    registerTowerClock(root.geometry, root.scale.x, root.userData.clockHands);
  }
  const floor = root.userData.walkingFloor as LandmarkFloor | undefined;
  if (floor) {
    const c = Math.cos(turn), s = Math.sin(turn);
    const projectLine = (line: Point2[]) => line.map(([u, v]): Point2 => [x + c*u - s*v, y + s*u + c*v]);
    const project = (polys: LandmarkFloor['walls']) => polys.map(poly => poly.map(projectLine));
    landmarkFloors.set(scene, { pavement: project(floor.pavement), walls: project(floor.walls),
      replacedWalls: floor.replacedWalls?.map(projectLine) });
    // Narrow strips under an authored flight can span several terrain cells.
    // Only trim the hill where a loaded mesh supplies the replacement steps.
    const grades = root.userData.underSteps as { edge: Point2[]; grade: Point2[] }[] | undefined;
    if (grades) landmarkGrades.set(scene, grades.map(({ edge, grade }, i) => walkwaySurface(
      projectLine(edge), grade.map(([u, h]) => [u, h + model.elevation]), model.file + '-' + i, true)));
  }
  root.traverse(mesh => {
    if (!(mesh instanceof THREE.Mesh)) return;
    const original = mesh.material as THREE.MeshStandardMaterial;
    if (original.map) original.map.anisotropy = 4;
    const material = new THREE.MeshLambertMaterial({ map: original.map, side: original.side,
      transparent: original.transparent, opacity: original.opacity, depthWrite: !original.transparent });
    if (original.transparent) material.forceSinglePass = true;
    landmarkFinish(mesh, finish);
    mesh.material = landmarkGlass(model.file, root.userData, mesh.geometry, material)
      ?? cutAway(material, 'landmark-finish');
    finishLandmark(material, SUN_DIR);
    mesh.castShadow = !original.transparent;
    mesh.receiveShadow = true;
    // The museum steps and pool replace the ground here. Use the same
    // ordering as a portal face so the coarse tunnel cover cannot cut them.
    if (model.file === 'national-museum.glb') mesh.renderOrder = FRONT_FIRST;
    original.dispose();
  });
  if (model.tube !== undefined) splitTube(scene, model.tube);
  return scene;
}
