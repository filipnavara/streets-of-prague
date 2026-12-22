import { test } from 'node:test';
import assert from 'node:assert/strict';
import { stairLinks, fitStairs, squareFlight, stairBoxes, stairClearance, stairDetail, stairSeeds, stairWallLines, stairSideBands, withStairs } from '../src/map/stairFit.ts';
import { coarseGround, withRamps } from '../src/terrain.ts';
import { bridgeFlightGeometry, bridgeOpening, landingCuts } from '../src/map/bridgeFlights.ts';
import { notSurveyed, stairLandings, surveyedStairGeometry } from '../src/map/stairs.ts';
import { groundLayers } from '../src/ground.ts';
import { withBridgeWalk } from '../src/map/bridgeWalk.ts';

const box = [0, 0, 40, 40];

test('a returning bridge stair has its own continuous floor and a flat landing on the deck', () => {
  const ramp = { w: 2, stairTo: 1, pts: [
    [0, 0, 181], [4.65, 0, 183.5], [5, 0, 183.5], [5, .35, 183.5],
    [5, 2.65, 183.5], [5, 3, 183.5], [4.65, 3, 183.5], [1, 3, 185.5], [0, 3, 185.5],
  ] };
  const read = withRamps(() => 0, [ramp], 180);
  assert.equal(read(0, 0), 1);
  assert.equal(read(0, 3), 5.5);
  assert.equal(read(.5, 3), 5.5);
  assert.equal(read(5, 1.5), 3.5);
  assert.ok(Number.isNaN(read(2, 1.5)), 'no invented level between the two runs');
  assert.ok(Number.isNaN(read(-.1, 0)), 'no extension behind the foot');
  for (const [x, y, h] of ramp.pts) assert.ok(Math.abs(read(x, y) - (h - 180)) < .001);
  const { body, stone, edges } = bridgeFlightGeometry(ramp, 180);
  for (const mesh of [body, stone, edges]) {
    assert.ok(mesh.index.length);
    assert.ok(mesh.normal.every(Number.isFinite));
    assert.equal(mesh.normal.length, mesh.position.length);
    assert.ok(mesh.index.every(i => 3 * i < mesh.position.length));
  }
  for (let i = 0; i < body.position.length; i += 3) {
    const [x, z, y] = body.position.subarray(i, i + 3);
    const gap = z - read(x, -y);
    assert.ok(gap > 0 && gap < .21, 'visible tread stays within a riser of the walking grade');
  }
  assert.deepEqual(landingCuts([.5, 0], [.5, 6], [bridgeOpening(ramp)]).sort(), [1/3, 2/3]);
  // Only an independently confirmed pier extends to the pavement. Its
  // texture follows the wall, and the walk and the stair treads stay put.
  const supported = { ...ramp, pier: [[[[2, -1], [4, -1], [4, 1], [2, 1]]]] };
  const solid = bridgeFlightGeometry(supported, 180, () => .8);
  assert.deepEqual(solid.body, body);
  assert.deepEqual(solid.edges, edges);
  assert.equal(stone.uv, undefined);
  assert.equal(solid.stone.uv.length, solid.stone.position.length * 2 / 3);
  assert.ok(solid.stone.uv.every(Number.isFinite));
  const bottom = mesh => Math.min(...mesh.position.filter((_, i) => i % 3 === 1));
  assert.ok(bottom(stone) > .6);
  assert.ok(bottom(solid.stone) < .4);
});
const path = { hw: 'footway', pts: [[20, 22], [20, 18]], width: 3 };
// A rectangular survey sliced obliquely into two wedges and a middle tread.
const flight = {
  t: [
    [200, 19,18, 21,18, 19,20],
    [200.64, 19,20, 21,18, 21,20, 19,22],
    [201.28, 19,22, 21,20, 21,22],
  ],
  n: [[200.64, 19,20, 21,18], [201.28, 19,22, 21,20]],
};
const raw = (x,y) => 100 + .32*(y-18) + .15*(x-20);
const fit = (paths = [path], blocked) => fitStairs([flight], paths, box, raw, 100, blocked);

