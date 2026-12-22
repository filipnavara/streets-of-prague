import { vinohradyCutting, withVinohradyCutting, yardSide } from '../src/map/vinohradyCutting.ts';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildTin, tinSampler } from '../src/tin.ts';
import { gradedForks, tunnelApron, fitTerrain, fittedHeight, repairWallGaps, portalRoads, bankMount, bankGrid, quayBoxes, quayPoints } from '../src/terrain-banks.ts';
import { stepEdges, stepSides, separateWalls, stampEdges } from '../src/stepEdges.ts';
import { groundLayers } from '../src/ground.ts';
import { fenceArrays, hedgeVertex, SECTION_STRIDE } from '../src/map/fences.ts';
import { wallArrays } from '../src/map/buildings.ts';

const box = [0, 0, 40, 40], road = { pts: [[12, 0], [12, 40]], width: 7 };
const vertical = x => ({ pts: [[x, 0], [x, 40]] });
const close = (a, b) => assert.ok(Math.abs(a - b) < .001, `${a} vs ${b}`);

// A road beside a bank on a 5% grade, no wall in the input.
function cutting({ width = 2, rise = 6, tile = {}, ref = 180, highWest = false } = {}) {
  const xy = [], h = [];
  for (const y of [0, 40]) for (const x of [0, 20 - width / 2, 20 + width / 2, 40]) {
    xy.push([x, y]);
    h.push([[0, 200 + .05 * y + ((x > 20) !== highWest ? rise : 0)]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, ref, () => NaN).sample;
  const fit = fitTerrain(mesh, { drive: [road], ...tile }, raw, ref);
  return { mesh, raw, fit, height: fittedHeight(raw, fit, ref) };
}

test('a nearby ramp supplies its toe and upper slope across a cut without a second face', () => {
  for (const sign of [-1, 1]) {
    const wall = Array.from({ length: 21 }, (_, i) => ({
      x: 40.5, y: 10 + i, lo: 198, hi: 205, graded: true, back: [40.5 + sign * 2, 10 + i],
    }));
    const read = tile => cutting({ tile: { ...tile, roadGrades: [] }, rise: 0 });
    const local = read({ corridorWalls: [wall] });
    const neighbour = read({ corridorHalo: [wall] });
    assert.equal(neighbour.fit.banks, undefined);
    for (const x of [38.8, 39.3, 39.999]) {
      for (const y of [10, 11.5, 15, 20, 29]) {
        close(neighbour.height(x, y), local.height(x, y));
        close(neighbour.height(x, y, 0), local.height(x, y));
      }
    }
    close(neighbour.height(39.999, 20), sign > 0 ? 18 : 25);
  }
});

test('a short path from a tunnel to a footbridge stays below the projected road', () => {
  const { mesh, raw } = cutting({ rise: 0 });
  const bore = { hw: 'footway', pts: [[20, 6], [20, 16]], u: 'a', v: 'b', level: -3, tunnel: true };
  const link = { hw: 'footway', pts: [[20, 16], [20, 22]], u: 'b', v: 'c', width: 2 };
  const span = { hw: 'footway', pts: [[20, 22], [20, 36]], u: 'c', v: 'd', level: 2, bridge: true };
  const structures = [
    { level: -3, kind: 'tunnel', polys: [[[[18,6],[22,6],[22,16],[18,16]]]] },
    { level: 2, kind: 'bridge', polys: [[[[19,22],[21,22],[21,36],[19,36]]]] },
    { level: 1, kind: 'bridge', polys: [[[[8,5],[32,5],[32,16],[8,16]]]] },
  ];
  const roadGrades = [[0, 7, 18, 12, 20500, 0, 22, 12, 20500, 0, 100, 100, 10, false, true]];
  const grid = h => new Float32Array(41*41).fill(h);
  const highway = { level: 1, width: 10, bridge: true, pts: [[8,11],[32,11]] };
  const make = (extra = {}, z = 20.3) => fitTerrain(mesh, {
    drive: [highway], walk: [bore, link, span], pathBridges: [{ pts: span.pts, ends: [0,1] }], structures, roadGrades, ...extra
  }, raw, 180, undefined, [grid(20), grid(z), grid(25)]);
  const plain = fittedHeight(raw, make({ walk: [] }), 180);
  for (const path of [link, { ...link, pts: link.pts.slice().reverse(), u: 'c', v: 'b' }]) {
    const height = fittedHeight(raw, make({ walk: [bore, path, span] }), 180);
    for (let i=0; i<=20; i++) close(height(20, 6+i/2), 20);
    for (let i=0; i<=12; i++) close(height(20, 16+i/2), 20 + .025*i);
    for (const x of [17, 23]) close(height(x, 17), plain(x, 17));
  }
  assert.equal(make({}, 24).surfacePaths, undefined);
  assert.equal(make({ drive: [] }).surfacePaths, undefined);
  assert.equal(make({ walk: [bore, { ...link, u: 'other' }, span] }).surfacePaths, undefined);
  assert.equal(make({ drive: [highway, { pts: [[10,19],[30,19]], width: 5 }] }).surfacePaths, undefined);
  assert.equal(make({ roadGrades: [] }).surfacePaths, undefined);
});

test('a bare-earth climb stays clear of a road shoulder without moving the street', () => {
  const roadGrades = [[0, 6, 10, 8, 20500, 0, 10, 32, 20500, 0, 100, 100]];
  const run = Array.from({ length: 41 }, (_, i) => [15, 15 + i / 4, 1, 1]);
  const get = pathMargins => cutting({ tile: { drive: [], roadGrades, pathMargins }, rise: 0 });
  const original = get(undefined), current = get([run]);
  for (const y of [15, 18.1, 21, 25]) {
    assert.ok(original.height(15, y) - current.height(15, y) > 2);
    for (const x of [14.7, 15, 15.3]) close(current.height(x, y), current.raw(x, y));
    for (const x of [10, 13.95, 16.05]) close(current.height(x, y), original.height(x, y));
    const edge = current.height(14.25, y);
    assert.ok(edge > current.raw(14.25, y) && edge < original.height(14.25, y));
  }
  const half = get([run.map(([x, y, radius]) => [x, y, radius, .5])]);
  close(half.height(15, 20), (original.height(15, 20) + current.height(15, 20)) / 2);
});

test('a surveyed bank restores a gradient outside the road without a wall or a step in the mesh', () => {
  for (const sign of [-1, 1]) {
    const bank = Array.from({ length: 11 }, (_, i) => ({
      x: 20, y: 15 + i, graded: true, back: [20 + sign*2, 15 + i],
      hi: 201, lo: 199.7, slope: [199.3, 199.7, 200.2, 200.6, 201].map(z => z + .05*(i-5)),
    }));
    const { fit, height } = cutting({ tile: { bankSlopes: [bank], roadGrades: [] }, rise: 0 });
    assert.equal(fit.banks, undefined);
    for (const side of [false, 0]) {
      close(height(20-2*sign, 20, side), 19.7);
      close(height(20-1.5*sign, 20.5, side), 19.975);
      close(height(20+sign, 20, side), 21);
      close(height(20-4*sign, 20, side), 21);
      close(height(20-sign, 15, side), 20.75);
    }
    const other = fittedHeight(() => 14, fit, 180);
    close(other(20, 20), 14);
  }
});

test('a shared slope has identical mesh anchors on either tile while the face retains its low side', () => {
  const wall = Array.from({ length: 21 }, (_, i) => ({
    x: 39.5, y: 10 + i, lo: 198, hi: 205, graded: true, back: [41.5, 10 + i],
  }));
  const read = tile => cutting({ tile: { ...tile, roadGrades: [] }, rise: 0 }).height;
  const owner = read({ corridorWalls: [wall] }), next = read({ corridorHalo: [wall] });
  for (const y of [10, 11.5, 15, 20, 29]) {
    close(owner(40, y, 0), next(40, y, 0));
    close(owner(40, y, 0), owner(40, y));
  }
  close(owner(40, 20, 0), 25);
  close(owner(39.5, 20, 0), 18);
});

test('a surveyed crest replaces only the overlapping part of a longer contour', () => {
  for (const dir of [-1, 1]) {
    const wall = Array.from({ length: 47 }, (_, i) => {
      const y = 1 + .5*i, x = 20 + dir;
      return { x, y, back: [x + 3.45*dir, y], shelf: i < 2 || i >= 45 ? 0 : 1,
        hi: 203.1 + .05*y, lo: 200 + .05*y, foot: 2.6 };
    });
    const { fit, height } = cutting({ rise: 3.1, highWest: dir < 0, tile: { corridorWalls: [wall] } });
    const [continuation, measured] = fit.banks.runs;
    assert.ok(continuation.every(p => p.y >= 24) && continuation.some(p => p.y > 35));
    assert.equal(measured.at(-1).shelf, 1);
    assert.equal(wall.at(-1).shelf, 0);
    for (let y = 8; y <= 24; y += .1) {
      close(height(20 + dir*.9, y), 20 + .05*y);
      close(height(20 + dir*1.1, y), 23.1 + .05*y);
    }
    // Similar plan geometry is insufficient if one is a different floor.
    const higher = wall.map(p => ({ ...p, hi: p.hi + 2 }));
    const other = cutting({ rise: 3.1, highWest: dir < 0, tile: { corridorWalls: [higher] } });
    assert.ok(other.fit.banks.runs[0].some(p => p.y < 6));
    assert.equal(other.fit.banks.runs.at(-1).at(-1).shelf, 0);
  }
});

test('a sustained bank becomes a two-sided wall, with a matching parapet and collision edge', () => {
  for (const highWest of [false, true]) {
    const { mesh, raw, fit, height } = cutting({ highWest });
    const steps = [fit.banks.terrace];
    assert.equal(fit.banks.runs.length, 1);
    const dir = highWest ? -1 : 1;
    close(height(20, 20, 0), 21);
    close(height(20, 20, steps[0].label), 27);
    close(height(20 + .01 * dir, 20), 27);
    close(height(20 - .01 * dir, 20), 21);
    for (const x of [12, 16, 18, 22, 24]) close(height(x, 20), raw(x, 20));
    for (const y of [0, 1, 39, 40]) close(height(20, y), raw(20, y));
    const edges = stepEdges(steps, [], height, box, []);
    const front = edges.filter(e => Math.abs(e.nx) > .99);
    assert.ok(front.length > 20 && front.every(e => dir * e.nx > .99));
    assert.ok(edges.every(e => e.parapet));
    // At either end the high side wraps back into the bank.
    for (const sign of [-1, 1]) assert.ok(edges.some(e => e.ny * sign > .99));
    const cells = new Uint8Array(80 * 80);
    stampEdges(edges, cells, 80, 80, (x, y) => [2 * x, 2 * y]);
    assert.equal(cells[40 * 80 + 40], 255);
    assert.equal(cells[40 * 80 + 24], 0);
    const { layers } = groundLayers({ areas: {}, roads: { pavement: [[[[14, 6], [26, 6], [26, 34], [14, 34]]]] }, rails: [] },
      { box, height, tin: mesh, steps, fine: 2, flat: 8 });
    assert.ok(layers.some(l => l.wall));
    for (const layer of layers.filter(l => l.base || l.pattern === 'pavement')) {
      const { index, position } = layer.geometry;
      for (let i = 0; i < index.length; i += 3) {
        const ids = index.subarray(i, i + 3);
        if (!ids.every(id => -position[id * 3 + 2] > 6 && -position[id * 3 + 2] < 34)) continue;
        const h = [...ids].map(id => position[id * 3 + 1]);
        assert.ok(Math.max(...h) - Math.min(...h) < 1, 'a triangle spans the drop');
      }
    }
  }
});

test('a straight cutting meets a surveyed corner unless a path or a landing separates them', () => {
  const { mesh, raw } = cutting();
  const grid = bankGrid(mesh);
  // The mapped step takes over the eastern bank at y = 30.
  grid.near.fill(1, grid.stride * 30);
  const sample = (x, y, side) => y >= 30 && side === 2 ? 26 + .05 * y : raw(x, y, side);
  function run(tile = {}) {
    const terraces = [{ label: 2, polys: [[[[20, 30], [25, 30], [25, 40], [20, 40]]]] }];
    return fitTerrain(mesh, { drive: [road], terraces, ...tile }, sample, 180, grid).banks.runs[0];
  }
  const end = run()[0];
  assert.deepEqual(end.back, [22, 30]);
  close(end.x, 20);
  close(end.y, 30);
  close(end.hi - end.lo, 6);
  assert.ok(!run({ walk: [{ pts: [[15, 29], [24, 29]] }] })[0].joined);
  assert.ok(!run({ pathBridges: [{ pts: [[21, 29], [12, 29]], ends: [0] }] })[0].joined);
});

test('a slanted side wall ends at the tunnel face for the walker and for the mesh', () => {
  const a = { x: 2, y: 3, lo: 0, hi: 8, joined: true };
  const b = { x: 1, y: 0, lo: 0, hi: 8, joined: true, back: [3, 0] };
  const terrace = { label: 3, polys: [[[[2, 3], [1, 0], [3, 0], [4, 3]]]] };
  const H = fittedHeight(() => 6, { banks: { runs: [[a, b]], terrace }, portals: [], ramps: [] }, 0);
  close(H(.2, .1), 0);
  close(H(.2, .1, 0), 0);
  close(H(1.4, .1), 8);
  close(H(1.4, 0, 3), 8);
  close(H(1.4, 0, 0), 6);
  close(H(1.4, -.1), 6);
});

test('a hollow behind a joined wall needs a high back and no path through it', () => {
  const { mesh, raw } = cutting();
  const grid = bankGrid(mesh);
  grid.near.fill(1, grid.stride * 28);
  const terraces = [{ label: 2, polys: [[[[20, 28], [28, 28], [28, 40], [20, 40]]]] }];
  const wall = { kind: 'wall', pts: [[20, 19], [20, 29]] };
  function join(open = false, path = false) {
    const sample = (x, y, side) => {
      if (y >= 28 && (side === 2 || x > 20)) return 26 + .05 * y;
      if (y >= 26 && y <= 28 && x > 20 && (x <= 24 || open)) return 20 + .05 * y;
      return raw(x, y, side);
    };
    const walk = path ? [{ pts: [[24, 25], [24, 32]] }] : [];
    const fit = fitTerrain(mesh, { drive: [road], terraces, walls: [wall], walk }, sample, 180, grid);
    return { fit, h: fittedHeight(sample, fit, 180) };
  }
  const { fit, h } = join();
  const edge = fit.banks.runs[0][0];
  assert.ok(edge.shoulder);
  close(h(22.5, 27), 27.35);
  close(h(22, 28, 2), h(22, 28, fit.banks.terrace.label));
  close(h(19, 27), 21.35);
  assert.ok(!join(true).fit.banks.runs[0][0].shoulder);
  assert.ok(!join(false, true).fit.banks.runs[0][0].shoulder);
});

test('a sunken corner needs a sound return and a continuous shoulder clear of paths', () => {
  const { mesh, raw } = cutting({ rise: 7 });
  const grid = bankGrid(mesh);
  grid.near.fill(1, grid.stride * 30);
  const terraces = [{ label: 2, polys: [[[[20, 30], [25, 30], [25, 40], [20, 40]]]] }];
  function join(drop = false, walk = []) {
    const sample = (x, y, side) => {
      if (side === 2 && (x <= 21 || drop)) return 25 + y * .05;
      return raw(x, y, side);
    };
    const fit = fitTerrain(mesh, { drive: [road], terraces, walk }, sample, 180, grid);
    return { end: fit.banks.runs[0][0], h: fittedHeight(sample, fit, 180) };
  }
  const { end, h } = join();
  assert.ok(end.joined);
  close(h(20, 30, 2), 28.5);
  close(h(20, 30, 0), 21.5);
  assert.ok(!join(true).end.joined);
  assert.ok(!join(false, [vertical(22.5)]).end.joined);
});

test('a bracket behind the crest is attached to the face and points into the road', () => {
  const { fit } = cutting();
  const mount = bankMount(fit.banks, 20.4, 20, 180);
  close(mount.x, 20);
  close(mount.y, 20);
  close(mount.z, 21);
  close(Math.cos(mount.angle), -1);
  assert.equal(bankMount(fit.banks, 25, 20, 180), undefined);
  assert.equal(bankMount(cutting({ rise: 3 }).fit.banks, 20.4, 20, 180), undefined);
});

test('a tapered notch needs an intact foot and a complete collapse between two high ends', () => {
  function crest(mid, floor) {
    const mesh = {
      box, coords: [20, 5, 20, 7, 20, 9, 20, 11, 20, 13],
      first: [0, 2, 4, 6, 8, 10], side: [2, 3, 2, 3, 2, 3, 2, 3, 2, 3],
      height: [2, 10, 2, 6, floor, mid, 2, 5, 2, 10], segs: [0, 1, 2, 3, 1, 2, 2, 3, 2, 3, 2, 3, 3, 4, 2, 3]
    };
    repairWallGaps(mesh, { drive: [road], terraces: [{ label: 2 }, { label: 3 }] }, () => NaN, 0);
    return mesh.height[5];
  }
  close(crest(2, 2), 10);
  close(crest(3, 2), 3);
  close(crest(4, 4), 4);
});

test('a notch along plain ground needs a tall wall with an intact street below it', () => {
  function repair({ floor = 2, high = 10, walk = [], inner = 6, back = 10 } = {}) {
    const mesh = {
      box, coords: [20, 5, 20, 7, 20, 9, 20, 11, 20, 13],
      first: [0, 2, 4, 6, 8, 10], side: [0, 2, 2, 0, 0, 2, 0, 2, 0, 2],
      height: [2, high, inner, floor, 2, 2, 2, inner, 2, high],
      segs: [0, 1, 0, 2, 1, 2, 0, 2, 2, 3, 0, 2, 3, 4, 0, 2],
    };
    mesh.coords.push(21, 9);
    mesh.first.push(11);
    mesh.height.push(3);
    mesh.side.push(2);
    repairWallGaps(mesh, { drive: [road], terraces: [{ label: 2 }], walk }, x => (x > 20 ? back : 2) - 100, 100);
    if (mesh.height[5] === 10) close(mesh.height[10], 10);
    else close(mesh.height[10], 3);
    return mesh.height[5];
  }
  close(repair(), 10);
  close(repair({ back: 5 }), 2);
  close(repair({ floor: 3 }), 2);
  close(repair({ high: 6 }), 2);
  close(repair({ inner: 2 }), 2);
  close(repair({ walk: [{ pts: [[12, 9], [25, 9]] }] }), 2);
});

test('workers can reuse absolute wall heights with another reference elevation', () => {
  const { fit, mesh } = cutting();
  const raw = tinSampler(mesh, 100, () => NaN).sample;
  const worker = fittedHeight(raw, structuredClone(fit), 100);
  close(worker(20, 20, 0), 101);
  close(worker(20, 20, fit.banks.terrace.label), 107);
});

test('ordinary grades, low banks, elevated roads and routes along the bank are left alone', () => {
  assert.equal(cutting({ width: 12 }).fit.banks, undefined);
  assert.equal(cutting({ rise: 1.5 }).fit.banks, undefined);
  for (const tile of [{ drive: [{ ...road, bridge: true }] }, { drive: [vertical(19)] }, { walk: [vertical(20)] },
  { rails: [vertical(20)] }, { terraces: [{ label: 255, polys: [] }] }]) {
    assert.equal(cutting({ tile }).fit.banks, undefined);
  }
  const { height, raw } = cutting({ tile: { walk: [{ pts: [[14, 20], [26, 20]] }] } });
  close(height(20, 20), raw(20, 20));
});

test('repair a short collapse on both sides of a wall, but keep openings, water and landings', () => {
  function repair(tile = {}, high = 8) {
    const mesh = {
      box, coords: [20, 5, 20, 6, 20, 7], first: [0, 2, 4, 6], side: [2, 3, 3, 2, 2, 3],
      height: [2, 8, 4, 4, 2.2, high], segs: [0, 1, 2, 3, 1, 2, 2, 3]
    };
    repairWallGaps(mesh, { drive: [road], terraces: [{ label: 2 }, { label: 3 }], ...tile }, () => NaN, 0);
    return mesh.height.slice(2, 4);
  }
  assert.deepEqual(repair(), [8, 2.1]);
  assert.deepEqual(repair({ walk: [{ pts: [[12, 6], [25, 6]] }] }), [4, 4]);
  assert.deepEqual(repair({ terraces: [{ label: 2 }, { label: 3, h: 8 }] }), [4, 4]);
  assert.deepEqual(repair({ terraces: [{ label: 1 }, { label: 3 }] }), [4, 4]);
  assert.deepEqual(repair({}, 12), [4, 4]);
});

test('a road reaches a transverse portal without raising the floor or lowering the roof or a bridge landing', () => {
  const approach = { pts: [[20, 0], [20, 20]] }, tunnel = { pts: [[20, 20], [20, 38]], tunnel: true, width: 6 };
  const terraces = [{ label: 2, polys: [[[[14, 22], [26, 22], [26, 34], [14, 34]]]] }];
  const raw = (x, y, side) => side === 2 || (side !== 0 && y > 22) ? 28 : 20 + Math.max(0, y - 20);
  const { mesh } = cutting({ rise: 0 });
  const tile = { drive: [approach, tunnel], terraces };
  const fit = fitTerrain(mesh, tile, raw, 180);
  assert.equal(fit.portals.length, 1);
  const height = fittedHeight(raw, fit, 180);
  close(height(20, 22, 0), 20);
  close(height(20, 22, 2), 28);
  close(height(20, 23), 28);
  close(height(26, 21), 21);
  assert.deepEqual(portalRoads(fit.portals)[0][0][1], [23, 22]);
  const walls = [{ kind: 'wall', h: 1, pts: [[16, 20], [24, 20]] }];
  assert.deepEqual(separateWalls(walls, [], fit.portals), []);
  const walk = [{ pts: [[20, 21], [35, 21]], bridge: true }];
  assert.equal(fitTerrain(mesh, { ...tile, walk }, raw, 180).portals.length, 0);
  assert.equal(fitTerrain(mesh, { ...tile, drive: [tunnel] }, raw, 180).portals.length, 0);
});

test('only parallel overlapping survey walls are trimmed, keeping the continuation and the original data', () => {
  const { fit, height } = cutting();
  const edges = stepEdges([fit.banks.terrace], [], height, box, []);
  const wall = { ...vertical(20), kind: 'wall', h: 2 };
  const keep = [{ ...wall, kind: 'city_wall' }, { ...wall, h: 5 }, { ...wall, pts: [[10, 20], [30, 20]] }];
  const walls = separateWalls([wall, ...keep], edges);
  assert.equal(walls.length, 5);
  assert.deepEqual(walls.slice(2), keep);
  assert.ok(walls[0].pts.at(-1)[1] < 10 && walls[1].pts[0][1] > 30);
  assert.deepEqual(wall.pts, vertical(20).pts);
});

test('a garden wall follows both feet on a bend but its cap never slopes across its width', () => {
  const walls = [{ kind: 'wall', h: 2, pts: [[0, 0], [12, 0]] }];
  const { position: p } = wallArrays({ walls }, (x, y) => (y < 0 ? 5 : 1) + Math.max(0, 3 - Math.abs(x - 6)));
  assert.ok(p.includes(10));
  for (let i = 0; i < p.length; i += 54) {
    close(p[i + 37], p[i + 52]);
    close(p[i + 40], p[i + 43]);
  }
});

test('keep a passage through a bank where a footbridge lands, even without a ground path', () => {
  const tile = { pathBridges: [{ pts: [[0, 20], [23, 20]], ends: [1] }] };
  const { fit, raw, height } = cutting({ tile });
  assert.equal(fit.banks.runs.length, 2);
  for (const y of [17, 20, 23]) close(height(20, y), raw(20, y));
});

test('match the height and tangent of a shallow road extension and blend back to the survey', () => {
  const { mesh } = cutting({ rise: 0 });
  const ramp = { w: 10, pts: [[20, 4, 200], [20, 14, 200.3]], fallback: false };
  function join(r = ramp, raw = () => 20, terraces = []) {
    const fit = fitTerrain(mesh, { structures: [{ kind: 'bridge', ramps: [r] }], terraces }, raw, 180);
    return fittedHeight(raw, fit, 180);
  }
  const h = join();
  for (const x of [15, 20, 25]) {
    close(h(x, 14), 20.3);
    close((h(x, 14.001) - h(x, 14)) * 1000, .03);
    close(h(x, 26), 20);
    close(h(x, 10), 20);
    close(h(x, 14, 2), 20);
  }
  close(h(27, 14), 20);
  for (const fallback of [true, undefined]) close(join({ ...ramp, fallback })(20, 14), 20);
  close(join(ramp, x => x >= 24 ? 15 : 20)(20, 14), 20);
  close(join(ramp, () => 20, [{ label: 1, polys: [[[[14, 16], [25, 16], [25, 19], [14, 19]]]] }])(20, 14), 20);
  close(join({ ...ramp, pts: [[20, 22, 200], [20, 32, 200.3]] })(20, 32), 20);
});

test('two surveyed walls can recover the lane width when the survey rolls up both sides of a tunnel approach', () => {
  const { mesh } = cutting();
  const drive = [{ pts: [[20, 0], [20, 24]] }, { pts: [[20, 24], [20, 38]], tunnel: true, width: 7 }];
  const terraces = [{ label: 2, polys: [[[[12, 26], [28, 26], [28, 38], [12, 38]]]] }];
  const walls = [14.9, 25.1].map(x => ({ ...vertical(x), kind: 'wall' }));
  const raw = (x, y, side) => side === 2 || (side !== 0 && y > 26) ? 28
    : 20 + Math.max(0, y - 24) + Math.max(0, Math.abs(x - 20) - 1);
  const fit = fitTerrain(mesh, { drive, terraces, walls }, raw, 180);
  const height = fittedHeight(raw, fit, 180);
  assert.equal(fit.banks.runs.length, 2);
  assert.ok(fit.portals[0].cut);
  for (const x of [17, 20, 23]) close(height(x, 15), 20);
  close(height(20, 27), 28);
  close(height(29, 15), raw(29, 15));
  assert.equal(fitTerrain(mesh, { drive, terraces, walls: walls.slice(1) }, raw, 180).portals[0].cut, undefined);
});

test('a guardrail stays on one street through a cutting, in the mesh and collision grid', () => {
  const line = [[0, 0], [6, 0], [15, 0]];
  for (const pts of [line, line.toReversed()]) {
    const tile = { fences: [{ kind: 'guard_rail', pts }] };
    const { rail, sections } = fenceArrays(tile, (x, y) => x >= 6 && y > -.25 ? 8 : .05*x);
    assert.equal(sections.length, 5*SECTION_STRIDE);
    for (let i = 0; i < sections.length; i += SECTION_STRIDE)
      close(sections[i+4], (sections[i]+sections[i+2])*.025);
    assert.ok(rail.position.every((z, i) => i%3 !== 1 || z < 2));
    const drop = fenceArrays(tile, x => x < 6 ? 0 : 8);
    assert.equal(drop.sections.length, 4*SECTION_STRIDE);
    const bridge = fenceArrays({ fences: [{ ...tile.fences[0], level: 1 }] }, () => 0, () => () => 9);
    close(bridge.sections[4], 9);
  }
});

test('a hillside fork preserves both centre grades and starts a wall after the lanes separate', () => {
  const box = [0, 0, 120, 120], xy = [], h = [];
  for (const x of [0, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 120]) for (const y of [0, 58.2, 61.8, 120]) {
    xy.push([x, y]);
    h.push([[0, 210 + Math.max(0, Math.min(20, x - 55, 94 - x)) * (y > 60 ? .11 : -.11)]]);
  }
  const mesh = buildTin({ box, xy, h, segs: [] });
  const raw = tinSampler(mesh, 180, () => NaN).sample;
  const drive = [-1, 1].map((sign, i) => ({
    u: 'a', v: 'b' + i, id: 'a>b' + i + '>0', width: 7, pts: [[50, 60], [100, 60 + sign * 11]],
  }));
  const fit = fitTerrain(mesh, { drive }, raw, 180);
  const at = fittedHeight(raw, fit, 180);
  close(at(50, 60), raw(50, 60));
  for (const y of [55.6, 64.4]) assert.ok(Math.abs(at(70, y) - raw(70, y)) < .01);
  assert.ok(at(70, 60.05) - at(70, 59.95) > 2.5);
  const flat = fittedHeight(raw, fitTerrain(mesh, { drive, rails: [{ pts: [[52, 60], [88, 60]] }] }, raw, 180), 180);
  assert.ok(flat(70, 60.05) - flat(70, 59.95) < .5, 'no wall across a track');
});

test('a spike between the kerb and a nearby wall foot needs matching asphalt on the low side', () => {
  function strip({ lane = 201, gap = .3, step = 0, crest = 204, water = false } = {}) {
    const label = water ? 1 : 2;
    const mesh = {
      box, coords: [14, 8, 14, 9, 14 - gap, 8], first: [0, 2, 4, 6],
      side: [label, 3, 3, label, 0, label], height: [201, crest, crest, 201, 202, 202 + step],
      segs: [0, 1, label, 3], tri: [0, 1, 2], labels: [label],
    };
    repairWallGaps(mesh, { drive: [road], terraces: [{ label }, { label: 3 }] }, () => lane - 180, 180);
    return mesh.height;
  }
  assert.deepEqual(strip(), [201, 204, 204, 201, 201, 201]);
  for (const opt of [{ lane: 202 }, { gap: 1.2 }, { step: .4 }, { crest: 201.6 }, { water: true }])
    assert.equal(strip(opt)[4], 202);
});

test('a tramway under a bridge needs a continuous second track to remove a bank from one rail', () => {
  const { mesh } = cutting({ rise: 0 });
  const rails = [17, 20.5].map(y => ({ kind: 'tram', pts: [[0, y], [40, y]] }));
  const structures = [{ kind: 'bridge', level: 1, polys: [[[[9, 3], [29, 3], [29, 37], [9, 37]]]] }];
  const raw = (x, y) => 20 + .02 * x + (y < 15 ? 4 : x > 12 && x < 26 && y < 18 ? 2 : 0);
  const fit = (more = {}) => fitTerrain(mesh, { rails, structures, deckRails: [], ...more }, raw, 180);
  const height = fittedHeight(raw, fit(), 180);
  close(height(20, 17), 20.4);
  close(height(20, 20.5), 20.4);
  close(height(20, 17, 5), raw(20, 17));
  close(height(20, 13), raw(20, 13));
  assert.equal(fit({ deckRails: [{ level: 1 }] }).floors, undefined);
  assert.equal(fit({ rails: rails.slice(0, 1) }).floors, undefined);
  assert.equal(fit({ structures: [] }).floors, undefined);
});

test('pavement follows a steep unlabelled bank even within a metre', () => {
  const { mesh, raw } = cutting({ width: .4 });
  const pavement = [[[[14, 6], [26, 6], [26, 34], [14, 34]]]];
  const { layers } = groundLayers({ areas: {}, roads: { pavement }, rails: [] },
    { box, height: raw, tin: mesh, fine: 2, flat: 8 });
  const { index, position: p } = layers.find(l => l.pattern === 'pavement').geometry;
  let gap = 0;
  for (let i = 0; i < index.length; i += 3) {
    const a = 3 * index[i], b = 3 * index[i + 1], c = 3 * index[i + 2];
    const mean = k => (p[a + k] + p[b + k] + p[c + k]) / 3;
    gap = Math.max(gap, Math.abs(mean(1) - raw(mean(0), -mean(2))));
  }
  assert.ok(gap < 1, 'pavement spans the drop by ' + gap + ' m');
});

test('a pavement ending halfway along a short bridge joins the deck without raising the stream bed', () => {
  const mesh = buildTin({ box, xy: [[0, 0], [40, 0], [40, 40], [0, 40]], h: Array.from({ length: 4 }, () => [[0, 200]]), segs: [] });
  const drive = [
    { pts: [[0, 20], [12, 20]], width: 7 },
    { pts: [[12, 20], [28, 20]], width: 7, bridge: true, level: 1 },
    { pts: [[28, 20], [40, 20]], width: 7 },
  ];
  const walk = [
    { hw: 'footway', u: 'a', v: 'b', pts: [[12, 25], [20, 25]], level: 1, bridge: true },
    { hw: 'footway', u: 'b', v: 'c', pts: [[20, 25], [35, 25]] },
  ];
  const structures = [{ level: 1, kind: 'bridge', polys: [[[[12, 13], [28, 13], [28, 27], [12, 27]]]] }];
  const raw = x => x >= 12 && x <= 28 ? 18 : 20;
  const grid = Float32Array.from({ length: 41 ** 2 }, (_, i) => 18 + Math.min(2, Math.max(0, (i % 41 - 12) / 8)));
  const fit = fitTerrain(mesh, { drive, walk, structures }, raw, 180, undefined, [grid]);
  const h = fittedHeight(raw, fit, 180);
  close(h(21, 25), 20);
  close(h(21, 20), 18);
  close(h(21, 30), 18);
});

test('unassigned motorway barriers stay above a recovered underpass while the lower railing follows it', () => {
  const cut = { x: 20, y: 20, dx: 1, dy: 0 };
  const fence = pts => ({ kind: 'guard_rail', pts });
  const height = pts => {
    const { sections } = fenceArrays({ fences: [fence(pts)] }, () => 20, undefined, { cuts: [cut], upper: () => 25 });
    return sections[4];
  };
  close(height([[20, 10], [20, 30]]), 25);
  close(height([[10, 20], [30, 20]]), 20);
  close(height([[10, 10], [10, 30]]), 20);
});

test('extend a measured bank at a split-level fork whose junction is in the next tile', () => {
  const main = { width: 12, pts: [[-5, 30], [80, 30]] };
  const branch = { width: 5.5, pts: [[80, 47], [-5, 30]] };
  const tile = {
    drive: [main, branch],
    roadGrades: [[0, 5.37, 40, 30, 20000, 0, 41, 30, 20000, 0, 100, 100],
      [0, 2.75, -5, 30, 0, 0, 80, 47, 0, 0, -1, -1]]
  };
  const measured = Array.from({ length: 7 }, (_, i) => ({ x: 43 + i, y: 37, lo: 200, hi: 203 }));
  const infer = (extra = {}, bank = measured, rise = 3) => {
    const runs = [bank];
    gradedForks({ ...tile, ...extra }, [0, 0, 90, 90], (x, y) => y > 36 ? 20 + rise : 20, 180, runs);
    return runs[0];
  };
  const wall = infer();
  assert.ok(wall.length >= 18);
  // Carry the face into the narrowing verge, stopping before either lane.
  assert.ok(wall[0].x >= 30 && wall[0].x <= 31);
  for (const p of wall) {
    assert.ok(p.graded && p.y > 35 && p.y < 38);
    close(p.lo, 200);
    close(p.hi, 203);
  }
  assert.equal(infer({ rails: [{ pts: [[20, 36], [60, 36]] }] }), measured);
  assert.equal(infer({}, measured, 0), measured);
  assert.equal(infer({ roadGrades: tile.roadGrades.slice(0, 1) }), measured);
  const remote = measured.map(p => ({ ...p, y: 50 }));
  assert.equal(infer({}, remote), remote);
});

test('fork shoulder spreads the last half metre and both ends meet the original ground', () => {
  const line = Array.from({ length: 10 }, (_, x) => ({ x, y: 0, lo: 200, hi: 203, graded: true, forkTip: x === 0 }));
  for (const run of [line, [...line].reverse()]) {
    const banks = { runs: [run], terrace: { label: 3, polys: [] } };
    const h = fittedHeight((x, y) => 21 + Math.min(0, y), { banks, roadGrades: [], portals: [], ramps: [] }, 180);
    close(h(0, 0, 0), 21);
    close(h(0, 0, 0) - h(0, -1, 0), .5);
    close(h(1, 0, 0), 20.5);
    for (const side of [0, 3]) {
      close(h(0, 1, side), 21);
      close(h(9, 0, side), 21);
    }
  }
});

test('street hedge rings follow a sloping verge and share the collision line', () => {
  const line = { kind: 'hedge', pts: [[0, 0], [3, 0]] };
  const tile = { fences: [line], onRoad: (x, y) => y < .15 };
  const { hedge, sections } = fenceArrays(tile, (x, y) => x * .3 + y);
  close(sections[1], .6);
  close(sections[3], .6);
  for (let ring = 0; ring < 3; ring++) {
    const point = k => hedgeVertex(ring, k) * 3;
    close(hedge.position[point(4)], ring * 1.5);
    close(-hedge.position[point(4) + 2], .6);
    close(hedge.position[point(8) + 1], .55 + ring * .45);
    assert.ok(hedge.position[point(0) + 1] < hedge.position[point(8) + 1]);
  }
  close(fenceArrays(tile).sections[1], 0);
  close(fenceArrays(tile, (x, y) => y * 5).sections[1], 0);
  assert.deepEqual(line.pts, [[0, 0], [3, 0]]);
});

test('a walled approach uses the bore grade when the survey lifts the road at the mouth', () => {
  const { mesh } = cutting();
  const drive = [{ pts: [[20, 0], [20, 24]] }, { pts: [[20, 24], [20, 38]], level: -1, tunnel: true, width: 7 }];
  const polys = [[[[12, 26], [28, 26], [28, 38], [12, 38]]]];
  const walls = [14.9, 25.1].map(x => ({ ...vertical(x), kind: 'wall' }));
  const tile = { drive, walls, terraces: [{ label: 2, polys }], structures: [{ kind: 'tunnel', level: -1, polys }] };
  const floor = y => 20 + .05 * (24 - y);
  const raw = (x, y, side) => side === 2 || (side !== 0 && y > 26) || Math.abs(x - 20) > 7 ? 28
    : floor(y) + Math.max(0, .24 * (y - 19)) + Math.max(0, y - 24);
  const level = Float32Array.from({ length: 41 ** 2 }, (_, i) => floor(Math.floor(i / 41)));
  const fit = fitTerrain(mesh, tile, raw, 180, undefined, [level]);
  const h = fittedHeight(raw, fit, 180);
  for (const x of [17.2, 18.6, 20, 21.4, 22.8]) for (let y = 8; y <= 24; y++) close(h(x, y), floor(y));
  close(h(20, 26, 0), 20);
  close(h(20, 26, 2), 28);
  // A different underground level must not pull the approach down.
  const unrelated = fitTerrain(mesh, tile, raw, 180, undefined, [level.map(h => h - 1)]);
  assert.equal(unrelated.portals[0].cut, undefined);
});

test('the Vinohradská wall separates one open yard from the street across four tiles', () => {
  const tiles = [];
  for (const x of [-2563.84, -2313.84]) for (const y of [1930.67, 2180.67]) {
    const box = [x, y, x + 250, y + 250], cut = vinohradyCutting(box, 12);
    assert.ok(cut);
    tiles.push({ box, h: withVinohradyCutting(() => 35, cut, 180), side: yardSide(cut, () => 0) });
  }
  for (let u = -26; u <= 19; u++) {
    const a = Math.PI / 9, x = -2304 + u * Math.cos(a), y = 2176 - u * Math.sin(a);
    const { h } = tiles.find(({ box: [l, b, r, t] }) => x >= l && x <= r && y >= b && y <= t);
    assert.ok(h(x, y - .05) > 40);
    assert.ok(h(x, y + .05) < 30);
    assert.ok(h(x, y, 0) - h(x, y, 12) > 10);
  }
  // The unlabelled half of a sleeper strip extending over the tile
  // boundary must use the same height as the labelled half next door.
  for (const { side, h } of tiles.slice(2)) for (const y of [2180.2, 2180.67, 2181.2]) {
    assert.ok(h(-2281, y) < 30);
    close(h(-2281, y, side(-2281, y)), h(-2281, y));
    close(h(-2281, 2140), 35);
  }
});

test('opposing ramp cuts preserve both wall heights and the shared forecourt', () => {
  const roadCut = {
    origin: [10, 20], forward: [0, 1], apron: 210,
    slots: [
      { label: 6, start: -50, end: 1, left: -2, right: 2, mouth: -50, slope: -.07 },
      { label: 7, start: -20, end: 30, left: -8, right: -2.3, mouth: 30, slope: .08 },
    ],
  };
  const sample = fittedHeight(() => 29, { ramps: [], portals: [], roadCut }, 180);
  assert.equal(sample(10, 20, false), 26.5);
  assert.equal(sample(5, 20), 27.6);
  assert.equal(sample(8, 20, 6), 26.5);
  assert.equal(sample(8, 20, 0), 30);
  assert.equal(sample(7.85, 20), 30);
  assert.equal(sample(5, 50), 30);
  assert.equal(sample(10, -30), 30);
  assert.equal(sample(18, 20), 29);
});

test('the surveyed crest takes over a complete redundant lower contour only', () => {
  const measured = Array.from({ length: 81 }, (_, i) => ({
    x: 20.9, y: i / 2, lo: 200 + i * .025, hi: 206 + i * .025,
    back: [24.35, i / 2], shelf: 1, foot: 2.65,
  }));
  function build(section) {
    return cutting({ tile: { corridorWalls: [section] } });
  }
  const { fit, height } = build(measured);
  const { terrace, runs } = fit.banks;
  assert.equal(runs.length, 1);
  assert.equal(terrace.priorityCuts, 1);
  close(height(20, 20), 21);
  close(height(20.9, 20, 0), 21);
  close(height(20.9, 20, terrace.label), 27);
  close(height(21.3, 20), 27);
  assert.equal(build(measured.slice(30)).fit.banks.runs.length, 2);
  assert.equal(build(measured.map(p => ({ ...p, lo: p.lo - 2 }))).fit.banks.runs.length, 2);
});

test('a wide upper pavement reaches the surveyed return but the lower side stays narrow', () => {
  const cut = [[[[10, 0], [16.5, 0], [16.5, 40], [10, 40]]]];
  const wall = [-2, 20, 42].map(y => ({ x: 10, y, back: [16.5, y], shelf: 1, foot: 1, lo: 192, hi: 196 }));
  wall[0].cut = cut;
  const { fit } = cutting({ tile: { corridorWalls: [wall] }, rise: 0 });
  assert.deepEqual(fit.banks.terrace.polys, cut);
  const h = fittedHeight(() => 14, fit, 180);
  close(h(14, 20), 16);
  assert.ok(h(15, 20) > 14 && h(15, 20) < 16);
  close(h(16.45, 20), 14);
  close(h(8, 20), 14);
  close(h(9.8, 20), 12);
  close(h(14, 20, 1), 14);
  assert.ok(quayPoints(fit).some(([x]) => x > 13));
});

test('a narrow crest returns to the adjoining walk before the back of the cut', () => {
  const wall = [8, 20, 32].map(y => ({ x: 10, y, back: [11.25, y], shelf: 1, foot: 4, lo: 192, hi: 196 }));
  const { fit } = cutting({ tile: { corridorWalls: [wall] }, rise: 0 });
  const h = fittedHeight(() => 14, fit, 180);
  close(h(10.3, 20), 16);
  assert.ok(h(10.85, 20) > 14 && h(10.85, 20) < 16);
  close(h(11.12, 20), 14);
  close(h(11.26, 20), 14);
  close(h(8, 20), 12);
});

test('a wide lower walkway stops at the wall ends and never takes the inland ground', () => {
  const wall = [8, 20, 32].map(y => ({ x: 10, y, back: [13.45, y], shelf: 1, foot: 6, lo: 192, hi: 196 }));
  const { fit } = cutting({ tile: { corridorWalls: [wall] }, rise: 0 });
  const h = fittedHeight(() => 14, fit, 180);
  close(h(6, 20), 12);
  close(h(6, 20.25), 12);
  close(h(6, 34), 14);
  close(h(6, 16, 1), 14);
  close(h(14, 20), 14);
  close(h(11, 20), 16);
  assert.ok(quayPoints(fit).some(([x]) => x < 8));
});

test('a lower walkway can taper independently of the upper quay pavement', () => {
  const wall = [8, 20, 32].map((y, i) => ({
    x: 10, y, back: [13.45, y], shelf: 1, lowerBlend: [0, .5][i], foot: 6, lo: 192, hi: 196,
  }));
  const { fit } = cutting({ tile: { corridorWalls: [wall] }, rise: 0 });
  const h = fittedHeight(() => 14, fit, 180);
  close(h(8, 20), 13);
  close(h(11, 20), 16);
  close(h(8, 32), 12);
});

test('visible ground and collision agree where a flat terrace overlaps a measured crest', () => {
  const old = { label: 2, h: 202, polys: [[[[14, 2], [33, 2], [33, 38], [14, 38]]]] };
  const crest = { label: 3, priorityCuts: 1, polys: [
    [[[20, 4], [23.45, 4], [23.45, 36], [20, 36]]],
    [[[26, 4], [29, 4], [29, 36], [26, 36]]],
  ] };
  const wall = [4, 8, 32, 36].map((y, i) => ({ x: 20, y, lo: 194, hi: 200, shelf: i === 0 || i === 3 ? 0 : 1, foot: 2.5 }));
  const banks = { terrace: crest, runs: [wall] };
  const fit = { banks, portals: [], ramps: [] };
  const raw = (_x, _y, side) => side === 1 ? 4 : 22;
  const height = fittedHeight(raw, fit, 180);
  for (const steps of [[old, crest], [crest, old]]) {
    const { at } = stepSides(steps, []);
    assert.equal(at(20.1, 20), 3);
    assert.equal(at(19.9, 20), 2);
    assert.equal(at(27, 20), 2);
    close(height(20.1, 20, at(20.1, 20)), 20);
    close(height(19.9, 20, at(19.9, 20)), 14);
    close(height(19.9, 20, 1), 4);
    close(height(20.1, 4), 22);
    close(height(17.45, 20), 22);
    close(height(23.3, 20), 22);
    const edges = stepEdges(steps, [], height, box, []);
    assert.ok(edges.some(e => e.nx > .95 && e.parapet));
  }
});

test('a free crest end uses the adjacent upper TIN triangle only if it agrees with the survey', () => {
  const wall = [8, 9, 20].map((y, i) => ({ x: 16, y, back: [19.45, y], lo: 190, hi: 193,
    shelf: i ? 1 : 0, foot: 1.2 }));
  const terrace = { label: 4, priorityCuts: 1, polys: [[[[16, 8], [19.45, 8], [19.45, 20], [16, 20]]]] };
  const fit = { banks: { terrace, runs: [wall] }, portals: [], ramps: [] };
  const sample = upper => fittedHeight(x => x > 16.03 ? upper : 10, fit, 180);
  close(sample(12.9)(16, 8, 4), 12.9);
  close(sample(12.9)(16, 8, 0), 10);
  close(sample(17)(16, 8, 4), 10);
  close(sample(17)(16, 9, 4), 13);
});

test('a joined survey ends at the return, whichever way the wall was recorded', () => {
  const wall = [8, 9, 20].map(y => ({ x: 16, y, back: [19.45, y], lo: 190, hi: 193,
    shelf: 1, foot: 2.65, joined: y === 8 }));
  const terrace = { label: 4, priorityCuts: 1, polys: [[[[16, 8], [19.45, 8], [19.45, 20], [16, 20]]]] };
  for (const run of [wall, wall.toReversed()]) {
    const fit = { banks: { terrace, runs: [run] }, portals: [], ramps: [] };
    const sample = fittedHeight(x => x > 17 ? 13 : 10, fit, 180);
    close(sample(18, 7.9), 13);
    close(sample(16.6, 8), 13);
    close(sample(16.6, 8, 0), 10);
    close(sample(16.1, 8.15), 13);
    close(sample(15.9, 8.15), 10);
  }
});

test('a shared oblique return leaves no wedge of the old slope between two quay faces', () => {
  const section = y => ({ x:16, y, back:[19.45, y+.4], lo:190, hi:193,
    shelf:1, foot:2.65, joined:y === 8 });
  const north = [8, 9, 20].map(section), south = [2, 7, 8].map(section);
  const terrace = { label:4, priorityCuts:2, polys:[north, south].map(run =>
    [[[16,run[0].y],run[0].back,run.at(-1).back,[16,run.at(-1).y]]]) };
  for (const runs of [[north,south],[south.toReversed(),north.toReversed()]]) {
    const height = fittedHeight(() => 11.6, { banks:{ terrace,runs }, portals:[], ramps:[] }, 180);
    for (const offset of [-.02,0,.02]) {
      close(height(15.68,8+offset,0),10);
      close(height(16.32,8+offset,4),13);
    }
    // At a fitted-to-fitted join even a high buried terrace belongs
    // below the new face. It isn't the neighbouring wall's upper vertex.
    const buried = fittedHeight(() => 12.95, { banks:{ terrace,runs }, portals:[], ramps:[] }, 180);
    close(buried(16,8,3),10);
    close(buried(16,8,4),13);
    // A joined end without its neighbour is still a hard boundary.
    const single = fittedHeight(() => 11.6, { banks:{ terrace,runs:[north] }, portals:[], ramps:[] }, 180);
    close(single(15.68,7.85,0),11.6);
  }
});

test('a shared end vertex retains both heights of the old continuation', () => {
  const wall = [8, 9, 20].map(y => ({ x: 16, y, back: [19.45, y], lo: 190, hi: 193,
    shelf: 1, foot: 2, joined: y === 8 }));
  const terrace = { label: 4, priorityCuts: 1, polys: [[[[16, 8], [19.45, 8], [19.45, 20], [16, 20]]]] };
  const sample = fittedHeight((x, y, side) => side === 3 ? 12.95 : 10.1,
    { banks: { terrace, runs: [wall] }, portals: [], ramps: [] }, 180);
  close(sample(16, 8, 4), 13);
  close(sample(16, 8, 3), 13);
  close(sample(16, 8, 2), 10);
  close(sample(16, 7.9, 3), 12.95);
});

test('pavement behind a curved abutment keeps its own section through the return', () => {
  const face = [[10, 2], [6, 5], [6, 14], [10, 17], [11, 18]];
  const run = face.map(([x, y]) => ({ x, y, section: true, back: [18, y], lo: 190,
    hi: 193 + .02*y, shelf: y === 18 ? 0 : 1, foot: 3 }));
  const terrace = { label: 4, priorityCuts: 2, polys: [[[...face, [18, 18], [18, 2]]]] };
  for (const wall of [run, run.toReversed()]) {
    const height = fittedHeight(() => 11.6, { banks: { terrace, runs: [wall] }, portals: [], ramps: [] }, 180);
    for (let y = 3; y < 16; y += .1) {
      close(height(12, y), 13 + .02*y);
      close(height(12, y, 4), 13 + .02*y);
    }
    close(height(5, 9), 10);
    close(height(12, 19), 11.6);
  }
});

test('the high end of a wall tapers to its own bank above a widening road', () => {
  const wall = [8, 9, 20].map(y => ({ x: 16, y, back: [19.45, y], lo: 190, hi: 195,
    shelf: y === 8 ? 0 : 1, foot: 1.2 }));
  const terrace = { label: 4, priorityCuts: 1, polys: [[[[16, 8], [19.45, 8], [19.45, 20], [16, 20]]]] };
  const roadGrades = [[0, 3.2, 14, 0, 19000, 0, 14, 16, 19000, 0, 100, 100]];
  const fit = { banks: { terrace, runs: [wall] }, portals: [], ramps: [], roadGrades };
  const sample = fittedHeight(x => x > 16 ? 14.8 : 10, fit, 180);
  assert.ok(sample(16.5, 8.25) >= 14.8);
  close(sample(15.75, 8.25), 10);
  close(sample(16.5, 8.25, 0), 10);
  close(sample(16.5, 9), 15);
});

test('a dry quay walk goes below the bridge and feathers without changing water or other surfaces', () => {
  const raw = (x, y, side) => side === 1 ? 3 : side === 2 ? 11 : 14;
  const fit = { ramps: [], portals: [], surfacePaths: [
    { w: 4, feather: 1, bounds: box, pts: [[5, 15, 187], [12, 15, 187], [34, 15, 187]] },
  ] };
  const height = fittedHeight(raw, fit, 180);
  close(height(12, 15), 7);
  close(height(20, 15, 2), 7);
  close(height(20, 15, 1), 3);
  close(height(20, 15, true), 14);
  close(height(20, 18, 2), 11);
  close(height(20, 16.55, 2), 9);
  close(height(7, 15), 10.5);
  close(height(34, 15), 14);
  const points = quayPoints(fit);
  assert.equal(points.filter(([x]) => x === 12).length, 1);
  assert.ok(points.slice(1).every(([x], i) => x - points[i][0] <= 2));
  assert.ok(quayBoxes(fit).some(([a,b,c,d]) => a < 21 && b < 15 && c > 21 && d > 15));
  assert.deepEqual(quayPoints(), []);
});

test('a surveyed roof stops a wide approach at the headwall and tapers back to the hill', () => {
  const approach = [0, 7, 0, 12, 19000, 0, 10, 12, 19000, 0, 100, 100];
  const roof = { pts: [[12, 12, 198], [24, 12, 198]], headwall: true, feather: 2, w: 18 };
  const { fit } = cutting({ tile: { tunnelRoofs: [roof], roadGrades: [approach] }, rise: 0 });
  const h = fittedHeight(() => 17, fit, 180);
  close(h(11.9, 12), 10);
  close(h(12, 12), 18);
  close(h(12.1, 16), 18);
  close(h(12, 12, true), 17);
  close(h(22, 12), 18);
  close(h(23, 12), 17.5);
  close(h(25, 12), 17);
});

test('only a flush upper corner blends past a tunnel mouth', () => {
  const roof = { pts: [[12, 12, 198], [24, 12, 198]], headwall: true,
    flushSides: [true, false], feather: 2, w: 18 };
  const { fit } = cutting({ tile: { tunnelRoofs: [roof] }, rise: 0 });
  const h = fittedHeight(() => 17, fit, 180);
  close(h(12, 12), 18);
  close(h(12, 5), 17.025);
  close(h(13, 5), 17.5);
  close(h(14, 5), 18);
  close(h(12, 19), 18);
});

test('the open tunnel apron clears plants at the fitted road elevation only', () => {
  for (const dir of [-1, 1]) {
    const cap = { start: [10, 10], end: [10 + 6*dir, 18], half: 3, floor: [20, 19.3] };
    const open = (s, u, z, extra) => tunnelApron([{ ...cap, ...extra }],
      10 + .6*dir*s + .8*u, 10 + .8*s - .6*dir*u, () => z);
    assert.ok(open(-2, 0, 20.14));
    assert.ok(open(9, -2.95, 19.37));
    assert.ok(!open(9, 0, 25));
    assert.ok(!open(2, 0, 16));
    assert.ok(!open(4, 3.01, 19.72));
    assert.ok(!open(11, 0, 19.23));
    assert.ok(!open(-4, 0, 20.28));
    assert.ok(!open(0, 0, 20, { deck: 1 }));
    assert.ok(open(0, 0, 20, { deck: 1, merged: true }));
    assert.ok(!open(0, 0, 14, { deck: 1, merged: true }));
    assert.ok(!open(0, 0, 27, { deck: 1, merged: true }));
    assert.ok(!open(0, 0, 20, { floor: undefined }));
  }
});

test('surveyed guardrails replace parapets without a second run of ironwork', () => {
  const tile = { fences: [{ kind: 'railing', h: 1, quay: true, pts: [[0,.09], [4,.09]] }] };
  const lip = { a: [1,0], b: [2,0], nx: 0, ny: 1, ha: 0, hb: 0, railing: true };
  const mesh = edges => fenceArrays(tile, () => 0, undefined, undefined, edges).railing.position.length;
  assert.ok(mesh([])>0);
  assert.equal(mesh([lip]), mesh([]));
  assert.ok(mesh([{ ...lip, a: [5,0], b: [6,0] }]) > mesh([]));
});

test('a graded footbridge pad lowers only its labelled face and preserves its inland edge', () => {
  const mesh = { box: [100, 200, 130, 230], coords: [5, 5, 0, 5, 10, 5], first: [0, 2, 4, 6],
    side: [2, 1, 2, 1, 2, 1], height: [105, 95, 105, 95, 105, 95], segs: [] };
  const terraces = [{ label: 2, h: 105, pathGrade: [105, 205, 1, 0, 101, 5] }];
  repairWallGaps(mesh, { terraces }, () => 95, 90);
  assert.deepEqual(mesh.height, [101, 95, 105, 95, 101, 95]);
});
