// A broadleaf tree for the view from the street. The crown drawn from above is tufts laid
// like shingles (vegetation.ts): made to be looked down on, and from below a dark lid on a
// pole. This one is made to be stood under: a trunk with a flared foot, boughs that rise and
// fork into the crown, and at every branch end a few sprays of leaves, flat cards with a
// picture of a leafy branch end on them (public/street-trees.webp, assets/trees/), growing
// outwards from the wood. In winter the same cards show bare twigs.
//
// It lives in the top-down crown's own frame (the crown's middle at the origin, its radius
// 1, the ground a tree's own distance below), so the same instances place both, and the
// tree pool (trees.ts) draws this one in place of the other near you in first person.
//
// `part` of each vertex: x 1 on wood, 0 on a card; y on the lower trunk, how far up from
// the ground to the crown's foot it is (0 to 1; -1 elsewhere: the height is its own);
// z a card's own random number (which cards lose their leaves first); w how deep inside
// the crown it is (1 at its surface), for the shade inside it.
import * as THREE from 'three';
import { rng } from './geo.ts';

// Where the lower trunk ends and the crown begins, in the crown's frame as this model is
// made: well below the top-down crown's, since a tree seen from the side has leaves most of
// the way down. The shader moves it to each tree's own crown base (CROWN_BASE in
// vegetation.ts), drawing the part below TREE_FROM out or in to fit.
export const CROWN_FOOT = -1.3, TREE_FROM = 0.2;
// `part.y` of a spray laid over the crown seen from above (canopyGeometry): such a card is
// not drawn once its leaves are gone (the tufts' own bare twigs show instead).
export const CANOPY = -2;
// …and of a conifer's bough (coniferGeometry): its card shows the atlas's third picture.
export const BOUGH = -3;
// part.x on the small clusters of flowers attached to park shrub shoots.
export const FLORET = 2;