test('the path sets the width, the terrain sets uphill and both landings are level', () => {
  const fits = fit();
  assert.equal(fits.length, 1);
  const height = withStairs(raw, fits, 100);
  const { t, n } = squareFlight(fits[0]);
  assert.equal(t.length, 8);
  for (const [h,x,y,u,v] of n) {
    assert.equal(y, v);
    assert.equal(Math.abs(u-x), 3);
    assert.ok(h-100 > height(x,y));
  }
  for (const x of [18.5, 20, 21.5]) {
    assert.equal(height(x,17), 100);
    assert.ok(Math.abs(height(x,23)-101.28) < 1e-6);
    assert.equal(height(x,20,1), raw(x,20));
  }
  assert.equal(height(20,25), raw(20,25));
  assert.equal(height(23,20), raw(23,20));
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [], flights: [{ t,n }], ref: 100 }, { box, height });
  assert.deepEqual(layers.filter(l => l.stair).map(l => l.pattern), ['stairStone', 'concrete']);
});

test('reject offset and elevated paths, nearby roads and competing landings', () => {
  assert.deepEqual(fit([{ ...path, pts: [[21,18],[21,22]] }]), []);
  assert.deepEqual(fit([{ ...path, bridge: true }]), []);
  assert.deepEqual(fit([path], (_,y) => y < 16), []);
  assert.deepEqual(fitStairs([flight, flight], [path], box, raw, 100), []);
});

test('treads meet both drifting pavement edges without widening into junctions', () => {
  const left = y => 18.4 + .05 * (y - 18);
  const right = y => 21.4 + .03 * (y - 18);
  const paved = (x, y) => x >= left(y) && x <= right(y);
  const match = inside => fitStairs([flight], [path], box, raw, 100, undefined, inside)[0];
  const f = match(paved);
  const { t, n } = squareFlight(f);
  for (const [,a,y,b,,c,v,d] of t) {
    assert.ok(Math.abs(a - right(y)) < .001 && Math.abs(b - left(y)) < .001);
    assert.ok(Math.abs(c - left(v)) < .001 && Math.abs(d - right(v)) < .001);
  }
  for (const [,a,y,b] of n) assert.ok(Math.abs(a - right(y)) < .001 && Math.abs(b - left(y)) < .001);
  assert.equal(match((x,y) => y > 21 || paved(x,y)).edges, undefined);
});

test('surveyed stair sides meet the slope at every corner', () => {
  const fits = fit();
  const height = withStairs(raw, fits, 100);
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [], flights: [squareFlight(fits[0])], ref: 100 }, { box, height });
  const { position, normal } = layers.find(l => l.pattern === 'stairStone').geometry;
  let bottoms = 0;
  for (let i = 0; i < position.length; i += 3) {
    if (normal[i+1]) continue;
    const clearance = position[i+1] - height(position[i], -position[i+2]);
    assert.ok(clearance >= -.006, 'stone below the landing would show from the side');
    if (clearance <= 0) bottoms++;
  }
  assert.equal(bottoms, fits[0].count * 8);
});

test('survey profile gives the walking ramp and the stone the same landing and taper', () => {
  const f = {
    x: 0, y: 0, dx: 1, dy: 0, half: 1.5, length: 2, count: 3, low: 190, high: 190.32, index: 0,
    profile: [[0,190],[.4,190.16],[1.6,190.16],[2,190.32]],
    edges: [[-1,1],[-1,1.1],[-1,1.4],[-1,1.5]],
    margin: 1, approaches: [[2,189.9],[1,190.32]],
  };
  const read = withStairs(() => 16, [f], 180);
  assert.equal(read(0,0,4), 10);
  assert.equal(read(0,0,1), 16);
  assert.equal(read(-3,0), 16);
  assert.ok(Math.abs(read(-1,0)-9.95)<1e-6);
  assert.ok(Math.abs(read(1,1.25)-10.16)<1e-6);
  assert.equal(read(1,-2), 16);
  const { t,n } = squareFlight(f);
  assert.equal(n.length, 2);
  assert.equal(t[0][0], t[1][0]);
  assert.deepEqual(t[1].slice(1,5), [.4,-1,.4,1.1]);
  assert.deepEqual(t[1].slice(5), [1.6,1.4,1.6,-1]);
});

