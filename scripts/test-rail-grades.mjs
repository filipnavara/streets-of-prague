import { test } from 'node:test';
import assert from 'node:assert/strict';
import { fitNetwork } from './rail-grades.mjs';
import { gradeSampler, railData } from '../src/map/railGrades.ts';
import { groundLayers } from '../src/ground.ts';
import { HEAD } from '../src/map/railway.ts';
import { bufferStops } from '../src/map/stationSheds.ts';

const index = {origin:[50,50], size:[100,100], tile:50, built:'test', rails:[]};
const line = (tile,pts,level=0) => ({tile,pts,level});

test('a seam carries one grade across a switch and leaves an overpass alone', () => {
  const branch = line('b',[[0,0,9,0],[1,1,6,0],[2,2,4,0]]);
  const a = line('a',[[-2,0,3,1],[-1,0,3,1],[0,0,3,1]]);
  const b = line('b',[[0,0,19,1],[1,0,8,1],[2,0,4,1]]);
  const deck = line('b',[[0,-2,20],[0,0,20],[0,2,20]],1);
  const {tiles} = fitNetwork([a,b,branch,deck],index,100);
  const west = gradeSampler(tiles.a,100), east = gradeSampler(tiles.b,100);
  const z = west(0,0,0,3);
  assert.ok(z>=3 && z<=4);
  assert.equal(z,east(0,0,0,19));
  assert.equal(z,east(0,0,0,9));
  assert.equal(east(1,0,0,20),20);
  assert.equal(west(0,-2,0,3),3);
  assert.equal(railData(index,'a').grades,undefined);
});

test('the raised bed, sleepers and both heads use the fitted profile and tile reference', () => {
  const pts = [[-4,0],[0,0],[4,0]];
  const grades = [[0,[[-4,0,180],[0,0,181],[4,0,180]]]];
  const {layers} = groundLayers({areas:{},roads:{},rails:[{kind:'rail',pts}],railGrades:grades,ref:180},
    {box:[-10,-10,10,10],height:()=>0});
  const head = layers.find(l=>l.pattern==='railHead').geometry.position;
  const joint = [];
  for (let i=0;i<head.length;i+=3) if (Math.abs(head[i])<.001) joint.push(head[i+1]);
  assert.ok(joint.length>=4 && joint.every(h=>Math.abs(h-1-HEAD)<.001));
  assert.ok(layers.some(l=>l.solid && l.pattern==='gravel' && l.geometry.position.some((z,i)=>i%3===1 && z===1)));
});

test('only clear terminal ends receive stopblocks, facing into the siding at bed height', () => {
  const lines = [
    line('a',[[-50,0,0],[0,0,0]]),line('b',[[0,0,0],[10,0,2]]),
    line('b',[[10,0,2],[20,0,2]]),line('b',[[10,0,2],[10,10,2]]),
    line('b',[[25,-5,2],[25,5,2]],-1),
    line('a',[[-10,-10,0],[-10,-1,0]]),
  ];
  const rails = lines.map(r=>({kind:'rail',pts:r.pts.map(p=>p.slice(0,2))}));
  const {stops} = fitNetwork(lines,{...index,rails},100);
  const sites = Object.values(stops).flat();
  assert.deepEqual(sites.map(s=>s.slice(0,2)).sort(),[[-10,-10],[10,10],[20,0]]);
  const stop = sites.find(([x])=>x===20);
  assert.ok(Math.cos(stop[2])<-.999);
  const [mesh] = bufferStops([stop],()=>-100,100);
  mesh.geometry.computeBoundingBox();
  assert.ok(mesh.geometry.boundingBox.min.y>2 && mesh.geometry.boundingBox.max.x<20.1);
});

test('Prague stopblocks leave turntables and transfer tables accessible', async () => {
  const {default: network} = await import('../src/map/railGrades.json', {with:{type:'json'}});
  const {default: platforms} = await import('../src/map/railPlatforms.json', {with:{type:'json'}});
  const stops = Object.values(network.stops).flat();
  assert.ok(platforms.transfers.length && stops.length>Object.values(platforms.stops).flat().length);
  for (const [x,y,angle,z] of stops) {
    assert.ok([x,y,angle,z].every(Number.isFinite));
    assert.ok(!platforms.transfers.some(([a,b,c,d])=>x>=a-2 && x<=c+2 && y>=b-2 && y<=d+2));
  }
  // Any tile the fit touched: which ones depends on the map it was fitted to.
  const tile = Object.keys(network.tiles)[0];
  assert.ok(railData(network,tile).grades.length);
  assert.equal(railData({...network,built:'different'},tile).grades,undefined);
});
