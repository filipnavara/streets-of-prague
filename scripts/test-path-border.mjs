import { footSurfaces, frontagePaving } from '../src/map/footing.ts';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { groundLayers, raisedKerbs } from '../src/ground.ts';

const strip = (a, b) => [[a,0], [b,0], [b,20], [a,20]];
const border = (ring, park) => groundLayers({
  areas: { park }, roads: { path: [[ring]], pavement: [[strip(12, 15)]] }, rails: [],
}, { box: [0,0,20,20], height: () => 0 }).layers.find(l => l.pattern === 'pathBorder');

test('only the grass side gets a stone course, with soil outside and no tile seam', () => {
  for (const ring of [strip(8,12), strip(8,12).reverse()]) {
    const { position, kerbAt, trackCoord } = border(ring, [[strip(0,20)]]).geometry;
    assert.equal(trackCoord.length, position.length / 3);
    assert.ok(kerbAt.some(d => d < -.15) && kerbAt.some(d => d > .12));
    kerbAt.forEach((d,i) => assert.ok(Math.abs(position[3*i] - 8 - d) < .001));
  }
  assert.equal(border(strip(8,12), []), undefined);
});

test('only narrow street frontages get paving, including the recessed sill', () => {
  const walls = [[[[8,2],[16,2],[16,18],[8,18]]]];
  const road = [[strip(2,7.2)]];
  const square = frontagePaving(walls, { road }, [0,0,20,20]);
  assert.equal(square.length, 1);
  const ground = footSurfaces({ park: [[strip(0,20)]], square }, {road}, walls);
  assert.equal(ground(7.5,10), 'hard');
  assert.equal(ground(10,10), 'hard');
  assert.equal(ground(16.1,10), 'grass');
  assert.equal(footSurfaces({ park: [[strip(0,20)]], square }, {})(8.4,10), 'hard');
  assert.deepEqual(frontagePaving(walls, {road: [[strip(2,6)]]}, [0,0,20,20]), []);
});

test('kerb caps meet the street face along a changing grade in either direction', () => {
  for (const right of [true,false]) {
    const {position, normal, index} = raisedKerbs([[[0,0],[26,0]]], [right], (x,y) => Math.sin(x)*.1+y, () => .12);
    const top = new Set(), face = new Set();
    for (let i=0; i<position.length; i+=3) {
      const [x,h,z] = position.slice(i,i+3);
      if (normal[i+1] && Math.abs(z) > .29) {
        assert.ok(Math.abs(h-Math.sin(x)*.1) < .00001);
        top.add([x,h].join());
      }
      if (!normal[i+1] && Math.abs(h-Math.sin(x)*.1) < .00001) face.add([x,h].join());
    }
    // A 26 m road edge split at midpoints must not get uniformly spaced
    // kerb pieces at unrelated positions, even if their tops meet.
    assert.deepEqual([...face].map(pair => Number(pair.split(',')[0])).sort((a,b) => a-b), [0,6.5,13,19.5,26]);
    assert.deepEqual(top, face);
    for (let i=0; i<index.length; i+=3) {
      const [a,b,c] = index.slice(i,i+3).map(v => 3*v);
      const up = (position[b+2]-position[a+2])*(position[c]-position[a]) -
        (position[b]-position[a])*(position[c+2]-position[a+2]);
      assert.ok(up >= 0);
    }
  }
});

test('grass stops at the back of kerbs, including island holes and horizontal band seams', () => {
  const island = [[5,4],[10,4],[10,10],[5,10]];
  const ground = footSurfaces({park:[[strip(0,20)]]}, {road:[[strip(2,12),island]]});
  assert.equal(ground(7,4.29), 'hard');
  assert.equal(ground(7,4.31), 'grass');
  assert.equal(ground(7,9.8), 'hard');
  assert.equal(ground(12.29,9), 'hard');
  assert.equal(ground(12.31,9), 'grass');
});