function steps(x, low, index) {
  return {
    x, y:0, dx:1, dy:0, half:1, length:1, count:2, index, low, high:low+.32,
    profile:[[0,low],[.5,low+.16],[1,low+.32]],
    edges:[[-.5,.5],[-.75,.75],[-1,1]],
    margin:1, approaches:[[1,low],[1,low+.32]],
  };
}

test('a continuing retaining wall separates the pavement from the foot of the stairs', () => {
  const f = { ...steps(0, 200, 1), length: 6, half: 1, margin: 1.5, high: 203,
    profile: [[0,200],[3,201.5],[6,203]], edges: [[-1,1],[-1,1],[-1,1]],
    sides: [[203,203,203], null], sideWidths: [3,0], wallSide: 0 };
  const base = (x,y,upper) => upper || y < -1.3 ? 23 : 20;
  const read = withStairs(base, [f], 180);
  assert.equal(read(-.5, -1.31), 23);
  assert.equal(read(0, -1.3, 5), 23);
  assert.equal(read(0, -1.3), 20);
  assert.equal(read(0, -1), 20);
  assert.equal(read(3, -1), 21.5);
  assert.ok(withStairs(base, [{...f, wallSide: undefined}], 180)(0, -1.31) < 23);
});

test('a vertical face under the coping keeps the seaward path off the stair slope', () => {
  for (const sign of [-1, 1]) {
    const side = sign > 0 ? 1 : 0;
    const f = { ...steps(0, 200, 1), length: 6, half: 1, margin: 1.5, high: 203,
      profile: [[0,200],[3,201.5],[6,203]], edges: [[-1,1],[-1,1],[-1,1]],
      lowerWall: side, wallSide: 1-side };
    const read = withStairs(() => 20, [f], 180);
    assert.equal(read(4, sign), 22);
    assert.equal(read(4, sign*1.25), 20);
    assert.equal(read(5.9, sign*1.5), 20);
    assert.ok(read(4, -sign*1.25) > 21);
  }
});

test('a measured shelf keeps the upper walk beside a flight without lifting the stone or the lower landing', () => {
  const f = { ...steps(0, 200, 1), length: 6, half: 1, margin: 1.5, high: 203,
    profile: [[0,200],[3,201.5],[6,203]], edges: [[-1,1],[-1,1],[-1,1]],
    sides: [[203,203,203], null], sideWidths: [3,0] };
  const base = (x,y) => y < -1 ? 22.4 : 20;
  const read = withStairs(base, [f], 180);
  assert.equal(read(1, -2.75), 23);
  assert.equal(read(1, -4), 22.4);
  assert.equal(read(1, 2.75), 20);
  assert.equal(read(1, -1), 20.5);
  assert.equal(read(-.5, 0), 20);
  assert.equal(read(1, -2.75, true), 22.4);
  assert.equal(withStairs(() => 20, [f], 180)(1, -2.75), 20);
  assert.equal(withStairs(base, [{...f, sideWidths: undefined}], 180)(1, -2.75), 22.4);
  assert.ok(stairBoxes([f])[0][1] <= -4);
});

