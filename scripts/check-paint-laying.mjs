#!/usr/bin/env node
// Check that road paint on setts takes the setts' laying, piece by piece, and quickly: a
// tile's worth of crossings over a large field of setts (paintLaying in src/ground.ts once
// rebuilt its grid over every setts triangle for each piece of paint, slowing tile builds).
import assert from 'node:assert/strict';
import { paintLaying } from '../src/ground.ts';
import { PAINT_ON_SETTS } from '../src/laying.ts';

// A field of setts, 1 m triangles over 200 × 200 m, laid at `lay` (the west half) and
// `lay2` (the east half), in the ground's (x, y, z).
function field(x0, x1, z0, z1, lay, lay2 = lay) {
  const position = [], index = [], lays = [];
  for (let x = x0; x <= x1; x++) for (let z = z0; z <= z1; z++) { position.push(x, 0, z); lays.push(x < (x0 + x1) / 2 ? lay : lay2); }
  const nz = z1 - z0 + 1;
  for (let i = 0; i < x1 - x0; i++) for (let k = 0; k < z1 - z0; k++) {
    const a = i * nz + k, b = a + nz;
    index.push(a, b, a + 1, a + 1, b, b + 1);
  }
  return { position: new Float32Array(position), index: new Uint32Array(index), lay: new Float32Array(lays) };
}
// Pieces of paint: each a 0.5 × 3 m stripe (two triangles) with its south-west corner at (x, z).
function stripes(corners) {
  const position = [], index = [];
  for (const [x, z] of corners) {
    const v = position.length / 3;
    position.push(x, 0, z, x + .5, 0, z, x + .5, 0, z + 3, x, 0, z + 3);
    index.push(v, v + 1, v + 2, v, v + 2, v + 3);
  }
  return { position: new Float32Array(position), index };
}
const setts = [field(-100, 100, -100, 100, .3, .9)];

// One stripe on each half, one off the setts: the laying under each, and 0 off them.
{
  const { position, index } = stripes([[-50.2, 10.3], [50.2, 10.3], [150, 10]]);
  const out = paintLaying(position, index, setts);
  for (let v = 0; v < 4; v++) assert.ok(Math.abs(out[v] - (.3 + PAINT_ON_SETTS)) < 1e-5, `west stripe on the west laying (${out[v]})`);
  for (let v = 4; v < 8; v++) assert.ok(Math.abs(out[v] - (.9 + PAINT_ON_SETTS)) < 1e-5, `east stripe on the east laying (${out[v]})`);
  for (let v = 8; v < 12; v++) assert.equal(out[v], 0, 'off the setts');
}
// A stripe across the seam between the two layings takes one throughout (the one under
// its middle), not a blend of the two.
{
  const { position, index } = stripes([[-.1, 0]]);
  const out = paintLaying(position, index, setts);
  assert.ok(out.every((l) => l === out[0]) && out[0] > PAINT_ON_SETTS, `one laying across the seam (${[...out]})`);
}
// A tile's worth of crossings: 600 stripes over the field's 80,000 triangles.
{
  const corners = [];
  for (let i = 0; i < 600; i++) corners.push([-95 + (i % 30) * 6.3, -95 + Math.floor(i / 30) * 9.1]);
  const { position, index } = stripes(corners);
  const t0 = performance.now();
  const out = paintLaying(position, index, setts);
  const ms = performance.now() - t0;
  assert.ok(out.every((l) => l > PAINT_ON_SETTS), 'every stripe on setts');
  assert.ok(ms < 500, `600 pieces of paint laid in ${ms.toFixed(0)} ms (one grid over the setts, not one per piece)`);
  console.log(`paint laying: ok (600 pieces over 80,000 triangles in ${ms.toFixed(0)} ms)`);
}
