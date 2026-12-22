// A sloping road passes underneath the upper street. The approaches are open,
// its roof faces down, and switching to walking below it preserves the upper road.
import assert from 'node:assert/strict';
import { DECK_REVEAL, portalFrame, tunnelClearance, tunnelInterior } from '../src/map/tunnelInterior.ts';
import { splitTunnelEarth, TunnelIndex, tunnelPrisms } from '../src/map/tunnelEarth.ts';

const floor = (x, y) => y / 20;
const ground = (x, y) => floor(x, y) + 4;
const polys = [[[[2, 0], [8, 0], [8, 30], [2, 30]]]];
const positions = [], indices = [];
for (let y = 0; y <= 30; y++) {
  positions.push(2, floor(2, y), -y, 8, floor(8, y), -y);
  const i = y * 2;
  if (y) indices.push(i - 2, i - 1, i + 1, i - 2, i + 1, i);
}
const mesh = {
  position: Float32Array.from(positions),
  index: Uint32Array.from(indices),
  normal: new Float32Array(positions.length),
};
const { roof, walls } = tunnelInterior(polys, mesh, [[[5, 5], [5, 25]]], [-5, -2, 15, 34], ground, floor);
function assertGeometry(g) {
  assert.ok(g.index.length > 0);
  assert.ok([...g.position, ...g.normal, ...g.uv].every(Number.isFinite));
  assert.equal(g.position.length, g.normal.length);
  assert.equal(g.uv.length, g.position.length / 3 * 2);
  assert.ok(Math.max(...g.index) < g.position.length / 3);
}
for (const g of [roof, walls]) assertGeometry(g);
const extent = (g, i) => {
  const p = g.position.filter((_, j) => j % 3 === i);
  return [Math.min(...p) + 0, Math.max(...p) + 0];
};
assert.deepEqual(extent(roof, 2), [-25, -5]);
assert.deepEqual(extent(walls, 2), [-25, -5]);
for (let i = 0; i < roof.index.length; i += 3) {
  const [a, b, c] = roof.index.slice(i, i + 3).map((v) => v * 3), p = roof.position;
  const up = (p[b + 2] - p[a + 2]) * (p[c] - p[a]) - (p[b] - p[a]) * (p[c + 2] - p[a + 2]);
  assert.ok(up <= 0, 'the ceiling is visible from below');
}
for (let j = 0; j < walls.index.length; j += 3) {
  const xs = walls.index.slice(j, j + 3).map((i) => Math.round(walls.position[i * 3]));
  assert.equal(xs[0], xs[1]);
  assert.equal(xs[1], xs[2], 'no end wall blocks the approach');
}
const seam = tunnelInterior(polys, mesh, [[[5, 0], [5, 30]]], [0, 0, 10, 30], ground, floor);
assert.deepEqual(extent(seam.roof, 2), [-30, 0]);
// A notch in the first few decimetres of two joining floor outlines
// must not leave free-standing slivers of lining between the lanes.
const notched = [[[[2,0],[4,0],[4,.3],[6,.3],[6,0],[8,0],[8,30],[2,30]]]];
const joinWalls = merged => tunnelInterior(notched, mesh, [[[5,0],[5,30]]], [-5,-2,15,34],
  ground, floor, undefined, [], false, [{ start:[5,0], end:[5,12], half:3, merged, backing:false }]).walls;
const hasDivider = g => g.position.some((v, j) => j%3 === 0 && v > 3 && v < 7);
assert.ok(hasDivider(joinWalls(false)));
const joined = joinWalls(true);
assert.ok(joined.index.length && !hasDivider(joined));
const old = tunnelInterior(polys, mesh, [], [-5, -2, 15, 34], ground, floor);
assertGeometry(old.roof);
const shallow = tunnelInterior(polys, mesh, [], [-5, -2, 15, 34], floor, floor);
assert.equal(shallow.roof.index.length, 0);
const rampGround = (x, y) => floor(x, y) + Math.min(3.6, .12 * y);
const ramp = tunnelInterior(polys, mesh, [[[5, 0], [5, 30]]], [-5, -2, 15, 34], rampGround, floor);
assertGeometry(ramp.roof);
for (const surface of [ramp.roof, ramp.walls]) {
  for (let i = 0; i < surface.position.length; i += 3) {
    const [x, h, z] = surface.position.subarray(i, i + 3);
    assert.ok(h <= rampGround(x, -z) - .45, 'the portal lining stays below the upper street');
  }
}

