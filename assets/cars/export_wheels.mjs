// Bake the game's close wheels for other engines. No browser, custom vertex
// attributes, texture dependencies or glTF extensions are required to load them.
// node assets/cars/export_wheels.mjs /path/to/wheels.glb
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { DoubleSide, Group, Mesh, MeshStandardMaterial, Scene } from 'three';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';
import { buildStreetWheels } from '../../src/streetWheels.ts';

const output = process.argv[2];
if (!output) throw Error('Pass the destination .glb path');
const file = readFileSync(new URL('../../public/cars.glb', import.meta.url));
const { nodes } = JSON.parse(file.subarray(20, 20 + file.readUInt32LE(12)));
const scene = new Scene(), parts = new Map();
const finish = new MeshStandardMaterial({ vertexColors: true, roughness: .64, side: DoubleSide });
const group = (parent, name) => {
  const child = new Group();
  child.name = name;
  parent.add(child);
  return child;
};
for (const { name, extras } of nodes) {
  const mounts = extras?.wheelMounts;
  if (!mounts) continue;
  assert.equal(mounts.length, 16, name);
  const model = group(scene, name + '_wheels');
  for (let i = 0; i < mounts.length; i += 4) {
    const [x, r, z, width] = mounts.slice(i, i + 4);
    const corner = name + (x > 0 ? '_front' : '_rear') + (z > 0 ? '_right' : '_left');
    // Share the rotating mesh. Keep the two small fixed castings handed
    // so the importer doesn't have to reverse winding for a negative scale.
    const key = [name, r, width].join('/');
    if (!parts.has(key)) {
      const fit = {};
      for (const side of [1, -1]) {
        const [wheel, well, caliper] = buildStreetWheels(name === 'sedan' ? 'sport-sedan' : name, [0, r, side, width]);
        for (const g of [wheel, well, caliper].filter(Boolean)) {
          g.translate(0, -r, -side);
          g.deleteAttribute('hinge'); g.deleteAttribute('painted');
          for (const attr of Object.values(g.attributes)) assert(attr.array.every(Number.isFinite), name);
        }
        fit.wheel ??= wheel;
        fit[side] = { well, caliper };
      }
      parts.set(key, fit);
    }
    const fit = parts.get(key), { well, caliper } = fit[Math.sign(z)];
    const steer = group(model, corner + '_hub');
    steer.position.set(x, r, z);
    const rotating = new Mesh(fit.wheel, finish);
    rotating.name = corner + '_wheel';
    if (z < 0) rotating.rotation.y = Math.PI;
    steer.add(rotating);
    if (caliper) {
      const brake = new Mesh(caliper, finish);
      brake.name = corner + '_caliper';
      steer.add(brake);
    }
    const liner = new Mesh(well, finish);
    liner.name = corner + '_well';
    liner.position.copy(steer.position);
    model.add(liner);
  }
}
assert(scene.children.length > 0);
// The exporter uses the browser FileReader API even for an in-memory blob.
globalThis.FileReader ??= class {
  async readAsArrayBuffer(blob) { this.result = await blob.arrayBuffer(); this.onloadend(); }
};
const bytes = await new GLTFExporter().parseAsync(scene, { binary: true, trs: true });
writeFileSync(output, new Uint8Array(bytes));
console.log(`${scene.children.length} cars, ${parts.size} wheel fits, ${bytes.byteLength} bytes`);
