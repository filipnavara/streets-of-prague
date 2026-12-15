// The grass seen from the street. From above a lawn is a patterned green surface, which
// is all a camera 100 m up can make out; from the pavement it reads as paint on the
// ground. So round the eye, wherever your feet would sound grass (map/footing.ts), blades
// stand on it: strips of photographed lawn grass (assets/grass/) as low cards, each
// turned and leaning its own way, up to 34 to a square metre close by and fewer further off.
// (webgpu/streetGrass.ts draws them, in the lawn's colour and the season's.)
//
// The lawn is worked through a cell of 6 m at a time, the nearest first, in short frame slices, and
// a cell is let go once you are well away. Where the grass is comes from the map; every
// blade's place is made up, and so is its length (a mown lawn here, longer there).

import * as THREE from 'three';
import { STREET_DETAIL } from './streetHedges.ts';
import { GRASS_REACH, LAWN_CELL as CELL, lawnCell, lawnElements, type GrassGround } from './map/lawn.ts';
export { GRASS_REACH, GRASS_FADE, GRASS_THIN, type GrassGround } from './map/lawn.ts';

const FORGET = 40; // m
const SLICE_MS = 1;

let material: (() => THREE.Material) | null = null, ready: { value: boolean } = { value: false };
export const setGrassMaterial = (make: () => THREE.Material, isReady: { value: boolean }) => { material = make; ready = isReady; };

export class StreetGrass {
  readonly group = new THREE.Group();
  private cells = new Map<string, THREE.Mesh | null>(); // null: no grass there
  private made: THREE.Material | null = null;
  private on = false;
  private ground: GrassGround | null = null;
  private revision = -1;
  private pending: { i: number; j: number; job: Generator<void, THREE.Mesh | null> } | null = null;

  constructor() { this.group.name = 'street-grass'; }

  // Each frame: whether the view is from the street, where the eye is (the game's x, y),
  // the ground to ask, and a number that changes when the map round you does (cells found
  // empty before their tile had loaded are then asked again).
  street(on: boolean, x = 0, y = 0, ground: GrassGround | null = null, revision = 0) {
    on &&= !!material && STREET_DETAIL.value;
    if (!on && !this.on) return;
    this.on = on;
    if (!on) this.pending = null;
    if (on && !this.made) this.made = material!();
    const shown = on && ready.value;
    this.group.visible = shown;
    if (!shown || !ground) return;
    this.ground = ground;
    if (revision !== this.revision) {
      this.pending = null;
      this.revision = revision;
      for (const [k, m] of this.cells) if (!m) this.cells.delete(k);
    }
    const ci = Math.floor(x / CELL), cj = Math.floor(y / CELL), r = Math.ceil(GRASS_REACH / CELL);
    let next: [number, number] | null = null, nearest = Infinity;
    for (let i = ci - r; i <= ci + r; i++) for (let j = cj - r; j <= cj + r; j++) {
      const d = Math.hypot((i + 0.5) * CELL - x, (j + 0.5) * CELL - y);
      if (d > GRASS_REACH + CELL * 0.7 || this.cells.has(`${i},${j}`)) continue;
      if (d < nearest) { nearest = d; next = [i, j]; }
    }
    if (this.pending && Math.hypot((this.pending.i + .5) * CELL - x, (this.pending.j + .5) * CELL - y) > GRASS_REACH + CELL) this.pending = null;
    if (!this.pending && next) this.pending = { i: next[0], j: next[1], job: this.build(next[0], next[1]) };
    const pending = this.pending, until = performance.now() + SLICE_MS;
    if (pending) do {
      const step = pending.job.next();
      if (step.done) {
        this.cells.set(`${pending.i},${pending.j}`, step.value);
        this.pending = null;
        break;
      }
    } while (performance.now() < until);
    for (const [k, m] of this.cells) {
      const [i, j] = k.split(',').map(Number), d = Math.hypot((i + 0.5) * CELL - x, (j + 0.5) * CELL - y);
      if (m) {
        const g = m.geometry;
        const count = lawnElements(d, g.attributes.blade.array as Float32Array);
        g.setDrawRange(0, count);
        m.visible = count > 0;
      }
      if (d > FORGET) {
        if (m) { this.group.remove(m); m.geometry.dispose(); }
        this.cells.delete(k);
      }
    }
  }

  private *build(i: number, j: number): Generator<void, THREE.Mesh | null> {
    const { at, corner, uv, blade, lie, index } = yield* lawnCell(i, j, this.ground!);
    if (!index.length) return null;
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.Float32BufferAttribute(at, 3));
    geo.setAttribute('corner', new THREE.Float32BufferAttribute(corner, 3));
    geo.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
    geo.setAttribute('blade', new THREE.Float32BufferAttribute(blade, 3));
    geo.setAttribute('lie', new THREE.Float32BufferAttribute(lie, 2));
    geo.setIndex(at.length / 3 > 65535 ? new THREE.Uint32BufferAttribute(index, 1) : new THREE.Uint16BufferAttribute(index, 1));
    geo.computeBoundingSphere();
    geo.boundingSphere!.radius += 1;
    const mesh = new THREE.Mesh(geo, this.made!);
    mesh.renderOrder = 1; // Like trees, after the street-level depth pass in surface.ts.
    mesh.receiveShadow = true;
    mesh.matrixAutoUpdate = false;
    this.group.add(mesh);
    return mesh;
  }
}

export const streetGrass = new StreetGrass();
