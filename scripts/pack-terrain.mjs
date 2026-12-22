// Make a separate transport copy after overlay assembly and all terrain edits.
// Usage: node scripts/pack-terrain.mjs merged/praha_now packed/praha_now
import assert from 'node:assert/strict';
import { constants, cpSync, mkdirSync, readFileSync, realpathSync, writeFileSync } from 'node:fs';
import { basename, dirname, join, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';
import { isDeepStrictEqual } from 'node:util';
import { gzipSync, gunzipSync } from 'node:zlib';
import { PACKED_TERRAIN_FORMAT, gradeUnits, unpackGrades, unpackHeights } from '../src/map/terrainPacking.ts';

export function packGrades(parts) {
  const records = [];
  let previous, run;
  for (const p of parts) {
    const v = p.slice(2, 10).map((x, i) => Math.round(x * gradeUnits[i % 4]));
    // No rounding of the data. A non-quantised or signed-zero coordinate,
    // or a delta too large for exact arithmetic, stays an ordinary grade.
    if (v.length !== 8 || v.some((x, i) => !Number.isSafeInteger(x)
        || Object.is(p[i + 2], -0) || x / gradeUnits[i % 4] !== p[i + 2]
        || (i >= 4 && !Number.isSafeInteger(x - v[i - 4])))) {
      records.push(p);
      run = undefined;
      continue;
    }
    const header = [p[0], p[1], ...p.slice(10)];
    if (!run || !isDeepStrictEqual(run[0], header) || previous.some((x, i) => x !== v[i])) {
      run = [header, ...v.slice(0, 4)];
      records.push(run);
    }
    for (let i = 0; i < 4; i++) run.push(v[i + 4] - v[i]);
    previous = v.slice(4);
  }
  return records;
}

export function packHeights(raw, n) {
  const size = n * n;
  assert.equal(raw.length, size * 3, 'Expected a labelled height lattice');
  const bytes = Buffer.alloc(1 + raw.length);
  bytes[0] = 1;
  const h = k => raw.readUInt16LE(k * 2);
  for (let k = 0; k < size; k++) {
    let d = h(k);
    if (k % n) d -= h(k - 1);
    if (k >= n) d -= h(k - n) - (k % n ? h(k - n - 1) : 0);
    // Signed difference modulo 2^16. Split the low and high planes for gzip.
    d = (d << 16) >> 16;
    const z = (d << 1) ^ (d >> 15);
    bytes[k + 1] = z;
    bytes[k + 1 + size] = z >> 8;
  }
  bytes.set(raw.subarray(size * 2), 1 + size * 2);
  return bytes;
}

// JSON.stringify otherwise changes -0 to 0 even in unrelated map fields.
const stringify = value => JSON.stringify(value, (_, x) => Object.is(x, -0) ? JSON.rawJSON('-0') : x);

export function packTile(raw, heights, n) {
  const tile = JSON.parse(raw);
  const packed = { ...tile };
  for (const name of ['roadGrades', 'railGradesV2']) if (tile[name]) packed[name] = packGrades(tile[name]);
  const json = Buffer.from(stringify(packed));
  const decoded = JSON.parse(json);
  unpackGrades(decoded);
  assert.deepEqual(decoded, tile);
  const lattice = gunzipSync(heights);
  const height = gzipSync(packHeights(lattice, n), { level: 6 });
  assert(lattice.equals(Buffer.from(unpackHeights(gunzipSync(height), n))), 'Height round trip failed');
  return { json, height };
}

export function packMap(source, target) {
  const root = realpathSync(source);
  const index = JSON.parse(readFileSync(join(root, 'index.json')));
  assert(index.format === 2 && index.gzip && Number.isSafeInteger(index.terrain?.n) && index.terrain.n > 0 && index.tiles.length, 'Expected a complete format-2 map with terrain');
  const dir = resolve(target);
  assert(dir !== root && !dir.startsWith(root + sep), 'Choose a destination outside the source');
  // Create the destination exactly once. Never modify a source map or an
  // existing destination, including when a parent is a symlink.
  mkdirSync(dirname(dir), { recursive: true });
  const dest = join(realpathSync(dirname(dir)), basename(dir));
  assert(dest !== root && !dest.startsWith(root + sep), 'Choose a destination outside the source');
  mkdirSync(dest);
  cpSync(root, dest, {
    recursive: true, dereference: true, mode: constants.COPYFILE_FICLONE,
    filter: path => path !== join(root, 'index.json') && !(dirname(path) === join(root, 'tiles')
      && /^-?\d+_-?\d+\.(json|height\.bin\.gz)$/.test(basename(path))),
  });
  const sizes = { tiles: 0, json: [0, 0], heights: [0, 0] };
  for (const [i, j] of index.tiles) {
    assert(Number.isInteger(i) && Number.isInteger(j));
    const key = join('tiles', i + '_' + j);
    const raw = readFileSync(join(root, key + '.json'));
    const heights = readFileSync(join(root, key + '.height.bin.gz'));
    const { json, height } = packTile(raw, heights, index.terrain.n);
    writeFileSync(join(dest, key + '.json'), json, { flag: 'wx' });
    writeFileSync(join(dest, key + '.height.bin.gz'), height, { flag: 'wx' });
    sizes.tiles++;
    sizes.json[0] += raw.length; sizes.json[1] += json.length;
    sizes.heights[0] += heights.length; sizes.heights[1] += height.length;
  }
  // An interrupted export has no index and cannot be served as ready.
  writeFileSync(join(dest, 'index.json'), stringify({ ...index, format: PACKED_TERRAIN_FORMAT }), { flag: 'wx' });
  return sizes;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.argv.length !== 4) throw Error('Usage: node scripts/pack-terrain.mjs merged/praha_now packed/praha_now');
  console.log(packMap(process.argv[2], process.argv[3]));
}
