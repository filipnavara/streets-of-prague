import { GLTFExporter } from 'three/addons/exporters/GLTFExporter.js';

// The exporter uses the browser FileReader API even for an in-memory blob.
globalThis.FileReader ??= class {
  async readAsArrayBuffer(blob) { this.result = await blob.arrayBuffer(); this.onloadend(); }
};
export async function encode(scene) {
  return new Uint8Array(await new GLTFExporter().parseAsync(scene, { binary: true, trs: true }));
}
