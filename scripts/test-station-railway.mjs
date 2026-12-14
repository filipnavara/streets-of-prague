import assert from 'node:assert/strict';
import { test } from 'node:test';
import { groundLayers, carriedRails, fitRailDeckEnds, railDeckJoints, endsOn, alignRailDecks } from '../src/ground.ts';
import { crossoverTimbers } from '../src/map/vinohradyCutting.ts';
import { HEAD, PLATFORM, TIE_SPACING, trackLayout, tieSpan, platformFloor } from '../src/map/railway.ts';
import { stationAt, stationSheds, bufferStops, openPlatforms, depotTurntables } from '../src/map/stationSheds.ts';
import data from '../src/map/railPlatforms.json' with { type: 'json' };

const turnout = [[[-10,0],[0,0]], [[0,0],[36,0]], [[36,3.6],[0,0]]];
test('a reversed turnout shares ties and two check rails, a diamond does neither', () => {
  const { paths, guards } = trackLayout(turnout);
  assert.equal(guards.length,2);
  const [lo,hi] = tieSpan(paths[1],10,10,0,0,1);
  assert.equal(lo,-1.26);
  assert.ok(Math.abs(hi - 1.26 - 10*Math.sin(Math.atan(.1))) < 1e-6);
  assert.equal(tieSpan(paths[2],paths[2].length-10,10,1,0,-1),null);
  const crossing = trackLayout([...turnout.slice(0,2),[[0,0],[36,4]],[[-36,-4],[0,0]]]);
  assert.equal(crossing.guards.length,0);
  assert.ok(crossing.paths.every(p => p.ends.every(e => !e.peer)));
});

test('the through way can include a switch node in its interior', () => {
  const { onGround } = carriedRails([[[-10,0],[0,0],[36,0]],turnout[2]],()=>0);
  assert.equal(trackLayout(onGround).guards.length,2);
  const clipped = carriedRails([[[-10,0],[10,0]],[[0,-10],[0,10]]],()=>0);
  assert.equal(clipped.onGround.length,2);
});

const box = [-15,-10,40,12], height = (x,y) => 4+x*.01+y*.04;
function mesh(lines, platforms) {
  return groundLayers({ areas:{}, roads:{}, rails:lines.map(pts=>({kind:'rail',pts})), platforms }, {box,height}).layers;
}
test('finished rail sections are level across the gauge and meet on both sides of the switch', () => {
  const g = mesh(turnout).find(l=>l.pattern==='railHead').geometry;
  const near = [];
  for (let i=0; i<g.position.length; i+=24) {
    const [x,z,y] = g.position.slice(i,i+3);
    const distance = j => Math.hypot(x-g.position[i+j], y-g.position[i+j+2]);
    assert.ok(Math.abs(distance(12)-1.51)<.001);
    assert.equal(z,g.position[i+13]);
    if (x < -9.99) assert.ok(Math.abs(distance(3)-.075)<.001);
    for (const j of [0,6,12,18]) if (Math.abs(g.position[i+j])<.001) {
      assert.ok(Math.abs(g.position[i+j+1]-4-HEAD)<.001);
      near.push(g.position[i+j+2]);
    }
  }
  // Three legs each deliver both rail centres to the same section.
  assert.equal(near.length,6);
  for (const side of [-1,1]) assert.equal(near.filter(y=>side*y>0).length,3);
});

test('platform paving follows the walking surface, keeps the stair hole and leaves the track clear', () => {
  const tops = [[[[1,2],[20,2],[20,7],[1,7]],[[4,4],[4,5],[6,5],[6,4]]]];
  const p = { tops, edges:[], warning:[], seats:[] };
  const floor = platformFloor(p,height,box);
  assert.equal(floor(5,4.5),height(5,4.5));
  assert.equal(floor(5,0),height(5,0));
  assert.ok(Math.abs(floor(10,3)-height(10,3)-PLATFORM)<1e-6);
  const g = mesh([],p).find(l=>l.solid && l.pattern==='slabs').geometry;
  for (let i=0; i<g.position.length; i+=3) {
    const [x,z,y] = g.position.slice(i,i+3);
    assert.ok(Math.abs(z-height(x,-y)-PLATFORM)<.001);
  }
});