export function streetTreeGeometry(seed: number, boughs: number, sprays: number, woodDetail = 1) {
  const r = rng(seed);
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], part: number[] = [], idx: number[] = [];
  const v = (p: THREE.Vector3, n: THREE.Vector3, s: number, t: number, a: number, b: number, c: number, d: number, root = p) => {
    // Position and attachment share a buffer: adding the anchor must not add another
    // vertex buffer to the instanced tree material on mobile GPUs.
    pos.push(p.x, p.y, p.z, root.x, root.y, root.z); nor.push(n.x, n.y, n.z); uv.push(s, t); part.push(a, b, c, d);
    return part.length / 4 - 1;
  };
  const up = new THREE.Vector3(0, 1, 0), side = new THREE.Vector3(1, 0, 0);

  // A tube through `points` ([place, radius, how far up the lower trunk or -1]), `sides` round.
  const tube = (points: [THREE.Vector3, number, number][], sides: number, turns: number) => {
    sides = Math.max(3, Math.round(sides * woodDetail));
    let last: number[] = [];
    const trunk = points[0][2] >= 0;
    let along = Math.abs(points[0][0].y) * 1.7;
    const u = new THREE.Vector3(), w = new THREE.Vector3(), dir = new THREE.Vector3(), n = new THREE.Vector3(), p = new THREE.Vector3();
    points.forEach(([at, radius, rise], i) => {
      dir.copy(points[Math.min(i + 1, points.length - 1)][0]).sub(points[Math.max(i - 1, 0)][0]).normalize();
      if (i) {
        // Carry the previous ring's seam along the branch. Choosing a new
        // reference axis at every bend twisted the wood and its bark at forks.
        u.addScaledVector(dir, -u.dot(dir));
        along += at.distanceTo(points[i - 1][0]) * 6;
      }
      if (!i || u.lengthSq() < .001) u.crossVectors(Math.abs(dir.y) > .9 ? side : up, dir);
      u.normalize();
      w.crossVectors(dir, u);
      const ring: number[] = [];
      for (let j = 0; j <= sides; j++) {
        const th = (j / sides) * Math.PI * 2;
        n.copy(u).multiplyScalar(Math.cos(th)).addScaledVector(w, Math.sin(th));
        const flare = trunk && rise >= 0 ? Math.max(0, 1 - rise / .18) ** 2 : 0;
        const width = radius * (1 + flare * (.18 * Math.cos(3 * th + .5) + .08 * Math.cos(2 * th - .7)));
        p.copy(at).addScaledVector(n, width);
        const mature = Math.min(1, radius / .024);
        ring.push(v(p, n, (j / sides) * turns, trunk ? -1 : along, 1, rise, 0, mature));
      }
      if (last.length) for (let j = 0; j < sides; j++) idx.push(last[j], last[j + 1], ring[j], last[j + 1], ring[j + 1], ring[j]);
      last = ring;
    });
  };

  // The trunk: the lower part stretches from the ground to the crown's foot (part.y), the
  // upper part runs on up into the crown and thins out into a leader.
  const lean = (r() - 0.5) * 0.08, bend = r() * Math.PI * 2;
  const axis = (y: number) => new THREE.Vector3(Math.cos(bend) * lean * (y + 0.4), y, Math.sin(bend) * lean * (y + 0.4));
  const fork = axis(CROWN_FOOT);
  const lower = (y: number, rise: number) => {
    const bow = .024 * Math.sin(Math.PI * rise);
    return new THREE.Vector3(fork.x * rise + Math.sin(bend) * bow, y, fork.z * rise - Math.cos(bend) * bow);
  };
  tube([
    // (The lower rings' heights here only keep them apart: the shader puts them by `rise`.)
    [lower(CROWN_FOOT - 1, 0), .07, 0], [lower(CROWN_FOOT - .95, .04), .048, .04], [lower(CROWN_FOOT - .8, .18), .041, .18],
    [lower(CROWN_FOOT - .4, .6), .038, .6], [fork, .035, 1], [axis(-.85), .031, -1], [axis(-.4), .026, -1], [axis(0), .019, -1], [axis(.38), .01, -1], [axis(.6), .001, -1],
  ], 8, 2);

  // Boughs: off the upper trunk, out and up in a bow, each forking into two or three
  // branches. Every end, and the middle of every bough, is somewhere a spray of leaves grows.
  const ends: { at: THREE.Vector3; dir: THREE.Vector3 }[] = [];
  // From `from` to `to` in a bow (three bends, sagging outwards and rising at the end), as wood grows.
  const grow = (from: THREE.Vector3, to: THREE.Vector3, r0: number, r1: number, sides: number, leafAlong: boolean) => {
    const span = from.distanceTo(to), sag = span * (0.1 + r() * 0.12), swing = (r() - 0.5) * span * 0.25;
    const out = to.clone().sub(from).setY(0).normalize(), sideways = new THREE.Vector3(-out.z, 0, out.x);
    const points: [THREE.Vector3, number, number][] = [];
    for (let k = 0; k <= 4; k++) {
      const t = k / 4, at = from.clone().lerp(to, t);
      at.y += Math.sin(t * Math.PI) * sag * (t < 0.5 ? 1 : 0.4) - (1 - t) * t * span * 0.1;
      at.addScaledVector(sideways, Math.sin(t * Math.PI) * swing);
      points.push([at, k === 4 ? r1 * .22 : r0 + (r1 - r0) * Math.sqrt(t), -1]);
    }
    // On the lower tiers keep the main forks and all five attachment points.
    // Only a terminal twig has no smaller branches joining its middle rings.
    const wood = !leafAlong && woodDetail<1 ? [points[0],points[2],points[4]] : points;
    tube(wood, sides, 1);
    ends.push({ at: to, dir: to.clone().sub(points[3][0]).normalize() });
    if (leafAlong) ends.push({ at: points[2][0], dir: new THREE.Vector3(r() - 0.5, 0.5 + r() * 0.5, r() - 0.5).normalize() });
    return points;
  };
  const turn = r() * Math.PI * 2;
  for (let i = 0; i < boughs; i++) {
    const k = i / Math.max(1, boughs - 1), a = turn + i * 2.4 + (r() - 0.5) * 0.5; // (the golden angle: no two above each other)
    // From just above the crown's foot to near its top, reaching furthest a little below the middle.
    const y0 = CROWN_FOOT + 0.1 + k * 1.45, reach = 0.36 + 0.44 * Math.sin(Math.PI * (0.12 + 0.8 * k)) + (r() - 0.5) * 0.1;
    const from = axis(y0), to = new THREE.Vector3(Math.cos(a) * reach, y0 + 0.1 + r() * 0.22, Math.sin(a) * reach);
    const bough = grow(from, to, 0.022 - k * 0.01, 0.006, 5, true);
    const forks = 2 + (r() < 0.6 ? 1 : 0);
    for (let f = 0; f < forks; f++) {
      const b = a + (f - (forks - 1) / 2) * 1.0 + (r() - 0.5) * 0.5, far = reach * (0.7 + r() * 0.35);
      const tip = new THREE.Vector3(Math.cos(b) * far, to.y + (r() - 0.3) * 0.3, Math.sin(b) * far);
      grow(bough[1 + Math.floor(r() * 3)][0].clone(), tip, 0.008, 0.003, 3, false);
    }
  }
  ends.push({ at: axis(0.6), dir: up.clone() }, { at: axis(0.38), dir: new THREE.Vector3(0.6, 0.6, 0.3).normalize() }, { at: axis(0.38), dir: new THREE.Vector3(-0.5, 0.6, -0.5).normalize() });

  // Sprays: at each end, flat cards growing outwards from it, their stems at the wood.
  // Their normals lean towards the crown's own round shape, so the whole crown has a sunny
  // side and a shaded one however the cards happen to lie.
  const grown = new THREE.Vector3(), across = new THREE.Vector3(), face = new THREE.Vector3(), centre = new THREE.Vector3(), round = new THREE.Vector3(), corner = new THREE.Vector3(), n = new THREE.Vector3();
  for (const end of ends) for (let s = 0; s < sprays; s++) {
    const size = 0.4 + r() * 0.18;
    grown.set(r() - 0.5, r() - 0.3, r() - 0.5).multiplyScalar(1.1).add(end.dir).normalize();
    across.set(r() - 0.5, (r() - 0.5) * 0.6, r() - 0.5).cross(grown).normalize();
    face.crossVectors(across, grown).normalize();
    centre.copy(end.at).addScaledVector(grown, size * 0.42);
    // (How near the crown's surface the spray is: by how far out it stands for its height, or how near the top.)
    const height = (centre.y - CROWN_FOOT) / (0.6 - CROWN_FOOT), girth = 0.4 + 0.5 * Math.sin(Math.PI * (0.1 + 0.8 * Math.min(1, Math.max(0, height))));
    const deep = Math.min(1, Math.max(Math.hypot(centre.x, centre.z) / girth, (centre.y - 0.1) / 0.45)), own = r(), flip = r() < 0.5;
    round.set(centre.x, (centre.y + 0.35) * 0.55, centre.z).normalize();
    const first = part.length / 4;
    for (const [cx, cy] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) {
      corner.copy(end.at).addScaledVector(grown, (cy - 0.08) * size).addScaledVector(across, cx * size * 0.5);
      n.copy(round).multiplyScalar(1.4).addScaledVector(face, face.dot(round) < 0 ? -0.5 : 0.5).addScaledVector(across, cx * 0.35).addScaledVector(grown, (cy - 0.5) * 0.35).normalize();
      v(corner, n, (cx > 0) !== flip ? 1 : 0, cy, 0, -1, own, deep, end.at);
    }
    idx.push(first, first + 1, first + 2, first, first + 2, first + 3);
  }

  const geom = new THREE.BufferGeometry();
  const points = new THREE.InterleavedBuffer(new Float32Array(pos), 6);
  (points as THREE.InterleavedBuffer & { shared?: boolean }).shared = true;
  geom.setAttribute('position', new THREE.InterleavedBufferAttribute(points, 3, 0));
  geom.setAttribute('branchAnchor', new THREE.InterleavedBufferAttribute(points, 3, 3));
  geom.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  geom.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geom.setAttribute('part', new THREE.Float32BufferAttribute(part, 4));
  geom.setIndex(idx);
  // Every page's trees use these buffers: the WebGPU renderer must keep them when one page goes.
  for (const a of [geom.index, ...Object.values(geom.attributes)]) if (a) (a as { shared?: boolean }).shared = true;
  return geom;
}

