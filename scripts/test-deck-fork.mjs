import { test } from 'node:test';
import assert from 'node:assert/strict';
import { deckForks } from '../src/map/deckFork.ts';

const yes = () => true;
const way = (u,v,lanes,pts,hw='primary') =>
  ({ u,v,level:2,bridge:true,oneway:true,lanes,pts,hw,width:3.25*lanes+1 });
const fork = [
  way('a','b',3,[[0,-60],[0,0]]),
  way('b','c',2,[[0,0],[0,50]]),
  way('b','d',1,[[0,0],[8,40]],'primary_link'),
  way('d','e',2,[[8,40],[9,65]],'primary_link'),
];

test('one lane peels off a three-lane span and widens into two', () => {
  const {edges,bars,asphalt} = deckForks(fork,yes);
  const [wide,main,ramp] = edges;
  assert.ok(bars.length > 3 && asphalt.length === 1);
  assert.equal(wide.pts.at(-1)[0]-wide.width/2,-main.width/2);
  assert.equal(ramp.pts[0][0]-ramp.width/2,main.width/2);
  assert.equal(ramp.pts[0][0]+ramp.width/2,wide.pts.at(-1)[0]+wide.width/2);
  assert.deepEqual(ramp.pts.at(-1),[8,40]);
  assert.equal(ramp.deckWidths.at(-1),fork[3].width);
  assert.deepEqual(fork[2].pts[0],[0,0]);
});

test('the opposite direction joins on the outside lane', () => {
  const reversed = fork.map(e => ({...e,u:e.v,v:e.u,pts:e.pts.map(([x,y])=>[-x,y]).reverse()}));
  const {edges,bars} = deckForks(reversed,yes);
  assert.ok(bars.length);
  assert.equal(edges[2].pts.at(-1)[0],-5.625);
});

test('leave other levels, narrow slabs and disconnected clipped pieces alone', () => {
  assert.equal(deckForks(fork,x=>x<6).changed.size,0);
  for (const change of [{level:1},{lanes:2},{pts:[[1,0],[8,40]]},{pts:[[0,0],[-8,40]]}]) {
    const altered = fork.map((e,i)=>i===2?{...e,...change}:e);
    assert.deepEqual(deckForks(altered,yes).edges,altered);
  }
});
