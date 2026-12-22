// Exercise the complete subdivision/cutting/draping path, not only the cut helper.
import assert from 'node:assert/strict';
import { test } from 'node:test';
import { walkBore, deckLayers, groundLayers, splitTrams, tramApproaches, tramTips, withTramTips, ballastJoints } from '../src/ground.ts';
import { edgeHeightSampler, conformTerrainEdges } from '../src/terrain-edges.ts';

const leftPolys=[[[[3,0],[8,0],[8,3.1],[4,6],[3,6]]]],rightPolys=[[[[8,0],[16,0],[16,4],[10,4],[8,3.1]]]];
const H=(x,y,label)=>.1*y*y+(label?3:0);
function build(box,polys,label=1,fine=2) {
  const d={areas:label===1?{water:polys}:{},roads:{},rails:[]};
  return groundLayers(d,{box,height:H,fine,steps:[{label,polys}]}).layers.find(l=>l.base).geometry;
}
function edges(geometry,x=8,vertical=true) {
  const out=[],p=geometry.position,idx=geometry.index;
  for(let k=0;k<idx.length;k+=3)for(let e=0;e<3;e++) {
    let a=idx[k+e],b=idx[k+(e+1)%3];
    const normal=i=>vertical?p[i*3]:-p[i*3+2],along=i=>vertical?-p[i*3+2]:p[i*3];
    if(Math.abs(normal(a)-Math.fround(x))>1e-6||Math.abs(normal(b)-Math.fround(x))>1e-6)continue;
    if(along(a)>along(b))[a,b]=[b,a];
    const y0=along(a),y1=along(b);
    if(y1-y0>1e-7)out.push({y0,y1,h0:p[a*3+1],h1:p[b*3+1]});
  }
  return out.sort((a,b)=>a.y0-b.y0||a.h0-b.h0);
}
function height(edges,y) {
  const e=edges.find(e=>e.y0<y&&e.y1>y);
  assert.ok(e,`no rendered edge at y=${y}`);
  return e.h0+(e.h1-e.h0)*(y-e.y0)/(e.y1-e.y0);
}
function check(left,right) {
  const a=edges(left),b=edges(right);
  const positions=es=>[...new Set(es.flatMap(e=>[e.y0,e.y1]))].sort((a,b)=>a-b);
  assert.deepEqual(positions(a),positions(b),'pre-cut subdivision disagrees across the tile edge');
  for(let y=.173;y<8;y+=.193) {
    if(Math.abs(y-3.1)<1e-4)continue;
    assert.ok(Math.abs(height(a,y)-height(b,y))<1e-6,`rendered seam at y=${y}`);
  }
  return {positions:positions(a),gapAt5:Math.abs(height(a,5)-height(b,5))};
}
test('groundLayers keeps independently clipped shoreline meshes joined over curved terrain',()=>{
  const result=check(build([0,0,8,8],leftPolys),build([8,0,16,8],rightPolys));
  assert.equal(result.gapAt5,0);
  console.log('integrated shoreline seam:',JSON.stringify(result));
});
test('different ground quality tiers retain the same shoreline edge profile',()=>{
  for(const left of [2,4]) for(const right of [2,4]) {
    check(build([0,0,8,8],leftPolys,1,left),build([8,0,16,8],rightPolys,1,right));
  }
});
test('coarser ground reduces triangles without changing planar heights or step walls',()=>{
  const water=[[[[3,0],[12,0],[12,32],[3,32]]]];
  const make=fine=>groundLayers({areas:{water},roads:{},rails:[]},{box:[0,0,32,32],height:(x,y,side)=>x*.03+y*.02+(side?2:0),fine,steps:[{label:1,polys:water}]}).layers;
  const full=make(2),coarse=make(4),a=full.find(l=>l.base).geometry,b=coarse.find(l=>l.base).geometry;
  assert.ok(b.index.length<a.index.length,'ordinary ground has fewer triangles while step refinement stays fine');
  for(const l of coarse) if(l.base) for(let i=0;i<l.geometry.position.length;i+=3) {
    const p=l.geometry.position,x=p[i],y=-p[i+2],h=p[i+1];
    assert.ok(Math.min(Math.abs(h-(x*.03+y*.02)),Math.abs(h-(x*.03+y*.02+2)))<1e-5,'both terrace planes retain their heights');
  }
  assert.deepEqual(coarse.filter(l=>l.wall),full.filter(l=>l.wall),'retaining-wall geometry is unchanged');
});
test('groundLayers edge refinement agrees with reversed rings and different local terrace labels',()=>{
  const reversed=rightPolys.map(rings=>rings.map(ring=>ring.slice().reverse()));
  check(build([0,0,8,8],leftPolys,2),build([8,0,16,8],reversed,3));
});
test('a one-sided outline touching the edge does not create a curved-terrain gap',()=>{
  const tangent=[[[[8,3.1],[11,1.1],[11,5.1]]]];
  const a=edges(build([0,0,8,8],[])),b=edges(build([8,0,16,8],tangent));
  for(let y=.173;y<8;y+=.193) assert.ok(Math.abs(height(a,y)-height(b,y))<1e-6,`one-sided contact gap at ${y}`);
});
test('world-aligned perimeter stations join meshes with shifted tile endpoints',()=>{
  const shift=polys=>polys.map(rings=>rings.map(ring=>ring.map(([x,y])=>[x,y+.5])));
  const a=edges(build([0,.5,8,8.5],shift(leftPolys))),b=edges(build([8,.5,16,8.5],shift(rightPolys)));
  for(let y=.673;y<8.5;y+=.193) assert.ok(Math.abs(height(a,y)-height(b,y))<1e-6,`shifted seam at ${y}`);
});
test('Float32 uploads at large map coordinates retain a shared edge profile',()=>{
  const offset=10000, water=[[[[8,3.1+offset],[11,1.1+offset],[11,5.1+offset]]]];
  const h=(x,y,side)=>.1*(y-offset)**2+(side?3:0);
  const make=(box,water)=>groundLayers({areas:{water},roads:{},rails:[]},{box,height:h,steps:[{label:1,polys:water}]}).layers.find(l=>l.base).geometry;
  const a=edges(make([0,offset,8,offset+8],[])),b=edges(make([8,offset,16,offset+8],water));
  for(let y=offset+.173;y<offset+8;y+=.193)assert.ok(Math.abs(height(a,y)-height(b,y))<1e-6,`uploaded seam at ${y}`);
});
test('perimeter refinement preserves winding, sides, alpha, and interior density',()=>{
  const pos=[0,0,0,8,0,0,0,0,-8,8,0,-8],idx=[0,1,2,1,3,2],alpha=[0,8,8,16],side=[2,2,2,2];
  const out=conformTerrainEdges(pos,idx,alpha,side,[0,0,8,8],2);
  let area=0;
  for(let k=0;k<out.idx.length;k+=3){
    const [a,b,c]=out.idx.slice(k,k+3).map(i=>[out.pos[i*3],-out.pos[i*3+2]]);
    const signed=((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2;
    assert.ok(signed>0);area+=signed;
  }
  assert.ok(Math.abs(area-64)<1e-10);
  out.extra.forEach((v,i)=>assert.ok(Math.abs(v-(out.pos[i*3]-out.pos[i*3+2]))<1e-7));
  assert.ok(out.side.every(v=>v===2));
  const inside=conformTerrainEdges([1,0,-1,3,0,-1,1,0,-3],[0,1,2],null,null,[0,0,8,8],2);
  assert.equal(inside.pos.length,9);assert.deepEqual(inside.idx,[0,1,2]);
});
test('edge height profile preserves flat steps and raw interior samples',()=>{
  const raw=(x,y,side)=>side?7:.1*y*y;
  const h=edgeHeightSampler(raw,[0,0,8,8],2);
  assert.equal(h(8,3.1,2),7);
  assert.equal(h(7,3.1,0),raw(7,3.1,0));
  assert.equal(h(8,0,0),Math.fround(raw(8,0,0)));assert.equal(h(8,8,0),Math.fround(raw(8,8,0)));
});
test('Float32 rounding near fractional tile ends never samples beyond the tile',()=>{
  const lo=10000.37,hi=10007.999999;
  const raw=(x,y)=>{assert.ok(y>=lo&&y<=hi,`sample outside tile: ${y}`);return .1*(y-lo)**2;};
  const h=edgeHeightSampler(raw,[0,lo,8,hi],2);
  assert.ok(Number.isFinite(h(8,hi-.00001,0)));
});

test('horizontal neighbouring tiles use the same curved edge profile',()=>{
  const swap=polys=>polys.map(rings=>rings.map(ring=>ring.map(([x,y])=>[y,x])));
  const h=(x,y,side)=>.1*x*x+(side?3:0);
  const make=(box,water)=>groundLayers({areas:{water},roads:{},rails:[]},{box,height:h,steps:[{label:1,polys:water}]}).layers.find(l=>l.base).geometry;
  const a=edges(make([0,0,8,8],swap(leftPolys)),8,false),b=edges(make([0,8,8,16],swap(rightPolys)),8,false);
  for(let x=.173;x<8;x+=.193)assert.ok(Math.abs(height(a,x)-height(b,x))<1e-6,`horizontal seam at ${x}`);
});
test('fractional large normal coordinates share stations when their uploads coincide',()=>{
  for(const normal of[10008.37,-10008.37])for(const vertical of[true,false]) {
    const near=normal-.00005;
    assert.equal(Math.fround(near),Math.fround(normal));
    const box=vertical?[normal-8,0,normal,8]:[0,normal-8,8,normal];
    const poly=vertical?[[[[normal-8,0],[near,0],[near,8],[normal-8,8]]]]:[[[[0,normal-8],[8,normal-8],[8,near],[0,near]]]];
    const raw=(x,y)=>.1*(vertical?y:x)**2;
    const layers=groundLayers({areas:{dtm_yard:poly},roads:{},rails:[]},{box,height:raw}).layers;
    const base=layers.find(l=>l.base).geometry,yard=layers.find(l=>l.pattern==='concrete'&&!l.wall).geometry;
    const a=edges(base,normal,vertical),b=edges(yard,normal,vertical);
    assert.deepEqual(a.map(e=>[e.y0,e.y1]),b.map(e=>[e.y0,e.y1]));
    for(let u=.173;u<8;u+=.193)assert.ok(Math.abs(height(a,u)-height(b,u))<1e-6,`normal ${normal}, vertical ${vertical}, u=${u}`);
  }
});
test('fitted paint on one deck keeps the centre line on a different span at the same level', () => {
  const edges = [12, 42].map((y,i) => ({ u:'a'+i, v:'b'+i, bridge:true, hw:'secondary', level:1,
    width:7, lanes:2, oneway:false, pts:[[0,y],[64,y]] }));
  const polys = edges.map(({pts:[[x,y]]}) => [[[x,y-5],[64,y-5],[64,y+5],[x,y+5]]]);
  const surface = {road:polys, pavement:[], paint:[[[0,13],[64,13]]]};
  const layers = deckLayers(polys, [], edges, 1, [], surface, true, undefined, undefined, [0,0,64,64], [['a0','b0']]);
  const paint = layers.filter(l => l.deck && l.pattern === 'paint');
  const near = y => paint.some(l => l.geometry.position.some((z,i) => i%3 === 2 && Math.abs(z+y)<.2));
  assert.ok(near(13), 'fitted marking');
  assert.ok(!near(12), 'no duplicate automatic line');
  assert.ok(near(42), 'automatic marking on the second span');
});

test('a narrow terrace has a full wall on both sides even when the outlines are 12 cm apart', () => {
  const polys = [[[[4, 0], [4.12, 0], [4.12, 8], [4, 8]]]];
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [] },
    { box: [0, 0, 8, 8], steps: [{ label: 2, polys }], height: (_x, _y, label) => label === 2 ? 3 : 0, fine: 2 });
  const wall = layers.find(l => l.wall);
  assert.ok(wall);
  for (const x of [4, 4.12]) for (const z of [0, 3]) {
    const length = edges(wall.geometry, x).filter(e => e.h0 === z && e.h1 === z)
      .reduce((sum, e) => sum + e.y1 - e.y0, 0);
    assert.ok(Math.abs(length - 8) < .001, `wall at x=${x}, z=${z} covers ${length} m`);
  }
});