test('a verified lower walk continues alongside the high end of a flight without lowering the landing', () => {
  const f = { ...steps(0, 200, 1), length: 6, half: 1, margin: 1.5, high: 203,
    profile: [[0,200],[3,201.5],[6,203]], edges: [[-1,1],[-1,1],[-1,1]],
    sides: [null, [200,200,200]], lowerSides: [false, true],
    approaches: [[1,200],[1,203]], fades:[[1,3],[1,5]] };
  const base = (x,y) => y > 1 && y < 1.7 && x > 4 ? 22.7 : 20;
  const read = withStairs(base, [f], 180);
  assert.equal(read(5, 1.6), 20);
  assert.equal(read(7, 1.6), 20);
  assert.equal(read(8, 1.75), 20);
  assert.equal(read(5, 1), 22.5);
  assert.equal(read(7, 0), 23);
  assert.equal(read(7, 1.6, true), 22.7);
  assert.equal(read(12, 1.6), 22.7);
  assert.ok(read(7, -1.6) > 21);
  assert.ok(withStairs(base, [{...f, lowerSides: undefined}], 180)(7, 1.6) > 22);
});

test('the overhead tunnel mask follows a lowered flight and its neighbouring landing', () => {
  const f = { ...steps(8,200,-1), y:8, dx:0, dy:-1, fades:[[1,5],[1,2]] };
  const boxes = stairBoxes([f]);
  assert.deepEqual(boxes,[[6,5,10,13]]);
  const hm = new Float32Array(7*7).fill(22);
  const sample = withStairs(() => 22, [f], 180);
  const { position } = coarseGround(hm,[0,0,24,24],7,4,{ sample, boxes });
  // Both triangles in each cell touched by the step stay below it.
  for (const j of [1,2,3]) for (const i of [1,2,3])
    assert.ok(position[3*(7*j+i)+1] < 20);
  assert.ok(position.at(-2) > 21.6);
  assert.equal(hm[2*7+2],22);
  assert.deepEqual(stairBoxes(undefined),[]);
});

test('overlapping landings are continuous and cannot displace neighbouring stone', () => {
  const a = steps(0,200,0), b = steps(1.5,200.5,-1);
  const own = withStairs(() => 19,[a,b],180);
  const next = withStairs(() => 19,[b,a],180);
  assert.ok(Math.abs(own(1.25,0)-20.41)<1e-8);
  for (const f of [a,b]) {
    for (const [s,h] of f.profile)
      assert.ok(Math.abs(own(f.x+s,.4)+180-h)<1e-8);
  }
  for (let x=0; x<2.5; x+=.01) {
    for (const w of [0,.8,1.3]) assert.ok(Math.abs(own(x,w)-next(x,w))<1e-9);
    assert.ok(Math.abs(own(x,0)-own(x+.01,0))<.01);
  }
});

test('a neighbouring tile shares the path and tree clearance, without a second flight', () => {
  const f = { ...steps(5,200,-1), y:8, dx:0, dy:1 };
  const clear = stairClearance([f]);
  assert.deepEqual(stairSeeds([f]), [5,8,5,8.5,5,9]);
  assert.ok(clear(5,8.6) && clear(5,7.2) && clear(5,10));
  assert.ok(!clear(7,8.6) && !clear(5,11));
  assert.equal(stairClearance(fit()), undefined);
  assert.deepEqual(stairSeeds(fit()), []);
});

test('a walkway under a bridge preserves the flight and blends back on the approach', () => {
  const fits = [steps(0,200,0)];
  const base = withStairs(() => 19,fits,180);
  const path = { box:[-5,-2,5,2], segments:[{ x:-5,y:0,dx:10,dy:0,d2:100,z:199,dz:0,half:2 }] };
  const at = withBridgeWalk(base,path,180,fits);
  assert.equal(at(.5,0),base(.5,0));
  assert.equal(at(-1,0),base(-1,0));
  assert.ok(at(-1.5,0)>19 && at(-1.5,0)<base(-1.5,0));
  assert.equal(at(-3,0),19);
  assert.equal(withBridgeWalk(base,path,180)(.5,0),19);
});

