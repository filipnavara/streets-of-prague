// A flat six-metre reference patch for independent importers.
// node assets/grass/export.mjs /tmp/park-lawn.glb
import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { BufferGeometry, DoubleSide, Float32BufferAttribute, Mesh, MeshStandardMaterial } from 'three';
import { encode, withTexture } from '../encode_glb.mjs';
import { grassLimit, LAWN_CELL, lawnCell } from '../../src/map/lawn.ts';

const path = process.argv[2];
if (!path?.endsWith('.glb')) throw Error('Pass the output .glb path');
const job = lawnCell(0, 0, { grass: () => true, height: () => 0 });
let result;
do { result = job.next(); } while (!result.done);
const { at, corner, uv, blade, index } = result.value;
const colour = [], normal = [], limits = [];
for (let i = 0; i < at.length / 3; i++) {
  const j = i * 3;
  at[j] += corner[j] - LAWN_CELL / 2;
  at[j+1] += corner[j+1];
  at[j+2] += corner[j+2] + LAWN_CELL / 2;
  const tip = uv[2*i+1], weight = (.85 + blade[j] * .32) * (.79 + tip * .39);
  colour.push(.21 * weight, .31 * weight, .095 * weight);
  normal.push(0,1,0);
  limits.push(grassLimit(blade[j+1]));
  uv[2*i+1] = 1 - (.2 + .66 * tip);
}
assert(at.every(Number.isFinite) && limits.every((d,i) => !i || d <= limits[i-1]));
const g = new BufferGeometry();
for (const [name, data, size] of [['position',at,3],['normal',normal,3],['uv',uv,2],['color',colour,3],['_FADE_END',limits,1]]) {
  g.setAttribute(name,new Float32BufferAttribute(data,size));
}
g.setIndex(index);
const mat = new MeshStandardMaterial({name:'Lawn', vertexColors:true, alphaTest:.3, side:DoubleSide, roughness:1});
const mesh = new Mesh(g,mat);
mesh.name = 'Park lawn';
mesh.userData = { size:LAWN_CELL, cardCount:index.length/6 };
const bytes = withTexture(await encode(mesh),fileURLToPath(new URL('../../public/grass-blades.webp',import.meta.url)),'Lawn');
writeFileSync(path,bytes);
console.log(path, index.length/6, 'tufts,', bytes.length, 'bytes');
