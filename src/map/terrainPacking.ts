// Optional transport representation of a completed format-2 map. Only the
// consumer boundary changes. Ground construction and physics use normal tiles.
import type { RoadGrade } from '../magistrala.ts';

export const PACKED_TERRAIN_FORMAT = 3;

// A run shares [level, halfWidth, ...attributes] across consecutive grades.
// It starts with an absolute (x, y, z, crossfall), then one delta per end.
// Unrepresentable grades retain their original array (numeric first item).
export const gradeUnits = [1000, 1000, 100, 100] as const;

export function decodeGrades(records: unknown[]): RoadGrade[] {
  if (!Array.isArray(records)) throw new Error('Invalid terrain grades');
  const out: RoadGrade[] = [];
  for (const row of records) {
    if (!Array.isArray(row)) throw new Error('Invalid terrain grade');
    if (typeof row[0] === 'number' && row.length >= 10) {
      out.push(row as RoadGrade);
      continue;
    }
    const header = row[0];
    if (!Array.isArray(header) || header.length < 2 || row.length < 9 || row.length % 4 !== 1
        || !Number.isFinite(header[0]) || !Number.isFinite(header[1])) throw new Error('Invalid terrain grade run');
    const point = row.slice(1, 5);
    if (!point.every(Number.isSafeInteger)) throw new Error('Invalid terrain grade start');
    for (let k = 5; k < row.length; k += 4) {
      const part = new Array(8 + header.length);
      part[0] = header[0]; part[1] = header[1];
      for (let j = 0; j < 4; j++) {
        const d = row[k + j];
        part[2 + j] = point[j] / gradeUnits[j];
        if (!Number.isSafeInteger(d) || !Number.isSafeInteger(point[j] + d)) throw new Error('Invalid terrain grade delta');
        point[j] += d;
        part[6 + j] = point[j] / gradeUnits[j];
      }
      for (let j = 2; j < header.length; j++) part[8 + j] = header[j];
      out.push(part as RoadGrade);
    }
  }
  return out;
}

export function unpackGrades(tile: { roadGrades?: unknown[]; railGradesV2?: unknown[] }) {
  if (tile.roadGrades !== undefined) tile.roadGrades = decodeGrades(tile.roadGrades);
  if (tile.railGradesV2 !== undefined) tile.railGradesV2 = decodeGrades(tile.railGradesV2);
}

// The two byte planes store zigzagged second differences, first across
// columns and then rows. The last plane holds the untouched terrain labels.
export function unpackHeights(bytes: Uint8Array, n: number): ArrayBuffer {
  const size = n * n;
  if (!Number.isSafeInteger(n) || n < 1 || bytes.length !== size * 3 + 1 || bytes[0] !== 1) throw new Error('Invalid packed terrain heights');
  const buffer = new ArrayBuffer(size * 3);
  const heights = new Uint16Array(buffer, 0, size);
  for (let k = 0; k < size; k++) {
    const z = bytes[k + 1] + (bytes[k + 1 + size] << 8);
    heights[k] = ((z >> 1) ^ -(z & 1)) + (k >= n ? heights[k - n] : 0);
  }
  for (let k = 0; k < size; k += n) {
    for (let i = k + 1; i < k + n; i++) heights[i] += heights[i - 1];
  }
  new Uint8Array(buffer, size * 2).set(bytes.subarray(1 + size * 2));
  return buffer;
}
