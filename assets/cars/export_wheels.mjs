// Bake the game's close wheels for other engines. No browser, custom vertex
// attributes, texture dependencies or glTF extensions are required to load them.
// node assets/cars/export_wheels.mjs /path/to/wheels.glb
import { writeFileSync } from 'node:fs';
import { Scene } from 'three';
import { addWheels, encode, vehicles } from './portable.mjs';

const output = process.argv[2];
if (!output) throw Error('Pass the destination .glb path');
const scene = new Scene(), parts = new Map();
for (const { name, extras } of vehicles) addWheels(scene, name, extras.wheelMounts, parts);
const bytes = await encode(scene);
writeFileSync(output, bytes);
console.log(`${scene.children.length} cars, ${parts.size} wheel fits, ${bytes.byteLength} bytes`);