test('Prague station overlay has no artificial end faces and its sheds have finite meshes', () => {
  assert.equal(stationAt('ujezd',data.origin,data.tile,'60_62').platforms,undefined);
  for (const key of ['60_62','52_52','42_50','51_46']) assert.ok(data.tiles[key].warning.length);
  for (const [key,t] of Object.entries(data.tiles)) {
    const origin = key.split('_').map((n,i)=>Number(n)*data.tile-data.origin[i]);
    for (const line of t.edges) for (let i=1;i<line.length;i++) {
      // A few centimetres of a nearly tangent edge can round onto a seam.
      if (Math.hypot(line[i][0]-line[i-1][0], line[i][1]-line[i-1][1]) < .05) continue;
      for (let j=0;j<2;j++) for (const limit of [origin[j],origin[j]+data.tile]) {
        assert.ok(Math.abs(line[i-1][j]-limit)>.001 || Math.abs(line[i][j]-limit)>.001, key);
      }
    }
  }
  const sheds = stationSheds(Object.keys(data.roofs).map(id=>({id,h:6})),{seats:[],tops:[]},()=>0);
  assert.equal(sheds.length,2);
  const stops = bufferStops(Object.values(data.stops).flat(),()=>0);
  assert.equal(stops.length,1);
  for (const m of [...sheds,...stops]) assert.ok(m.geometry.attributes.position.array.every(Number.isFinite));
});

test('deck joints follow their own outline without trimming a tile seam or another level', () => {
  const decks = [{ level: 1, polys: [[[[2,-2],[18,-2],[18,2],[2,2]]]] }];
  const track = { level: 1, pts: [[1,0],[5,0],[15,0],[19,0]] };
  const tunnel = { ...track, level: -1 };
  const [trimmed, below] = fitRailDeckEnds([track,tunnel],decks,box);
  assert.equal(below,tunnel);
  assert.ok(Math.abs(trimmed.pts[0][0]-2) < .001);
  assert.ok(Math.abs(trimmed.pts.at(-1)[0]-18) < .001);
  const [seam] = fitRailDeckEnds([track],decks,[1,-10,19,10]);
  assert.equal(seam,track);
  const [way,crossing] = railDeckJoints([[[0,0],[30,0]],[[2,-5],[2,5]]],[trimmed]);
  assert.deepEqual(way,[[0,0],trimmed.pts[0],trimmed.pts.at(-1),[30,0]]);
  assert.deepEqual(crossing,[[2,-5],[2,5]]);
});

test('Smíchov north approach eases a survey axis jump and retains both joints', () => {
  const pts = [[-4158.71,246.14],[-4158.96,249.37],[-4159.49,256.2],[-4160.17,264.81],
    [-4155.98,272.88],[-4156.6,281.13],[-4157.17,288.68],[-4154.32,339.63]];
  const [laid] = carriedRails([pts],()=>0).onGround;
  assert.deepEqual(laid[0],pts[0]);
  assert.deepEqual(laid.at(-1),pts.at(-1));
  let prev;
  for (let i=1;i<laid.length;i++) {
    const angle = Math.atan2(laid[i][0]-laid[i-1][0],laid[i][1]-laid[i-1][1]);
    if (prev!==undefined) assert.ok(Math.abs(angle-prev)<.15);
    prev = angle;
  }
});

test('both outer edges clear a skew abutment across short segments in either direction', () => {
  const decks = [{level:1, polys:[[[[-2,-2],[20,-2],[20,2],[2,2]]]]}];
  const line = [[0,0],[.45,0],[.72,0],[4,0],[12,0]];
  for (const reverse of [false,true]) {
    const [track] = fitRailDeckEnds([{level:1,pts:reverse ? line.slice().reverse() : line}],decks,box);
    const tip = track.pts.at(reverse ? -1 : 0);
    assert.ok(Math.abs(tip[0]-.8)<.001);
    assert.equal(endsOn(track.pts,line[2],tip),false);
    assert.equal(endsOn(track.pts,tip,line[3]),true);
  }
});

test('a short deck can fit between a skew abutment and a clipped tile edge', () => {
  const decks = [{level:1, polys:[[[[-1,-2],[3.25,-2],[3.25,2],[1,2]]]]}];
  const track = {level:1,pts:[[3.3,0],[0,0]]};
  const [trimmed] = fitRailDeckEnds([track],decks,[-2,-3,3.3,3]);
  assert.deepEqual(trimmed.pts[0],track.pts[0]);
  assert.ok(Math.abs(trimmed.pts[1][0]-.4)<.001);
});

test('only the outside map boundary terminates a diagonal deck crossing a seam', () => {
  const decks = [{level:1,polys:[[[[0,-5],[20,-5],[20,5],[0,5]]]]}];
  const tile = [0,-5,20,5], track = {level:1,pts:[[0,0],[4,4]]};
  assert.equal(fitRailDeckEnds([track],decks,tile,box)[0],track);
  const [trimmed] = fitRailDeckEnds([track],decks,tile,tile);
  assert.ok(Math.abs(trimmed.pts[0][0]-.8/Math.SQRT2)<.001);
});

