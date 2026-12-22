import assert from 'node:assert/strict';
import { test } from 'node:test';
import { shelterGlass } from '../src/shelterGlass.ts';

test('a surface shelter survives traffic underneath, but breaks at the tunnel mouth', () => {
  const tile = 'test', cells = new Uint8Array([255]);
  const stop = { shelter: 1, kind: 'roof', h: 3, rings: [[[-2, -1], [2, -1], [2, 1], [-2, 1]]] };
  const grid = { indexAt: () => 0, cells };
  const car = { spec: { L: 4, W: 2 }, level: -1, x: 0, y: -1.9, h: 0, vx: 0, vy: 10, gz: 42, knock() {} };
  shelterGlass.addTile(tile, { buildings: [stop] }, grid, () => 50);
  try {
    shelterGlass.collide(car);
    assert.equal(shelterGlass.near(0, 0, 5)[0].broken, false);
    assert.equal(cells[0], 255);
    car.gz = 49.8;
    shelterGlass.collide(car);
    assert.equal(shelterGlass.near(0, 0, 5)[0].broken, true);
    assert.equal(cells[0], 0);
  } finally {
    shelterGlass.removeTile(tile);
  }
});
