#!/usr/bin/env node
// Check the fixed ground order, surfaces, and the asphalt-grey pavement choice.
import assert from 'node:assert/strict';
import { COLORS, groundLayers, layerBuffers } from '../src/ground.ts';
import { deckStairs, groundStairs } from '../src/map/stairs.ts';
import { PITCH_LOOKS } from '../src/map/pitches.ts';

const poly = [[[[1, 1], [9, 1], [9, 9], [1, 9]]]];
const data = (areas = {}, roads = {}) => ({ areas, roads, rails: [] });
const make = (areas, roads) => groundLayers(data(areas, roads), { box: [0, 0, 10, 10] }).layers;
const layer = (layers, color, pattern) => layers.find((item) => item.color === color && item.pattern === pattern);

const layers = make({ dtm_yard: poly, dtm_green: poly, cover_grass: poly,
  park: poly, square_setts: poly, square: poly, square_asphalt: poly,
  square_loose: poly }, { road: poly });
const base = layer(layers, COLORS.pavement, 'asphalt');
const yard = layer(layers, COLORS.dtmYard, 'concrete');
const dtmGreen = layer(layers, COLORS.park, 'lawn');
const cover = layer(layers, '#84a05a', 'grass');
const setts = layer(layers, COLORS.squareSetts, 'setts');
const slabs = layer(layers, COLORS.square, 'slabs');
const loose = layer(layers, COLORS.dirt, 'gravel');
const road = layers.findLast((item) => item.color === COLORS.asphalt && item.pattern === 'asphalt');
for (const item of [base, yard, dtmGreen, cover, setts, slabs, loose, road]) assert.ok(item);
assert.ok(base.order < yard.order && yard.order < dtmGreen.order);
assert.ok(dtmGreen.order < cover.order && cover.order < slabs.order);
assert.ok(slabs.order < setts.order && setts.order < loose.order && loose.order < road.order);
assert.equal(COLORS.pavement, '#92908c');
assert.notEqual(COLORS.dtmYard, COLORS.pavement);

// Surveyed pavements lie over the greenery and the footways' ribbons, under the
// carriageways; a tram's own bed lies over the carriageway beside it.
const paved = make({ park: poly }, { path: poly, pavement: poly, pavement_asphalt: poly, sett: poly, road: poly, trambed: poly });
const ribbon = paved.find((item) => item.color === COLORS.path && item.pattern === 'mosaic');
const mosaic = paved.findLast((item) => item.color === COLORS.path && item.pattern === 'pavement');
const plain = paved.findLast((item) => item.color === COLORS.pavement && item.pattern === 'asphalt');
const bed = layer(paved, COLORS.trackBallast, 'gravel');
const carriageway = paved.findLast((item) => item.color === COLORS.asphalt && item.pattern === 'asphalt');
for (const item of [ribbon, mosaic, plain, bed, carriageway]) assert.ok(item);
assert.ok(!plain.base && ribbon.order < plain.order && plain.order < mosaic.order, 'surveyed pavements over the ribbons');
assert.ok(layer(paved, COLORS.park, 'grass').order < plain.order, 'surveyed pavements over the greenery');
assert.ok(mosaic.order < layer(paved, COLORS.sett, 'setts').order && mosaic.order < carriageway.order, 'carriageways over the pavements');
assert.ok(carriageway.order < bed.order, 'a tram bed over the carriageway');
assert.equal(road.order, carriageway.order, 'the carriageway slot is stable across tiles');

const sparse = make({ square_setts: poly, dtm_pitch: poly }, {});
assert.equal(layer(sparse, COLORS.squareSetts, 'setts').order, setts.order,
  'square sett slot must be stable across tiles');