// Leaves for the crown seen from above: the same sprays laid over the top-down crown's
// tufts like shingles, each growing outwards and down the crown's slope from a stem nearer
// the middle, a little clear of the tufts, the outermost hanging over the crown's edge. The
// tufts underneath keep the crown's shape, its shade and its shadow; these give it real
// leaves and a ragged outline in place of the tufts' smooth lobes. `rings`: how many
// sprays in each ring, from the top outwards.
export function canopyGeometry(seed: number, rings: number[]) {
  const r = rng(seed);
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], part: number[] = [], idx: number[] = [];
  // The crown's top surface: how high it is at a distance from the middle (the tufts' tiers
  // in vegetation.ts run from 0.5 at the top to -0.08 at the rim).
  const dome = (d: number) => 0.6 - 0.62 * Math.pow(Math.min(d, 1.15), 1.7);
  const at = new THREE.Vector3(), out = new THREE.Vector3(), grown = new THREE.Vector3(), across = new THREE.Vector3(), corner = new THREE.Vector3(), n = new THREE.Vector3(), round = new THREE.Vector3();
  rings.forEach((count, ring) => {
    const d0 = rings.length > 1 ? (ring / (rings.length - 1)) * 0.74 : 0, turn = r() * Math.PI * 2;
    for (let i = 0; i < count; i++) {
      const a = turn + (i / count) * Math.PI * 2 + (r() - 0.5) * 0.5, d = Math.max(0, d0 + (r() - 0.5) * 0.14);
      const size = 0.46 + r() * 0.16, lift = 0.05 + r() * 0.06;
      out.set(Math.cos(a), 0, Math.sin(a));
      // Down the slope from the stem, swung a little to one side, never steeper than the dome.
      const slope = (dome(d + 0.2) - dome(d)) / 0.2;
      grown.copy(out).applyAxisAngle(new THREE.Vector3(0, 1, 0), (r() - 0.5) * 0.9).setY(slope * 0.8 + 0.08).normalize();
      across.set(-grown.z, (r() - 0.5) * 0.3, grown.x).normalize();
      at.copy(out).multiplyScalar(d).setY(dome(d) + lift);
      const own = r(), flip = r() < 0.5, first = pos.length / 3;
      for (const [cx, cy] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) {
        corner.copy(at).addScaledVector(grown, (cy - 0.12) * size).addScaledVector(across, cx * size * 0.5);
        // Lit as the crown's round shape is there, each corner a little its own way.
        round.set(corner.x, Math.max(0.25, 0.9 - corner.length() * 0.5), corner.z).normalize();
        n.copy(round).addScaledVector(across, cx * 0.18).addScaledVector(grown, (cy - 0.5) * 0.18).normalize();
        pos.push(corner.x, corner.y, corner.z); nor.push(n.x, n.y, n.z); uv.push((cx > 0) !== flip ? 1 : 0, cy);
        // (No wood, a canopy card at its own height, its own number; fully in the light, a little less at the rim.)
        part.push(0, CANOPY, own, 1 - 0.25 * Math.min(1, d) + (r() - 0.5) * 0.2);
      }
      idx.push(first, first + 2, first + 1, first, first + 3, first + 2);
    }
  });
  return sprayGeometry(pos, nor, uv, part, idx);
}

