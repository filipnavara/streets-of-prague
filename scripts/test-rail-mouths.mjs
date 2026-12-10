#!/usr/bin/env node
// A railway tunnel's track is the tunnel's from the face in, and the ground's in front
// of it (underCover in src/ground.ts).
//   node scripts/test-rail-mouths.mjs
import assert from 'node:assert/strict';
import { underCover } from '../src/ground.ts';

// A tunnel running north along x = 0 from y = 0, its floor at 10 m, the face at y = 3.2:
// the cutting's floor in front, the hill 6 m up behind.
const floor = () => 10;
const hill = (x, y) => y < 3.2 ? 10.03 : 16;
const track = { level: -1, pts: [[0, 0], [0, 30]] };
{
  const { tracks, open } = underCover([track], hill, floor);
  assert.equal(tracks.length, 1);
  assert.equal(open.length, 1);
  const first = tracks[0].pts[0], last = open[0][open[0].length - 1];
  // Cut at the face, on its open side, and the two meet there.
  assert.ok(first[1] < 3.2 && first[1] > 3.1, `the tunnel's track starts at the face: ${first[1]}`);
  assert.deepEqual(first, last);
  assert.deepEqual(open[0][0], [0, 0]);
  assert.deepEqual(tracks[0].pts[tracks[0].pts.length - 1], [0, 30]);
  assert.equal(tracks[0].level, -1);
}
// Open at both ends.
{
  const { tracks, open } = underCover([track], (x, y) => y < 3.2 || y > 25.5 ? 10 : 16, floor);
  assert.equal(open.length, 2);
  assert.ok(tracks[0].pts.every(([, y]) => y > 3.1 && y < 25.6));
}
// Left as it is: covered from its end; over ground far below (a mouth onto a bridge); up a
// slope in front of the face; with no ground known; in the open for longer than a mouth is;
// and a bridge's track.
for (const [name, ground] of [['covered', () => 16], ['over a street', (x, y) => y < 3.2 ? -3 : 16], ['a slope', (x, y) => y < 3.2 ? 11.2 : 16],
  ['unknown', (x, y) => y < 3.2 ? NaN : 16], ['long', (x, y) => y < 45.5 ? 10 : 16], ['never covered', () => 10]]) {
  const { tracks, open } = underCover([{ level: -1, pts: [[0, 0], [0, name === 'long' ? 60 : 30]] }], ground, floor);
  assert.equal(open.length, 0, name);
  assert.equal(tracks[0].pts.length, 2, name);
}
{
  const deck = { level: 1, pts: [[0, 0], [0, 30]] };
  const { tracks, open } = underCover([deck], () => 10, floor);
  assert.equal(tracks[0], deck);
  assert.equal(open.length, 0);
}
console.log('rail mouths: ok');
