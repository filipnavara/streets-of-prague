// Low planting at the front of park borders. Each instance is a small colony:
// folded leaves skirt the soil, with either blue five-petalled flowers or upright
// spires among them. Separate flower batches let the season hide the whole draw.
import * as THREE from 'three';
import { rng } from './geo.ts';
import { BED_SEASON } from '../groundSeason.ts';

const STRIDE = 8; // x, height, northing, turn, scale, kind, east slope, north slope
type Surface = { positions: number[]; colors: number[]; indices: number[] };

function plantShape(spires: boolean) {
  const rand = rng(spires ? 614 : 237);
  const surface = (): Surface => ({ positions: [], colors: [], indices: [] });
  const foliage = surface(), blooms = surface();
  const vertex = (s: Surface, x: number, y: number, z: number, color: THREE.Color) => {
    s.positions.push(x, y, z); s.colors.push(color.r, color.g, color.b);
    return s.positions.length / 3 - 1;
  };
  const leafUV: number[] = [];
  const leaf = (x: number, z: number, a: number, length: number, width: number, rise: number) => {
    const dx = Math.cos(a), dz = Math.sin(a);
    const green = new THREE.Color(spires ? '#8e9e71' : '#73936b').multiplyScalar(0.82 + 0.48 * rand());
    const tilt = (rand() - 0.5) * 0.72, flip = rand() < 0.5;
    const first = foliage.positions.length / 3;
    for (const t of [0, 0.5, 1]) {
      for (const side of [-1, 1]) {
        const offset = side * width;
        vertex(foliage, x + dx * t * length - dz * offset,
          0.014 + rise * (1.3 * t + 0.5 * Math.sin(t * Math.PI)) + offset * tilt,
          z + dz * t * length + dx * offset, green);
        leafUV.push(((side > 0) !== flip ? 0.99 : 0.01) / 3, 0.02 + 0.96 * t);
      }
    }
    for (const v of [first, first + 2]) foliage.indices.push(v, v + 1, v + 2, v + 1, v + 3, v + 2);
  };
  const stemColor = new THREE.Color('#738151');
  const petal = new THREE.Color(spires ? '#9459b1' : '#7b8bdb'), eye = new THREE.Color(spires ? '#ccb1da' : '#ecce85');
  for (let plant = 0; plant < 10; plant++) {
    const angle = plant * 2.4 + rand() * 0.5, d = Math.sqrt(rand()) * 0.47;
    const x = Math.cos(angle) * d, z = Math.sin(angle) * d;
    for (let l = 0; l < 5; l++) leaf(x, z, angle + l * 2.4 + rand() * 0.7,
      0.23 + rand() * 0.18, spires ? 0.12 : 0.16, 0.06 + rand() * (spires ? 0.13 : 0.065));
    if (plant % 3 === 0) continue;
    const h = spires ? 0.34 + rand() * 0.21 : 0.18 + rand() * 0.065;
    const tx = x + 0.05 * Math.cos(angle), tz = z + 0.05 * Math.sin(angle);
    const base = vertex(blooms, x - 0.007, 0.03, z, stemColor);
    vertex(blooms, x + 0.007, 0.03, z, stemColor); vertex(blooms, tx, h, tz, stemColor);
    blooms.indices.push(base, base + 1, base + 2);
    const levels = spires ? 6 : 1;
    for (let k = 0; k < levels; k++) {
      const t = spires ? 0.56 + k * 0.084 : 1;
      const cx = x + (tx - x) * t, cz = z + (tz - z) * t, cy = h * t;
      const centre = vertex(blooms, cx, cy, cz, eye);
      const size = spires ? 0.042 - k * 0.0038 : 0.038;
      for (let j = 0; j < 5; j++) {
        const a = angle + k * 2.4 + j * 2 * Math.PI / 5;
        const left = vertex(blooms, cx + size * Math.cos(a - 0.43), cy + size * 0.22, cz + size * Math.sin(a - 0.43), petal);
        vertex(blooms, cx + size * 1.04 * Math.cos(a), cy + size * 0.39, cz + size * 1.04 * Math.sin(a), petal);
        vertex(blooms, cx + size * 0.8 * Math.cos(a + 0.46), cy + size * 0.25, cz + size * 0.8 * Math.sin(a + 0.46), petal);
        blooms.indices.push(centre, left, left + 1, centre, left + 1, left + 2);
      }
    }
  }
  return [foliage, blooms].map(s => {
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute('position', new THREE.Float32BufferAttribute(s.positions, 3));
    geometry.setAttribute('color', new THREE.Float32BufferAttribute(s.colors, 3));
    if (s === foliage) geometry.setAttribute('uv', new THREE.Float32BufferAttribute(leafUV, 2));
    geometry.setIndex(s.indices); geometry.computeVertexNormals();
    return geometry;
  });
}

