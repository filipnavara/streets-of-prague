import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { gzipSync } from 'node:zlib';
import { packGrades, packHeights, packMap, packTile } from './pack-terrain.mjs';
import { decodeGrades, PACKED_TERRAIN_FORMAT, unpackGrades, unpackHeights } from '../src/map/terrainPacking.ts';
import { onPolygons } from '../src/map/geo.ts';

const first = [0, 3.1, -2.153, 0, 18123, -0.02, -1.3, 0, 18111, 0.02, 100, 100, null, false, false, 1, [1.5, null]];
const second = [0, 3.1, ...first.slice(6, 10), 0.8, 0.33, 18110, -0.07, ...first.slice(10)];
const third = [0, 3.1, ...second.slice(6, 10), 2.4, 0.51, 18126, -0.13, 100, 30];
test('grade runs preserve order, optional attributes, breaks and non-quantised coordinates', () => {
  const parts = [first, second, third, third, ...[-0, 0.00034, 1e15].map(x => first.with(3, x)), second];
  const packed = packGrades(parts);
  assert.equal(packed.length, parts.length - 1);
  assert.deepEqual(packed[0].slice(1), [-2153, 0, 1812300, -2, 853, 0, -1200, 4, 2100, 330, -100, -9]);
  assert.deepEqual(decodeGrades(packed), parts);
  const tile = { roadGrades: [], railGradesV2: packGrades([third]) };
  unpackGrades(tile);
  assert.deepEqual(tile, { roadGrades: [], railGradesV2: [third] });
  assert.throws(() => decodeGrades([packed[0].slice(0, -1)]));
  assert.throws(() => decodeGrades([packed[0].with(7, null)]));
  assert.throws(() => unpackGrades({ roadGrades: 'bad' }));
});

test('height predictor preserves extrema, abrupt steps, signed wraps and labels', () => {
  for (const n of [1, 2, 63, 64]) {
    const raw = Buffer.alloc(n * n * 3);
    for (let k = 0; k < n * n; k++) {
      raw.writeUInt16LE([0, 65535, 32767, 32768, 0, k][k % 6], k * 2);
      raw[n * n * 2 + k] = k;
    }
    const wire = packHeights(raw, n);
    assert.deepEqual(Buffer.from(unpackHeights(wire, n)), raw);
    assert.throws(() => unpackHeights(wire, -n));
    assert.throws(() => unpackHeights(wire.subarray(1), n));
    assert.throws(() => unpackHeights(wire.with(0, 2), n));
  }
});

test('packing writes a separate copy and keeps signed zero, ordinary assets and source intact', t => {
  const root = mkdtempSync(join(tmpdir(), 'terrain-pack-'));
  t.after(() => rmSync(root, { force: true, recursive: true }));
  const src = join(root, 'src'), dest = join(root, 'dst');
  const tile = '{"roadGrades":' + JSON.stringify([first, second]) + ',"box":[-0,0,1,1]}';
  const height = gzipSync(Buffer.alloc(12));
  mkdirSync(join(src, 'tiles'), { recursive: true });
  writeFileSync(join(src, 'index.json'), '{"format":2,"terrain":{"n":2},"gzip":true,"tiles":[[0,0,0]]}');
  writeFileSync(join(src, 'tiles/0_0.json'), tile);
  writeFileSync(join(src, 'tiles/0_0.tin.bin.gz'), 'unmodified');
  assert.throws(() => packMap(src, join(src, 'packed')));
  assert.throws(() => packMap(src, join(root, 'incomplete')));
  assert.equal(existsSync(join(root, 'incomplete/index.json')), false);
  writeFileSync(join(src, 'tiles/0_0.height.bin.gz'), height);
  packMap(src, dest);
  assert.throws(() => packMap(src, dest));
  assert.equal(JSON.parse(readFileSync(join(dest, 'index.json'))).format, PACKED_TERRAIN_FORMAT);
  assert.equal(readFileSync(join(src, 'tiles/0_0.json'), 'utf8'), tile);
  assert.equal(readFileSync(join(dest, 'tiles/0_0.tin.bin.gz'), 'utf8'), 'unmodified');
  const encoded = readFileSync(join(dest, 'tiles/0_0.json'));
  assert.deepEqual(encoded, packTile(tile, height, 2).json);
  const decoded = JSON.parse(encoded);
  unpackGrades(decoded);
  assert.deepEqual(decoded, JSON.parse(tile));
});

test('long ring edge bins preserve ray crossings at vertices, holes and shared edges', () => {
  const ring = Array.from({ length: 256 }, (_, k) => {
    const t = 2 * Math.PI * k / 256, r = k % 5 ? 2 : 1;
    return [r * Math.cos(t), r * Math.sin(t)];
  });
  const hole = [[-.25, -.25], [-.25, .25], [.25, .25], [.25, -.25]];
  const contains = onPolygons([[ring, hole]]);
  const straight = (loop, x, y) => {
    let hit = false;
    for (let i = 0, j = loop.length - 1; i < loop.length; j = i++) {
      const [a, b] = loop[i], [c, d] = loop[j];
      if ((b > y) !== (d > y) && x < (c - a) * (y - b) / (d - b) + a) hit = !hit;
    }
    return hit;
  };
  for (const [x, y] of [...ring, ...hole, ...Array.from({ length: 513 }, (_, i) => [.5, i / 128 - 2])]) {
    assert.equal(contains(x, y), straight(ring, x, y) && !straight(hole, x, y));
  }
});
