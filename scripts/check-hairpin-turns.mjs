#!/usr/bin/env node
// The curve traffic takes through a junction (src/network.ts, junctionCurve): no turn on it
// sharper than a car turns, even where a street turns nearly back on itself, and random
// traffic doesn't take such a hairpin where there is another way. Where Sekaninova's two
// one-way branches meet at a 164° hairpin by Na Slupi, the curve was a straight line from
// one lane to the other: cars swung round 150° in a fifth of a second, moving 0.3 m.
// node scripts/check-hairpin-turns.mjs
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import ts from 'typescript';

registerHooks({ load(url, context, next) {
  if (!url.endsWith('.ts')) return next(url, context);
  const source = readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '({})');
  return { format: 'module', shortCircuit: true, source: ts.transpileModule(source, {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext },
  }).outputText };
}});
globalThis.location = { search: '' };
globalThis.self = globalThis;
Object.defineProperty(globalThis, 'localStorage', { value: { getItem: () => null, setItem: () => {} }, configurable: true });
const { DriveGraph, junctionCurve, nextEdge, turnAngle } = await import('../src/network.ts');

const LIMIT = 25; // degrees a metre: a car at full lock turns about 13

// The curve between two lanes `gap` m apart, the second heading `end` radians.
const worstPerMetre = (a, b) => {
  const c = junctionCurve(a, b);
  let worst = 0;
  // (With the lanes either side: the old curve's straight line had one heading all along,
  // and the car turned where it met them.)
  const h = (s) => (s < 0 ? a.ang : s > c.length ? b.ang : c.at(s).ang);
  for (let s = -1; s <= c.length; s += 0.25) worst = Math.max(worst, turnAngle(h(s), h(s + 1)));
  const last = c.pts[c.pts.length - 1];
  assert.ok(Math.hypot(last[0] - b.x, last[1] - b.y) < 1e-6, 'the curve ends on the next lane');
  return worst * 180 / Math.PI;
};
for (const [gap, end, side] of [[2, Math.PI, 1], [3, Math.PI - 0.2, 1], [6, Math.PI + 0.25, 1], [3, Math.PI, -1], [4, 2.5, 1]]) {
  const w = worstPerMetre({ x: 0, y: 0, ang: 0 }, { x: 0, y: side * gap, ang: side * end });
  assert.ok(w <= LIMIT, `a ${(turnAngle(0, end) * 180 / Math.PI).toFixed(0)}° turn between lanes ${gap} m apart turns ${w.toFixed(0)}° in a metre`);
}
// (An ordinary right-angle turn keeps its old curve.)
assert.ok(worstPerMetre({ x: 0, y: 0, ang: 0 }, { x: 7, y: 7, ang: Math.PI / 2 }) <= LIMIT);

// The hairpin is left out of random routes where another street goes on, and kept where
// it is the only way.
const edge = (id, u, v, pts) => ({ id, u, v, pts, hw: 'tertiary', oneway: true, width: 7 });
const g = new DriveGraph();
const [into] = g.add([edge('in', 'A', 'J', [[-40, 0], [0, 0]])]);
g.add([edge('hairpin', 'J', 'B', [[0, 0], [-40, 3]]), edge('on', 'J', 'C', [[0, 0], [30, 20]])]);
const seen = new Set();
let r = 1;
const random = () => { r = (r * 16807) % 2147483647; return r / 2147483647; };
for (let i = 0; i < 200; i++) seen.add(nextEdge(g, into, random)?.id);
assert.deepEqual([...seen], ['on'], 'random traffic goes on instead of round the hairpin');
const lone = new DriveGraph();
const [into2] = lone.add([edge('in', 'A', 'J', [[-40, 0], [0, 0]])]);
lone.add([edge('hairpin', 'J', 'B', [[0, 0], [-40, 3]])]);
assert.equal(nextEdge(lone, into2, random)?.id, 'hairpin', 'a hairpin that is the only way is taken');
console.log('hairpin turns: ok');
