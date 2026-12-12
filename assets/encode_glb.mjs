import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';

// The exporter uses the browser FileReader API even for an in-memory blob.
globalThis.FileReader ??= class {
  async readAsArrayBuffer(blob) { this.result = await blob.arrayBuffer(); this.onloadend(); }
};
export async function encode(scene) {
  return new Uint8Array(await new GLTFExporter().parseAsync(scene, { binary: true, trs: true }));
}

// The web atlases are WebP. Embed the lossless PNG conversion in the same
// binary buffer as the mesh so an importer needs no WebP extension or DOM.
export function withTexture(bytes, file, material) {
  const png = execFileSync('magick', [file, '-strip', 'png32:-'], { maxBuffer: 8 << 20 });
  const input = Buffer.from(bytes);
  const end = 20 + input.readUInt32LE(12);
  const doc = JSON.parse(input.subarray(20, end));
  const binary = input.subarray(end + 8);
  assert(!doc.images && !doc.textures && doc.buffers.length === 1 && binary.length % 4 === 0);
  doc.images = [{ mimeType: 'image/png', bufferView: doc.bufferViews.length }];
  doc.bufferViews.push({ buffer: 0, byteOffset: binary.length, byteLength: png.length });
  doc.textures = [{ source: 0 }];
  doc.materials.find(m => m.name === material).pbrMetallicRoughness.baseColorTexture = { index: 0 };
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
