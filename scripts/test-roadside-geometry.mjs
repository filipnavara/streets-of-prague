import { test } from 'node:test';
import assert from 'node:assert/strict';
import { edgeOffset, wallSections } from '../src/roadside-geometry.ts';
import { groundLayers, raisedKerbs } from '../src/ground.ts';
import { wallArrays } from '../src/map/buildings.ts';

const close = (a, b) => assert.ok(Math.abs(a-b) < 1e-5, a+' vs '+b);

test('mitres keep both widths through uneven segments and closed islands', () => {
  const corner = [[0,0],[12,0],[12,2]];
  const right = edgeOffset(corner,.3);
  assert.deepEqual(right[1], [12.3,-.3]);
  assert.deepEqual(edgeOffset(corner.toReversed(),-.3).reverse(),right);
  const closed = edgeOffset([...corner,[0,2],[0,0]],.3);
  assert.deepEqual(closed[0],closed.at(-1));
  assert.deepEqual(closed[0],[-.3,-.3]);
  const narrow = edgeOffset([[0,0],[2,0],[2,.1],[0,.1]],-.3);
  assert.ok(narrow[1][1] < narrow[2][1]);
});

test('kerb fronts stay surveyed and tops meet sloping paving without following a cliff', () => {
  for (const sign of [-1,1]) {
    const {position:p} = raisedKerbs([[[0,0],[2,0]]], [sign>0], (x,y) => y*.1, () => .12, true);
    close(p[1],0);
    close(p[4],-.03*sign);
    close(p[13],-.12);
    const cliff = raisedKerbs([[[0,0],[2,0]]], [sign>0], (x,y) => Math.abs(y)*20, () => .12, true);
    close(cliff.position[4],.04);
  }
});

test('coping preserves a linear grade through irregular samples and follows short bumps less than the foundation', () => {
  const line = [[0,0],[2.43,0],[12,0]];
  for (const p of wallSections(line,.22,2,x=>.2*x)) {
    close(p.lt[2],.2*p.s+2);
    close(p.rt[2],p.lt[2]);
  }
  const bumpy = wallSections([[0,0],[12,0]],.22,2,x=>Math.max(0,1-Math.abs(x-6)));
  const mid = bumpy.find(p=>p.s===6);
  assert.ok(mid.lt[2]<2.5 && mid.l[2]<1 && mid.l[2]>.5);
});

test('joined stone walls close their ends and respect landmark replacements', () => {
  const pts = [[0,0],[3,0],[3,4]];
  const data = {walls:[{kind:'wall',h:2,pts}]};
  const {position:p,uv} = wallArrays(data,()=>0,undefined,undefined,true);
  assert.equal(p.length,8*18);
  assert.equal(uv.length,8*12);
  assert.ok(p.every(Number.isFinite));
  assert.equal(wallArrays(data,()=>0,undefined,[pts],true).position.length,0);
});

test('pavement edging follows grass only on fitted tiles and stays off the road', () => {
  const strip = (a,b) => [[[[a,0],[b,0],[b,20],[a,20]]]];
  const data = {areas:{park:strip(0,20)},roads:{pavement:strip(6,9),road:strip(9,12)},rails:[]};
  const borders = coverage => groundLayers(data,{box:[0,0,20,20],height:()=>0,
    kerbs:{box:[0,0,20,20],coverage,w:80,h:80,drop:new Uint8Array(6400),fade:null}
  }).layers.filter(l=>l.pattern==='pathBorder');
  assert.equal(borders(false).length,0);
  const [{geometry:g}] = borders(true);
  assert.ok(g.position.every((x,i)=>i%3!==0 || Math.abs(x-6)<.17));
});
