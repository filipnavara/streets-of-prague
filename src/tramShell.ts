import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import type { TramSources } from './tramStreetModel.ts';

// The colours the parts are named after (the same as HEX in the build script).
const PART: Record<string, string> = {
  Red: '#c8161d', Cream: '#efe5c8', White: '#eeefeb', Silver: '#b4b8bb', Light: '#dcdedc', Roof: '#8f9396',
  Black: '#1d1c1b', Dark: '#3a3d40', Glass: '#1e2830', Skirt: '#2b2a29', Bellows: '#252423', Lamp: '#fff6d8',
  Bogie: '#2b2a29', Mirror: '#1d1c1b', Tail: '#b3161b', Metal: '#5d6064', Pan: '#d9a21b',
};

// Named parts are retained for the fitted mesh. The distant body still
// merges every surface, including the closed doors, into one draw.
export function tramShell(node: THREE.Object3D) {
  const c = new THREE.Color(), inv = node.matrixWorld.clone().invert(), m = new THREE.Matrix4();
  const parts: THREE.BufferGeometry[] = [], surfaces: TramSources = { opaque: [], glass: [] };
  node.traverse((o) => {
    if (!(o instanceof THREE.Mesh)) return;
    const g = new THREE.BufferGeometry();
    g.setIndex(o.geometry.index);
    g.setAttribute('position', o.geometry.attributes.position.clone());
    g.setAttribute('normal', o.geometry.attributes.normal.clone());
    g.applyMatrix4(m.multiplyMatrices(inv, o.matrixWorld));
    const name = (Array.isArray(o.material) ? o.material[0] : o.material).name;
    g.name = name;
    c.set(PART[name.replace(/^Door_/, '')] || '#777777');
    const col = new Float32Array(g.attributes.position.count * 3);
    for (let k = 0; k < col.length; k += 3) col.set([c.r, c.g, c.b], k);
    g.setAttribute('color', new THREE.BufferAttribute(col, 3));
    parts.push(g);
    if (name === 'Glass') surfaces.glass.push(g);
    else if (!name.startsWith('Door_') && !['Lamp','Tail','Mirror','Bogie'].includes(name)) surfaces.opaque.push(g);
  });
  return { geometry: mergeGeometries(parts), surfaces };
}
