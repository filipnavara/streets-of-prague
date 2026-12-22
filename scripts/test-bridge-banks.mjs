import assert from 'node:assert/strict';
import { test } from 'node:test';
import './offline-city.mjs';
import { groundLayers } from '../src/ground.ts';
import { WalkGraph } from '../src/network.ts';

const { Crowd } = await import('../src/people.ts');
const rect = (x0, y0, x1, y1) => [[[[x0,y0], [x1,y0], [x1,y1], [x0,y1]]]];

function rectangleMask(t) {
  // The only mask here is one rectangle. Sample it at cell centres.
  globalThis.OffscreenCanvas = class {
    constructor(w, h) { this.w = w; this.h = h; }
    getContext() {
      const xs = [], ys = [], data = new Uint8ClampedArray(this.w * this.h * 4);
      const point = (x,y) => { xs.push(x); ys.push(y); };
      return { beginPath() {}, moveTo: point, lineTo: point, closePath() {}, getImageData: () => ({data}),
        fill: () => {
          for (let j = Math.min(...ys); j < Math.max(...ys); ++j)
            data.fill(255, 4*(j*this.w + Math.min(...xs)), 4*(j*this.w + Math.max(...xs)));
        } };
    }
  };
  t.after(() => { delete globalThis.OffscreenCanvas; });
}

test('soil at a crossing supports the shoulder without pulling the traffic lane down to it', t => {
  rectangleMask(t);
  const box = [-10,-10,40,40], polys = rect(0,-5,30,5);
  const height = (x,y) => y < -4.8 ? 12.76 : 4;
  const deckSurface = { road: polys, pavement: [], backfill: rect(0,-8,30,-4.8) };
  const level = { polys, kind: 'bridge', height: () => 13, level: 1, deckSurface, roads: true };
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [] },
    { box, height, fine: 1, levels: [level] });
  let samples = 0;
  for (const layer of layers) {
    if (layer.level !== 1 || layer.pattern !== 'asphalt') continue;
    const pos = layer.geometry.position;
    for (let i = 0; i < pos.length; i += 3) {
      if (pos[i] < 4 || pos[i] > 26 || pos[i + 2] < 4) continue;
      assert.ok(pos[i + 1] >= 12.99, 'the side bank is a separate grade');
      samples++;
    }
  }
  assert.ok(samples > 4);
});

test('a seat reaches from the descending masonry to the slab without raising the deck', t => {
  rectangleMask(t);
  const box = [-10,-10,40,40], polys = rect(0,-5,30,5);
  const seat = [[6,4,191], [9,4,190], [9,4.6,190], [6,4.6,191]];
  const level = { polys, kind:'bridge', height:() => 12, level:1, bearingSeats:[seat] };
  const { layers } = groundLayers({ areas:{}, roads:{}, rails:[], ref:180 },
    { box, height:() => 4, fine:1, levels:[level] });
  const slab = layers.find(l => l.slab && l.level === 1).geometry.position;
  for (const [x,y,z] of seat) {
    const heights = [];
    for (let i = 0; i < slab.length; i += 3) {
      if (Math.hypot(slab[i] - x, slab[i+2] + y) < 1e-4) heights.push(slab[i+1]);
    }
    assert.ok(heights.length >= 2);
    assert.ok(Math.min(...heights) < z - 180);
    assert.ok(Math.min(...heights) > z - 180.25);
    assert.ok(Math.max(...heights) > 11.4 && Math.max(...heights) < 12);
  }
});

test('both shoulders of a measured span stay outside the lanes even over a lower street', () => {
  const [e] = new WalkGraph().add([{
    id:'a>b', u:'a', v:'b', width:7, hw:'secondary', pts:[[0,0],[30,0]],
    bridge:true, level:1, deckMargin:5.1,
  }]);
  const crowd = Object.assign(Object.create(Crowd.prototype), {
    sides: () => { throw new Error('queried the lower street'); }, grid:{ at: () => 0 },
  });
  for (const side of [-1, 1]) for (const lane of [0, .5, 1]) {
    const spot = crowd.spot({e, fwd:true, side, lane, s:15, dodge:0});
    assert.ok(-side * spot.y >= 3.9 && -side * spot.y <= 4.46);
  }
  e.level = 0;
  crowd.sides = () => null;
  assert.ok(crowd.lane({ e, side:1, lane:1, s:15 }) < 3.5);
});

test('a fence under an elevated footway only stops crowds on its own level', async t => {
  const { fences } = await import('../src/fences.ts');
  const crowd = Object.assign(Object.create(Crowd.prototype), { grid:{ at: () => 0 } });
  const calls = [];
  t.mock.method(fences, 'blocks', (x, y, r, up, z) => {
    calls.push(z);
    return x > 0 && (z == null || z < 4);
  });
  const move = gz => {
    const p = { x:0, y:0, gz, pause:0, s:0, fwd:true, speed:1, cap:1, dodge:0, dodgeTo:0, e:{path:{length:50}} };
    crowd.spot = () => ({x:1, y:0, ang:0});
    crowd.follow(p, .1);
    return p.x;
  };
  assert.equal(move(0), 0);
  assert.ok(move(10) > 0);
  assert.ok(calls.includes(10));
});
