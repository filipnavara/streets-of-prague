import * as THREE from 'three';
import { rng } from './geo.ts';
import type { LitterGround, NearbyTree } from '../streetLitter.ts';

const reach = 15,
  limit = 8,
  roots = 5,
  rows = 8,
  cols = 7;
const rays = 20,
  bands = 4;
const capacity = limit * (roots * rows * cols + rays * bands);
const tint = new THREE.Color();
let bark: THREE.Texture | undefined;
export function setRootBark(map: THREE.Texture) {
  bark = map;
}

// A root starts inside the lower stem and arcs into the soil. Check the
// ground along its length so roots on the downhill side don't hang in air.
export function* rootGeometry(trees: NearbyTree[], ground: LitterGround) {
  const pos: number[] = [],
    uv: number[] = [],
    colours: number[] = [],
    indices: number[] = [];
  if (!ground.grass) return;
  const soil: number[] = [];
  let count = 0;
  for (const tree of trees) {
    if (tree.distance > reach || count >= limit) break;
    const { x, y, radius } = tree;
    if (radius < 2.8 || !ground.grass(x, y)) continue;
    const z = ground.height(x, y),
      random = rng(tree.seed);
    const phase = random() * Math.PI * 2;
    count++;
    yield;
    // A broken fringe of leaf mould and contact shade gives way to turf.
    // Sample each spoke independently so the fringe stops at paving.
    const first = pos.length / 3,
      edge = rng(tree.seed ^ 99089);
    for (let j = 0; j < rays; j++) {
      const angle = (j * 2 * Math.PI) / rays;
      const extent = radius * (0.119 + edge() * 0.038);
      let last = 0;
      for (let k = 0; k < bands; k++) {
        const d = extent * [0.18, 0.43, 0.69, 1][k];
        const a = x + d * Math.cos(angle),
          b = y + d * Math.sin(angle);
        const h = ground.height(a, b);
        if (last === k && ground.grass(a, b) && Math.abs(h - z) < 0.55) {
          pos.push(a, h + 0.012, -b);
          colours.push(0.68, 0.46, 0.25, [0.95, 0.83, 0.4, 0][k]);
          last++;
        } else {
          // Collapse the rest of the spoke at the last grass sample.
          const prev = pos.length - 3;
          if (k) colours[colours.length - 1] = 0;
          pos.push(k ? pos[prev] : x, k ? pos[prev + 1] : z, k ? pos[prev + 2] : -y);
          colours.push(0, 0, 0, 0);
        }
        uv.push(a * 1.6, b * 1.6);
        if (k) {
          const i = first + j * bands + k,
            next = first + ((j + 1) % rays) * bands + k;
          soil.push(i - 1, i, next, i - 1, next, next - 1);
        }
      }
    }
    for (let k = 0; k < roots; k++) {
      if (k === 2) yield;
      const angle = phase + ((k + random() * 0.44) * Math.PI * 2) / roots;
      const dx = Math.cos(angle),
        dy = Math.sin(angle),
        bend = (random() - 0.5) * 0.065;
      const length = 0.14 + random() * 0.066,
        width = 0.015 + random() * 0.012;
      const shoulder = 0.095 + random() * 0.04;
      const start = pos.length / 3,
        shift = random();
      let previous = z;
      for (let i = 0; i < rows; i++) {
        const t = i / (rows - 1),
          d = radius * (0.029 + t * (length - 0.029));
        const w = radius * width * (1 - 0.82 * t),
          curve = radius * bend * t * Math.sin(5 * t);
        const a = x + d * dx - curve * dy,
          b = y + d * dy + curve * dx;
        const h = ground.height(a, b);
        if (
          !ground.grass(a, b) ||
          Math.abs(h - previous) > 0.27 ||
          !ground.grass(a - dy * w, b + dx * w) ||
          !ground.grass(a + dy * w, b - dx * w)
        )
          break;
        previous = h;
        // An uphill root dives into the bank, never climbs it.
        const rise = radius * (shoulder * (1 - t) ** 5 + 0.012 * (1 - t) - 0.012 * t ** 3);
        if (h - z > rise + 0.05 || Math.abs(h - z) > 0.4) break;
        const l = ground.height(a - dy * w, b + dx * w),
          r = ground.height(a + dy * w, b - dx * w);
        if (Math.max(Math.abs(h - l), Math.abs(h - r)) > 0.24) break;
        for (let j = 0; j < cols; j++) {
          const s = j / (cols - 1),
            across = Math.sin((s - 0.5) * Math.PI);
          const u = a - dy * w * across,
            v = b + dx * w * across;
          const floor = h + Math.abs(across) * ((across > 0 ? l : r) - h);
          const arc = Math.cos((s - 0.5) * Math.PI);
          const height = Math.min(floor, z) + rise * arc - 0.055 * (1 - arc);
          const id = pos.length / 3;
          pos.push(u, height, -v);
          uv.push(shift + s * 0.32, (d - rise) * 1.1);
          tint.setRGB(1, 0.96, 0.89).multiplyScalar((0.42 + 1.24 * arc) * (1 - 0.23 * t));
          colours.push(tint.r, tint.g, tint.b, 1);
          if (i && j) indices.push(id - cols - 1, id - 1, id, id - cols - 1, id, id - cols);
        }
      }
      // An interrupted root must disappear into the soil before a hard edge.
      if (pos.length / 3 > start)
        for (let j = 0; j < cols; j++) {
          const id = pos.length - 3 * (j + 1);
          pos[id + 1] = Math.min(pos[id + 1], ground.height(pos[id], -pos[id + 2]) - 0.055);
        }
    }
  }
  if (!soil.length) return;
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  g.setAttribute('color', new THREE.Float32BufferAttribute(colours, 4));
  g.setIndex([...indices, ...soil]);
  g.addGroup(0, indices.length, 0);
  g.addGroup(indices.length, soil.length, 1);
  g.computeVertexNormals();
  g.computeBoundingSphere();
  return g;
}

