#!/usr/bin/env node
// Check that setts, mosaic, slabs and concrete are laid along the edges of what they cover.
import assert from 'node:assert/strict';
import { layAlongStreets, layingAngles, layMosaic } from '../src/laying.ts';
import { groundLayers, layerBuffers } from '../src/ground.ts';

const deg = (a) => (a * 180) / Math.PI;
// Same laying (mod 180°: a row of stones has no front).
const near = (a, b, tol = 1.01) => { const d = Math.abs(((deg(a - b) % 180) + 270) % 180 - 90); return d <= tol; };
// A polygon as a mesh: fan-triangulated, in the ground's (x, 0, -y).
function mesh(polys) {
  const pos = [], idx = [];
  for (const ring of polys) {
    const base = pos.length / 3;
    for (const [x, y] of ring) pos.push(x, 0, -y);
    for (let i = 1; i < ring.length - 1; i++) idx.push(base, base + i, base + i + 1);
  }
  return { position: new Float32Array(pos), index: new Uint32Array(idx) };
}
const turn = (ring, a, [cx, cy] = [0, 0]) => ring.map(([x, y]) => [cx + x * Math.cos(a) - y * Math.sin(a), cy + x * Math.sin(a) + y * Math.cos(a)]);

// A pavement 40 m long and 3 m wide, turned 27°: laid along its length.
const strip = [[0, 0], [40, 0], [40, 3], [0, 3]];
for (const a of [0, 0.47, 1.2, -0.9, 2.6]) {
  const { position, index } = mesh([turn(strip, a, [500, -300])]);
  const lay = layingAngles(position, index);
  assert.ok(lay.every((v) => v === lay[0]), 'one direction over a piece');
  assert.ok(near(lay[0], a), `strip at ${deg(a).toFixed(0)}° laid at ${deg(lay[0]).toFixed(1)}°`);
}

// An L round a block corner: its two arms agree on the grid.
const ell = [[0, 0], [30, 0], [30, 3], [3, 3], [3, 25], [0, 25]];
{
  const a = 0.3, { position, index } = mesh([turn(ell, a)]);
  const lay = layingAngles(position, index);
  assert.ok(near(lay[0], a) || near(lay[0], a + Math.PI / 2), 'an L keeps its arms square to the grid');
}

// Two pieces, each its own way; and the tile's edge, which cut the first, doesn't count.
{
  const box = [0, 0, 100, 100];
  // A street at 20° cut off by the tile's left edge (x = 0): the cut is a long side at 90°.
  const cut = [[0, 10], [60, 10 + 60 * Math.tan(0.35)], [60, 13 + 60 * Math.tan(0.35)], [0, 13]];
  const other = turn([[0, 0], [12, 0], [12, 2], [0, 2]], -0.6, [70, 70]);
  const { position, index } = mesh([cut, other]);
  const lay = layingAngles(position, index, box);
  assert.ok(near(lay[0], 0.35, 2), `the cut street keeps its own direction (${deg(lay[0]).toFixed(1)}°)`);
  assert.ok(near(lay[lay.length - 1], -0.6), 'the second piece is laid its own way');
}

// On the ground: every laid layer carries its direction, and the worker hands it over.
{
  const poly = [[turn([[0, 0], [60, 0], [60, 4], [0, 4]], 0.5, [20, 10])]];
  const result = groundLayers({ areas: { square: poly, square_setts: poly }, roads: { pavement: poly, sett: poly }, rails: [] }, { box: [0, 0, 100, 100] });
  const laid = result.layers.filter((l) => ['setts', 'slabs', 'pavement'].includes(l.pattern));
  assert.equal(laid.length, 4);
  const buffers = layerBuffers(result);
  // The street's setts (drawn after the square's) have their rows across it.
  const street = laid.filter((l) => l.pattern === 'setts').sort((a, b) => b.order - a.order)[0];
  for (const l of laid) {
    assert.equal(l.geometry.lay.length, l.geometry.position.length / 3);
    const want = l === street ? 0.5 + Math.PI / 2 : 0.5;
    assert.ok(l.geometry.lay.every((v) => near(v, want)), `${l.pattern} laid ${l === street ? 'across' : 'along'} its long side`);
    assert.ok(buffers.includes(l.geometry.lay.buffer));
  }
  assert.ok(result.layers.filter((l) => l.pattern === 'asphalt' || l.pattern === 'flat').every((l) => !l.geometry.lay), 'only laid surfaces carry it');
}
// A tapering pavement. The street side is a single straight kerb even
// when the terrain builder has cut it into metre pieces.
{
  const outline = [[10,10],[30,11],[30,14.4],[10,14],[10,10]];
  const kerb = Array.from({ length: 21 }, (_,i) => [10+i,10+i*.05]);
  const g = mesh([outline.slice(0,-1)]);
  g.normal = new Float32Array(g.position.length);
  layMosaic(g, [outline], [kerb.reverse()], [0,0,50,50]);
  assert.ok(g.lay.every(a => near(a, Math.atan(.05), .13)), 'kerb wins over the opposite edge');
}