test('the foot and top of the retaining wall follow the actual cut in a curved base', () => {
  const polys = [[[[4.3, 0], [8, 0], [8, 8], [4.3, 8]]]];
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [] },
    { box: [0, 0, 8, 8], steps: [{ label: 2, polys }], height: H, fine: 2 });
  const profile = layer => edges(layer.geometry, 4.3)
    // Exclude the diagonals crossing from the foot to the top of a quad.
    .filter(e => Math.abs(e.h1 - e.h0 - (H(0, e.y1) - H(0, e.y0))) < .001)
    .map(({ y0, y1, h0, h1 }) => [y0, y1, h0, h1]);
  const base = profile(layers.find(l => l.base));
  assert.ok(base.length > 10);
  assert.deepEqual(profile(layers.find(l => l.wall)), base);
});

test('uploaded-normal classification preserves side and alpha and leaves other buckets alone',()=>{
  const normal=10008.37,near=normal-.00005,box=[normal-8,0,normal,8];
  const pos=[normal-8,0,0,near,0,0,normal-8,0,-8,near,0,-8],side=[2,2,2,2],alpha=[0,0,8,8];
  const out=conformTerrainEdges(pos,[0,1,2,1,3,2],alpha,side,box,2);
  assert.ok(out.side.every(s=>s===2));out.extra.forEach((a,i)=>assert.ok(Math.abs(a+out.pos[i*3+2])<1e-7));
  const raw=(x,y,s)=>.1*y*y+(s?7:0),h=edgeHeightSampler(raw,box,2);
  for(const s of[0,2,3])assert.equal(h(near,3.1,s),h(normal,3.1,s));
  const inside=normal-.005;
  assert.notEqual(Math.fround(inside),Math.fround(normal));
  assert.equal(h(inside,3.1,2),raw(inside,3.1,2));
  const plain=conformTerrainEdges([inside-1,0,-2,inside,0,-2,inside,0,-6],[0,1,2],null,null,box,2);
  assert.equal(plain.pos.length,9);assert.deepEqual(plain.idx,[0,1,2]);
});