test('narrow measured stair walls stay solid and keep the original width away from the flight', () => {
  const near = stairClearance([steps(0,200,0)]);
  const pts = [[-6,.8],[0,.8],[1,.8],[1,-.8],[5,-.8]];
  const wall = { kind:'wall', h:2, pts };
  const { normal, measured } = stairWallLines([wall], near);
  assert.deepEqual(normal,[pts.slice(0,2),pts.slice(3)]);
  assert.deepEqual(measured,[pts.slice(1,4)]);
  assert.deepEqual(stairWallLines([wall],undefined),{normal:[pts],measured:[]});
  for (const other of [{ kind:'wall',pts },{ ...wall,kind:'city_wall' }])
    assert.deepEqual(stairWallLines([other],near),{normal:[pts],measured:[]});
});

test('retaining walls follow the flight with continuous repeating texture and raised coping', () => {
  const f = { ...steps(20,190,0), y:20, sides:[[192,192,192],null] };
  const height = withStairs(() => 10,[f],180);
  const { layers } = groundLayers({ areas:{}, roads:{}, rails:[], flights:[squareFlight(f)], ref:180 }, { box,height });
  const { geometry:wall, pattern } = layers.find(l => l.wall);
  assert.equal(pattern,'concrete');
  assert.equal(wall.uv.length, wall.position.length/3*2);
  assert.ok(wall.index.length >= 36);
  for (let i=0; i<wall.position.length/3; i++) {
    assert.ok(Math.abs(wall.uv[i*2+1]*4.5-wall.position[3*i+1])<1e-5);
    assert.ok(Number.isFinite(wall.uv[i*2]));
  }
  const cap = layers.find(l => l.stair && l.pattern === 'concrete');
  assert.ok(Array.from(cap.geometry.position).some((value,i) => i%3===1 && value>12.1));
});

test('a quay and an ordinary stair on one tile keep separate finishes and level courses', () => {
  const land = { ...steps(20,190,0), y:20, sides:[[192,192,192],null] };
  const quay = { ...land, y:30, wallSide:0 };
  const flights = [quay, land].map(squareFlight);
  const height = withStairs(() => 10,[land,quay],180);
  const { layers } = groundLayers({ areas:{}, roads:{}, rails:[], flights, ref:180 }, { box,height });
  const walls = layers.filter(l => l.wall);
  assert.deepEqual(walls.map(l => l.pattern).sort(), ['concrete','masonry']);
  const { geometry } = walls.find(l => l.pattern === 'masonry');
  for (let i=0; i<geometry.position.length/3; i++) {
    assert.ok(-geometry.position[3*i+2] > 25);
    assert.ok(Math.abs(geometry.uv[i*2+1]*4.5-geometry.position[3*i+1])<1e-5);
  }
});

test('a tile copy prevents duplicate path stairs and protects both ends from parking', () => {
  const halo = { ...steps(5,200,-1), y:8, dx:0, dy:1 };
  const path = { pts:[[5,7],[5,10]], width:1 };
  assert.deepEqual(notSurveyed([path],undefined,[halo]),[]);
  assert.deepEqual(notSurveyed([path],undefined),[path]);
  assert.deepEqual(stairLandings([], [halo]), [
    { x:5,y:7,radius:.5 },{ x:5,y:10,radius:1 },
  ]);
});

test('two long approaches share a sloping landing without pulling in the raw terrace', () => {
  const lower = { ...steps(0,200,0), approaches:[[1,200],[5.5,200.87]], fades:[[1,2],[5.5,6.5]] };
  const upper = { ...steps(11,201.32,1), approaches:[[5.5,200.77],[1,201.64]], fades:[[5.5,6.5],[1,2]] };
  const fromLeft = withStairs(() => 27,[lower,upper],180);
  const fromRight = withStairs(() => 12,[upper,lower],180);
  for (let x=1; x<=11; x+=.01) {
    const z = fromLeft(x,0);
    assert.ok(Math.abs(fromRight(x,0)-z) < 1e-10);
    assert.ok(Math.abs(z-20.32-.1*(x-1)) < .02);
    assert.ok(Math.abs(fromLeft(x+.01,0)-z) < .005);
  }
  assert.equal(fromLeft(6,2.1),27);
});

