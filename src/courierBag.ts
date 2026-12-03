import * as THREE from 'three';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

// A food courier's insulated backpack, in metres: about 40 cm wide, 42 cm tall and 30 cm
// deep, the size the delivery apps hand out. Its middle is at the origin; +x is towards
// the wearer's back (the side with the straps), +y up, +z to the wearer's right.
// Soft-sided, so its edges are rounded; a lid with a zip round it, a darker hard base,
// a grab handle, a reflective band and a plain light patch where a logo would be.
// With `torso` (a life-size avatar's, rocketbox.ts), the shoulder straps too, fitted to it.
export const BAG = { w: 0.4, h: 0.42, d: 0.3 };

// A wearer's upper body, in metres from their upper spine (Bip01_Spine2) along its
// forward and up: where their back is and the top of their shoulders.
export interface Torso { back: number; top: number }
// The bag's middle on that spine: against the back, with its top at the shoulders.
export const bagOn = (t: Torso) => ({ forward: t.back - BAG.d / 2 - 0.004, up: t.top - 0.05 - BAG.h / 2 });

const DARK = new THREE.Color('#2b2c30');
const BAND = new THREE.Color('#b9bcc0');
const PATCH = new THREE.Color('#ece9e2');

export function courierBag(colour: string, torso?: Torso): THREE.BufferGeometry {
  const c = new THREE.Color(colour);
  const parts: THREE.BufferGeometry[] = [];
  const { w, h, d } = BAG;
  // Each part takes one colour, darkened towards its bottom (the light from the sky
  // reaches the top of a bag more than its underside).
  const paint = (g: THREE.BufferGeometry, col: THREE.Color, shadeLow = 0.78) => {
    if (g.index) g = g.toNonIndexed();
    g.deleteAttribute('uv');
    const pos = g.getAttribute('position'), out = new Float32Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const t = THREE.MathUtils.clamp((pos.getY(i) + h / 2) / h, 0, 1);
      const s = shadeLow + (1 - shadeLow) * t;
      out.set([col.r * s, col.g * s, col.b * s], i * 3);
    }
    g.setAttribute('color', new THREE.BufferAttribute(out, 3));
    parts.push(g);
  };
  const box = (sx: number, sy: number, sz: number, x: number, y: number, z: number, col: THREE.Color, round = 0) => {
    const g = round ? new RoundedBoxGeometry(sx, sy, sz, 2, round) : new THREE.BoxGeometry(sx, sy, sz);
    g.translate(x, y, z);
    paint(g, col);
  };
  const lid = c.clone().multiplyScalar(0.88);
  box(d, h - 0.07, w, 0, -0.035, 0, c, 0.04); // the body
  box(d + 0.012, 0.075, w + 0.012, 0, h / 2 - 0.045, 0, lid, 0.025); // the lid
  box(d + 0.004, 0.012, w + 0.004, 0, h / 2 - 0.09, 0, DARK); // the zip under it
  box(d + 0.01, 0.045, w + 0.01, 0, -h / 2 + 0.02, 0, DARK, 0.015); // the hard base
  box(0.03, 0.018, 0.13, 0, h / 2 + 0.006, 0, DARK, 0.008); // the grab handle
  box(0.008, 0.032, w - 0.03, -d / 2 - 0.002, -0.09, 0, BAND); // the reflective band
  box(0.008, 0.13, 0.2, -d / 2 - 0.002, 0.05, 0, PATCH.clone().lerp(c, 0.12), 0.003); // the patch
  // The side pockets' seams, a shade darker.
  for (const s of [-1, 1]) box(d - 0.06, 0.18, 0.008, 0, -0.05, s * (w / 2 + 0.002), c.clone().multiplyScalar(0.8));
  if (torso) {
    // From the top of the bag up over each shoulder blade, into the shoulder (the front
    // of a chest is too different from one person to the next to lay them down it),
    // and the lower ends from the bag's bottom corners towards the armpits, 4.5 cm wide.
    // Points as [forward, up] from the spine, then moved to the bag's middle.
    const at = bagOn(torso), { back, top } = torso;
    const strap = (pts: [number, number][], z: number) => {
      for (let i = 1; i < pts.length; i++) {
        const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
        const len = Math.hypot(x1 - x0, y1 - y0);
        const g = new THREE.BoxGeometry(len + 0.012, 0.012, 0.045);
        g.rotateZ(Math.atan2(y1 - y0, x1 - x0));
        g.translate((x0 + x1) / 2 - at.forward, (y0 + y1) / 2 - at.up, z);
        paint(g, DARK, 0.9);
      }
    };
    const low = at.up - BAG.h / 2 + 0.04;
    for (const s of [-1, 1]) {
      strap([[back - 0.012, top - 0.07], [back * 0.75, top - 0.02], [back * 0.25, top - 0.012]], s * 0.085);
      strap([[back - 0.012, low], [back + 0.04, low + 0.03]], s * 0.15);
    }
  }
  const g = mergeGeometries(parts);
  g.computeBoundingSphere();
  return g;
}

// The fabric: a little sheen, no metal.
export const bagMaterial = new THREE.MeshStandardMaterial({ vertexColors: true, roughness: 0.62, metalness: 0 });