// A bend shares two corners. The stone grid must turn without interpolating
// an angle across the join, and the extra corners must retain the same normals.
{
  const g = mesh([[[10,10],[22,10],[22,13],[10,13],[32,15],[32,18]]]);
  g.index = new Uint32Array([0,1,2, 0,2,3, 1,4,5, 1,5,2]);
  g.normal = g.position.map((_,i) => i%3 === 1 ? 1 : 0);
  const old = g.index.map(i => i);
  const pos = g.position;
  layMosaic(g, [[[10,10],[22,10],[32,15]], [[10,13],[22,13],[32,18]]], [], [0,0,50,50]);
  assert.equal(g.lay.length, 8);
  g.index.forEach((v,i) => {
    assert.equal(g.lay[v], g.lay[g.index[i-i%3]]);
    assert.ok(near(g.lay[v], i < 6 ? 0 : Math.atan(.5), .13));
    assert.deepEqual(g.position.slice(v*3,v*3+3), pos.slice(old[i]*3,old[i]*3+3));
    assert.equal(g.normal[v*3+1], 1);
  });
}
// Two streets crossing at 70° in one surface of setts: each arm is laid square to its own
// street (rows across it), not to a direction between them; and a curve drawn in short pieces turns at few seams.
{
  const A = 0.4, B = 0.4 + 70 * Math.PI / 180, c = [200, 200];
  const arm = (a) => turn([[-60, -5], [60, -5], [60, 5], [-60, 5]], a, c);
  // One piece: the cross as a grid of small triangles, kept where an arm covers them.
  const inside = (ring, x, y) => { let k = false; for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) { const [xi, yi] = ring[i], [xj, yj] = ring[j]; if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) k = !k; } return k; };
  const pos = [], idx = [], at = new Map();
  const corner = (i, j) => { const k = i * 1000 + j; if (!at.has(k)) { at.set(k, pos.length / 3); pos.push(140 + i * 2, 0, -(140 + j * 2)); } return at.get(k); };
  for (let i = 0; i < 60; i++) for (let j = 0; j < 60; j++) {
    const x = 141 + i * 2, y = 141 + j * 2;
    if (!inside(arm(A), x, y) && !inside(arm(B), x, y)) continue;
    idx.push(corner(i, j), corner(i + 1, j), corner(i + 1, j + 1), corner(i, j), corner(i + 1, j + 1), corner(i, j + 1));
  }
  const g = { position: new Float32Array(pos), normal: new Float32Array(pos.length), index: new Uint32Array(idx) };
  const line = (a) => [-1, 1].map((s) => [c[0] + s * 60 * Math.cos(a), c[1] + s * 60 * Math.sin(a)]);
  layAlongStreets(g, [line(A), line(B)], [0, 0, 400, 400]);
  for (const [a, other] of [[A, B], [B, A]]) {
    // 25 m out along each arm, both sides of its middle.
    for (const side of [-3, 3]) {
      const x = c[0] + 25 * Math.cos(a) - side * Math.sin(a), y = c[1] + 25 * Math.sin(a) + side * Math.cos(a);
      let t = -1;
      for (let k = 0; k < g.index.length; k += 3) {
        const v = g.index[k] * 3;
        if (Math.hypot(g.position[v] - x, -g.position[v + 2] - y) < 2.2) { t = k; break; }
      }
      assert.ok(t >= 0);
      const lay = g.lay[g.index[t]];
      // Rows across the street: a quarter turn from it.
      assert.ok(near(lay, a + Math.PI / 2) && !near(lay, other + Math.PI / 2, 5), `arm at ${deg(a).toFixed(0)}° laid at ${deg(lay).toFixed(1)}°`);
    }
  }
  // A quarter circle of 60 m radius drawn every metre: a few dozen runs, not a hundred.
  const arc = Array.from({ length: 95 }, (_, i) => [60 * Math.cos(i / 60), 60 * Math.sin(i / 60)]);
  const seen = new Set();
  for (let i = 0; i < 94; i++) {
    const m = mesh([[arc[i], arc[i + 1], [arc[i][0] * .9, arc[i][1] * .9]]]);
    m.normal = new Float32Array(9);
    layAlongStreets(m, [arc]);
    seen.add(m.lay[0]);
  }
  assert.ok(seen.size < 30, `a gentle curve turns at ${seen.size} seams`);
}
console.log('Laying: strips, corners, tile cuts, ground layers, kerbs, bends and streets passed');
