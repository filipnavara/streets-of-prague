import assert from 'node:assert/strict';
import { leaveStepOverlap } from '../src/walkOverlap.ts';

const step = (x) => x >= -.4 && x <= .4;
const body = (x) => x >= -.7 && x <= .7;
const clear = () => false;
const escape = leaveStepOverlap(0, 0, -2, 0, step, body, clear);
assert.ok(escape && escape[0] < -.7 && escape[0] >= -.8);
assert.equal(leaveStepOverlap(-1, 0, 2, 0, step, body, clear), null, 'a valid start cannot enter a step');
assert.equal(leaveStepOverlap(0, 0, 0, 0, step, body, clear), null, 'standing still never teleports');
assert.equal(leaveStepOverlap(0, 0, 2, 0, step, body, x => x > .2), null, 'a wall or fence stops escape');
assert.equal(leaveStepOverlap(0, 0, 2, 0, () => true, () => true, clear), null, 'deep overlap is never searched beyond 80 cm');
assert.equal(leaveStepOverlap(0, 0, 2, 0, x => step(x) || x > .5, () => true, clear), null, 'never crosses a second step');
console.log('Doorway overlap recovery respects walls, fences, movement and the 80 cm limit');
