// The edges at the tops of steps (src/stepEdges.ts), on a made-up tile: no browser or map needed.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { stepEdges, stampEdges, parapetArrays, EDGE_DROP } from '../src/stepEdges.ts';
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
