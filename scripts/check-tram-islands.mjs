import assert from 'node:assert/strict';
import { tramIslandNoses } from '../src/tramIslands.ts';

// A street running east: the tracks down y = 0, a stop island from x = 0 to 40 on their
// right (y -1 to -3), the cars' lane beyond it (y -3 to -7). The cars come up from the
// west, so the island's west end gets the board and the hatched wedge.
const rect = (x0, y0, x1, y1) => [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]];
const island = rect(0, -3, 40, -1);
const road = rect(-100, -8, 100, 4);
const trams = [[[-100, 0], [100, 0]]];
const box = [-100, -100, 100, 100];

const [nose, ...rest] = tramIslandNoses([island], [road], trams, [], box);
assert.equal(rest.length, 0, 'one nose: the end the cars come up to');
assert.ok(Math.abs(nose.ang) < .05, `the cars run east past it (${nose.ang.toFixed(2)})`);
assert.ok(nose.x > 0 && nose.x < 1 && nose.y < -1 && nose.y > -3, `the board on the island's west end (${nose.x.toFixed(2)}, ${nose.y.toFixed(2)})`);
assert.ok(nose.hatch.length > 4, 'the wedge has its lines and bars');
for (const [ring] of nose.hatch) for (const [x, y] of ring) {
  assert.ok(x <= .3 && x >= -15.5, `the wedge in front of the island (${x.toFixed(2)})`);
  assert.ok(y <= -.8 && y >= -3.2, `the wedge as wide as the island (${y.toFixed(2)})`);
}

// A crossing right in front of the nose: the board stays, no wedge.
const [crossed] = tramIslandNoses([island], [road], trams, [[[-2, -8], [-2, 4]]], box);
assert.ok(crossed && !crossed.hatch.length, 'no wedge over a crossing');

// The kerb comes out 6 m before the island (Újezd, platform A): the wedge stops short
// enough to leave a lane's width between its line and the kerb.
const [narrow] = tramIslandNoses([island, rect(-30, -8, -6, -4.5)], [road], trams, [], box);
assert.ok(narrow?.hatch.length, 'a shorter wedge still');
for (const [ring] of narrow.hatch) for (const [x] of ring) assert.ok(x >= -8.5, `the wedge clear of the narrower lane (${x.toFixed(2)})`);

// An island between two tracks (no cars beside it), and a wide pavement: no nose.
assert.equal(tramIslandNoses([island], [road], [...trams, [[-100, -4], [100, -4]]], [], box).length, 0, 'no board between two tracks');
assert.equal(tramIslandNoses([rect(0, -9, 40, -1)], [road], trams, [], box).length, 0, 'no board on a wide pavement');
console.log('tram islands: ok');
