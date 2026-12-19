import { test } from 'node:test';
import assert from 'node:assert/strict';
import { Vector3 } from 'three';
import { wallArrays } from '../src/map/buildings.ts';
import { parapetArrays } from '../src/stepEdges.ts';
import { groundLayers, layerBuffers } from '../src/ground.ts';
import { STONE_REPEAT, STONE_TOP, CAP_START } from '../src/map/wallPanels.ts';

const close = (x, y) => assert.ok(Math.abs(x - y) < 1e-5, `${x} vs ${y}`);

test('stone joints turn with a garden wall and line up across both faces and the coping', () => {
  const { position, uv } = wallArrays({ walls: [{ kind: 'wall', pts: [[0, 0], [3, 0], [3, 4]] }] });
  assert.equal(uv.length, position.length / 3 * 2);
  const u = i => uv[i * 2] * STONE_REPEAT;
  for (const i of [1, 6, 13, 18, 25, 30]) close(u(i), 3);
  close(u(19), 7);
  close(uv[5], STONE_TOP);
  close(uv[25], CAP_START);
  const tall = wallArrays({ walls: [{ kind: 'city_wall', pts: [[0, 0], [3, 0]] }] });
  close((STONE_TOP - tall.uv[1]) / (STONE_TOP - uv[1]), 5.1 / 2.7);
});

test('parapets face out whichever way the survey runs, including their end caps', () => {
  for (const ny of [1, -1]) {
    const edges = [0, 1, 4].map(x => ({
      a: [x, 0], b: [x+1, 0], nx: 0, ny, ha: 2+x*.1, hb: 2+(x+1)*.1,
      first: x !== 1, last: x !== 0, parapet: true,
    }));
    const { position, normal, uv } = parapetArrays(edges);
    const p = i => new Vector3().fromArray(position, i);
    for (let i = 0; i < position.length; i += 9) {
      const n = p(i+3).sub(p(i)).cross(p(i+6).sub(p(i)));
      assert.ok(n.dot(new Vector3().fromArray(normal, i)) > 0);
    }
    // Four quads per piece on the first run, then a fresh run after a gap.
    for (const i of [0, 24, 48]) {
      const u = Math.min(uv[2*i], uv[2*i+2]);
      close(u * STONE_REPEAT, i === 24 ? 1 : 0);
    }
  }
});

test('retaining wall joints stay level on a grade and continuous through cuts and bends', () => {
  const ring = [[2, 1], [6, 1], [6, 7], [2, 7]];
  const steps = [{ label: 2, polys: [[ring]] }];
  const ground = groundLayers({ areas: {}, roads: {}, rails: [] }, {
    box: [0, 0, 8, 8], steps, height: (x, y, side) => x*.2 + (side === 2 ? 5 : 0),
  });
  const { geometry: g } = ground.layers.find(l => l.wall);
  assert.ok(layerBuffers(ground).includes(g.uv.buffer));
  assert.equal(g.uv.length, g.position.length / 3 * 2);
  assert.ok(g.uv.length > 32);
  for (let i = 0; i < g.position.length; i += 3) {
    const [x, h, z] = g.position.subarray(i, i+3);
    const along = z === -1 ? x-2 : x === 6 ? 4-z-1 : z === -7 ? 10+6-x : 14+7+z;
    const s = 6*g.uv[2*i/3];
    if (s !== 0 || along !== 0) close(s, along === 0 ? 20 : along);
    close(4.5*g.uv[2*i/3+1], h);
  }
});

test('the inner parapet face reaches a descending bank without lowering the coping', () => {
  const edge = { a: [0,0], b: [2,0], nx: 0, ny: 1, ha: 6, hb: 6, first: true, last: true, parapet: true };
  const { position } = parapetArrays([edge], (x,y) => 6-4*y);
  const inner = [], outer = [];
  for (let i=0; i<position.length; i+=3)
    (position[i+2] === 0 ? outer : inner).push(position[i+1]);
  close(Math.min(...inner), 4.3);
  close(Math.min(...outer), 5.9);
  close(Math.max(...inner), 6.9);
  close(Math.max(...outer), 6.9);
});
