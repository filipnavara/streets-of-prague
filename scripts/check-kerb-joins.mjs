import assert from 'node:assert/strict';
import { kerbJoinDepth, KERB_HEIGHT } from '../src/kerbDrop.ts';

// A surveyed landing like Řepy's northbound one: a 2.9% apron meets the
// nearly level approach. Sample the combined terrain and procedural kerb
// at 80 km/h, every sixth of a second, through every sampling phase.
const spacing = 80 / 3.6 / 6;
function worst(depth, graded) {
  let max = 0;
  for (let phase = 0; phase < spacing; phase += .01) {
    const z = [];
    for (let s = -25 + phase; s <= 30; s += spacing) {
      const base = graded ? s < 0 ? .029 * s : -.006 * Math.min(s, 8) : 0;
      z.push(base - (s > 0 ? KERB_HEIGHT * depth(s) : 0));
    }
    for (let i = 1; i < z.length - 1; i++) max = Math.max(max, Math.abs(z[i + 1] - 2 * z[i] + z[i - 1]));
  }
  return max;
}
const old = d => { const t = Math.max(0, Math.min(1, (d - 1.5) / 6.5)); return t * t * (3 - 2 * t); };
assert.ok(worst(old, true) > .15, 'the former fade reproduces the crest');
assert.ok(worst(kerbJoinDepth, true) < .15, 'the graded landing stays smooth for every sampling phase');
assert.ok(worst(kerbJoinDepth, false) < .05, 'a level landing stays smooth too');
assert.equal(kerbJoinDepth(0), 0);
assert.equal(kerbJoinDepth(1.5), 0);
assert.equal(kerbJoinDepth(24), 1);
assert.equal(kerbJoinDepth(100), 1);
console.log(`Kerb joins passed: graded ${worst(kerbJoinDepth, true).toFixed(3)} m, level ${worst(kerbJoinDepth, false).toFixed(3)} m`);
