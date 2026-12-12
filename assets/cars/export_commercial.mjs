// Bake the seven larger street vehicles. Node 24+ and ImageMagick 7.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Color, DoubleSide, Group, Mesh, MeshStandardMaterial, Uint16BufferAttribute, Vector3 } from 'three';
import { mergeVertices } from 'three/addons/utils/BufferGeometryUtils.js';
import { ambulanceGeometry, busGeometry, commercialSizes, fireStreetGeometry, garbageGeometry, truckGeometry } from '../../src/commercialBodies.ts';
import { busDimensions, busDoors } from '../../src/busBody.ts';
import { encode } from '../encode_glb.mjs';

const directory = process.argv[2];
if (!directory) throw Error('Pass the destination directory for the assembled commercial vehicles');
const assets = fileURLToPath(new URL('../../public/', import.meta.url));
assert.notEqual(resolve(directory), resolve(assets), 'Keep assembled vehicles outside the web asset directory');
mkdirSync(directory, { recursive: true });
const liveries = { ambulance: 'ambulance-livery.webp', fire: 'fire-appliance.webp' };

// The web atlases are WebP. Embed the lossless PNG conversion in the same
// binary buffer as the mesh so an importer needs no WebP extension or DOM.
function withLivery(bytes, file) {
  const png = execFileSync('magick', [join(assets, file), '-strip', 'png32:-'], { maxBuffer: 8 << 20 });
  const input = Buffer.from(bytes);
  const end = 20 + input.readUInt32LE(12);
  const doc = JSON.parse(input.subarray(20, end));
  const binary = input.subarray(end + 8);
  assert(!doc.images && !doc.textures && doc.buffers.length === 1 && binary.length % 4 === 0);
  doc.images = [{ mimeType: 'image/png', bufferView: doc.bufferViews.length }];
  doc.bufferViews.push({ buffer: 0, byteOffset: binary.length, byteLength: png.length });
  doc.textures = [{ source: 0 }];
  doc.materials.find(m => m.name === 'Body').pbrMetallicRoughness.baseColorTexture = { index: 0 };
  doc.buffers[0].byteLength = binary.length + png.length;
  const padded = (b, fill = 0) => Buffer.concat([b, Buffer.alloc((4 - b.length % 4) % 4, fill)]);
  const json = padded(Buffer.from(JSON.stringify(doc)), 32);
  const bin = padded(Buffer.concat([binary, png]));
  const header = Buffer.from(input.subarray(0, 20)), binHeader = Buffer.from(input.subarray(end, end + 8));
  header.writeUInt32LE(28 + json.length + bin.length, 8);
  header.writeUInt32LE(json.length, 12);
  binHeader.writeUInt32LE(bin.length);
  return Buffer.concat([header, json, binHeader, bin]);
}

