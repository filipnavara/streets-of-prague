#!/usr/bin/env node
// A stop's sign hit by a car goes over where it stands (src/stopSign.ts), whatever ground it
// was first put up on: it is put up as soon as its street is there, and a detailed tile, or
// solved ground, can take that ground's place at another height.
//   node scripts/check-stop-sign-knock.mjs
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync } from 'node:fs';
import ts from 'typescript';
registerHooks({ load(url, context, next) {
  if (!url.endsWith('.ts')) return next(url, context);
  return { format: 'module', shortCircuit: true, source: ts.transpileModule(
    readFileSync(new URL(url), 'utf8').replaceAll('import.meta.env', '({})'),
    { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext } },
  ).outputText };
} });
globalThis.location = { search: '?go' };
// (What is printed on it doesn't matter here.)
const paint = new Proxy({}, { get: (_, k) => (k === 'canvas' ? {} : () => ({ addColorStop() {}, width: 10 })), set: () => true });
globalThis.document = { createElement: () => ({ getContext: () => paint }) };
const { StopSign } = await import('../src/stopSign.ts');
const { looseFurniture } = await import('../src/looseFurniture.ts');
const { posts } = await import('../src/posts.ts');

let ground = 0;
looseFurniture.world = { ground: () => ground, grid: () => ({ cells: new Uint8Array(1), indexAt: () => 0 }) };
// (As BusStops.sync does every frame.)
const sync = (sign) => { sign.position.set(4, ground, 0); sign.stand(4, 0, ground); };
for (const [first, then] of [[20, 20], [0, 27], [22, 20], [19.2, 20]]) {
  const sign = new StopSign('bus', 'Muzeum', 0, []);
  ground = first; sync(sign);
  ground = then; sync(sign);
  posts.knock(posts.near(4, 0, 0.1)[0], 0, 30 / 3.6);
  let top = 0;
  for (let k = 0; k < 240; k++) {
    looseFurniture.update(1 / 60);
    sync(sign);
    top = Math.max(top, looseFurniture.pieces()[0].z - ground);
  }
  const up = sign.matrix.elements[5], how = `first at ${first} m, then ${then} m: ${top.toFixed(1)} m up, ${Math.round(Math.acos(up) * 180 / Math.PI)}° over`;
  assert.ok(top < 4, `thrown about as high as it is, ${how}`);
  assert.ok(Math.abs(up) < 0.35 && !looseFurniture.pieces()[0].awake, `flat on the ground and at rest, ${how}`);
  sign.lift();
}
console.log('stop signs knocked over: ok');