export class ParkPerennials {
  readonly group = new THREE.Group();
  private readonly leaves = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, alphaTest: 0.4 });
  private readonly flowers = [0, 1].map(() => new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }));
  private readonly shapes = [plantShape(false), plantShape(true)];
  private readonly tiles = new Map<string, THREE.Group>();

  constructor() {
    this.group.name = 'Park ground cover';
  }

  season() {
    this.group.visible = BED_SEASON.value.x > 0.12;
    this.flowers[0].visible = BED_SEASON.value.y > 0.25;
    this.flowers[1].visible = this.flowers[0].visible && BED_SEASON.value.z === 1;
  }

  add(key: string, plants?: Float32Array) {
    if (!plants?.length) return;
    if (!this.leaves.map) {
      this.leaves.map = new THREE.TextureLoader().load('street-trees.webp');
      this.leaves.map.colorSpace = THREE.SRGBColorSpace;
      this.leaves.map.anisotropy = 4;
      this.leaves.needsUpdate = true;
    }
    const cells = new Map<string, number[]>();
    for (let i = 0; i < plants.length; i += STRIDE) {
      const cell = Math.floor(plants[i] / 24) + ',' + Math.floor(plants[i + 2] / 24);
      const offsets = cells.get(cell);
      if (offsets) offsets.push(i); else cells.set(cell, [i]);
    }
    const tile = new THREE.Group();
    const pose = new THREE.Object3D(), up = new THREE.Vector3(0, 1, 0), normal = new THREE.Vector3();
    for (const offsets of cells.values()) {
      // Cull small colonies together. Their flowers are sub-pixel across the park.
      const lod = new THREE.LOD(), near = new THREE.Group(), origin = offsets[0];
      lod.position.set(plants[origin], plants[origin + 1], -plants[origin + 2]);
      lod.addLevel(near, 0); lod.addLevel(new THREE.Group(), 64, 0.1);
      tile.add(lod);
      for (const [kind, shapes] of this.shapes.entries()) {
        const selected = offsets.filter(i => plants[i + 5] === kind);
        if (!selected.length) continue;
        const leaves = new THREE.InstancedMesh(shapes[0], this.leaves, selected.length);
        const flowers = new THREE.InstancedMesh(shapes[1], this.flowers[kind], selected.length);
        selected.forEach((i, slot) => {
          pose.position.set(plants[i], plants[i + 1], -plants[i + 2]).sub(lod.position);
          normal.set(-plants[i + 6], 1, plants[i + 7]).normalize();
          pose.quaternion.setFromUnitVectors(up, normal); pose.rotateY(plants[i + 3]);
          pose.scale.setScalar(plants[i + 4]); pose.updateMatrix();
          leaves.setMatrixAt(slot, pose.matrix); flowers.setMatrixAt(slot, pose.matrix);
        });
        leaves.receiveShadow = flowers.receiveShadow = true;
        near.add(leaves, flowers);
      }
    }
    this.group.add(tile);
    this.tiles.set(key, tile);
  }

  remove(key: string) {
    const tile = this.tiles.get(key);
    if (!tile) return;
    tile.removeFromParent();
    tile.traverse(child => { if (child instanceof THREE.InstancedMesh) child.dispose(); });
    this.tiles.delete(key);
  }

  dispose() {
    for (const key of this.tiles.keys()) this.remove(key);
    for (const shape of this.shapes.flat()) shape.dispose();
    this.leaves.map?.dispose();
    this.leaves.dispose();
    for (const material of this.flowers) material.dispose();
  }
}
