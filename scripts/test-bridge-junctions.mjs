import { test } from 'node:test';
import assert from 'node:assert/strict';
import { bridgeJunctions } from './bridge-junctions.mjs';

const road = { net: 'drive', id: 'a>b', u: 'a', v: 'b', pts: [[-25, 0], [0, 0]] };
const span = { net: 'drive', id: 'b>c', u: 'b', v: 'c', pts: [[0, 0], [8, 0]], bridge: true, level: 1 };
const scan = (sample, edges = [road, span]) => bridgeJunctions(new Map([['b', edges]]), sample, (x, y) => [x, y]);

test('a short smooth drop under an overlapping bridge is visible even with a flush join', () => {
  const { findings } = scan(x => ({ z: Math.max(x, 0), decks: [[2, 7]] }));
  assert.deepEqual(findings[0].issues.map(i => i.kind), ['steep approach', 'diverging slabs']);
  assert.equal(findings[0].issues[0].metres, 6);
  assert.deepEqual(scan(() => ({ z: 7, decks: [[2, 7]] })).findings, []);
});

test('a lower carriageway crossing a bridge is not a diverging slab', () => {
  assert.deepEqual(scan(x => ({ z: x * .06, decks: [[2, 8]] })).findings, []);
  assert.equal(scan(() => assert.fail(), [road, { ...span, net: 'walk' }]).checked, 0);
});

test('check deck-to-deck steps and missing coverage on the assigned level', () => {
  const other = { ...road, bridge: true, level: 2 };
  const split = scan((x, y, level) => ({ z: level * 4, decks: [] }), [other, span]);
  assert.equal(split.findings[0].issues[0].kind, 'join');
  const absent = scan((x, y, level) => ({ z: level ? NaN : 0, decks: [[2, 0]] }));
  assert.equal(absent.findings[0].issues[0].kind, 'missing deck');
});

test('read the incoming edge from its far end and honour changes of level', () => {
  const incoming = { ...road, bridge: true, level: 2, levels: [[0, 2], [12, 1]] };
  assert.deepEqual(scan((x, y, level) => {
    assert.equal(level, x < -13 ? 2 : 1);
    return { z: 5, decks: [] };
  }, [incoming, span]).findings, []);
});
