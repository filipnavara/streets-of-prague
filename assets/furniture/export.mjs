// Fixed park furniture with its material atlas embedded. Node 24+ and ImageMagick 7.
import assert from 'node:assert/strict';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { DoubleSide, Mesh, MeshStandardMaterial } from 'three';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { bench, bin, treeGrate } from '../../src/parkFurniture.ts';
import { encode, withTexture } from '../encode_glb.mjs';

const directory = process.argv[2];
if (!directory) throw Error('Pass the output directory');
mkdirSync(directory, { recursive: true });
const atlas = fileURLToPath(new URL('../../public/furniture-surfaces.webp', import.meta.url));
for (const [name, build] of Object.entries({ bench, bin, treeGrate })) {
  const g = mergeVertices(build(), 1e-6);
  // Match the tile worker's placement in a flat scene with the pavement at Y=0.
  g.translate(0, -.04, 0);
  for (const attr of Object.values(g.attributes)) assert(attr.array.every(Number.isFinite));
  const uv = g.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setY(i, 1 - uv.getY(i));
  const mesh = new Mesh(g, new MeshStandardMaterial({
    name: 'Surface', vertexColors: true, roughness: .86, side: DoubleSide,
  }));
  mesh.name = name;
  const bytes = withTexture(await encode(mesh), atlas, 'Surface');
  writeFileSync(join(directory, name + '.glb'), bytes);
  console.log(name, g.index.count / 3, 'triangles,', bytes.length, 'bytes');
}
