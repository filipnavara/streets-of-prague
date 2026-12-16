import { test } from 'node:test';
import assert from 'node:assert/strict';
import { enclosedWalkways } from '../src/map/enclosedWalkway.ts';
import { stairPortals } from '../src/map/stairPortal.ts';
import { roadSections, withRoadSections } from '../src/road-grade.ts';
import { fitTerrain } from '../src/terrain-banks.ts';
import { buildTin } from '../src/tin.ts';

const box = [0, 0, 100, 100];
const grid = z => new Float32Array(101 ** 2).fill(z);
const road = { id: 'a>b>0', u: 'a', v: 'b', pts: [[0,50],[100,50]], width: 7 };

test('only an unrouted ground-height duplicate with a matching overhead shell is dropped', () => {
  const ring = [[48,30],[48,70],[52,70],[52,30]];
  const tile = { box, structures: [{kind:'bridge',level:1,polys:[[ring]]}, {kind:'tunnel',level:-1}], drive:[road] };
  const triangles = [];
  for (let i=0; i<4; i++) {
    const [x,y] = ring[i], [u,v] = ring[(i+1)%4];
    triangles.push(x,0,y, u,0,v, x,9,y, x,9,y, u,9,v, u,0,v);
  }
  const buffer = new ArrayBuffer(8+triangles.length*2);
  new DataView(buffer).setUint32(0,triangles.length/9,true);
  new Int16Array(buffer,8).set(triangles.map(x => x*100));
  const below = grid(-8), heights = [grid(0),below];
  const detect = (t, h) => enclosedWalkways(t,h,buffer,() => 0);
  assert.equal(detect(tile,[grid(4),below]).lifts.length,0);
  assert.equal(detect({...tile,walk:[{level:1}]},heights).lifts.length,0);
  assert.equal(detect({...tile,bridgeTracks:[{level:1}]},heights).lifts.length,0);
  const out = detect(tile,heights);
  assert.equal(out.lifts[0].feet.length,12);
  assert.equal(out.lifts[0].height,500);
  assert.equal(out.tile.structures[0].level,-1);
  assert.deepEqual(heights,[below]);
});

test('a hillside stair has a landing only at the exposed end beside the street', () => {
  const tile = {box,drive:[road],walk:[{hw:'steps',width:3,pts:[[50,54],[50,80]],tunnel:true,level:-1}],
    structures:[{kind:'tunnel',level:-1,polys:[[[[47,54.5],[53,54.5],[53,80],[47,80]]]]}]};
  const floor = grid(0);
  for (let i=0; i<floor.length; i++) floor[i] = (Math.floor(i/101)-54)*.15;
  const mesh = {box,coords:[50,54],first:[0,3],height:[99.6,103.7,108]};
  assert.equal(stairPortals(tile,mesh,[floor],()=>0,100).portals.length,0);
  const out = stairPortals(tile,mesh,[floor],(_,y)=> y>57 ? 8 : 0,100);
  assert.equal(out.portals.length,1);
  assert.deepEqual(mesh.height,[100,100,108]);
  assert.equal(out.tile.structures[0].ramps[0].pts[0][2],100);
});

test('an undersized slab above a transverse path needs two low approaches', () => {
  const mesh = buildTin({box,xy:[[0,0],[100,0],[100,100],[0,100]],h:Array.from({length:4},()=>[[0,100]]),segs:[]});
  const tile = {drive:[{...road,level:1,bridge:true,width:3,kerb:[3,3],pts:[[45,50],[55,50]]}],
    walk:[{hw:'footway',pts:[[50,35],[50,65]],width:3}],
    structures:[{level:1,kind:'bridge',polys:[[[[45,48.5],[55,48.5],[55,51.5],[45,51.5]]]]}]};
  const fit = read => fitTerrain(mesh,structuredClone(tile),read,100,undefined,[grid(4)]);
  assert.equal(fit((_,y)=>y>55 ? 4 : 0).boxes.length,0);
  assert.equal(fit(()=>0).boxes[0].deck,1);
});

test('smooth a local ridge along a continuous slope but preserve a summit', () => {
  const smooth = raw => withRoadSections(raw,roadSections({drive:[road]},box,raw,0),box,0);
  const rise = x => .06*x + (x===50 ? .21 : 0);
  assert.ok(Math.abs(smooth(rise)(50,50)-3)<.03);
  const crest = x => 3-.06*Math.abs(x-50);
  assert.equal(smooth(crest)(50,50),3);
});
