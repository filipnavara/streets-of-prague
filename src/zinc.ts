// Galvanised steel on the street lamps' shafts, arms and heads (lamps.ts, closeLanterns.ts):
// a photographic texture of weathered zinc (assets/lamps/galvanised.webp, packed by
// assets/lamps/build.py), laid on in the world (triplanar.ts) so no two poles match.
import type * as THREE from 'three';
import { triplanar } from './triplanar.ts';

export const ZINC = { file: 'galvanised.webp', tile: 0.7, world: true };
export const galvanised = <M extends THREE.Material>(material: M) => triplanar(material, ZINC);
