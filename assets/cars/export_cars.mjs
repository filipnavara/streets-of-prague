// Bake complete, engine-independent cars from the close bodies and runtime parts.
// node assets/cars/export_cars.mjs /path/to/output-directory
import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Box3, BoxGeometry, DoubleSide, Mesh, MeshStandardMaterial, Uint8BufferAttribute } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { passengerCabin } from '../../src/cabinGeometry.ts';
import { addWheels, encode, vehicles } from './portable.mjs';

const directory = process.argv[2];
if (!directory) throw Error('Pass the destination directory for the assembled cars');
const assets = fileURLToPath(new URL('../../public/', import.meta.url));
assert.notEqual(resolve(directory), resolve(assets), 'Keep assembled cars out of the web asset directory');
mkdirSync(directory, { recursive: true });
const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const fixed = { taxi: '#e9c62f', police: '#c9ced2', police_city: '#e9ebe7' };
const glass = ['Window', 'RearWindow', 'LensCover'];

function prepareBody(node, name, materials = new Map()) {
  // Bake static shading into standard linear vertex colours. Only painted
  // surfaces take a body tint. Keep glass and functional light masks separate.
  const bins = new Map();
  for (const mesh of [...node.children]) {
    if (!mesh.isMesh) {
      prepareBody(mesh, name, materials);
      continue;
    }
    const g = mesh.geometry, source = mesh.material, id = source.name;
    const paint = id === 'Paint' || id === 'DoorPaint';
    const keep = glass.includes(id) || ['Lamp', 'Tail', 'Plate', 'GaugeFace', 'DisplayFace', 'BeaconLED'].includes(id);
    const key = paint ? 'Paint' : keep ? id : source.metalness > .5 ? 'Metal' : source.roughness < .23 ? 'Optics' : 'Trim';
    const shade = g.getAttribute('_cavity');
    assert(shade && g.index && shade.count === g.attributes.position.count, name + ': malformed ' + id);
    const rgb = new Uint8BufferAttribute(new Uint8Array(shade.count * 3), 3, true);
    for (let i = 0; i < shade.count; i++) {
      const ao = keep ? 1 : shade.getX(i);
      const c = source.color;
      rgb.setXYZ(i, c.r * ao, c.g * ao, c.b * ao);
    }
    g.deleteAttribute('_cavity');
    g.setAttribute('color', rgb);
    mesh.updateMatrix();
    g.applyMatrix4(mesh.matrix);
    if (!materials.has(key)) {
      const material = new MeshStandardMaterial({
        name: key, vertexColors: true, side: DoubleSide,
        roughness: source.roughness, metalness: source.metalness,
        transparent: source.transparent, opacity: source.opacity,
      });
      if (paint) material.color.set(fixed[name] ?? '#8192a3');
      // These two animated panels normally sample the game's instruments.
      if (key === 'GaugeFace' || key === 'DisplayFace') material.color.set('#202528');
      materials.set(key, material);
    }
    if (!bins.has(key)) bins.set(key, []);
    bins.get(key).push(g);
    node.remove(mesh);
  }
  for (const [key, pieces] of bins) {
    const geometry = mergeGeometries(pieces);
    assert(geometry, name + ': incompatible geometry for ' + key);
    const mesh = new Mesh(geometry, materials.get(key));
    mesh.name = node.name + '_' + key;
    node.add(mesh);
  }
}

for (const { name, extras } of vehicles) {
  const data = readFileSync(join(assets, name + '-street.glb'));
  const { scene } = await loader.parseAsync(data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength), '');
  const root = scene.getObjectByName(name === 'sedan' ? 'sedan_coachwork' : name);
  assert(root, name);
  prepareBody(scene, name);
  if (name !== 'sedan') {
    const pieces = passengerCabin(name, extras.cabinLayout, root.userData.cabHeader);
    for (const g of pieces) {
      g.deleteAttribute('hinge');
      g.deleteAttribute('painted');
    }
    const cabin = new Mesh(mergeGeometries(pieces), new MeshStandardMaterial({
      name: 'Cabin', vertexColors: true, roughness: .8, side: DoubleSide,
    }));
    cabin.name = name + '_cabin';
    scene.add(cabin);
    if (name !== 'coupe' && !root.userData.undertray) {
      // The other cars rely on a floor supplied at runtime. Stay within
      // the wheel tubs and behind the tapered bumper corners.
      const { min, max } = new Box3().setFromObject(root, true);
      const [, , z, width] = extras.wheelMounts;
      const pan = new Mesh(new BoxGeometry(max.x - min.x - .42, .08, 2 * Math.abs(z) - width - .04),
        new MeshStandardMaterial({ name: 'Undertray', color: '#1d1d1d', roughness: .86 }));
      pan.name = name + '_undertray';
      pan.position.set((min.x + max.x) / 2, extras.cabinLayout[3] - .06, 0);
      scene.add(pan);
    }
  }
  addWheels(scene, name, extras.wheelMounts);
  const bytes = await encode(scene);
  const length = new DataView(bytes.buffer).getUint32(12, true);
  const doc = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + length)));
  assert(!doc.extensionsRequired?.length && !doc.images && !doc.buffers.some(b => b.uri), name);
  assert.equal(doc.nodes.filter(n => n.name?.endsWith('_hub')).length, 4);
  const doorCount = ['coupe', 'van', 'smallvan'].includes(name) ? 2 : 4;
  assert.equal(doc.nodes.filter(n => /_door[1-4]$/.test(n.name)).length, doorCount);
  for (const id of ['Window', 'LensCover']) {
    assert(doc.materials.some(m => m.name === id && m.alphaMode === 'BLEND'), name + ': opaque ' + id);
  }
  writeFileSync(join(directory, name + '.glb'), bytes);
  console.log(name, bytes.length, 'bytes');
}