// Multi-stem shrub in the same frame as the overhead tufts. The shoots carry the
// foliage: gaps between neighbouring forks expose the stems below and break the skyline.
export function shrubGeometry(seed: number) {
  const r = rng(seed);
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], part: number[] = [], idx: number[] = [];
  const detail: number[] = [], blossoms: number[] = [];
  const up = new THREE.Vector3(0, 1, 0);
  const stem = (from: THREE.Vector3, to: THREE.Vector3, base: number, tip: number) => {
    const dir = to.clone().sub(from).normalize();
    const u = dir.clone().cross(up).normalize(), v = dir.clone().cross(u);
    const first = pos.length / 3;
    for (let k = 0; k < 2; k++) for (let j = 0; j < 3; j++) {
      const a = j * 2 * Math.PI / 3;
      const n = u.clone().multiplyScalar(Math.cos(a)).addScaledVector(v, Math.sin(a));
      const p = (k ? to : from).clone().addScaledVector(n, k ? tip : base);
      pos.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z); uv.push(j / 3, k);
      part.push(1, BOUGH, 1, 0.1); // bark, with the shrub's unscaled local height
    }
    for (let j = 0; j < 3; j++) {
      const here = first + j, next = first + (j + 1) % 3;
      detail.push(here, next, here + 3, next, next + 3, here + 3);
    }
  };
  const spray = (root: THREE.Vector3, heading: number, rise: number, size: number, tip: boolean, interior = false) => {
    const dir = new THREE.Vector3(Math.cos(heading), rise, Math.sin(heading)).normalize();
    const side = new THREE.Vector3(-dir.z, r() - 0.5, dir.x).normalize();
    const first = pos.length / 3, own = r(), flip = r() < 0.5;
    for (const [x, y] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) {
      const p = root.clone().addScaledVector(dir, y * size).addScaledVector(side, x * size * (interior ? 0.78 : 0.55));
      const n = new THREE.Vector3(p.x, 0.4 + p.y, p.z).normalize();
      pos.push(p.x, p.y, p.z); nor.push(n.x, n.y, n.z);
      // The top-left shoot in the broadleaf atlas has a handful of individually visible leaves.
      const u = (x > 0) !== flip ? 1 : 0;
      uv.push(tip ? 0.33 + 0.16 * u : u, tip ? 0.68 + y * 0.16 : y);
      part.push(0, CANOPY, own, tip ? 1 : (interior ? 0.56 : 0.72) + own * 0.22);
    }
    (tip || interior ? detail : idx).push(first, first + 2, first + 1, first, first + 3, first + 2);
  };
  // Shallow flower heads made of small pale florets. Keep them on real shoots;
  // the material opens these only on flowering instances during spring.
  const flowers = rng(seed ^ 0x31a7);
  const flowerHead = (at: THREE.Vector3, angle: number) => {
    const sideways = new THREE.Vector3(-Math.sin(angle), 0, Math.cos(angle));
    const forward = new THREE.Vector3(Math.cos(angle), -0.5, Math.sin(angle)).normalize();
    const opening = 0.12 + flowers() * 0.72;
    for (let f = 0; f < 9; f++) {
      const turn = 2.4 * f, spread = 0.054 * Math.sqrt(f / 8);
      const centre = at.clone().addScaledVector(sideways, Math.cos(turn) * spread).addScaledVector(forward, Math.sin(turn) * spread);
      centre.y += 0.025 * (1 - f / 8);
      const first = pos.length / 3, size = 0.012 + flowers() * 0.008;
      for (let k = 0; k < 4; k++) {
        const a = turn + k * Math.PI / 2;
        const p = centre.clone().addScaledVector(sideways, size * Math.cos(a)).addScaledVector(forward, size * Math.sin(a));
        pos.push(p.x, p.y, p.z); nor.push(forward.x * 0.4, 0.9, forward.z * 0.4); uv.push(0, 0);
        part.push(FLORET, CANOPY, opening, 0.64 + 0.12 * k);
      }
      blossoms.push(first, first + 1, first + 2, first, first + 2, first + 3);
    }
  };
  for (let i = 0; i < 17; i++) {
    const a = i * 2.4 + r() * 0.4, outward = Math.pow(r(), 0.55);
    const radius = 0.18 + outward * (0.50 + 0.14 * Math.cos(3 * a));
    const fork = new THREE.Vector3(radius * Math.cos(a), 0.19 + 0.4 * (1 - outward) + (r() - 0.5) * 0.28, radius * Math.sin(a));
    const root = new THREE.Vector3(fork.x * 0.55, -0.65, fork.z * 0.55);
    const bend = root.clone().lerp(fork, 0.49);
    bend.x += 0.09 * Math.sin(a); bend.z -= 0.09 * Math.cos(a);
    stem(root, bend, 0.011, 0.008);
    stem(bend, fork, 0.008, 0.004);
    for (let j = 0; j < 3; j++) {
      const heading = a + (j - 1) * 1.25 + (r() - 0.5) * 0.6;
      const start = j === 0 ? bend : bend.clone().lerp(fork, j * 0.48);
      const length = 0.13 + r() * 0.16;
      const end = start.clone().add(new THREE.Vector3(length * Math.cos(heading), 0.07 + r() * 0.14, length * Math.sin(heading)));
      stem(start, end, 0.006, 0.0025);
      // Low shoots arch over their stems. The outer leaves turn sideways along
      // the edge while the denser sprays inside grow up through the fork.
      spray(start, heading + 0.9, j === 0 ? -0.28 : 0.48 + r(), 0.29 + r() * 0.17, false);
      spray(end, heading - 0.7, r() - 0.25, 0.21 + r() * 0.12, false);
      const rise = 0.4 + r(), size = 0.14 + r() * 0.06;
      spray(end, heading + 0.6, rise, size, true);
      if (j === 2) {
        const shoot = new THREE.Vector3(Math.cos(heading + 0.6), rise, Math.sin(heading + 0.6)).normalize();
        flowerHead(end.clone().addScaledVector(shoot, size), heading);
      }
    }
  }
  // Cross the lower shoots at different angles to cover the stems from the path.
  // Interleave several fans at ankle and knee height, with offsets around the
  // forks. Keep the highest leaves and woody tips of the original silhouette.
  const fill = rng(seed ^ 0x5b21);
  for (let i = 0; i < 21; i++) {
    const a = i * 2.4 + fill() * 0.45;
    const reach = 0.22 + 0.29 * fill() + 0.08 * Math.cos(3 * a);
    const low = new THREE.Vector3(reach * Math.cos(a), -0.37 + 0.1 * fill(), reach * Math.sin(a));
    spray(low, a + 0.75, 0.78 + fill(), 0.40 + 0.14 * fill(), false, true);
    spray(low, a - 0.9, 0.35 + fill(), 0.33 + 0.15 * fill(), false, true);
    if (i % 2 === 0) {
      const skirt = low.clone().multiplyScalar(1.25);
      skirt.y = -0.21 + 0.08 * Math.cos(a * 2);
      spray(skirt, a + 0.3, -0.31, 0.32 + 0.12 * fill(), false, true);
    }
    const middle = low.clone().multiplyScalar(0.7);
    middle.y = -0.13 + 0.12 * fill();
    spray(middle, a + 1.65, 1 + fill(), 0.44 + 0.14 * fill(), false, true);
  }
  const shape = sprayGeometry(pos, nor, uv, part, idx.concat(detail, blossoms));
  shape.userData.overheadCount = idx.length;
  shape.userData.streetCount = idx.length + detail.length;
  return shape;
}

