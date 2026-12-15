import * as THREE from 'three';
import legacy from '../assets/landmark-glass.json' with { type: 'json' };
import { KINDS, type Kind } from './reflections.ts';
import { shadeLandmarkGlass } from './shading.ts';

// Keep the old glass towers at full strength. Historic panes are smaller,
// often leaded or stained, and need to retain the colour of the underlying sash.
const modern = new Set([
  'dancing-house', 'o2-arena', 'zlaty-andel', 'novy-smichov', 'charles-square-center',
  'congress-centre', 'eden-arena', 'national-technical-library', 'hvezda-rink',
  'motol', 'na-homolce', 'uvn', 'vinohrady-hospital',
  'prg-terminal-1', 'prg-terminal-2', 'podoli-pool', 'okamura', 'zizkov',
  'barrandovske-terasy', 'veletrzni-palac', 'manes',
]);
const streets: Partial<Record<Kind, string[]>> = {
  river: ['na-frantisku', 'dancing-house', 'manes', 'smetanovo', 'rudolfinum', 'faculty-of-arts', 'national-theatre',
    'old-town-bridge-tower', 'lesser-town-bridge-towers', 'podoli-pool', 'podolska-vodarna'],
  tenements: ['pankrac', 'vinohrady-hospital', 'zlaty-andel', 'novy-smichov', 'karlin-church', 'ludmila', 'svaty-prokop', 'sacred-heart',
    'vinohradska-trznice', 'vinohradska-vodarenska-vez', 'veletrzni-palac', 'zizkov', 'invalidovna'],
  estate: ['o2-arena', 'congress-centre', 'eden-arena', 'prg-terminal-1', 'prg-terminal-2', 'hvezda-rink'],
  park: ['bulovka', 'motol', 'na-homolce', 'thomayerova', 'uvn', 'hvezda', 'letohradek-kinskych', 'petrin-tower', 'trojsky-zamek', 'vitkov', 'vysehrad'],
  villas: ['okamura', 'barrandovske-terasy', 'dablice-observatory'],
};

// Existing models predate glassPanes. Their rectangles use the same normalized
// uint16 coordinates as the GLB texture coordinates, including atlas padding.
const existing: Record<string, number[][]> = legacy;

export function landmarkGlass(file: string, data: THREE.Object3D['userData'], geometry: THREE.BufferGeometry,
  material: THREE.MeshLambertMaterial) {
  const name = file.slice(file.lastIndexOf('/') + 1, -4);
  const panes: number[][] | undefined = data.glassPanes ??
    (data.glassUV ? [data.glassUV.map((v: number) => Math.round(v * 65535))] : existing[name]);
  const uv = geometry.getAttribute('uv');
  if (!panes?.length || !uv) return;
  const strength = data.glassUV ? 1 : modern.has(name) ? .56 : .14;
  const mask = new Float32Array(uv.count);
  let glass = false;
  // Vertices on opposite sides of a material seam have distinct UVs. Classify
  // once at load time so the fragment shader has no rectangle loop.
  for (let i = 0; i < uv.count; i++) {
    const x = Math.round(uv.getX(i) * 65535), y = Math.round(uv.getY(i) * 65535);
    for (const rect of panes) {
      if (x < rect[0] - 1 || x > rect[2] + 1 || y < rect[1] - 1 || y > rect[3] + 1) continue;
      mask[i] = strength;
      glass = true;
      break;
    }
  }
  if (!glass) return;
  geometry.setAttribute('landmarkGlass', new THREE.BufferAttribute(mask, 1));
  const street = KINDS.find(kind => streets[kind]?.includes(name)) ?? 'oldtown';
  return shadeLandmarkGlass(material, KINDS.indexOf(street));
}
