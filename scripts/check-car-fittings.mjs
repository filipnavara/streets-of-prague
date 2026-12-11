// The bounds in each GLB are local to the hinge. A raked front window
// extends past the latch post, but its handle must stay on the front door.
import { readFileSync } from 'node:fs';
import assert from 'node:assert/strict';

function glb(name) {
  const b = readFileSync(new URL('../public/' + name + '.glb', import.meta.url));
  return JSON.parse(b.subarray(20, 20 + b.readUInt32LE(12)));
}

let checked = 0;
for (const { name, extras } of glb('cars').nodes) {
  if (!extras?.wheelMounts || name === 'sedan' || name === 'coupe') continue;
  const { nodes, meshes, materials, accessors } = glb(name + '-street');
  const door = n => nodes.find(node => node.name === name + '_door' + n);
  for (const n of [1, 2]) {
    const front = door(n), rear = door(n + 2);
    assert(front, name + ' missing front door ' + n);
    const parts = meshes[front.mesh].primitives;
    assert(!parts.some(p => materials[p.material].name === 'WindowInside'), name + ' duplicate glazing');
    const paint = parts.find(p => materials[p.material].name === 'DoorPaint');
    assert(paint, name + ' missing handle');
    if (!rear) continue;
    const back = front.translation[0] + accessors[paint.attributes.POSITION].min[0];
    assert(back > rear.translation[0] + .02, name + ' handle crosses the shut line on door ' + n);
    checked++;
  }
}
assert(checked > 0);
console.log(checked + ' front door handles clear the rear doors.');