// A sharp face has no intermediate ground at the cut. Its ceiling keeps
// the covered side's clearance all the way to daylight.
const cliff = tunnelInterior(polys, mesh, [[[5, 0], [5, 30]]], [-5, -2, 15, 34],
  (x, y) => floor(x, y) + (y < 10 ? 0 : 6), floor);
assertGeometry(cliff.roof);
for (let i = 0; i < cliff.roof.position.length; i += 3) {
  const [x, h, z] = cliff.roof.position.subarray(i, i + 3);
  assert.ok(h - floor(x, -z) > 3.5, 'a vertical portal face stays open');
}

// A draped triangle can sample the middle of a vertical headwall right
// at the clipping line. Neither side of a fitted opening may dip there.
const mouth = tunnelInterior(polys, mesh, [[[5, 0], [5, 30]]], [-5, -2, 15, 34],
  (x, y) => floor(x, y) + (y < 10 ? 3.2 : 6), floor, undefined, [], false,
  [{ start: [5, 10], end: [5, 22], half: 3.5, backing: false }]);
let clipped = 0;
for (let i = 0; i < mouth.roof.position.length; i += 3) {
  const [x, h, z] = mouth.roof.position.subarray(i, i + 3);
  if (Math.abs(-z - 9.98) > .001) continue;
  assert.ok(h - floor(x, -z) > 3.7);
  clipped++;
}
assert.ok(clipped >= 2);

const prism = new TunnelIndex(tunnelPrisms(polys, floor));
function quad(h) {
  const position = Float32Array.from([0, h, 0, 10, h, 0, 10, h, -30, 0, h, -30]);
  return {
    position,
    normal: new Float32Array(12),
    index: Uint32Array.of(0, 1, 2, 0, 2, 3),
    alpha: Float32Array.of(0, 1, 1, 0),
  };
}
const high = quad(15);
assert.equal(splitTunnelEarth(high, prism), undefined, 'upper streets above the clearance stay whole');
const g = quad(3), outside = splitTunnelEarth(g, prism);
assert.ok(outside > 0 && outside < g.index.length);
const area = (from, to) => {
  let sum = 0;
  for (let k = from; k < to; k += 3) {
    const [a, b, c] = g.index.slice(k, k + 3).map((v) => v * 3);
    const p = g.position;
    sum += Math.abs((p[b] - p[a]) * (p[c + 2] - p[a + 2]) - (p[c] - p[a]) * (p[b + 2] - p[a + 2])) / 2;
  }
  return sum;
};
assert.ok(Math.abs(area(0, outside) - 120) < .0001, 'the two outer shoulders are retained');
assert.ok(Math.abs(area(0, g.index.length) - 300) < .0001, 'from above the full ground area is retained');
for (let i = 0; i < g.alpha.length; i++) {
  assert.ok(Math.abs(g.alpha[i] - g.position[i * 3] / 10) < 1e-6, 'surface paint interpolates across cuts');
}
console.log('Tunnel portals, winding, legacy maps, tile seams, ground area and paint interpolation passed');

// A rail bore has upright jambs and a half-round crown, even if the
// input floor has vertices only along the two walls. A road stays flat.
const coveredRail = tunnelInterior(polys,mesh,[],[0,0,10,30],
  (x,y)=>floor(x,y)+10,floor,undefined,[[[5,0],[5,30]]]);
assertGeometry(coveredRail.roof);
const profile = new Map();
for (let i=0;i<coveredRail.roof.position.length;i+=3) {
  const [x,z,y] = coveredRail.roof.position.subarray(i,i+3);
  if (Math.abs(y+15)<.01) profile.set(x,z-floor(x,-y));
}
assert.ok(profile.size>=7);
assert.ok(Math.abs(profile.get(5)-6.2)<.01);
for (const x of [2,8]) assert.ok(Math.abs(profile.get(x)-3.2)<.01);
const shallowRail = tunnelInterior(polys,mesh,[],[0,0,10,30],ground,floor,undefined,[[[5,0],[5,30]]]);
for (let i=0;i<shallowRail.roof.position.length;i+=3) {
  const [x,z,y] = shallowRail.roof.position.subarray(i,i+3);
  assert.ok(z<=ground(x,-y)-.49,'vault stays beneath the surface');
}