test('a short transition returns to the mesh before the road, independently of width', () => {
  const fit = { ...steps(0,200,0), margin:.5, fades:[[0,.32],[.8,3]] };
  const read = withStairs(() => 19,[fit],180);
  assert.equal(read(-.33,0),19);
  assert.equal(read(4,0),19);
  assert.ok(Math.abs(read(-.16,0)-19.5) < 1e-8);
  assert.ok(read(2.5,0)>19);
  assert.equal(read(2.5,1.51),19);
});

test('the shoulder of an older street cannot raise a surveyed tread or its tile copy', async () => {
  const { withStreetProfile } = await import('../src/magistrala.ts');
  for (const index of [0, -1]) {
    const stairs = [steps(0,200,index)];
    const base = withStairs(() => 20, stairs, 180);
    const grades = [[0, 2, -3, 0, 20200, 0, 4, 0, 20200, 0],
                    [1, 2, -3, 0, 21000, 0, 4, 0, 21000, 0]];
    const walk = withStreetProfile(base, grades, 0, 180, stairs);
    assert.equal(walk(.5, .75), base(.5, .75));
    assert.ok(walk(.5, 1.25) > base(.5, 1.25) && walk(.5, 1.25) < 22);
    assert.equal(walk(.5, 2), 22);
    assert.equal(withStreetProfile(base, grades, 1, 180, stairs)(.5, 0), 30);
  }
});

test('two arms of a turning stair share the same landing, mitres and continuous upper and lower walks', () => {
  for (const sign of [-1, 1]) {
    const half = .88, length = 4.66, gap = 1.34;
    const flight = (x,y,dx,dy,low,end) => ({
      x,y,dx,dy,low,high:low+2,length,half,count:12,margin:1.5,
      turn:{ end, side: sign === 1 ? 1 : 0, skew:1, depth:.42, other:length },
      sides:[0,1].map(side => Array(13).fill(side === (sign === 1 ? 1 : 0) ? 194 : 190)),
      profile:Array.from({length:13}, (_,i) => [length*i/12,low+i/6]),
      edges:Array.from({length:13}, () => [-half, half]),
      approaches:[[gap,low],[gap,low+2]], fades:[[gap,2.4],[gap,2.4]],
    });
    const stairs = [flight(-6,0,1,0,190,1),flight(0,-sign*gap,0,-sign,192,0)];
    for (const order of [stairs, stairs.toReversed()]) {
      const detail = stairDetail(order);
      assert.ok(detail(-6.07, sign*1.22, false) > 1, 'refine paving at the first return');
      assert.ok(detail(-1.22, -sign*6.07, false) > 1, 'refine paving at the other return');
      assert.equal(detail(-6.07, sign*1.8, false), 1);
      const h = withStairs(() => 11, order, 180);
      for (let x=-.85; x<.88; x+=.05) for (let y=-.85; y<.88; y+=.05) {
        assert.ok(Math.abs(h(x,y)-12) < .001, 'no terrain in the landing');
      }
      for (let s=-5.9; s<1.6; s+=.05) {
        assert.equal(h(s,sign*1.65),14);
        assert.equal(h(1.65,sign*s),14);
        if (s < -1.65) {
          assert.equal(h(s,-sign*1.65),10);
          assert.equal(h(-1.65,sign*s),10);
        }
      }
      assert.equal(h(0,0,true),11);
      assert.equal(h(0,0,1),11);
      for (const f of order) {
        const { walls } = surveyedStairGeometry([squareFlight(f)],180,h);
        assert.ok(walls.position.length && walls.position.every(Number.isFinite));
        const points = new Set();
        for (let i=0; i<walls.position.length; i+=3) {
          points.add([walls.position[i],walls.position[i+1],-walls.position[i+2]].map(n=>n.toFixed(2)).join());
        }
        for (const [x,z] of [[1.3,14.06],[-1.3,12.19]]) {
          const key = [x,z,sign*x].map(n=>n.toFixed(2)).join();
          assert.ok(points.has(key), 'missing corner at '+key);
        }
      }
    }
  }
});

