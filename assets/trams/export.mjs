// Bake each street tram in its straight pose. Run with Node 24+ from any cwd.
import assert from 'node:assert/strict';
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DoubleSide, Group, Mesh, MeshStandardMaterial, Uint16BufferAttribute } from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { encode } from '../encode_glb.mjs';
import { tramShell } from '../../src/tramShell.ts';
import { tramFittings } from '../../src/tramStreetModel.ts';

const directory = process.argv[2];
if (!directory) throw Error('Pass the destination directory for the assembled trams');
const assets = fileURLToPath(new URL('../../public/', import.meta.url));
assert.notEqual(resolve(directory), resolve(assets), 'Keep assembled street trams out of the web asset directory');
mkdirSync(directory, { recursive: true });
const loader = new GLTFLoader();
const data = readFileSync(join(assets, 'trams.glb'));
const { scene } = await loader.parseAsync(data.buffer.slice(data.byteOffset, data.byteOffset + data.byteLength), '');
scene.updateMatrixWorld(true);
const enamel = new MeshStandardMaterial({ name: 'Enamel', vertexColors: true, roughness: .36 });
const glass = new MeshStandardMaterial({ name: 'Glass', color: '#43545b', transparent: true, opacity: .31, side: DoubleSide, roughness: .15 });
const display = new MeshStandardMaterial({ name: 'Destination', color: '#171d17', roughness: .51 });
const number = new MeshStandardMaterial({ name: 'FleetNumber', vertexColors: true, transparent: true, opacity: 0 });

// Hash the door displacement along with the closed position. A hinge or stile
// can meet a fixed jamb at rest, but must remain a separate vertex when open.
function indexed(g, expected) {
  const normals = g.attributes.normal;
  for (let i = 0; i < normals.count; i++) {
    const length = Math.hypot(normals.getX(i), normals.getY(i), normals.getZ(i));
    assert(Math.abs(length - 1) < .01, 'Invalid tram normal at vertex ' + i);
  }
  const delta = g.morphAttributes.position[0];
  assert(g.morphTargetsRelative && delta.count === g.attributes.position.count);
  const moving = delta.array.some(x => Math.abs(x) > .001);
  assert.equal(moving, expected, 'Unexpected door motion');
  if (moving) g.setAttribute('doorDelta', delta);
  const geo = mergeVertices(g, 1e-6);
  geo.deleteAttribute('doorDelta');
  if (moving) geo.morphAttributes.position[0].name = 'OpenDoors';
  else geo.morphAttributes = {};
  if (geo.attributes.color) {
    const c = geo.attributes.color;
    const rgb = new Uint16BufferAttribute(new Uint16Array(c.count * 3), 3, true);
    for (let i = 0; i < c.count; i++) rgb.setXYZ(i, c.getX(i), c.getY(i), c.getZ(i));
    geo.setAttribute('color', rgb);
  }
  for (const attr of [...Object.values(geo.attributes), delta]) assert(attr.array.every(Number.isFinite));
  return geo;
}

for (const kind of ['T3', '15T', '14T', 'KT8', '52T']) {
  const root = new Group();
  root.name = kind;
  let triangles = 0, leaves = 0;
  for (let i = 0; ; i++) {
    const node = scene.getObjectByName(kind + '_' + i);
    if (!node) break;
    const { length, front, pivot, streetLayout } = node.userData;
    const layout = JSON.parse(streetLayout);
    const fit = tramFittings(kind, i, length, layout, tramShell(node).surfaces);
    const part = new Group();
    part.name = node.name;
    part.position.x = -front - length / 2;
    // A scalar distance along the track, distinct from a glTF transform pivot.
    part.userData = { front, length, trackHalfSpan: pivot, driver: fit.driver, headlamp: fit.headlamp, bogies: layout.bogies, doors: layout.doors };
    root.add(part);
    function attach(geometry, material, tag) {
      const mesh = new Mesh(geometry, material);
      mesh.name = part.name + '_' + tag;
      if (material === number) mesh.userData.fleetSeries = geometry.userData.fleetSeries;
      triangles += (geometry.index ?? geometry.attributes.position).count / 3;
      part.add(mesh);
    }
    const count = layout.doors.reduce((n, [a, b]) => n + (kind === 'T3' ? 4 : b - a < .8 ? 1 : 2), 0);
    const pane = fit.glass.morphAttributes.position[0];
    let moving = 0;
    for (let j = 0; j < pane.count; j++) if (Math.abs(pane.getX(j)) + Math.abs(pane.getZ(j)) > .001) moving++;
    assert.equal(moving, count * 6, part.name + ' moving panes');
    leaves += count;
    attach(indexed(fit.body, count > 0), enamel, 'Body');
    attach(indexed(fit.glass, count > 0), glass, 'Windows');
    fit.displays.forEach((g, j) => attach(g, display, 'Display' + j));
    if (fit.numbers) attach(fit.numbers, number, 'FleetNumber');
  }
  assert(root.children.length && leaves && root.children[0].userData.driver);
  const bytes = await encode(root);
  // Check that the exporter retained both targets on every boarding section.
  const result = await loader.parseAsync(bytes.buffer, '');
  for (const part of root.children) {
    const read = result.scene.getObjectByName(part.name);
    assert.equal(read.position.x, part.position.x);
    assert.equal(read.userData.trackHalfSpan, part.userData.trackHalfSpan);
    for (const src of part.children) {
      const mesh = read.getObjectByName(src.name);
      assert.equal(mesh.geometry.index.count, src.geometry.index.count);
      if (src.material === number) assert.deepEqual(mesh.userData.fleetSeries, src.userData.fleetSeries);
      if (src.material === enamel) assert(mesh.geometry.attributes._streetglow && mesh.geometry.attributes.color);
      if (src.morphTargetDictionary?.OpenDoors === 0) {
        assert.equal(mesh.morphTargetDictionary.OpenDoors, 0);
        assert.deepEqual(mesh.geometry.morphAttributes.position[0].array, src.geometry.morphAttributes.position[0].array);
      }
    }
  }
  writeFileSync(join(directory, kind + '.glb'), bytes);
  console.log(kind, root.children.length, 'sections,', leaves, 'moving leaves,', triangles, 'triangles,', bytes.length, 'bytes');
}
