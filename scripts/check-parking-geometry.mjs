#!/usr/bin/env node
// CPU regression: detailed strips replace broad parking guesses on one street side.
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
Object.defineProperty(globalThis, 'localStorage', { value: { getItem: () => null, setItem() {} }, configurable: true });
const { Zones, technicalParking, kerbPaint, inPoly } = await import('../src/parking.ts');
const { DriveGraph } = await import('../src/network.ts');
const rect = (x0, y0, x1, y1) => [[[x0,y0],[x1,y0],[x1,y1],[x0,y1]]];
const section = { code:'P1-0606', category:'RES', spaces:7, inside:1, polys:[rect(-10,0,10,100)] };
const zones = new Zones({ sections:[{ ...section, bays:[rect(4,10,6,90)] }] });
assert.equal(zones.allows(-5,50), false, 'no invented western parking within the broad section');
assert.equal(zones.allows(5,50), true, 'eastern strip remains usable');
assert.equal(zones.allows(20,50), true, 'parking outside the regulated section keeps its fallback');
const original = { areas:{parking:[rect(-6,10,6,90),rect(20,0,25,30)]}, lots:[
  { o:'parallel', rings:rect(-6,10,6,90) }, { o:'perpendicular', rings:rect(20,0,25,30) },
], rails:[] };
const result = technicalParking(original,zones);
assert.equal(result.lots.length,2);
assert.equal(result.lots.some(l=>inPoly(-5,50,l.rings)),false);
assert.equal(result.lots.find(l=>inPoly(5,50,l.rings)).o,'parallel');
const inferred = technicalParking({ ...original, lots:[{o:null,rings:rect(-6,10,6,90)}] },zones);
assert.equal(inferred.lots[0].o,'perpendicular','splitting a wide lot must preserve its inferred orientation');
assert.ok(result.lots.some(l=>inPoly(22,10,l.rings)), 'unregulated lot survives');
assert.equal(original.lots.length,2,'input tile is not mutated');
assert.equal(technicalParking(original,new Zones({sections:[section]})),original,'old tiles retain previous behaviour');
assert.equal(technicalParking(original,new Zones({sections:[{...section,bays:[]}]})).lots.length,1,
  'an explicitly empty detailed section must not resurrect mapped parking');
// A strip running on past the angled lot over it (Lípová before Ječná): the angled bays
// only where the lot is, the rest of the strip inferred from its own width.
const past = technicalParking({ areas:{parking:[rect(4,10,6,70)]}, lots:[{ o:'diagonal', rings:rect(1,10,6,70) }], rails:[] }, zones);
assert.equal(past.lots.find(l=>inPoly(5,40,l.rings)).o,'diagonal','the stretch under the lot keeps its layout');
assert.equal(past.lots.find(l=>inPoly(5,85,l.rings)).o,null,'the stretch beyond it is inferred');
assert.equal(technicalParking({ areas:{parking:[rect(4,10,6,88)]}, lots:[{ o:'diagonal', rings:rect(1,10,6,88) }], rails:[] }, zones).lots.length,1,
  'a short leftover joins the lot');
const graph = new DriveGraph();
const edges = graph.add([{ id:'a>b',u:'a',v:'b',hw:'residential',name:'test',oneway:true,width:7,lanes:1,
  pts:[[0,0],[0,100]],kerb:[6,6] }]);
assert.equal(kerbPaint(edges,zones,[-20,0,30,100],result.areas.parking).length,0,
  'mapped technical strips paint their outline once; no fallback line on either side');
console.log('Detailed parking geometry checks passed');