test('a shallow bridge approach needs the full gauge past the first few metres', () => {
  const decks = [{level:1,polys:[[[[0,-2],[30,-2],[30,1.9],[0,.4]]]]}];
  const track = {level:1,pts:[[.1,0],[3,0],[6,0],[9,0],[20,0]]};
  const [trimmed] = fitRailDeckEnds([track],decks,box);
  assert.ok(Math.abs(trimmed.pts[0][0]-8)<.001);
  const approach = [[-12,0],track.pts[0]], span = [track.pts[0],track.pts.at(-1)];
  const {lines,tracks} = alignRailDecks([approach,span],[track],decks,box);
  assert.deepEqual(lines[0].at(-1),lines[1][0]);
  const [,joined] = railDeckJoints(lines,tracks);
  const tip = tracks[0].pts[0];
  assert.deepEqual(joined[1],tip);
  assert.ok(tip[0] < 3.6 && tip[1]+.8 <= .4+.05*tip[0]);
  assert.ok(lines[1][0][1] < 0 && lines[1][0][1] >= -.6);
  assert.deepEqual(lines[1][1],span[1]);
  assert.deepEqual(track.pts[0],[.1,0]);
});

test('surveyed platform roofs yield their collision footprints and retain the station building', () => {
  const tiles = ['61_74','62_74','62_75','61_75','60_62','51_27','78_75','49_75'];
  for (const k of tiles) assert.ok(data.tiles[k].sheds?.length && data.tiles[k].masks?.length,k);
  for (const id of ['way/570020289','way/570020291','way/570020286']) assert.ok(data.roofs[id]);
  const hall = data.tiles['60_62'].sheds.find(s=>s.keep.length);
  const piece = Array.from({length:hall.count},()=>hall.at);
  const next = [[[0,0],[1,1],[2,0]]];
  assert.deepEqual(openPlatforms([[piece],next],data.tiles['60_62']),[...hall.keep,next]);
});

test('both depot turntables have one owner and a rail bridge over the pit', () => {
  const tables = stationAt('praha',data.origin,data.tile,'67_52').turntables;
  assert.equal(tables.length,2);
  assert.equal(stationAt('praha',data.origin,data.tile,'67_53').turntables.length,0);
  const [mesh] = depotTurntables(tables,[],()=>5);
  assert.ok(mesh.geometry.attributes.position.array.every(Number.isFinite));
  mesh.geometry.computeBoundingBox();
  assert.ok(mesh.geometry.boundingBox.max.y>7);
});

test('all four Vinohrady crossover routes meet their surface track at the wall', () => {
  const box = [-2313.84, 1930.67, -2063.84, 2180.67];
  const lines = [
    [[-2299.51,2180.67],[-2301.92,2173.78]],
    [[-2306.49,2175.08],[-2304.53,2180.67]],
    [[-2301.03,2180.67],[-2304.47,2173.56]],
    [[-2304.59,2173.59],[-2302.98,2180.67]],
  ];
  const decks = [
    [[-2300.86,2176.81],[-2300.96,2176.53],[-2301.92,2173.78]],
    [[-2305.39,2178.22],[-2305.74,2177.22],[-2306.49,2175.08]],
    [[-2302.6,2177.43],[-2302.73,2177.16],[-2304.47,2173.56]],
    [[-2304.59,2173.59],[-2303.7,2177.49],[-2303.63,2177.78]],
  ].map((pts, i) => ({ level: i === 1 ? -1 : -2, pts }));
  const { tracks } = alignRailDecks(lines, decks, [], box);
  const split = railDeckJoints(lines, tracks);
  for (const [i, line] of split.entries()) {
    assert.equal(line.length, 3);
    assert.deepEqual(line[1], tracks[i].pts.at(i === 3 ? -1 : 0));
    const [x,y] = line[1], a = Math.PI / 9;
    assert.ok(Math.abs((x+2304)*Math.sin(a)+(y-2176)*Math.cos(a)) < .002);
    assert.equal(tracks[i].level, decks[i].level);
  }
  assert.deepEqual(alignRailDecks([], decks, [], box).tracks, decks);
});

test('scissors crossover shares sleeper rows through the tile seam in both directions', () => {
  const a = Math.PI / 9, c = Math.cos(a), s = Math.sin(a);
  const point = (u,v) => [-2304+c*u+s*v,2176-s*u+c*v];
  const spans = [];
  for (const y of [1930.67,2180.67]) {
    const ties = crossoverTimbers([-2313.84,y,-2063.84,y+250], TIE_SPACING);
    for (const u of [-2.1,-.6,.9,2.4]) {
      const seam = (2180.67-2176+s*u)/c;
      ties.segment(point(u,seam),point(u,y < 2100 ? 0 : 10),29,29);
    }
    spans.push(...ties.spans());
    assert.ok(!ties.covers(point(14,3)));
  }
  for (let i=0; (i+.5)*TIE_SPACING<10; i++) {
    const v = (i+.5)*TIE_SPACING;
    const row = spans.filter(({centre:[x,y]}) => Math.abs((x+2304)*s+(y-2176)*c-v)<.001);
    const length = row.reduce((sum,t) => sum + 2*t.half,0);
    assert.ok(Math.abs(length - (4.5+2*1.26))<.001, `row ${i} covers ${length} m`);
  }
});
