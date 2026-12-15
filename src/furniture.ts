import * as THREE from 'three';
import { cutAway } from './shading.ts';
import { worn } from './wear.ts';
import { triplanar } from './triplanar.ts';
import { sendInstances } from './gpu.ts';
import { furnitureAtlas, furnitureModel, furnitureRelief } from './furnitureModels.ts';
import { parcelLockerMaterial } from './parcelLockerModel.ts';
import { textileContainerMaterial } from './textileContainerModel.ts';
import { furnitureOverview } from './furnitureOverview.ts';
import { localEdition, printMaterial } from './streetPrints.ts';
import { BILLBOARDS, KIND, STREET_CABINETS, type FurnitureInstances } from './map/furniture.ts';

let overview: ReturnType<typeof furnitureOverview> | undefined;
let street: ReturnType<typeof prepareStreet> | undefined;
const mapMaterial = cutAway(new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.92 }), 'furniture');
const depth = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking });
function prepareStreet() {
  const map = furnitureAtlas();
  // Most of their parts are flat colours (furnitureModels.ts: the atlas's plain swatch):
  // grime round the foot, streaks and dust (wear.ts), fixed to the model, since a knocked
  // bollard or bin moves.
  // The painted parts (cabinets, machines, bollards, castings) carry worn powder coat and
  // the plastic scuffed moulding (triplanar.ts), in the model's own space.
  // (After cutAway, which sets onBeforeCompile afresh; triplanar and worn chain on it.)
  const solid = worn(triplanar(cutAway(new THREE.MeshStandardMaterial({ map, normalMap: furnitureRelief(), vertexColors: true, roughness: 0.86 }), 'furniture-street'),
    { file: 'painted-steel.webp', tile: 0.8, plain: true, strength: 0.85 }),
    { foot: 0.45, grime: 0.7, streaks: 0.35, dust: 0.3, mottle: 0.12 });
  // The recycling bells and containers: moulded plastic and fibreglass with a little sheen,
  // dirtier than the rest (grime kicked up to the knee, rain run down from the lids).
  const plastic = worn(triplanar(cutAway(new THREE.MeshStandardMaterial({ map, vertexColors: true, roughness: 0.58 }), 'furniture-plastic'),
    { file: 'plastic-scuffs.webp', tile: 0.9, plain: true }),
    { foot: 0.55, grime: 0.8, streaks: 0.55, dust: 0.35, mottle: 0.1 });
  const shrub = cutAway(new THREE.MeshStandardMaterial({ map, vertexColors: true, roughness: 0.96, alphaTest: 0.42, side: THREE.DoubleSide }), 'furniture-leaves');
  const leafDepth = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map, alphaTest: 0.42, side: THREE.DoubleSide });
  return { solid, plastic, shrub, leafDepth };
}
// (The glass bells to the metal containers in `names`.)
const CONTAINERS = new Set([7, 8, 9, 10, 11, 12]);
const names = ['benches', 'bins', 'courtyard planters', 'bike stands', 'parking machines', 'bollards', 'post boxes',
  'glass bells', 'clear glass bells', 'paper containers', 'plastic containers', 'carton containers', 'metal containers', 'post boxes on walls', 'Stolpersteine',
  'street cabinets', 'advertising columns', 'poster cases', 'drinking fountains', 'tree grates', 'billboards', 'double-sided billboards', 'dog-bag dispensers', 'book exchanges', 'lit billboards', 'lit double-sided billboards',
  'two-faced street clocks', 'three-faced street clocks', 'four-faced street clocks', 'button ticket machines', 'touchscreen ticket machines', 'newsstands',
  'Z-BOX parcel lockers', 'AlzaBox parcel lockers', 'textile collection bins', 'public bistro tables', 'public folding chairs', 'public chairs with readers',
  'playground swings', 'playground spring riders', 'playground slides', 'sandpits', 'playground boat rockers'];
const rockerPaint = ['#d58472', '#e0b56d', '#88aea4', '#91b5c5'].map(hex => new THREE.Color(hex));

