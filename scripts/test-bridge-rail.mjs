import { test } from 'node:test';
import assert from 'node:assert/strict';
import { openCuttings } from '../src/deck-approach.ts';
import { railBed, withRailBed, railEnds, railFootprint } from '../src/map/railBed.ts';
import { onPolygons } from '../src/map/geo.ts';
import { alignDividedPaint, carriedRails, RAIL_HEAD, RAIL_OFFSET } from '../src/ground.ts';
import { fittedHeight } from '../src/terrain-banks.ts';

const box = [0,0,120,120];
const track = pts => ({kind:'rail',pts});

test('a short road bridge requires a measured cutting and a single exposed track', () => {
  const way = {bridge:true,level:1,width:7,pts:[[40,60],[80,60]]};
  const deck = {level:1,kind:'bridge',polys:[[[[40,54],[80,54],[80,66],[40,66]]]]};
  const heights = new Float32Array(61*61).fill(20);
  const rail = track([[60,10],[60,110]]);
  const read = x => Math.abs(x-60)<10 ? 14 : 20;
  const cut = (lines,h=read,water=[]) => openCuttings([way],lines,[deck],[heights],box,h,180,water);
  assert.equal(cut([rail]).length,1);
  assert.equal(cut([rail])[0].profile[0],194);
  assert.deepEqual(cut([rail],()=>20),[]);
  assert.deepEqual(cut([rail],read,deck.polys),[]);
  for (const lines of [[],[rail,rail],[{...rail,tunnel:true}],[rail,{pts:[[5,61],[115,61]]}]])
    assert.deepEqual(cut(lines),[]);
});

test('a level double-track crossing keeps panels and kerb cuts on flat ground', () => {
  const pair = [track([[0,58],[120,58]]),track([[120,62],[0,62]])];
  const road = {pts:[[51,0],[51,120]]};
  const fit = roads => railBed(pair,box,()=>4,180,roads);
  assert.ok(fit([road]));
  assert.equal(fit([{...road,bridge:true}]),undefined);
  assert.equal(fit([{...road,tunnel:true}]),undefined);
  assert.equal(fit([{pts:[[51,0],[51,40]]}]),undefined);
});

test('through tracks share crossfall and meet across a tile cut, including reversed lines', () => {
  const read = (x,y) => 20+.01*x+.2*(y-60);
  const sides = [0,120].map(a => {
    const bounds = [a,0,a+120,120];
    const pair = [track([[a,58],[a+120,58]]),track([[a+120,62],[a,62]])];
    const posts = railBed(pair,bounds,read,180);
    assert.ok(onPolygons(railFootprint(posts))(a+60,62));
    const bump = railBed(pair,bounds,(x,y) => read(x,y)+.9*Math.exp(-((x-a-60)**2)/14),180);
    assert.ok(bump, 'a brief hump must not disable the entire formation');
    assert.equal(railBed([...pair,pair[0]],bounds,read,180),undefined);
    assert.equal(railBed(pair,bounds,(x,y)=>read(x,y)+.15*x,180),undefined);
    const height = withRailBed(read,posts,180,railEnds(pair,bounds,read,180),bounds);
    assert.equal(height(a+60,58),height(a+60,62));
    assert.equal(height(a+60,62,1),read(a+60,62));
    return height;
  });
  for (let y=49;y<71;y+=.25) assert.equal(sides[0](120,y),sides[1](120,y));
  assert.ok(Math.abs(2*RAIL_OFFSET-RAIL_HEAD-1.435)<1e-8);
});

test('a crest leaving the look-ahead cannot create a vertical drop in a carried track', () => {
  const {carried} = carriedRails([[[0,0],[300,0]]], x => Math.abs(x-150)<3 ? 6 : 0);
  assert.ok(carried.length);
  for (const {h} of carried) for (let i=1;i<h.length;i++) assert.ok(Math.abs(h[i]-h[i-1])<.25);
});

test('matching bridge profiles trim protrusions while leaving the lower road alone', () => {
  const fit = {box,ramps:[],portals:[],slabCaps:[{pts:[[0,60,200],[60,60,200]],w:16}]};
  const h = fittedHeight((x,y)=>x<5?22:14,fit,180);
  assert.equal(h(0,60),20);
  assert.equal(h(10,60),14);
  assert.equal(h(0,80),22);
  const ways = [3,4].map(lanes=>({hw:'trunk',lanes,width:lanes*3.5,oneway:true,pts:[[0,60],[60,60]]}));
  const aligned = alignDividedPaint(ways,[{x:0,y:60}]);
  assert.equal(aligned[0].centre[0][0][1]+aligned[0].width/2,aligned[1].centre[0][0][1]+aligned[1].width/2);
});
