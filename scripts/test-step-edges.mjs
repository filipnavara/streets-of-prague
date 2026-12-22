// The edges at the tops of steps (src/stepEdges.ts), on a made-up tile: no browser or map needed.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { stepEdges, stampEdges, parapetArrays, separateWalls, EDGE_DROP } from '../src/stepEdges.ts';
import { bridgeApproaches } from '../src/roadLevels.ts';

// A terrace (label 2) over the west half of a 100 m tile, `drop` m below the rest.
const box = [0, 0, 100, 100];
const terrace = [{ label: 2, polys: [[[[0, 0], [50, 0], [50, 100], [0, 100]]]] }];
const height = (drop) => (x, y, side) => (side === 2 ? 0 : typeof drop === 'function' ? drop(y) : drop);
const metres = (edges) => edges.reduce((a, e) => a + Math.hypot(e.b[0] - e.a[0], e.b[1] - e.a[1]), 0);

test('a step of 3 m is an edge all along, facing the higher ground', () => {
  const edges = stepEdges(terrace, [], height(3), box, []);
  assert.ok(Math.abs(metres(edges) - 100) < 1e-6, `${metres(edges)} m`);
  for (const e of edges) { assert.equal(e.nx, 1); assert.equal(e.ha, 3); assert.equal(e.drop, 3); assert.ok(e.parapet); }
  assert.ok(edges[0].first && edges.at(-1).last && !edges[1].first);
});

test('a surveyed headwall uses a precise terminal band only above the lining', () => {
  const cap = {level: -1, start: [50,0], end: [50,12], half: 3, floor: [0,0], crest: [6,7,8]};
  const edges = (top, c) => stepEdges(terrace, [], height(top), box, [], null, [], [c]);
  const wall = edges(8, cap);
  assert.equal(wall[0].measured, true);
  assert.equal(wall.filter(e => e.measured).length, 1);
  assert.ok(!edges(8, {...cap, crest: undefined})[0].measured);
  assert.ok(!edges(8, {...cap, start: [65,0], end:[65,12]})[0].measured);
  assert.ok(!edges(3, cap)[0].measured);
});

test('a measured wall reaches a shallow tile crossing without closing the tile edge', () => {
  const end = [100, 50], approach = [99.966, 50.13];
  const crest = [{ label: 2, priorityCuts: 1, polys: [[[end, approach, [90, 90], [100, 90]]]] }];
  const edges = stepEdges(crest, [], height(3), box, []);
  assert.ok(edges.some(e => e.a[0] === 100 && e.a[1] === 50 && e.b[0] === approach[0]));
  assert.ok(!edges.some(e => e.a[0] === 100 && e.b[0] === 100));
});

test('an edge two terraces share (a wall\'s foot and its top) counts once', () => {
  const both = [...terrace, { label: 3, polys: [[[[50, 0], [80, 0], [80, 100], [50, 100]]]] }];
  const H = (x, y, side) => (side === 2 ? 0 : 3);
  const edges = stepEdges(both, [], H, box, []);
  assert.ok(Math.abs(metres(edges) - 100) < 1e-6, `${metres(edges)} m`);
});

test('a low step is none, and a ramp is open where it is low', () => {
  assert.equal(stepEdges(terrace, [], height(EDGE_DROP - 0.1), box, []).length, 0);
  const edges = stepEdges(terrace, [], height((y) => y * 0.05), box, []); // 0 m at the south end, 5 m at the north
  assert.ok(edges.every((e) => (e.a[1] + e.b[1]) / 2 > EDGE_DROP / 0.05 - 1));
  assert.ok(Math.abs(metres(edges) - (100 - EDGE_DROP / 0.05)) < 1.5, `${metres(edges)} m`);
});

test('a surveyed crest replaces coincident terrace faces even within a shared bank label', () => {
  const strip = (x, y, z) => [[[50, y], [x, y], [x, z], [50, z]]];
  const steps = [
    { label: 2, polys: [strip(48, 10, 90)] },
    { label: 3, polys: [strip(55, 10, 90)] },
    { label: 4, polys: [strip(54, 25, 75), strip(58, 25, 75)], priorityCuts: 1 },
  ];
  const edges = stepEdges(steps, [], (x, y, side) => side === 2 ? 0 : 3, box, [])
    .filter(e => e.a[0] === 50 && e.b[0] === 50);
  assert.equal(metres(edges), 80);
  assert.equal(metres(edges.filter(e => e.measured)), 50);
});

