import assert from 'node:assert/strict';
import { KIND } from '../src/map/furniture.ts';
import { placePublicSeating } from '../src/map/publicSeating.ts';
import { publicSeatingModel } from '../src/publicSeatingModel.ts';

// Centre a small map on the northern Mariánské náměstí table. It is the only pin in its bounds.
const lon = 14.4174461, lat = 50.0871928;
const index = { bbox_wgs84: [lon-.0001,lat-.0001,lon+.0001,lat+.0001] };
const tile = {box:[-10,-10,10,10], buildings:[], areas:{}, roads:{}, walls:[], rails:[], trees:[]};
const build = (overrides = {}, height = () => 3, mapped = [], reserved = []) =>
  placePublicSeating(index,{...tile,...overrides},height,mapped,reserved,[]);
const group = build(), [table,...chairs] = group;
assert.deepEqual(group.map(p => p.kind),[KIND.publicTable,KIND.occupiedPublicChair,KIND.publicChair]);
assert.deepEqual(group,build(), 'reloading a tile preserves its arrangement');
for (const seat of chairs) {
  const dx = table.x-seat.x, dy = table.y-seat.y;
  assert((-Math.sin(seat.angle)*dx + Math.cos(seat.angle)*dy)/Math.hypot(dx,dy) > .9, 'the reader and chairs face the table');
}
const cut = [[[-4,.36],[4,.36],[4,.42],[-4,.42]]];
assert.deepEqual(build({roads:{road:[cut]}}),[], 'a narrow strip of carriageway cuts through the whole group');
assert.deepEqual(build({walk:[{width:3,pts:[[-5,2.1],[5,2.1]]}]}),[], 'footway width counts');
assert.deepEqual(build({fences:[{pts:[[-5,.99],[5,.99]]}]}),[], 'a fence clips one chair');
assert.deepEqual(build({trees:[[.8,.7]]}),[]);
assert.deepEqual(build({box:[0,0,10,10]}),[], 'a group at a tile seam cannot straddle both tiles');
assert.deepEqual(build({}, () => NaN),[]);
assert.deepEqual(build({}, x => x),[]);
assert.deepEqual(build({}, () => 3, [], [1.01,0]),[], 'surveyed lamp footprint stays clear');
assert.deepEqual(build({}, () => 3, [KIND.bench,1.9,0,0]),[], 'mapped bench spans into the group');
for (const [kind,lo,hi] of [[KIND.publicTable,.73,.75],[KIND.publicChair,.82,.85],[KIND.occupiedPublicChair,1.28,1.36]]) {
  for (const detail of [false,true]) {
    const mesh = publicSeatingModel(kind,detail);
    mesh.computeBoundingBox();
    assert(mesh.boundingBox.max.y-.04 >= lo && mesh.boundingBox.max.y-.04 <= hi, 'grounded height in the game');
    assert(mesh.attributes.uv.count === mesh.attributes.position.count && mesh.attributes.color.count === mesh.attributes.position.count);
    mesh.dispose();
  }
}
console.log('Public seating passed placement, obstacle, facing and model checks.');