for (const [type, spec] of Object.entries(commercialSizes)) {
  const g = type === 'fire' ? fireStreetGeometry(spec.color) : type === 'ambulance' ? ambulanceGeometry(spec, true)
    : type === 'garbage' ? garbageGeometry(spec, true) : type.endsWith('bus') ? busGeometry(spec, true) : truckGeometry(type, spec, true);
  assert.equal(g.groups.length, 2, type + ' glass');
  const root = new Group();
  root.name = type;
  root.userData = { dimensions: [spec.L, spec.W, spec.H], driverSeat: g.userData.driverSeat };
  if (type.endsWith('bus')) {
    const { boardX, top, roof, sideBoardX, sideBoardY, roofBoardX, small } = busDimensions(spec.L, true);
    root.userData.doorCentres = busDoors(spec.L);
    root.userData.displays = {
      front: [boardX, (top + roof) / 2, 0, spec.W - .64, roof - top - .06],
      rear: small ? undefined : [-spec.L / 2 + .003, 2.645, 0, .668, .256],
      side: [sideBoardX, sideBoardY, spec.W / 2 + .029, small ? 1.35 : 2, .28],
      roof: [roofBoardX, roof + .005, 0, small ? 1.8 : 2.2, small ? .9 : 1.1],
    };
  }
  const paint = new Color(spec.color ?? '#728498');
  const sourceIndex = g.index;
  const { color, painted, hinge, uv, normal, position } = g.attributes;
  // Some polar lens patches collapse at their centre. Recover a unit normal
  // from an incident triangle, leaving all valid custom normals untouched.
  const a = new Vector3(), b = new Vector3(), c = new Vector3();
  for (let i = 0; i < (sourceIndex?.count ?? position.count); i += 3) {
    const va = sourceIndex ? sourceIndex.getX(i) : i;
    const vb = sourceIndex ? sourceIndex.getX(i + 1) : i + 1;
    const vc = sourceIndex ? sourceIndex.getX(i + 2) : i + 2;
    for (const v of [va, vb, vc]) {
      if (a.fromBufferAttribute(normal, v).lengthSq() > .99) continue;
      a.fromBufferAttribute(position, va);
      b.fromBufferAttribute(position, vb).sub(a);
      c.fromBufferAttribute(position, vc).sub(a);
      b.cross(c).normalize();
      if (b.lengthSq()) normal.setXYZ(v, b.x, b.y, b.z);
    }
  }
  for (let i = 0; i < normal.count; i++) {
    if (!a.fromBufferAttribute(normal, i).lengthSq()) normal.setXYZ(i, 0, 1, 0);
  }
  const rgb = new Uint16BufferAttribute(new Uint16Array(color.count * 3), 3, true);
  for (let i = 0; i < color.count; i++) {
    const tint = painted.getX(i) === 1;
    rgb.setXYZ(i, color.getX(i) * (tint ? paint.r : 1), color.getY(i) * (tint ? paint.g : 1), color.getZ(i) * (tint ? paint.b : 1));
    if (uv) uv.setY(i, 1 - uv.getY(i));
  }
  g.setAttribute('color', rgb);
  g.deleteAttribute('hinge');
  const body = new MeshStandardMaterial({ name: 'Body', vertexColors: true, roughness: .48, side: DoubleSide });
  const glass = new MeshStandardMaterial({ name: 'Glass', color: '#607680', transparent: true, opacity: .31, roughness: .17, side: DoubleSide });
  const leaves = new Map();
  let triangles = 0;
  for (const { start, count, materialIndex } of g.groups) {
    const bins = new Map();
    for (let i = start; i < start + count; i++) {
      const v = sourceIndex ? sourceIndex.getX(i) : i;
      const slot = hinge.getZ(v), x = hinge.getX(v), z = hinge.getY(v);
      const key = slot ? [x, z, slot].join('/') : 'fixed';
      if (slot && !leaves.has(key)) {
        const pivot = new Group();
        pivot.name = type + '_door_' + leaves.size;
        pivot.position.set(x, 0, z);
        pivot.userData.openAngleY = slot === 3 ? -1.45 : 1.45;
        root.add(pivot);
        leaves.set(key, pivot);
      }
      if (!bins.has(key)) bins.set(key, []);
      bins.get(key).push(v);
    }
    for (const [key, ids] of bins) {
      const parent = leaves.get(key) ?? root;
      g.setIndex(ids);
      const piece = mergeVertices(g, 1e-6);
      piece.clearGroups();
      if (parent !== root) piece.translate(-parent.position.x, 0, -parent.position.z);
      for (const attr of Object.values(piece.attributes)) assert(attr.array.every(Number.isFinite), type);
      const mesh = new Mesh(piece, materialIndex ? glass : body);
      mesh.name = parent.name + '_' + mesh.material.name;
      parent.add(mesh);
      triangles += ids.length / 3;
    }
  }
  assert.equal(triangles * 3, g.groups.reduce((n, b) => n + b.count, 0));
  assert.equal(leaves.size, type === 'bus' ? 6 : type === 'minibus' ? 4 : 0);
  for (const leaf of leaves.values()) assert.equal(leaf.children.length, 2);
  const bytes = await encode(root);
  const glb = liveries[type] ? withLivery(bytes, liveries[type]) : bytes;
  writeFileSync(join(directory, type + '.glb'), glb);
  console.log(type, triangles, 'triangles,', leaves.size, 'moving leaves,', glb.length, 'bytes');
}