test('twin tram decks share rail ends with the street and bridge only a narrow ballast joint', () => {
  const lines = [8, 12].map(y => [[0, y], [40, y]]);
  const decks = lines.map(([[, y]]) => ({ level: 1, pts: [[12, y], [28, y]] }));
  const build = gap => {
    const strip = (a, b) => [[[10.5, a], [29, a], [29, b], [10.5, b]]];
    const polys = [strip(6, 10 - gap / 2), strip(10 + gap / 2, 14)];
    const levels = [{ kind: 'bridge', level: 1, polys, height: () => 6,
      deckSurface: { road: [], pavement: [], ballast: polys } }];
    const parts = splitTrams(lines, decks, levels);
    const terrain = x => x > 12 && x < 28 ? 0 : 5.4;
    const ground = tramApproaches(terrain, levels, parts);
    const tips = tramTips(terrain, levels, parts);
    const movement = withTramTips(terrain, tips);
    const worker = withTramTips(terrain, structuredClone(tips));
    for (const x of [6, 7.5, 10.5, 13, 29, 32, 34]) {
      assert.equal(movement(x, 8), ground(x, 8));
      assert.equal(worker(x, 8), movement(x, 8));
    }
    assert.ok(movement(7.5, 8) > 5.4 && movement(7.5, 8) < 6, 'partway up the approach');
    for (const run of parts.get(1)) {
      assert.equal(run[0][0], 10.5);
      assert.equal(run.at(-1)[0], 29);
      for (const tip of [run[0], run.at(-1)]) {
        assert.ok(parts.get(0).some(g => g[0] === tip || g.at(-1) === tip));
        assert.ok(Math.abs(ground(...tip) - 6) < .1);
      }
    }
    assert.equal(ground(13, 8), 0);
    assert.equal(ground(10.5, 8, 2), 5.4);
    return ballastJoints(polys, parts.get(1)).length;
  };
  assert.equal(build(.5), 1);
  assert.equal(build(2), 0);
});

