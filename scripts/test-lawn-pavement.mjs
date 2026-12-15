import test from 'node:test';
import assert from 'node:assert/strict';
import { lawnSections, clearLawnKerb } from '../src/map/lawnPavement.ts';
import { withRoadSections } from '../src/road-grade.ts';

const strip = (a, b) => [
  [
    [
      [5, a],
      [55, a],
      [55, b],
      [5, b],
    ],
  ],
];
const tile = {
  box: [0, 0, 60, 60],
  roads: { road: strip(10, 20), pavement: strip(20, 24) },
  areas: { verge: strip(24, 40) },
  buildings: [],
  walls: [],
  trees: [
    [30, 24, 0, 15, 9],
    [32, 22],
    [28, 24, 3],
    [26, 26],
  ],
};
const hill = (x, y) => 70 + 0.05 * x + Math.max(0, y - 20) * 0.15;

test('lawn slope starts behind the paving while the street keeps its grade', () => {
  const sections = lawnSections(tile, tile.box, hill, 180);
  const height = withRoadSections(hill, sections, tile.box, 180);
  for (const x of [18, 25, 35]) {
    assert.equal(height(x, 19), hill(x, 19));
    assert.equal(height(x, 27), hill(x, 27));
    assert.equal(height(x, 24, 1), hill(x, 24));
    for (const d of [1, 2, 3, 4]) assert.ok(Math.abs(height(x, 20 + d) - hill(x, 20) - 0.015 * d) < 0.001);
  }
  assert.deepEqual(lawnSections({ ...tile, areas: {} }, tile.box, hill, 180), []);
  assert.deepEqual(lawnSections({ ...tile, terraces: [{ polys: strip(23, 27) }] }, tile.box, hill, 180), []);
  assert.deepEqual(
    lawnSections(tile, tile.box, (x, y) => (y > 22 ? 3 : 0), 180),
    [],
  );
});

test('set back only a kerb-straddling trunk with open grass behind it', () => {
  const sections = lawnSections(tile, tile.box, () => 0, 180);
  const moved = clearLawnKerb(tile, sections);
  assert.ok(moved[0][1] > 24.9 && moved[0][1] < 25.2);
  assert.equal(tile.trees[0][1], 24);
  assert.deepEqual(moved.slice(1), tile.trees.slice(1));
  assert.deepEqual(
    clearLawnKerb(
      {
        ...tile,
        walls: [
          {
            pts: [
              [20, 25],
              [40, 25],
            ],
          },
        ],
      },
      sections,
    ),
    tile.trees,
  );
});
