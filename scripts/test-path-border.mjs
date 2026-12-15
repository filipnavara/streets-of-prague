import { footSurfaces, frontagePaving } from '../src/map/footing.ts';
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { groundLayers } from '../src/ground.ts';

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
