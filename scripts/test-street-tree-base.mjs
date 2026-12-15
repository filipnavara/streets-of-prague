import test from 'node:test';
import assert from 'node:assert/strict';
import { streetTreeGeometry } from '../src/map/streetTree.ts';

test('broadleaf root collars stay round and join the taper without open edges', () => {
  for (const [seed, boughs] of [[5, 9], [9, 13]]) for (const detail of [1, .75, .5]) {
    const mesh = streetTreeGeometry(seed, boughs, 3, detail);
    const { part, uv } = mesh.attributes;
    // Weld the duplicated UV seam before counting incident faces. Only
    // the bottom rim is intentionally open where the trunk enters soil.
    const seam = [], edges = new Map();
    let first = 0, rim = 0;
    for (let i = 0; i < part.count && part.getY(i) >= 0; i++) {
      if (uv.getX(i) === 0) first = i;
      seam[i] = uv.getX(i) === 2 ? first : i;
      if (part.getY(i) === 0 && seam[i] === i) rim++;
    }
    assert.ok(rim >= (detail === 1 ? 24 : detail === .75 ? 12 : 8));
    const ids = mesh.index.array;
    for (let i = 0; i < ids.length; i += 3) for (let j = 0; j < 3; j++) {
      const a = seam[ids[i + j]], b = seam[ids[i + (j + 1) % 3]];
      if (a === undefined || b === undefined || Math.min(part.getY(a), part.getY(b)) >= 1) continue;
      assert.notEqual(a, b);
      const key = a < b ? [a, b].join() : [b, a].join();
      edges.set(key, (edges.get(key) ?? 0) + 1);
    }
    for (const [key, count] of edges) {
      const [a, b] = key.split(',').map(Number);
      assert.equal(count, part.getY(a) === 0 && part.getY(b) === 0 ? 1 : 2);
    }
    mesh.dispose();
  }
});
