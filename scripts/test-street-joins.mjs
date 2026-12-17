import { test } from 'node:test';
import assert from 'node:assert/strict';
import { dividedSlabs, jointHeight, jointAprons, tramJoints, tramJointHeight } from '../src/map/deckJoints.ts';
import { roadSections, withRoadSections } from '../src/road-grade.ts';
import { onPolygons } from '../src/map/geo.ts';

const box = [0,0,120,120];
const grid = z => new Float32Array(61*61).fill(z);
const road = { id: 'a>b>0', u:'a', v:'b', hw:'residential', width:5.5, pts:[[10,60],[110,60]] };
const level = {kind:'bridge',level:1,polys:[[[[49,47],[71,47],[71,73],[49,73]]]]};

test('a pair of skew motorway spans carries the outer lane and its approach', () => {
  const way = {...road,hw:'trunk',width:10,oneway:true,bridge:true,level:1,kerb:[9,5],pts:[[50,54],[70,54]]};
  const back = {...way,pts:[[70,66],[50,66]]};
  const ways = [way,back,{hw:'trunk',pts:[[70,54],[110,54]]}];
  const decks = [structuredClone(level)];
  const joins = dividedSlabs(ways,decks,box,[grid(25)],180,()=>25);
  assert.ok(onPolygons(decks[0].polys)(60,46));
  assert.ok(onPolygons(jointAprons(joins,box))(75,54));
  assert.equal(jointHeight(joins,box,74,54,19,180),25);
  assert.equal(jointHeight(joins,box,60,54,19,180),19);
  const single = [structuredClone(level)];
  dividedSlabs([way],single,box,[grid(25)],180,()=>25);
  assert.deepEqual(single,[level]);
});

test('a sagging tram deck joins a level street without raising the stream or moving the seam', () => {
  const deck = {...level,deckSurface:{road:level.polys}}, hm = grid(20);
  hm[30*61+35] = 19.5;
  const track = {pts:[[62,60],[66,60],[70,60]],level:1,cut:true};
  const tips = tramJoints([track],[deck],box,[hm],180,()=>20);
  assert.equal(tips.length,1);
  assert.equal(tramJointHeight(tips,box,70,60,19.5,180),20);
  assert.equal(tramJointHeight(tips,box,70,60,14,180),14);
  assert.equal(hm[30*61+35],20);
  assert.deepEqual(tramJoints([track],[deck],box,[hm],180,()=>20),[]);
});

test('a hillside starts beyond the kerb, with the original grade along the lane', () => {
  const raw = (x,y) => 20 + .03*x + Math.max(0,y-62.2)*.5;
  const fit = withRoadSections(raw,roadSections({drive:[road]},box,raw,180),box,180);
  assert.ok(Math.abs(fit(50,63)-fit(50,60)) < .05);
  assert.equal(fit(50,67),raw(50,67));
  assert.equal(fit(50,60),raw(50,60));
});

test('paired railway crossing shares a bed, a line beside the road does not move it', () => {
  const rails = [58,62].map(x => ({kind:'rail',pts:[[x,10],[x,110]]}));
  const raw = x => 20 + (x-60)*.23;
  const fit = withRoadSections(raw,roadSections({drive:[road],rails},box,raw,180),box,180);
  assert.ok(Math.abs(fit(57,50)-fit(59,50)) < .08);
  assert.ok(Math.abs(fit(58,60)-fit(62,60)) < .4);
  const beside = {...road,pts:[[55,10],[55,110]]};
  const parallel = roadSections({drive:[beside],rails},box,raw,180);
  assert.ok(!parallel?.some(p=>p.rail));
});

test('the approach and deck share one end, even when the map stops the bridge early', async () => {
  const {railContinuations, carriedRails} = await import('../src/ground.ts');
  const deck = [{level:1,pts:[[0,0],[4,0]]}];
  const {extensions,onGround} = railContinuations([[[12,0],[8,0],[4,0]],[[6,-4],[6,4]]], deck, (_,x) => x <= 7);
  assert.equal(extensions.length,1);
  assert.equal(extensions[0].pts.at(-1),onGround[0].at(-1));
  assert.equal(onGround[0].at(-1)[0],7);
  assert.deepEqual(onGround[1],[[6,-4],[6,4]]);
  const track = carriedRails([[[0,0],[50,0]]], x => x > 30 ? 23 : 20, x => x === 0 ? 20 : NaN);
  assert.ok(track.onGround.some(run => run[0][0] === 0) || track.carried.some(run => run.pts[0][0] === 0 && run.h[0] === 20));
});

test('a skew deck ends the extension where the first rail head loses support', async () => {
  const {railContinuations} = await import('../src/ground.ts');
  const deck = [{level:1,pts:[[0,0],[4,0]]}];
  const {extensions,onGround} = railContinuations([[[4,0],[8,0]]], deck, (_,x,y) => x + y <= 7);
  const end = extensions[0].pts.at(-1);
  assert.ok(Math.abs(end[0] - 6.2) < .005);
  assert.equal(end,onGround[0][0]);
});

test('a triangular tile fragment needs both a matching road and a drop beneath the outer lane', () => {
  const way = {...road,hw:'motorway',width:10,oneway:true,pts:[[40,60],[0,60]]};
  const stub = {...level,polys:[[[[0,60],[0,56],[2,60]]]]};
  const drop = (x,y) => y>62 && x<6 ? 14 : 20;
  const deck = structuredClone(stub);
  assert.deepEqual(dividedSlabs([way],[deck],box,[grid(20)],180,()=>20),[]);
  assert.deepEqual(dividedSlabs([{...way,oneway:false}],[deck],box,[grid(20)],180,drop),[]);
  assert.deepEqual(deck,stub);
  const joints = dividedSlabs([way],[deck],box,[grid(20)],180,drop);
  assert.equal(joints[0].stub,1);
  assert.ok(onPolygons(deck.polys)(2,63));
  assert.ok(!onPolygons(deck.polys)(2,70));
});

test('both tiles use the same crossfall on a divided highway cut by the tile edge', () => {
  const way = {...road,hw:'trunk',oneway:true,width:11,pts:[[95,60],[143,60]]};
  const raw = (x,y) => 21 + .14*(y-60);
  const halves = [box,[120,0,240,120]].map(b =>
    withRoadSections(raw,roadSections({drive:[way]},b,raw,180),b,180));
  for (const y of [55,60,65]) {
    assert.equal(halves[0](120,y),halves[1](120,y));
    assert.ok(Math.abs(halves[0](120,y)-21) < .08);
    assert.equal(halves[0](120,y,2),halves[1](120,y,0));
    assert.equal(halves[0](120,y,1),raw(120,y)); // water
  }
  assert.equal(halves[0](120,70),raw(120,70));
});