test('unconfirmed stairs keep the stone and nosings near the walk under each corner', () => {
  const ring = [201, 0,0, 3,0, 3,.3, 0,.3];
  const stair = { t: [ring], n: [[201, 0,0, 3,0]] };
  // One side of a broad tread lands on a bank. Raising the whole tread
  // to that corner previously hid the walker's legs on the open side.
  const floor = (x,y) => 20 + .25*x + .45*y;
  const { body, edges } = surveyedStairGeometry([stair], 180, floor);
  for (let i = 0; i < body.position.length; i += 3) {
    if (body.normal[i+1] !== 1) continue;
    const [x,z,y] = body.position.subarray(i,i+3);
    const diff = z - floor(x,-y);
    assert.ok(diff > .019 && diff < .221);
  }
  for (let i = 0; i < edges.position.length; i += 3) {
    const [x,z] = edges.position.subarray(i,i+2);
    assert.ok(Math.abs(z - floor(x,0) - (x === 0 ? .224 : .024)) < .001);
  }
});

test('level treads, fitted profiles and separate decks keep their horizontal tops', () => {
  const t = [[200, 0,0, 2,0, 2,.3, 0,.3]];
  const cases = [
    [{t,n:[]}, (x,y) => 20 + .5*y, 20.17],
    [{t,n:[],profile:[[0,199.85],[.3,200]]}, x => 20 + .3*x, 20.62],
    [{t,n:[]}, x => x < 1 ? 18 : 20, 20.02],
    [{t,n:[]}, x => x < 1 ? 19 : 20, 20.02],
  ];
  for (const [flight, ground, target] of cases) {
    const {body} = surveyedStairGeometry([flight],180,ground);
    assert.ok(body.position.length);
    for (let i = 0; i < body.position.length; i += 3) {
      if (body.normal[i+1] === 1) assert.ok(Math.abs(body.position[i+1] - target) < .001);
    }
  }
});

test('a transverse walk can join compatible lower stair landings without cutting through a road', () => {
  const flight = x => ({ x, y: 12, dx: 0, dy: 1, half: 1, profile: [[0,20],[2,21]], edges: [[-1,1],[-1,1]],
    length: 2, approaches: [[3,20],[1,21]] });
  const a = flight(10), b = flight(24);
  const link = (fits, blocked = () => false) => stairLinks(fits, [{ hw: 'footway', pts: [[10,10],[24,10]] }],
    [0,0,40,40], blocked);
  const sample = withRamps(() => 22, link([a,b]), 0);
  assert.equal(sample(17,10),20);
  assert.equal(sample(17,12),22);
  assert.equal(sample(10,10),22);
  assert.deepEqual(link([a]), []);
  assert.deepEqual(link([a,b], x => x > 16 && x < 18), []);
  assert.deepEqual(link([a,{ ...b, approaches: [[3,23],[1,24]] }]), []);
});

test('a reoriented flight stops sideways movement only along the high stone sides', () => {
  const f = { x: 10, y: 20, dx: 0, dy: 1, profile: [[0, 100], [1, 100.5], [2, 101]],
    edges: [[-2, 2], [-2, 2], [-2, 2]], sides: [[101.5, 101.5, 101.5], null] };
  assert.deepEqual(stairSideBands([f]), []);
  const bands = stairSideBands([{ ...f, reoriented: true }]);
  assert.deepEqual(bands, [{ x: 12.11, y: 20, dx: 0, dy: 1, length: 1, half: .11 }]);
});