export class StreetRoots {
  readonly group = new THREE.Group();
  private pending?: ReturnType<typeof rootGeometry>;
  private mesh?: THREE.Mesh<THREE.BufferGeometry, THREE.MeshLambertMaterial[]>;
  private x = Infinity;
  private y = Infinity;
  private revision = -1;
  private source = -1;

  street(
    on: boolean,
    x: number,
    y: number,
    ground: LitterGround | undefined,
    revision: number,
    source: number,
    nearby: () => NearbyTree[],
  ) {
    this.group.visible = on && !!ground?.grass && !!bark;
    if (!this.group.visible || !ground || !bark) return;
    const distance = Math.hypot(x - this.x, y - this.y);
    if (this.source !== source || this.revision !== revision || distance >= 4) {
      if (this.mesh && (this.source !== source || distance > reach)) this.mesh.visible = false;
      this.x = x;
      this.y = y;
      this.revision = revision;
      this.source = source;
      this.pending = rootGeometry(nearby(), ground);
    }
    if (!this.pending) return;
    const until = performance.now() + 0.75;
    let step = this.pending.next();
    while (!step.done && performance.now() < until) step = this.pending.next();
    if (!step.done) return;
    this.pending = undefined;
    const next = step.value;
    if (!next) {
      if (this.mesh) this.mesh.visible = false;
      return;
    }
    if (!this.mesh) {
      const g = new THREE.BufferGeometry();
      for (const [key, a] of Object.entries(next.attributes))
        g.setAttribute(key, new THREE.BufferAttribute(new Float32Array(capacity * a.itemSize), a.itemSize));
      g.setIndex(
        new THREE.BufferAttribute(
          new Uint16Array(limit * (roots * (rows - 1) * (cols - 1) + rays * (bands - 1)) * 6),
          1,
        ),
      );
      this.mesh = new THREE.Mesh(g, [
        new THREE.MeshLambertMaterial({ map: bark, vertexColors: true }),
        new THREE.MeshLambertMaterial({ map: bark, vertexColors: true, transparent: true, depthWrite: false }),
      ]);
      this.mesh.name = 'Exposed tree roots and soil';
      this.mesh.receiveShadow = true;
      this.mesh.renderOrder = 1;
      this.group.add(this.mesh);
    }
    const g = this.mesh.geometry;
    const update = (a: THREE.BufferAttribute, values: ArrayLike<number>) => {
      a.array.set(values);
      a.clearUpdateRanges();
      a.addUpdateRange(0, values.length);
      a.needsUpdate = true;
    };
    for (const [key, a] of Object.entries(next.attributes))
      update(g.getAttribute(key) as THREE.BufferAttribute, a.array);
    update(g.index!, next.index!.array);
    g.groups = next.groups;
    g.setDrawRange(0, next.index!.count);
    g.boundingSphere = next.boundingSphere;
    this.mesh.visible = true;
    next.dispose();
  }

  dispose() {
    this.mesh?.geometry.dispose();
    this.mesh?.material.forEach((m) => m.dispose());
  }
}