test('a way across the step opens it over its width; one along it does not', () => {
  const across = stepEdges(terrace, [], height(3), box, [{ pts: [[30, 40], [70, 40]], half: 3 }]);
  assert.ok(across.every((e) => Math.abs((e.a[1] + e.b[1]) / 2 - 40) >= 3));
  assert.ok(Math.abs(metres(across) - 93) <= 1.01, `${metres(across)} m`);
  const along = stepEdges(terrace, [], height(3), box, [{ pts: [[49, 0], [51, 100]], half: 3 }]);
  assert.ok(Math.abs(metres(along) - 100) < 1e-6);
});

test('a quay low above the water has no parapet, and a bank below the water no edge', () => {
  const water = [[[[0, 0], [50, 0], [50, 100], [0, 100]]]];
  const H = (up) => (x, y, side) => (side === true || side === 1 ? 0 : up);
  const low = stepEdges([], water, H(1.5), box, []);
  assert.ok(low.length && low.every((e) => e.wet && !e.parapet));
  assert.ok(stepEdges([], water, H(4), box, []).every((e) => e.parapet));
  assert.equal(stepEdges([], water, H(-2), box, []).length, 0);
});

test('the edge is solid in the grid on the higher side, and parapets have geometry', () => {
  const edges = stepEdges(terrace, [], height(3), box, [{ pts: [[30, 40], [70, 40]], half: 3 }]);
  const w = 200, h = 200, cells = new Uint8Array(w * h);
  stampEdges(edges, cells, w, h, (x, y) => [x * 2, (100 - y) * 2]);
  const at = (x, y) => cells[Math.floor((100 - y) * 2) * w + Math.floor(x * 2)];
  assert.equal(at(50.2, 80), 255);
  assert.equal(at(50.2, 40), 0);
  assert.equal(at(52, 80), 0);
  assert.equal(at(48, 80), 0);
  const p = parapetArrays(edges);
  assert.ok(p.position.length > 0 && p.position.length === p.normal.length && p.position.every(Number.isFinite));
});

// A bridge can open a pad at its raised stretch's ends, including where a raw edge
// continues onto ground. Its overhead middle must leave the wall below intact.
test('bridge approaches open pads at level transitions, not below the middle of a deck', () => {
  const edge = { bridge: true, pts: [[10, 40], [90, 40]], levels: [[0, 0], [40, 1], [70, 0]] };
  const ways = bridgeApproaches(edge).map((pts) => ({ pts, half: 3 }));
  const approach = stepEdges(terrace, [], height(3), box, ways);
  assert.ok(approach.every((e) => Math.abs((e.a[1] + e.b[1]) / 2 - 40) >= 3));
  assert.ok(metres(approach) < 95);
  const middle = { bridge: true, pts: [[10, 40], [90, 40]], level: 1 };
  const below = stepEdges(terrace, [], height(3), box, bridgeApproaches(middle).map((pts) => ({ pts, half: 3 })));
  assert.equal(metres(below), 100);
  assert.deepEqual(bridgeApproaches({ ...edge, bridge: false }), []);
  assert.deepEqual(bridgeApproaches({ bridge: true, pts: edge.pts, level: 0 }), []);
});

test('overlapping terrace outlines still supply one face on the visible edge', () => {
  const lower = { label: 3, polys: [[[[49.996, 0], [100, 0], [100, 100], [49.996, 100]]]] };
  for (const steps of [[...terrace, lower], [lower, ...terrace]]) {
    const faces = stepEdges(steps, [], height(6), box, []);
    assert.ok(Math.abs(metres(faces) - 100) < 1e-6);
    assert.ok(faces.every(e => e.drop === 6));
  }
});

test('an abrupt wall return cannot carry a parapet down through a stair opening', () => {
  const stairs = [{ x: 49, y: 50, dx: 1, dy: 0, half: 3, floor: 0 }];
  const profile = height(y => Math.abs(y-50) < 1 ? 0 : 8);
  const runs = openings => stepEdges(terrace, [], profile, box, [], null, openings);
  const hanging = e => Math.min(e.ha, e.hb) === 0;
  assert.ok(runs([]).some(hanging));
  const clear = runs(stairs);
  assert.ok(!clear.some(hanging));
  assert.ok(clear.some(e => e.parapet && e.ha === 8 && Math.abs(e.a[1]-50) < 3));
});

test('a parapet ends at a tram opening but stays above it and beside the tracks', () => {
  const mouth = { start:[52,50], end:[58,50], half:4, floor:[0,0], level:-1, tram:true };
  const profile = height(y => Math.abs(y-50) < 1 ? 0 : 6);
  const runs = cap => stepEdges(terrace, [], profile, box, [], null, [], [cap]);
  const hanging = e => Math.min(e.ha, e.hb) === 0;
  const clear = runs(mouth);
  assert.ok(!clear.some(hanging));
  assert.ok(clear.some(e => e.parapet && e.ha === 6 && Math.abs(e.a[1]-50) < 3));
  assert.ok(runs({...mouth, end:[52,56]}).some(hanging));
  assert.ok(runs({...mouth, floor:[-8,-8]}).some(hanging));
  assert.ok(runs({...mouth, floor:[7,7]}).some(hanging));
});