assert.ok(layer(sparse, COLORS.pitch, 'pitch'));
assert.ok(!sparse.some((item) => item.color === COLORS.paint), 'DTM pitch has no painted outline');
const courts = groundLayers({ ...data({ pitch_clay: poly, pitch_blue: poly, pitch: poly }), marks: [[[2, 2], [8, 2]]] }, { box: [0, 0, 10, 10] }).layers;
const clay = courts.find((item) => item.color === PITCH_LOOKS.find(([k]) => k === 'pitch_clay')[1]);
const blue = courts.find((item) => item.color === PITCH_LOOKS.find(([k]) => k === 'pitch_blue')[1]);
const grass = layer(courts, COLORS.pitch, 'pitch');
const paint = courts.find((item) => item.color === COLORS.paint);
assert.ok(clay && blue && grass && paint, 'each pitch look and the painted lines are drawn');
assert.ok(clay.order < grass.order && blue.order < grass.order && grass.order < paint.order, 'grass pitches over other looks, lines on top');
assert.ok(paint.geometry.hold && Math.abs(paint.geometry.hold[2] - .12) < 1e-6, 'sports lines keep their existing hold');

// All paint shares sports lines' pixel-width hold. It carries the physical width,
// not wider CPU geometry: dashes, their gaps and the road's layout stay unchanged.
const roadEdge = { u: 'a', v: 'b', hw: 'primary', width: 14, lanes: 4, pts: [[10, 50], [90, 50]] };
const roadPoly = [[[[10, 43], [90, 43], [90, 57], [10, 57]]]];
const parking = [[[[20, 15], [40, 15], [40, 20], [20, 20]]]];
const paintData = { areas: { parking }, roads: { road: roadPoly }, rails: [{ kind: 'tram', pts: [[10, 80], [90, 80]] }], crossings: [[[50, 40], [50, 60]]] };
const opts = { box: [0, 0, 100, 100], edges: [roadEdge], parkingZones: ['RES'] };
for (const height of [null, (x, y) => .002 * x * x + .01 * y]) {
  const result = groundLayers(paintData, { ...opts, height });
  const held = result.layers.filter(l => l.geometry.hold);
  assert.deepEqual([...new Set(held.map(l => Math.round(l.geometry.hold[2] * 100)))].sort((a, b) => a - b), [13, 15, 50], 'lane, bay and zebra widths');
  for (const { geometry: g } of held) {
    assert.equal(g.hold.length, g.position.length, 'terrain-added vertices also have hold offsets');
    assert.ok(g.hold.every(Number.isFinite));
    for (let i = 2; i < g.hold.length; i += 3) assert.ok(g.hold[i] > 0);
  }
  // A kerbside row's zone line (parking.ts kerbPaint) joins the bay lines of its zone.
  const blueOf = (r) => r.layers.find(l => l.color === '#3d7be0')?.geometry.position.length ?? 0;
  const withRow = groundLayers(paintData, { ...opts, height, kerbPaint: [{ cat: 'RES', pts: [[15, 44], [45, 44]] }] });
  assert.ok(blueOf(withRow) > blueOf(result), 'a kerbside row in a residents\' zone gets a blue line');
  const rail = result.layers.find(l => l.color === COLORS.steel);
  assert.ok(rail && !rail.geometry.hold, 'rails keep their physical width');
  // The straight lane dividers really are 13 cm wide before the shader widens them.
  const lane = held.find(l => Math.abs(l.geometry.hold[2] - .13) < 1e-6);
  for (let i = 0; i < lane.geometry.hold.length; i += 3) assert.ok(Math.hypot(lane.geometry.hold[i], lane.geometry.hold[i + 1]) <= .06501);
  assert.ok(!result.layers.some(l => l.pattern === 'tramBed'), 'tracks in the street lie in its own surface');
  assert.equal(rail.geometry.trackCoord.length, rail.geometry.position.length / 3, 'track coordinates survive terrain refinement');
  assert.ok(rail.geometry.trackCoord.every(Number.isFinite));
  assert.equal(Math.min(...rail.geometry.trackCoord), 0);
  assert.equal(Math.max(...rail.geometry.trackCoord), 1);
  const buffers = layerBuffers(result);
  assert.ok(buffers.includes(rail.geometry.trackCoord.buffer), 'worker transfers the rail profile');
  assert.ok(held.every(l => buffers.includes(l.geometry.hold.buffer)), 'worker transfers include paint attributes');
  const moved = structuredClone(result, { transfer: buffers });
  assert.ok(buffers.every(b => b.byteLength === 0), 'no copied or retained worker buffers');
  assert.ok(moved.layers.filter(l => l.geometry.hold).every(l => l.geometry.hold.length === l.geometry.position.length));
}