test('inferred riverbanks omit paving while a separate mapped quay keeps its stones', () => {
  const river = [[4, 0], [8, 0], [8, 20], [4, 20]];
  const pond = [[12, 4], [16, 4], [16, 8], [12, 8]];
  const { layers } = groundLayers({
    areas: { water: [[river], [pond]] }, roads: {}, rails: [],
    channelBanks: [[[4, 0], [4, 20]], [[8, 0], [8, 20]]],
  }, { box: [0, 0, 20, 20], height: () => 0 });
  const paving = layers.find(l => l.pattern === 'slabs');
  assert.ok(paving);
  assert.ok(paving.geometry.position.every((v, i) => i % 3 || v > 11));
});

test('the Poděbradská cycle bridge joins across the tile seam and leaves the tram bridge alone', async () => {
  const { fitCycleBridge, cycleSpan, cycleBridgeLayers } = await import('../src/map/rokytkaBridge.ts');
  const tram = [[[4485,4960],[4478,4980],[4500,4988],[4507,4968]]];
  const north = [[[4544.33,4930.67],[4541.68,4930.67],[4515.22,5005.17],[4517.58,5006.01]]];
  const south = [[[4558.26,4891.46],[4555.9,4890.62],[4541.68,4930.67],[4544.33,4930.67]]];
  const fit = (piece, y) => {
    const box = [4436.16,y,4686.16,y+250];
    const result = fitCycleBridge([{kind:'bridge',level:1,polys:[tram,piece]}],box);
    const [unchanged, cycle] = result.fitted[0].polys;
    assert.equal(unchanged, tram);
    assert.ok(cycleSpan(cycle));
    const layers = cycleBridgeLayers(box,1,()=>28.7);
    for (const l of layers) assert.ok(l.geometry.position.every(Number.isFinite));
    return cycle[0].filter(([,v])=>Math.abs(v-4930.67)<.001).sort(([a],[b])=>a-b);
  };
  const seam = fit(north,4930.67);
  assert.equal(seam.length,2);
  assert.deepEqual(seam,fit(south,4680.67));
  assert.ok(seam[1][0]-seam[0][0]>4.5);
});