// A sloping garage ramp gets the same lining as other walkable passages.
// Each four-vertex panel has two lower corners, both below the floor.
const garage = tunnelInterior(polys, mesh, [[[5, 0], [5, 30]]], [-5, -2, 15, 34],
  ground, floor, undefined, [], true);
assertGeometry(garage.walls);
for (let i = 0; i < garage.walls.position.length; i += 12) {
  for (const j of [i, i + 3]) {
    const [x, h, z] = garage.walls.position.subarray(j, j + 3);
    assert.ok(h < floor(x, -z), 'no daylight below the garage lining');
  }
}

// An exact survey cap overrides an ambiguous low sample only in the
// covered section. The approaching ramp still opens to the sky.
const capped = tunnelInterior(polys, mesh, [[[5, 0], [5, 30]]], [-5, -2, 15, 34],
  (x, y) => floor(x, y) + (x < 3 || y < 5 ? 0 : 8), floor, undefined, [], false,
  [{ start: [5, 5], end: [5, 17], half: 3 }]);
assertGeometry(capped.roof);
assertGeometry(capped.walls);
const edge = [];
for (let i = 0; i < capped.roof.position.length; i += 3) {
  const [x, h, z] = capped.roof.position.subarray(i, i + 3);
  assert.ok(-z >= 4.97, 'no lining across the approach');
  if (x === 2 && -z >= 5 && -z <= 17 && h - floor(x, -z) > 3.5) edge.push(-z);
}
assert.equal(new Set(edge).size, 13);

// A shared slab has no polygon edge between parallel drives. The
// divider still needs a lining on the exposed side of the opening.
const shared = tunnelInterior(polys, mesh, [[[3.5, 0], [3.5, 30]]], [-5, -2, 15, 34],
  ground, floor, undefined, [], false, [{ start: [3.5, 5], end: [3.5, 17], half: 1.5 }]);
assertGeometry(shared.walls);
const divider = [];
for (let i = 0; i < shared.walls.position.length; i += 3) {
  const [x, h, z] = shared.walls.position.subarray(i, i + 3);
  if (Math.abs(x - 4.92) < .001 && h < floor(x, -z)) divider.push(-z);
}
assert.deepEqual(divider, [5, 7, 9, 11, 13, 15, 17]);

// A label change inside a portal can leave either floor grid short of the
// far end. Use the shared profile once, even when both layers meet here.
const split = backing => tunnelInterior(polys, mesh, [[[3.5, 0], [3.5, 30]]], [-5, -2, 15, 34],
  ground, floor, undefined, [], false,
  [{ start: [3.5, 5], end: [3.5, 17], half: 1.5, floor: [.33, .81], backing }]);
for (const backing of [true, false]) {
  const { walls, roof } = split(backing);
  assertGeometry(walls);
  assertGeometry(roof);
  const bases = [];
  for (let i = 0; i < walls.position.length; i += 3) {
    const [x, h, z] = walls.position.subarray(i, i + 3);
    if (Math.abs(x - 4.92) < .001 && h < 1) {
      assert.ok(Math.abs(h - (.33 + (-z - 5) * .04 - .15)) < 1e-5);
      bases.push(-z);
    }
  }
  assert.deepEqual(bases, backing ? divider : []);
}