function sprayGeometry(pos: number[], nor: number[], uv: number[], part: number[], idx: number[]) {
  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geom.setAttribute('branchAnchor', geom.getAttribute('position'));
  geom.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  geom.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geom.setAttribute('part', new THREE.Float32BufferAttribute(part, 4));
  geom.setIndex(idx);
  for (const a of [geom.index, ...Object.values(geom.attributes)]) if (a) (a as { shared?: boolean }).shared = true;
  return geom;
}

// A conifer for the view from the street and, on Ultra, from above: boughs of needles in
// whorls round the trunk, laid over the top-down model's tiers of skirts (vegetation.ts,
// pineGeometry: the same frame, from -1.5 at its foot to 1.4 at its tip), which stay as the
// tree's dark body behind them. Each bough is a flat card with a spruce bough on it, its
// stem at the trunk, growing outwards and drooping, the lower ones longest; a few small
// ones stand up round the tip.
export function coniferGeometry(seed: number) {
  const r = rng(seed);
  const pos: number[] = [], nor: number[] = [], uv: number[] = [], part: number[] = [], idx: number[] = [];
  const at = new THREE.Vector3(), out = new THREE.Vector3(), grown = new THREE.Vector3(), across = new THREE.Vector3(), corner = new THREE.Vector3(), n = new THREE.Vector3();
  const bough = (a: number, y: number, length: number, droop: number, shade: number) => {
    out.set(Math.cos(a), 0, Math.sin(a));
    grown.copy(out).setY(-droop).normalize();
    across.set(-out.z, (r() - 0.5) * 0.25, out.x).normalize();
    at.copy(out).multiplyScalar(0.02).setY(y);
    const own = r(), flip = r() < 0.5, first = pos.length / 3, width = length * 0.78;
    for (const [cx, cy] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) {
      corner.copy(at).addScaledVector(grown, cy * length).addScaledVector(across, cx * width * 0.5);
      // Lit from above and from outside, as the whole tree is.
      n.copy(out).multiplyScalar(0.55).setY(0.8).addScaledVector(across, cx * 0.2).normalize();
      pos.push(corner.x, corner.y, corner.z); nor.push(n.x, n.y, n.z); uv.push((cx > 0) !== flip ? 1 : 0, cy);
      part.push(0, BOUGH, own, shade * (0.75 + 0.25 * cy) + (r() - 0.5) * 0.1);
    }
    idx.push(first, first + 2, first + 1, first, first + 3, first + 2);
  };
  const WHORLS = 9;
  for (let i = 0; i < WHORLS; i++) {
    // (Longer than the skirts behind them are wide, and starting above each: they stand out from the body.)
    const t = i / (WHORLS - 1), y = -1.12 + t * 2.2, reach = 1.3 * (1 - t * 0.78), count = Math.round(10 - t * 4), turn = r() * Math.PI * 2;
    for (let j = 0; j < count; j++) bough(turn + (j / count) * Math.PI * 2 + (r() - 0.5) * 0.4, y + (r() - 0.5) * 0.12, reach * (0.9 + r() * 0.25), 0.34 - t * 0.2 + r() * 0.14, 0.7 + 0.35 * t);
  }
  // The tip: three small boughs standing up.
  for (let j = 0; j < 3; j++) {
    const a = j * 2.1 + r();
    out.set(Math.cos(a), 0, Math.sin(a));
    grown.set(out.x * 0.25, 1, out.z * 0.25).normalize();
    across.set(-out.z, 0, out.x);
    at.set(0, 1.0, 0);
    const first = pos.length / 3, own = r();
    for (const [cx, cy] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) {
      corner.copy(at).addScaledVector(grown, cy * 0.5).addScaledVector(across, cx * 0.17);
      n.copy(out).setY(0.6).normalize();
      pos.push(corner.x, corner.y, corner.z); nor.push(n.x, n.y, n.z); uv.push(cx > 0 ? 1 : 0, cy);
      part.push(0, BOUGH, own, 1.05);
    }
    idx.push(first, first + 2, first + 1, first, first + 3, first + 2);
  }
  const geom = new THREE.BufferGeometry();
  geom.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3));
  geom.setAttribute('branchAnchor', geom.getAttribute('position'));
  geom.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  geom.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2));
  geom.setAttribute('part', new THREE.Float32BufferAttribute(part, 4));
  geom.setIndex(idx);
  for (const a of [geom.index, ...Object.values(geom.attributes)]) if (a) (a as { shared?: boolean }).shared = true;
  return geom;
}