test('a narrow terrace has a full wall on both sides even when the outlines are 12 cm apart', () => {
  const polys = [[[[4, 0], [4.12, 0], [4.12, 8], [4, 8]]]];
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [] },
    { box: [0, 0, 8, 8], steps: [{ label: 2, polys }], height: (_x, _y, label) => label === 2 ? 3 : 0, fine: 2 });
  const wall = layers.find(l => l.wall);
  assert.ok(wall);
  for (const x of [4, 4.12]) for (const z of [0, 3]) {
    const length = edges(wall.geometry, x).filter(e => e.h0 === z && e.h1 === z)
      .reduce((sum, e) => sum + e.y1 - e.y0, 0);
    assert.ok(Math.abs(length - 8) < .001, `wall at x=${x}, z=${z} covers ${length} m`);
  }
});

test('the foot and top of the retaining wall follow the actual cut in a curved base', () => {
  const polys = [[[[4.3, 0], [8, 0], [8, 8], [4.3, 8]]]];
  const { layers } = groundLayers({ areas: {}, roads: {}, rails: [] },
    { box: [0, 0, 8, 8], steps: [{ label: 2, polys }], height: H, fine: 2 });
  const profile = layer => edges(layer.geometry, 4.3)
    // Exclude the diagonals crossing from the foot to the top of a quad.
    .filter(e => Math.abs(e.h1 - e.h0 - (H(0, e.y1) - H(0, e.y0))) < .001)
    .map(({ y0, y1, h0, h1 }) => [y0, y1, h0, h1]);
  const base = profile(layers.find(l => l.base));
  assert.ok(base.length > 10);
  assert.deepEqual(profile(layers.find(l => l.wall)), base);
});

test('roadside triangles follow a steep shoulder without refining flat streets', () => {
  const box = [0, 0, 16, 16];
  function mesh(height, near) {
    return groundLayers({ roads: {}, areas: {}, rails: [] }, {
      box, height, flat: 8, fine: 2, roadSurfaceBoxes: near ? [box] : [],
    }).layers.find(l => l.base).geometry;
  }
  const bank = x => Math.max(0, x - 6.2);
  function error({ index, position }) {
    let worst = 0;
    for (let i = 0; i < index.length; i += 3) {
      const centre = axis => (position[3 * index[i] + axis] + position[3 * index[i + 1] + axis]
        + position[3 * index[i + 2] + axis]) / 3;
      worst = Math.max(worst, Math.abs(bank(centre(0)) - centre(1)));
    }
    return worst;
  }
  assert.ok(error(mesh(bank, true)) < error(mesh(bank, false)));
  assert.equal(mesh(() => 0, true).index.length, mesh(() => 0, false).index.length);
});