// An exposed mouth must have two faces, even in the overhead view where
// the lit lining is hidden. Cross both tile boundaries at a slant and
// check the clearance against the graded roadway, in either direction.
for (const sign of [-1, 1]) {
  const cap = { start: [0, 0], end: [6 * sign, 8], half: 5, deck: 1, floor: [12, 12 + sign * .6] };
  const frames = [], shadow = [];
  const collect = (...p) => frames.push(p);
  for (const x of [-10, 0]) for (const y of [-10, 0])
    portalFrame(cap, [x, y, x + 10, y + 10], collect, (...p) => shadow.push(p));
  assert.equal(frames.length, 9);
  assert.equal(shadow.length, 2);
  const dx = .6 * sign, dy = .8;
  const ceiling = tunnelClearance(10, .5);
  const faces = new Set();
  for (const [a, b, c, d, normal] of frames) {
    assert.ok(Math.abs(Math.hypot(...normal) - 1) < 1e-8);
    const side = normal[0] * dy + normal[2] * dx;
    for (const p of [a, b, c, d]) {
      const [x, h, z] = p, distance = x * dx - z * dy, offset = x * dy + z * dx;
      const clearance = h - cap.floor[0] - sign * distance * .06;
      assert.ok(Math.abs(normal.reduce((sum, n, k) => sum + n * (p[k] - a[k]), 0)) < 1e-8);
      assert.ok(distance > -1e-8 && distance < 10 + 1e-8);
      if (Math.abs(side) > .95) {
        assert.ok(Math.abs(offset) > cap.half - .08);
        faces.add(Math.sign(offset) + (side * offset > 0 ? ' outside' : ' inside'));
      } else if (Math.abs(normal[1]) > .95) {
        assert.ok(clearance > ceiling + .08);
        faces.add(normal[1] > 0 ? 'top' : 'soffit');
      } else {
        assert.ok(Math.abs(distance) < 1e-8);
        assert.ok(clearance > ceiling || Math.abs(offset) > cap.half - .08);
      }
    }
  }
  assert.equal(faces.size, 6);
  // A measured high bank starts above the lintel and steps back into
  // the hill. No new panel may enter the lane or hide it from outside.
  const crest = [6.5, 7, 7.5, 8, 8.5, 9], bank = [];
  portalFrame({ ...cap, crest }, [0, 0, 10, 10], (...p) => bank.push(p), () => {});
  assert.deepEqual(bank.slice(0, frames.length), frames);
  const extra = bank.slice(frames.length);
  assert.ok(extra.length > 0);
  const visible = new Set();
  for (const [a, b, c, d, normal] of extra) {
    for (const [x, h, z] of [a, b, c, d]) {
      const along = x * dx - z * dy;
      const rise = h - cap.floor[0] - along * sign * .06;
      assert.ok(along >= -1e-8 && along <= crest.length + 1e-8);
      assert.ok(rise > ceiling && rise < 9 + 1e-8);
      if (normal[1] > .9) visible.add(Math.round(100*rise)/100);
    }
  }
  assert.deepEqual([...visible], crest);
  for (const absent of [{ floor: undefined }, { end: cap.start }])
    portalFrame({ ...cap, ...absent }, [0, 0, 10, 10], () => assert.fail('spurious portal'));
}

// Even at a skew approach the soffit must cover the ground depth offset.
// The headwall stays in the tile of the surveyed mouth, even where the
// front of the frame projects into the next tile.
for (const sign of [-1, 1]) {
  const cap = { start: [0, 0], end: [6 * sign, 8], half: 4, floor: [0, -.7] };
  const walls = [];
  for (const x of [-10, 0]) for (const y of [-10, 0])
    portalFrame(cap, [x, y, x + 10, y + 10], (...p) => walls.push(p), () => {}, 5.6);
  assert.equal(walls.length, 9);
  const ceiling = tunnelClearance(8, .5);
  const vertices = walls.flatMap(w => w.slice(0, 4)).map(([x, h, z]) => {
    const s = x * .6 * sign - z * .8;
    return { s, lateral: x * .8 + z * .6 * sign, z: h + .07 * s };
  });
  const front = vertices.filter(p => p.s < -1.6);
  assert.ok(front.length && front.every(p => Math.abs(p.lateral) >= 3.95 || p.z > ceiling));
  assert.ok(Math.abs(Math.max(...front.map(p => p.z)) - 5.6) < 1e-6);
  for (const p of vertices) assert.ok(p.z > ceiling || p.z < 0);
  const under = [];
  portalFrame(cap, [0, 0, 10, 10], (...p) => under.push(p), () => {}, 5.6, true);
  const lintel = under[6].slice(0, 4);
  for (const [x, h, z] of lintel) {
    const along = x * .6 * sign - z * .8;
    assert.ok(along < -DECK_REVEAL && along > -DECK_REVEAL - .1);
    assert.ok(h + .07 * along > ceiling);
  }
}
