import test from 'node:test';
import assert from 'node:assert/strict';
import { dropAt, KERB_HEIGHT, streetDepth, withKerbs } from '../src/kerbDrop.ts';

function edge(coverage, faded = false) {
  // A straight edge across 25 cm cells after the separable blur.
  const row = [0, 0, 64, 191, 255, 255];
  return { box: [0, 0, 1.5, .5], w: 6, h: 2, drop: Uint8Array.from([...row, ...row]), coverage,
    fade: faded ? { w: 2, h: 2, cells: new Uint8Array(4).fill(128) } : null };
}

test('fractional coverage leaves the entire half-cell inside the kerb at street height', () => {
  const field = edge(true);
  for (let x = .75; x <= 1.4; x += .01) assert.equal(dropAt(field, x, .25), KERB_HEIGHT);
  const height = withKerbs(() => 10, field);
  assert.equal(height(.25, .25), 10);
  for (let x = .25; x < .75; x += .01) assert.ok(height(x, .25) >= height(x+.01, .25));
});

test('coverage and join fade are independent and the legacy depth field stays linear', () => {
  const field = edge(true, true);
  assert.equal(dropAt(field, .75, .25), KERB_HEIGHT * streetDepth(field, .75, .25));
  assert.equal(dropAt(edge(false), .75, .25), KERB_HEIGHT / 2);
});

test('padded tiles interpolate the same diagonal kerb at a shared corner', () => {
  // A diagonal edge in a common lattice, cropped into four overlapping rasters.
  function tile(x, y) {
    const drop = Uint8Array.from({ length: 64 }, (_, n) => {
      const col = 4*x + n%8, row = 4*y + Math.floor(n/8);
      return Math.max(0, Math.min(255, 96 + 64*(col-row)));
    });
    return { box: [x,y,x+1,y+1], w: 8, h: 8, drop, coverage: true, pad: .5, fade: null };
  }
  const corner = dropAt(tile(0,0), 1, 1);
  assert.ok(corner > 0 && corner < KERB_HEIGHT);
  for (const x of [0,1]) for (const y of [0,1]) {
    assert.equal(dropAt(tile(x,y), 1, 1), corner);
  }
  for (const y of [.875, .95, 1]) {
    assert.equal(dropAt(tile(0,0), 1, y), dropAt(tile(1,0), 1, y));
  }
});