test('a short pedestrian underpass cuts the embankment and keeps the road above', () => {
  const box = [-10,-10,40,40], ring = [[0,0],[6,0],[6,24],[0,24]];
  const walks = [{level:-1,pts:[[3,3],[3,21]]}];
  const ground = (x,y) => Math.min(3.6, y*.4, (24-y)*.4);
  const cuts = [], layers = [];
  const build = (bounds, traffic = [], height = ground) =>
    walkBore([ring], walks, traffic, -1, bounds, () => 0, height, cuts, layers);
  assert.equal(build([0,0,40,40]), false, 'a tile seam is not a portal');
  assert.equal(build(box, [[[3,2],[3,20]]]), false, 'keep vehicle tunnels');
  assert.equal(build(box, [], () => 0), false, 'no raised crossing');
  assert.equal(build(box, [[[15,3],[15,21]]]), true, 'unrelated tracks on the level are allowed');
  const inside = (x,h,y) => cuts.some(p => p.sides.every(f => f(x,h,y) >= -1e-6));
  for (const y of [2,12,22]) assert.ok(inside(3,1.8,y));
  assert.ok(!inside(3,3.6,12) && !inside(7,1,2));
  for (const {geometry:g} of layers) {
    assert.ok([...g.position, ...g.normal, ...g.uv ?? []].every(Number.isFinite));
    assert.ok(g.index.length && Math.max(...g.index) < g.position.length/3);
  }
  const [floor, walls] = layers.map(l => l.geometry.position);
  for (let i=0; i<floor.length; i+=3) {
    assert.ok(walls.some((x,j) => j%3===0 && x===floor[i] && walls[j+2]===floor[i+2] && walls[j+1]<=floor[i+1]));
  }
});

test('a shallow foot tunnel keeps asphalt at a skew road edge and both entrances open', () => {
  const box = [-10,-10,40,40], ring = [[0,0],[6,0],[6,24],[0,24]];
  const walks = [{level:-1,pts:[[3,3],[3,21]]}];
  const ground = (x,y) => Math.min(3.6, y*.4, (24-y)*.4);
  const cuts = [], layers = [];
  const roads = [[[[0,5.6],[6,8],[6,16],[0,18.4]]]];
  assert.ok(walkBore([ring], walks, [], -1, box, () => 0, ground, cuts, layers, roads));
  const inside = (x,h,y) => cuts.some(p => p.sides.every(f => f(x,h,y) >= -1e-6));
  for (const y of [6.25, 12, 17.75]) {
    assert.ok(!inside(.5,ground(.5,y),y));
    assert.ok(inside(.5,1.9,y));
  }
  for (const y of [2,22]) assert.ok(inside(3,3,y));
  const cover = layers.find(l => l.depthOnly && l.aboveOnly);
  assert.ok(cover.geometry.index.length);
  const p = cover.geometry.position;
  for (let i=0; i<p.length; i+=3) {
    assert.ok(-p[i+2]>=6 && -p[i+2]<=18);
    assert.ok(p[i+1]<ground(p[i],-p[i+2]));
  }
});

test('fitted landings keep wheel traces but leave repair patches farther down the road', () => {
  const edges = [{u: 'a', v: 'b', hw: 'primary', oneway: true, width: 10, lanes: 3, pts: [[0, 5], [200, 5]]}];
  const road = [[[[0, 0], [200, 0], [200, 10], [0, 10]]]];
  function repairs(fitted) {
    const corridorPaint = fitted ? {replaced: [['a', 'b']], lines: []} : undefined;
    const {layers} = groundLayers({roads: {road}, areas: {}, rails: [], corridorPaint},
      {edges, box: [0, 0, 200, 200], height: () => 0});
    const {position, alpha, index} = layers.find(l => l.shade).geometry;
    const patches = [];
    // The strips fade towards their sides. A repair has constant opacity.
    for (let i = 0; i < index.length; i += 3) {
      const [a, b, c] = index.subarray(i, i + 3);
      if (alpha[a] > 0 && alpha[a] === alpha[b] && alpha[b] === alpha[c]) {
        patches.push(position[3*a], position[3*b], position[3*c]);
      }
    }
    assert.ok(alpha.some((v, i) => v > 0 && position[3*i] === 0));
    return patches;
  }
  assert.ok(repairs(false).some(x => x < 24 || x > 176));
  const kept = repairs(true);
  assert.ok(kept.length > 0 && kept.every(x => x >= 24 && x <= 176));
});