test('a return between merging lanes cannot carry a parapet through their shared opening', () => {
  const mouth = { start:[52,44], end:[52,56], half:4, floor:[0,0], level:-1, deck:1, merged:true };
  const blocks = (cap, drop=3) => stepEdges(terrace, [], height(drop), box, [], null, [], [cap])
    .some(e => e.parapet && Math.abs(e.a[1]-50) < 2);
  assert.ok(!blocks(mouth));
  assert.ok(blocks({...mouth, merged:false}));
  assert.ok(blocks({...mouth, half:2.2}));
  assert.ok(blocks(mouth, 8));
});

test('surveyed parapets block every cell traversed by the face and leave the pavement free', () => {
  const size = 68;
  for (const angle of [0, .35, .63, Math.PI/4, Math.PI/2, 2.64]) {
    const cells = new Uint8Array(size * size);
    const px = (x, y) => [2*x, size-2*y];
    const cell = (x, y) => {
      const [i, j] = px(x, y).map(Math.floor);
      return cells[j * size + i];
    };
    const dx = Math.cos(angle), dy = Math.sin(angle);
    const p = (t, d) => [17 + dx*t - dy*d, 17 + dy*t + dx*d];
    const edge = { a:p(-10, 0), b:p(10, 0), nx:-dy, ny:dx, measured:true };
    stampEdges([edge], cells, size, size, px);
    for (let i=-1000; i<=1000; i++) {
      assert.equal(cell(...p(i/100, 0)), 255);
      for (const d of [-1.05, 1.05]) {
        const [x,y] = p(i/100, d);
        for (const [u,v] of [[.3,0],[-.3,0],[0,.3],[0,-.3]]) assert.equal(cell(x+u, y+v), 0);
      }
    }
  }
});

test('ironwork follows the measured lip without a second solid parapet or a gap beside a pier', () => {
  const edge = { ...terrace[0], priorityCuts: 1, guards: [
    [[50.08, 10], [50.08, 30]], [[50.08, 32], [50.08, 70]],
    [[49, 80.5], [52, 80.5]], [[50.6, 90], [50.6, 99]],
  ] };
  const walls = stepEdges([edge], [], height(3), box, []);
  const guarded = walls.filter(e => e.railing);
  assert.equal(metres(guarded), 58);
  assert.ok(guarded.every(e => e.measured));
  assert.equal(parapetArrays(guarded).position.length, 0);
  assert.equal(metres(walls.filter(e => !e.railing)), 42);
  assert.ok(walls.some(e => !e.railing && e.a[1] === 31));
});

test('a complete abutment still blocks the edge without a free-standing parapet', () => {
  const support = { ...terrace[0], priorityCuts: 1, abutments: terrace[0].polys };
  const walls = stepEdges(structuredClone([support]), [], height(4), box, []);
  assert.equal(metres(walls), 100);
  assert.ok(walls.every(e => e.measured && !e.parapet));
  assert.equal(parapetArrays(walls).position.length, 0);
  const cells = new Uint8Array(200 * 200);
  stampEdges(walls, cells, 200, 200, (x, y) => [x * 2, y * 2], new Map());
  assert.ok(cells[100 * 200 + 100]);
});

test('a confirmed old crest keeps the measured collision width without changing the step', () => {
  const mask = [[[[49.85, 20], [50.15, 20], [50.15, 40], [49.85, 40]]]];
  const marked = [{ ...terrace[0], quayCrests: mask }];
  const original = stepEdges(terrace, [], height(3), box, []);
  const edges = stepEdges(marked, [], height(3), box, []);
  assert.equal(metres(edges.filter(e => e.measured)), 20);
  assert.equal(metres(edges), metres(original));
  assert.deepEqual(parapetArrays(edges).position, parapetArrays(original).position);
  const cells = new Uint8Array(200 * 200);
  stampEdges(edges, cells, 200, 200, (x, y) => [2*x, 2*y]);
  assert.equal(cells[60*200 + 100], 255);
  assert.equal(cells[60*200 + 101], 0);
});

