#!/usr/bin/env node
import assert from 'node:assert/strict';
import { F_SURFACE, F_GROUND, F_BAY, F_STOREY, FLOWERS, LOOK, STOREY_FIT } from '../src/facades.ts';
import { balconyFurniture, balconyLayout, isLoggia } from '../src/map/balcony.ts';
import { buildStreetWall } from '../src/map/streetFacade.ts';

for (const layer of [28, 122, 123, 125, 113]) {
  const space = balconyLayout(layer, 4, 3.2, 4);
  for (const [choice, name] of [[.1, 'planter'], [.27, 'rack'], [.44, 'table'], [.56, 'rail towel'], [.8, 'empty']]) {
    const faces = balconyFurniture(space, layer, choice, .42);
    if (name === 'empty' || (layer === 125 && name !== 'table') || (name === 'rack' && space.right-space.doorEnd <= 1.22)) {
      assert.equal(faces.length, 0);
      continue;
    }
    const points = faces.flatMap(f => f.points);
    assert(points.length > 0 && points.every(([x,y]) => x >= space.left && x <= space.right && y >= space.deck));
    const bottom = Math.min(...points.map(p => p[1]));
    if (name === 'planter') {
      assert(Math.abs(bottom - space.guard) < .023, 'the planter stands on the guard');
    } else if (name === 'rail towel') {
      const top = Math.max(...points.map(p => p[1]));
      assert(top >= space.guard && top < space.guard+.035, 'the towel lies over the top of the rail');
      assert(bottom < space.guard-.45 && points.some(p => p[2] > space.front+.05 && p[1] < space.guard-.4),
        'the striped front hangs below and outside the guard');
      assert(points.some(p => p[2] < space.front-.10 && p[1] < space.guard-.15), 'short return inside the rail');
      assert.equal(new Set(faces.map(f=>f.paint)).size,2,'two colours of cloth');
    } else {
      assert.equal(bottom, space.deck, 'the table and airer stand on the floor');
      assert(points.every(([x,,z]) => x > space.doorEnd && z >= space.back && z < space.front),
        'furniture leaves the door and the guard clear');
    }
    assert(faces.reduce((sum,f) => sum + f.points.length - 2, 0) <= (name === 'planter' ? 175 : 100), 'single household triangle budget');
  }
}
const flowerBox = sample => balconyFurniture(balconyLayout(123,4,3.2,4),123,.10,sample).filter(f => f.seasonal);
assert.deepEqual(flowerBox(.4),flowerBox(.4),'same household regrows the same flowers');
assert.notDeepEqual(flowerBox(.4).map(f=>f.points), flowerBox(.41).map(f=>f.points),'households grow different shapes');
assert(new Set(flowerBox(.4).map(f=>f.paint)).size >= 6,'leaf and blossom colours vary across a box');

// Inspect the game's emitted mesh, including household choices, clipping and seasonal paint.
const width = 12 * F_BAY[3], top = 23, fit = 14;
const w = 3 + (19 * 1024 + fit * 32 + LOOK.renovatedPanel + .1875) / 32768;
const points = [[0,0],[width,0],[width,top],[0,0],[width,top],[0,top]];
const wall = buildStreetWall({
  position: Float32Array.from(points.flatMap(([x,y])=>[x,y,0])),
  facade: Float32Array.from(points.flatMap(([x,y])=>[x,y,width,w])),
  color: new Float32Array(18).fill(.6),
}, new Float32Array(6).fill(1), Uint32Array.of(0,1));
const occupied = new Set(), limit = F_GROUND[3] + 4*F_STOREY[3]*(STOREY_FIT[0] + fit/31*STOREY_FIT[1]);
let plants = 0;
for (let i=0; i<wall.detail.length; i+=4) {
  if (!isLoggia(wall.detail[i]) || wall.detail[i+2] !== F_SURFACE.shopPaint) continue;
  const x = wall.facade[i], y = wall.facade[i+1];
  assert(y > F_GROUND[3] && y <= limit, 'only near lower balconies get household geometry');
  occupied.add(Math.floor(x/F_BAY[3]));
  if (wall.detail[i+3] === FLOWERS) plants++;
}
assert(occupied.size >= 3 && plants > 0, 'multiple households and seasonal plants reach the merged wall');
console.log('Verified balcony supports, door clearance, enclosed loggias, seasonal paint and household mesh size.');