// Bridge/tunnel fixtures cover a whole rectangular mask; no canvas rasterisation
// is under test here. Their road paint follows the same rule as the ground's.
globalThis.OffscreenCanvas = class {
  constructor(w, h) { this.w = w; this.h = h; }
  getContext() { return { beginPath() {}, moveTo() {}, lineTo() {}, closePath() {}, fill() {},
    getImageData: () => ({ data: new Uint8ClampedArray(this.w * this.h * 4).fill(255) }) }; }
};
try {
  const levelPoly = [[[[0, 0], [100, 0], [100, 100], [0, 100]]]];
  // At a split stairway the lower flight can retain its original tunnel
  // tag. Both flights belong on the ramp, clear of the street below.
  {
    const walk = [
      { hw: 'steps', level: 1, tunnel: true, u: 'a', v: 'b', width: 3, pts: [[20, 50], [24, 50]] },
      { hw: 'steps', level: 1, u: 'c', v: 'b', width: 3, pts: [[30, 50], [24, 50]] },
      { hw: 'footway', level: 1, u: 'c', v: 'd', width: 3, pts: [[30, 50], [33, 50]] },
      { hw: 'footway', level: 2, u: 'd', v: 'e', width: 3, pts: [[33, 50], [33, 60]] },
    ];
    const stairs = deckStairs(walk);
    assert.deepEqual(stairs.openings.map(o => o.levels), [[1, 2]]);
    assert.equal(groundStairs(walk).length, 0);
    const { layers } = groundLayers({ ...data(), deckStairs: stairs }, {
      box: [0, 0, 100, 100], height: () => 0,
      levels: [{ kind: 'bridge', level: 1, polys: levelPoly, height: x => 5 + .52 * (x - 20) }],
    });
    const stone = layer(layers, COLORS.stairStone, 'stairStone');
    assert.equal(stone.level, 1);
    const { position, index } = stone.geometry;
    const count = Math.round(4 * .52 / .17) + Math.round(6 * .52 / .17);
    assert.equal(index.length, count * 24, 'one top, riser and two sides per step');
    assert.equal(layer(layers, COLORS.stairNose, 'concrete').geometry.index.length, count * 6);
    for (let i = 1; i < position.length; i += 48) {
      assert.equal(position[i], position[i + 6], 'level tread');
      if (i > 1) assert.ok(Math.abs(position[i] - position[i - 48] - .17) < .01, 'even risers');
    }
  }
  const railway = { kind: 'rail', pts: [[10, 50], [90, 50]] };
  const railwayOpts = { box: [0, 0, 100, 100], height: () => 0,
    levels: [{ kind: 'bridge', level: 1, polys: levelPoly, height: () => 10 }] };
  const railLayers = (tile) => groundLayers(tile, railwayOpts).layers
    .filter(l => l.pattern === 'railHead' && l.geometry.index.length);
  // A footbridge has no car edges. Its footprint alone must not lift the railway.
  for (const bridgeTracks of [undefined, []]) {
    const rails = railLayers({ ...data(), rails: [railway], bridgeTracks });
    assert.ok(rails.length && rails.every(l => l.level === undefined), 'railway beneath a footbridge stays on the ground, including older maps');
    assert.ok(rails.every(l => l.geometry.position.every((v, i) => i % 3 !== 1 || Math.abs(v - .16) < 1e-5)), 'rail heads stand 16 cm above the ground');
  }
  const elevated = { level: 1, pts: railway.pts };
  const raisedTile = { ...data(), rails: [railway], bridgeTracks: [elevated] };
  // The deck surface floats above its slab, but the steel must meet
  // both ground approaches at the same height on both sides of the gauge.
  const jointLayers = groundLayers({ ...raisedTile, bridgeTracks: [{level:1,pts:[[30,50],[70,50]]}] },
    // Limit the slab to the assigned span. A larger slab carries the
    // adjoining track to its edge via railContinuations.
    { ...railwayOpts, height: () => 10, levels: [{ ...railwayOpts.levels[0],
      polys: [[[[30, 45], [70, 45], [70, 55], [30, 55]]]] }] }).layers.filter(l => l.pattern === 'railHead');
  for (const x of [30,70]) {
    const sides = new Set();
    for (const l of jointLayers) {
      const p = l.geometry.position;
      for (let i=0; i<p.length; i+=3) if (Math.abs(p[i]-x)<.001) {
        assert.ok(Math.abs(p[i+1]-10.16)<.001, 'steel meets at the approach grade');
        sides.add([l.level ?? 0, Math.sign(p[i+2]+50)].join(','));
      }
    }
    assert.equal(sides.size,4);
  }
  const raisedRails = railLayers(raisedTile);
  assert.equal(raisedRails.length, 1, 'assigned railway is drawn once, without a duplicate on the ground');
  assert.equal(raisedRails[0].level, 1);
  assert.ok(raisedRails[0].exact, 'the deck mask cannot clip a rail head at an oblique joint');
  assert.ok(raisedRails[0].geometry.position.every((v, i) => i % 3 !== 1 || Math.abs(v - 10.28) < 1e-4), 'assigned railway follows the bridge deck');
  const crossing = { kind: 'rail', pts: [[50, 10], [50, 90]] };
  const crossingRails = railLayers({ ...raisedTile, rails: [railway, crossing] });
  const groundCrossing = crossingRails.find(l => l.level === undefined);
  assert.deepEqual(groundCrossing?.geometry.position, railLayers({ ...data(), rails: [crossing] })[0].geometry.position,
    'another railway passes beneath the assigned railway bridge without a gap');
  for (const kind of ['bridge', 'tunnel']) {
    const levelOpts = { ...opts, edges: [{ ...roadEdge, [kind]: true, level: 1 }],
      levels: [{ kind, level: 1, polys: levelPoly, height: () => kind === 'bridge' ? 5 : -5 }] };
    const result = groundLayers(data(), levelOpts);
    const paint = result.layers.filter(l => l.color === COLORS.paint);
    assert.equal(paint.length, 2, `${kind} has dashed and solid paint`);
    assert.ok(paint.every(l => l.geometry.hold && Math.abs(l.geometry.hold[2] - .13) < 1e-6));
    const detailed = groundLayers(data(), { ...levelOpts, fine: 2 }).layers.filter(l => l.level === 1);
    const economy = groundLayers(data(), { ...levelOpts, fine: 4 }).layers.filter(l => l.level === 1);
    assert.ok(detailed.length, `${kind} fixture has a raised/underground level`);
    assert.deepEqual(economy, detailed, `${kind} keeps full geometry precision on economy ground`);
  }
  // A separate pedestrian bore on the same level leaves the railway arch intact.
  {
    const mouth = groundLayers({ ...data(), bridgeTracks: [
      { level: -2, pts: [[22, 10], [22, 40]] },
      { level: -1, pts: [[20, 10], [20, 40]] }
    ] }, {
      box: [0, 0, 40, 40], fine: 2, height: (x, y, side) => side === 2 || (side !== 0 && y > 12) ? 10 : 0,
      steps: [{ label: 2, polys: [[[[10, 12], [20, 12], [20, 14], [38, 14], [38, 40], [10, 40]]]] }],
      tunnelWays: [{ level: -1, tunnel: true, pts: [[35, 10], [35, 40]] }],
      levels: [{
        // The lower railway overlaps the right half of the mouth in plan.
        kind: 'tunnel', level: -2, height: () => -4, polys: [[[[20, 10], [26, 10], [26, 40], [20, 40]]]]
      }, { kind: 'tunnel', level: -1, height: () => 0, polys: [
        [[[15, 10], [25, 10], [25, 40], [15, 40]]], [[[32, 10], [38, 10], [38, 40], [32, 40]]]
      ] }]
    });
    const pos = mouth.layers.find(l => l.aboveOnly).geometry.position;
    const top = x => Math.max(...pos.filter((_, i) => i % 3 === 1 && Math.abs(pos[i-1] - x) < .25));
    assert.ok(top(20) > 8 && top(15) > 3 && top(15) < 5);
    assert.ok(top(35) > 3 && top(35) < 4.4);
    assert.ok(pos.some((z, i) => i % 3 === 1 && z > 8 && pos[i-1] === 20 && pos[i+1] < -12 && pos[i+1] > -14),
      'the return between staggered railway headwalls clears the train');
    assert.ok(top(22) > 7, 'the lower bore does not cut off the right half of the upper arch');
    const rim = mouth.layers.find(l => l.solid && l.color === '#b8afa0').geometry;
    const front = [];
    for (let i = 0; i < rim.position.length; i += 3) {
      if (rim.normal[i+2] > .999) front.push([rim.position[i], rim.position[i+2]]);
    }
    assert.ok(front.some(([x]) => x < 16) && front.some(([x]) => x > 24));
    assert.ok(front.every(([, z]) => Math.abs(z + 11.84) < .001),
      'both jambs and the crown share one face across the two-metre setback');
    const heights = new Map();
    for (let i = 0; i < pos.length; i += 3) {
      const [x, h, z] = pos.subarray(i, i + 3);
      if (x > 26 || !h) continue;
      const key = x + ',' + z;
      if (heights.has(key)) assert.equal(h, heights.get(key), 'adjacent panels share a crown vertex');
      heights.set(key, h);
    }
  }
  // Vítkov's wing wall changes owner a few millimetres from a shared
  // outline. Different base meshes used to leave a strip open to the sky.
  for (const fine of [2, 4]) {
    const cut = groundLayers({ ...data(), bridgeTracks: [{ level: -1, pts: [[20, 10], [20, 40]] }] }, {
      box: [0, 0, 40, 40], fine, height: (x, y, side) => side === 2 || (side !== 0 && side !== 3 && y > 12) ? 10 : 0,
      steps: [
        { label: 2, polys: [[[[10, 12], [30, 12], [30, 40], [10, 40]]]] },
        { label: 3, polys: [[[[10, 8], [13.71, 8], [13.71, 12.005], [10, 12]]]] }
      ],
      levels: [{ kind: 'tunnel', level: -1, height: () => 0, polys: [[[[17, 10], [23, 10], [23, 40], [17, 40]]]] }]
    });
    const panels = [];
    for (const { wall, geometry: { position: p } } of cut.layers) {
      if (!wall) continue;
      for (let i = 0; i < p.length; i += 12) {
        if (Math.abs(p[i+2]+12) > .01 || Math.abs(p[i+5]+12) > .01 || p[i+7]-p[i+1] < 9) continue;
        panels.push([Math.min(p[i], p[i+3]), Math.max(p[i], p[i+3])]);
      }
    }
    let end = 10;
    for (const [a, b] of panels.sort((a, b) => a[0]-b[0])) {
      if (a > end + .0001) break;
      end = Math.max(end, b);
    }
    assert.ok(end >= 14, 'the wall stays closed across the ownership change');
  }
  // Both tram tracks have grooves at the entrance and on the shared tunnel floor.
  {
    const rails = [18, 22].map(x => ({ kind: 'tram', tunnel: true, pts: [[x, 0], [x, 40]] }));
    const deckRails = rails.map(({ pts }) => ({ level: -1, pts }));
    const { layers } = groundLayers({ areas: {}, roads: {}, rails, deckRails }, {
      box: [0, 0, 40, 40], height: (x, y) => y < 10 ? 0 : 6,
      levels: [{ kind: 'tunnel', level: -1, height: () => 0, polys: [[[[15, 0], [25, 0], [25, 40], [15, 40]]]] }],
    });
    const grooves = layers.filter(l => l.pattern === 'groovedRail');
    for (const below of [false, true]) {
      const layer = grooves.find(l => !!l.tunnel === below);
      assert.ok(layer);
      const xs = layer.geometry.position.filter((_, i) => i % 3 === 0);
      assert.ok(Math.min(...xs) < 18 && Math.max(...xs) > 22);
      if (below) assert.equal(layer.level, -1);
    }
  }
  // A 10 m wide bore passing under a transverse wall. A jamb snapped
  // to the nearest ground vertex can leave daylight beside the lining.
  for (const fine of [2, 4]) {
    const mouth = groundLayers(data(), {
      box: [0, 0, 40, 40], fine, height: (x, y, side) => side === 2 || (side !== 0 && y > 12) ? 8 : 0,
      steps: [{ label: 2, polys: [[[[10, 12], [30, 12], [30, 40], [10, 40]]]] }],
      edges: [{ ...roadEdge, tunnel: true, level: -1, pts: [[20, 10], [20, 40]] }],
      levels: [{ kind: 'tunnel', level: -1, height: () => 0, polys: [[[[15, 10], [25, 10], [25, 40], [15, 40]]]] }]
    });
    const opening = mouth.layers.find(l => l.aboveOnly).geometry.position;
    const x = opening.filter((_, i) => i % 3 === 0);
    const top = Math.max(...opening.filter((_, i) => i % 3 === 1));
    assert.ok(Math.abs(Math.min(...x) - 15.12) < .01 && Math.abs(Math.max(...x) - 24.88) < .01);
    assert.ok(top > 4 && top < 4.2, 'the lintel overlaps the low edge of the soffit');
    let lintel = false, jamb = false;
    for (const { wall, outsideTunnel, geometry: g } of mouth.layers) {
      if (!wall) continue;
      assert.equal(g.uv.length, g.position.length / 3 * 2);
      for (let k = 0; k < (outsideTunnel ?? g.index.length); k++) {
        const i = g.index[k] * 3, [x, h, z] = g.position.subarray(i, i + 3);
        if (x > 16 && x < 24 && Math.abs(z + 12) < .01) {
          assert.ok(h > 2.5, 'lane is open');
          if (h < 5) lintel = true;
        }
        if (x > 15 && x < 15.3 && z < -13 && h < 1) jamb = true;
      }
    }
    assert.ok(lintel && jamb, 'the chase camera still sees the lintel and jamb once the car is in the bore');
  }
  // With a real road merge, the longer bore's wall must not cut
  // through the adjoining lane. Stacked tunnels keep their linings.
  const lining = (z, joins) => groundLayers(data(), {
    box: [0, 0, 40, 40], height: () => 12, paint: false,
    edges: [
      { ...roadEdge, tunnel: true, level: -1, pts: [[16, 0], [19, 30]] },
      { ...roadEdge, tunnel: true, level: -2, pts: [[22, 10], [joins ? 19 : 23, 30]] },
    ],
    levels: [
      { kind: 'tunnel', level: -1, height: () => 0, polys: [[[[12, 0], [20, 0], [20, 40], [12, 40]]]] },
      { kind: 'tunnel', level: -2, height: () => z, polys: [[[[18, 10], [26, 10], [26, 30], [18, 30]]]] },
    ],
  }).layers.find(l => l.level === -1 && l.tunnelFinish === 'wall').geometry.position;
  const divides = p => p.some((x, i) => i % 3 === 0 && Math.abs(x - 20) < .1 && p[i+2] < -14 && p[i+2] > -26);
  assert.ok(divides(lining(0, false)));
  assert.ok(divides(lining(6, true)));
  assert.ok(!divides(lining(0, true)));
} finally { delete globalThis.OffscreenCanvas; }
console.log('Ground layer order, fixed slots, patterns, and pavement palette passed');
console.log('Paint: ground/bay/zebra/bridge/tunnel hold widths, terrain vertices, physical rails and worker transfers passed');