test('a surveyed cutting leaves a walk open beside the wall without narrowing the parapet', () => {
  const original = stepEdges(terrace, [], height(3), box, []);
  const edges = stepEdges([{ ...terrace[0], surveyedCut:true }], [], height(3), box, []);
  assert.equal(metres(edges.filter(e => e.measured)), 100);
  assert.deepEqual(parapetArrays(edges).position, parapetArrays(original).position);
  const cells = new Uint8Array(200 * 200);
  stampEdges(edges, cells, 200, 200, (x, y) => [2*x, 2*y]);
  for (let j = 0; j < 200; j++) {
    assert.equal(cells[j*200+100], 255);
    assert.equal(cells[j*200+101], 0);
  }
});

test('a measured railing replaces both surveyed coping lines in the collision grid', () => {
  const edges = Array.from({length: 8}, (_, x) => ({
    a:[x,0], b:[x+1,0], nx:0, ny:1, drop:2.8, measured:true, parapet:true, railing:true,
  }));
  const wall = y => ({kind:'wall', h:1, pts:[[0,y],[8,y]]});
  const turn = {kind:'wall', h:1, pts:[[4,0],[4,2]]};
  const high = {...wall(.4), h:4};
  assert.deepEqual(separateWalls([wall(-.5), wall(.55), wall(2), turn, high], edges),
    [wall(2), turn, high]);
});

test('a fitted opening clears a surveyed coping across the lanes and keeps its side walls', () => {
  for (const sign of [-1, 1]) {
    const cap = {start:[2,0], end:[2+sign*12,0], level:-2, half:4.5};
    const x = 2-sign*1.25;
    const side = {kind:'wall', h:2, pts:[[-7,-6],[x,-6]]};
    const across = {kind:'wall', h:2, pts:[[x,-6],[x,6]]};
    const remote = { ...across, pts:[[7,-6],[7,6]] };
    const high = { ...across, h:4 };
    assert.deepEqual(separateWalls([side, across, remote, high], [], [], [cap]),
      [side, {...across, pts:[[x,-6],[x,-5]]}, {...across, pts:[[x,5],[x,6]]}, remote, high]);
  }
});

test('a measured railing blocks every intersected cell but leaves the upper walk open', () => {
  const px = (x, y) => [x * 2, y * 2];
  const cells = new Uint8Array(400);
  const a = [1.01, 2.45], b = [8.98, 3.34];
  stampEdges([{ a, b, measured:true, railing:true }], cells, 20, 20, px);
  for (let i=0; i<=1000; i++) {
    const t = i/1000;
    const [u,v] = px(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t);
    assert.equal(cells[Math.floor(v)*20+Math.floor(u)], 255);
  }
  assert.equal(cells[4*20+1], 0);
  assert.equal(cells[4*20+2], 255);
  assert.equal(cells[6*20+18], 0);
});

test('surveyed wall collision follows the uphill side through corners and preserves other obstacles', async () => {
  const { Grid } = await import('../src/map/geo.ts');
  const geo = { W: 10, H: 10, ox: 0, oy: 0 };
  const make = reverse => {
    const grid = new Grid(geo, 2, null, new Uint8Array(20 * 20));
    const edges = [
      { a:[1, 4.31], b:[4.21, 4.31], nx:0, ny:1, measured:true },
      { a:[4.21, 4.31], b:[4.21, 9], nx:-1, ny:0, measured:true },
      { a:[6, 8], b:[9, 5], nx:Math.SQRT1_2, ny:Math.SQRT1_2, measured:true },
    ];
    grid.cells[grid.indexAt(2.1, 4.2)] = 255;
    grid.wallCells = new Map();
    stampEdges(reverse ? edges.map(e => ({ ...e, a:e.b, b:e.a })).reverse() : edges,
      grid.cells, 20, 20, (x, y) => [2*x, 20-2*y], grid.wallCells);
    return grid;
  };
  for (const grid of [make(false), make(true)]) {
    // All three share the same half-metre cell, including the low pavement.
    assert.equal(grid.at(4.21, 4.31), 255);
    assert.equal(grid.at(4.15, 4.43), 255);
    assert.equal(grid.at(4.27, 4.20), 0);
    assert.equal(grid.at(2.1, 4.05), 255);
    for (let i=0; i<=100; ++i) {
      const t = 3*i/100;
      assert.equal(grid.at(6+t, 8-t), 255);
      assert.equal(grid.at(6+t+.25, 8-t+.25), 255);
      assert.equal(grid.at(6+t-.08, 8-t-.08), 0);
    }
    const at = grid.indexAt(4.27, 4.20), before = grid.cells[at];
    grid.cells[at] = 255;
    assert.equal(grid.at(4.27, 4.20), 255);
    grid.cells[at] = before;
    assert.equal(grid.at(4.27, 4.20), 0);
  }
});