// A tile shares one edition per kind. Keep the edition chosen at creation even when a
// car moves its first case, and reuse the same geometries when switching cameras.
const backlit = new Set<number>([KIND.posterCase, KIND.litBillboard, KIND.litDoubleBillboard, KIND.clockTwo, KIND.clockThree, KIND.clockFour, KIND.touchTicketMachine]);
const printed = new Set<number>([...backlit, KIND.advertisingColumn, KIND.bookBooth, KIND.dogBags, KIND.ticketMachine]);
let kioskInk: THREE.MeshStandardMaterial | undefined;
function newsstandMaterial() {
  if (!kioskInk) {
    const map = new THREE.TextureLoader().load(import.meta.env.BASE_URL + 'newsstand.webp');
    map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 4;
    kioskInk = cutAway(new THREE.MeshStandardMaterial({ map, vertexColors: true, roughness: .8 }), 'furniture-kiosk');
  }
  return kioskInk;
}
let lockerInk: THREE.MeshStandardMaterial | undefined, textileInk: THREE.MeshStandardMaterial | undefined;
function cabinetMaterial(kind: number) {
  return kind === KIND.textileContainer
    ? (textileInk ??= cutAway(textileContainerMaterial(), 'furniture-textile'))
    : (lockerInk ??= cutAway(parcelLockerMaterial(), 'furniture-locker'));
}
function changeModel(body: THREE.InstancedMesh, fromStreet: boolean) {
  const kind: number = body.userData.kind;
  const board = BILLBOARDS.has(kind);
  const campaign = board || kind === KIND.posterCase;
  body.customDepthMaterial = depth;
  if (board || (fromStreet && printed.has(kind))) {
    body.geometry = furnitureModel(kind, campaign ? body.userData.edition : 0, fromStreet);
    body.material = printMaterial(backlit.has(kind));
  } else if (fromStreet && STREET_CABINETS.has(kind)) {
    body.geometry = furnitureModel(kind); body.material = cabinetMaterial(kind);
  } else if (fromStreet && kind === KIND.newsstand) {
    body.geometry = furnitureModel(kind); body.material = newsstandMaterial();
  } else if (fromStreet) {
    const { solid, plastic, shrub, leafDepth } = street ??= prepareStreet();
    body.geometry = furnitureModel(kind); body.material = kind === KIND.planter ? shrub : CONTAINERS.has(kind) ? plastic : solid;
    if (kind === KIND.planter) body.customDepthMaterial = leafDepth;
  } else {
    body.geometry = (overview ??= furnitureOverview())[kind]; body.material = mapMaterial;
  }
  body.computeBoundingBox(); body.computeBoundingSphere();
}

export function furnitureView(meshes: THREE.InstancedMesh[], fromStreet: boolean) {
  for (const mesh of meshes) changeModel(mesh, fromStreet);
}
export function furnitureMeshes(instances: FurnitureInstances, fromStreet = false) {
  const meshes: THREE.InstancedMesh[] = [];
  for (let kind = 0; kind < names.length; kind++) {
    const matrices = instances.matrices[kind], count = (matrices?.length ?? 0) / 16;
    if (!count) continue;
    const body = new THREE.InstancedMesh((overview ??= furnitureOverview())[kind], mapMaterial, count);
    body.name = names[kind]; body.userData.furniture = true; body.userData.kind = kind;
    body.userData.edition = localEdition(matrices[12], -matrices[14]);
    body.instanceMatrix.array.set(matrices);
    if (kind === KIND.springRider) {
      for (let i = 0; i < count; i++) {
        const x = Math.round(matrices[i * 16 + 12] * 10), y = Math.round(-matrices[i * 16 + 14] * 10);
        const seed = Math.imul(x, 73856093) ^ Math.imul(y, 19349663);
        body.setColorAt(i, rockerPaint[(seed >>> 0) % rockerPaint.length]);
      }
    }
    sendInstances(body);
    body.castShadow = body.receiveShadow = true; changeModel(body, fromStreet); meshes.push(body); made.add(body);
  }
  return meshes;
}

export function disposeFurniture(meshes: THREE.InstancedMesh[]) {
  for (const mesh of meshes) { mesh.dispose(); made.delete(mesh); }
}

// For tests (scene.mjs, importing this module in the page): every furniture mesh made so
// far that is still in the scene, by name, with its instances' positions.
const made = new Set<THREE.InstancedMesh>();
export function furnitureCounts() {
  const out: Record<string, number[][]> = {};
  const m = new THREE.Matrix4(), v = new THREE.Vector3();
  for (const mesh of made) {
    if (!mesh.parent) continue;
    const list = out[mesh.name] ??= [];
    for (let i = 0; i < mesh.count; i++) { mesh.getMatrixAt(i, m); v.setFromMatrixPosition(m); list.push([Math.round(v.x * 10) / 10, Math.round(-v.z * 10) / 10]); }
  }
  return out;
}