test('a narrow flight across a tile edge is not buried by either side of the bank', async () => {
  const { withStairs } = await import('../src/map/stairFit.ts');
  const fit = {
    x:7, y:5, dx:1, dy:0, length:2, half:.5, margin:.4, index:0, count:4, low:100, high:100.64,
    profile:Array.from({length:5}, (_,i) => [.5*i,100+.16*i]),
    edges:Array.from({length:5}, () => [-.5,.5]),
  };
  const make = (box,index,fine) => {
    const stairs = [{...fit,index}];
    const tin = {box, tri:[], fit:{stairs}};
    const height = withStairs(() => 3, stairs, 100);
    return edges(groundLayers({areas:{},roads:{},rails:[]},
      {box,tin,height,fine,flat:8}).layers.find(l=>l.base).geometry);
  };
  const a = make([0,0,8,8],0,2), b = make([8,0,16,8],-1,4);
  for (let y=.071; y<8; y+=.041) {
    const z=height(a,y);
    assert.ok(Math.abs(z-height(b,y)) < 1e-5);
    // Both two-metre stations (4 and 6) are on the tall bank.
    if (Math.abs(y-5)<.5) assert.ok(Math.abs(z-.32) < 1e-5);
    if (Math.abs(y-5)>1) assert.ok(Math.abs(z-3) < 1e-5);
  }
});

test('short diagonals stay inside the strip and reject collinear or concave replacements', async () => {
  const { shortenStripEdges } = await import('../src/map/stripTriangles.ts');
  for (const sign of [-1, 1]) {
    const triangles = (x, y) => {
      const points = [[0, 0], [100, 0], [75, 1], [x, y]];
      const pos = points.flatMap(([u, v]) => [u + 12345.71, 0, sign * v - 6723.98]);
      const idx = [0, 1, 2, 1, 0, 3];
      shortenStripEdges(pos, idx);
      return idx;
    };
    assert.deepEqual(triangles(73, -1), [2, 3, 1, 3, 2, 0]);
    // The prospective diagonal goes exactly through the last endpoint,
    // misses it only by roundoff or falls outside the original boundary.
    for (const y of [-1, -1 - 1e-10, -.25])
      assert.deepEqual(triangles(125, y), [0, 1, 2, 1, 0, 3]);
  }
});

test('refining a long fitted road preserves its hole, slope and maximum edge length', () => {
  const outside = [[0, 1.5], [240, 1.5], [240, 2.25], [0, 2.25]];
  const hole = [[35, 1.75], [35, 2], [36, 2], [36, 1.75]];
  const box = [0, 0, 250, 6];
  const height = (x, y) => .05 * x + .02 * y;
  const make = fitted => {
    const tin = { box, tri: [], fit: fitted ? { roadGrades: [] } : {} };
    const d = { roads: { road: [[outside, hole]] }, areas: {}, rails: [] };
    const { layers } = groundLayers(d, { box, tin, height, fine: 2 });
    return layers.find(l => !l.base && l.pattern === 'asphalt').geometry;
  };
  const { position: p, index: idx } = make(true);
  assert.ok(idx.length < make(false).index.length / 2);
  let area = 0;
  for (let i = 0; i < idx.length; i += 3) {
    const a = 3 * idx[i], b = 3 * idx[i + 1], c = 3 * idx[i + 2];
    const up = (p[b + 2] - p[a + 2]) * (p[c] - p[a]) - (p[b] - p[a]) * (p[c + 2] - p[a + 2]);
    assert.ok(up > 0);
    area += up / 2;
    const x = (p[a] + p[b] + p[c]) / 3, y = -(p[a + 2] + p[b + 2] + p[c + 2]) / 3;
    assert.ok(x <= 35 || x >= 36 || y <= 1.75 || y >= 2);
    for (const [j, k] of [[a, b], [a, c], [b, c]]) {
      assert.ok(Math.hypot(p[k] - p[j], p[k + 2] - p[j + 2]) < 2.0001);
      assert.ok(Math.abs(height(p[j], -p[j + 2]) - p[j + 1]) < 1e-5);
    }
  }
  assert.ok(Math.abs(area - (240 * .75 - .25)) < 1e-5);
});
