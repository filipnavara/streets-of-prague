import assert from 'node:assert/strict';
import { tramHalts, tramStopPaint } from '../src/tramStopPaint.ts';

// A street running east with the tram track down y = 0 in the carriageway, the kerb on
// the trams' right at y = -6: the trams halt at x = 0, heading east.
const rect = (x0, y0, x1, y1) => [[[x0, y0], [x1, y0], [x1, y1], [x0, y1]]];
const road = rect(-100, -6, 100, 4), kerb = rect(-100, -9, 100, -6);
const trams = [[[-100, 0], [100, 0]]];
const box = [-100, -100, 100, 100];

const [halt] = tramHalts([{ pts: [[-100, 0], [100, 0]], stops: [[100, 'Újezd', 'D']] }]);
assert.ok(Math.abs(halt.x) < 1e-6 && Math.abs(halt.y) < 1e-6 && Math.abs(halt.ang) < 1e-6, 'the halt on its track, heading east');

const { paint, area } = tramStopPaint([halt], [kerb], [road], trams, [], box);
assert.ok(paint.length > 40, `the line, the zigzag and the words (${paint.length})`);
assert.equal(area.length, 1, 'one lane kept clear of other paint');
for (const [ring] of paint) for (const [x, y] of ring) {
  assert.ok(x <= .5 && x >= -60, `behind the stop (${x.toFixed(2)})`);
  assert.ok(y <= -1.2 && y >= -6.2, `in the lane, up to the kerb (${y.toFixed(2)})`);
}

// Pieces belong to the tile their middle is in: two tiles split it between them.
const west = tramStopPaint([halt], [kerb], [road], trams, [], [-100, -100, -30, 100]).paint.length;
const east = tramStopPaint([halt], [kerb], [road], trams, [], [-30, -100, 100, 100]).paint.length;
assert.equal(west + east, paint.length, 'split between tiles without loss or overlap');

// A narrow lane, the kerb 3.6 m from the track: the cars go partly on the rails, and the
// lane is painted all the same (Nábřeží Edvarda Beneše, Bělehradská).
assert.ok(tramStopPaint([halt], [rect(-100, -9, 100, -3.6)], [rect(-100, -3.6, 100, 4)], trams, [], box).paint.length > 40, 'a narrow lane too');

// An island beside the track, a bed of its own, a crossing at the stop: nothing.
assert.equal(tramStopPaint([halt], [kerb], [road], trams, [], box, [rect(-80, -6, 20, -4)]).paint.length, 0, 'not where cars park along the kerb');
assert.equal(tramStopPaint([halt], [kerb, rect(-60, -3.5, 10, -1.8)], [road], trams, [], box).paint.length, 0, 'not at an island');
assert.equal(tramStopPaint([halt], [kerb], [rect(-100, -6, 100, -2)], trams, [], box).paint.length, 0, 'not beside a bed of its own');
assert.equal(tramStopPaint([halt], [kerb], [road], trams, [[[-8, -10], [-8, 4]]], box).paint.length, 0, 'not across a crossing');
console.log('tram stop paint: ok');
