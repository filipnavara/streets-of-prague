// Plan-view checks in local metres. Run with node scripts/check-street-paint.mjs.
import assert from 'node:assert/strict';
import { paintIndex } from '../src/map/signs.ts';
import { bayTapers, cyclePaint, finishLines, medianGuides, omitDivider } from '../src/streetPaint.ts';

const paint = paintIndex([[[10,11,12], true, 'advisory', 'lane'], [[12,13], false, null, null]]);
assert.equal(paint('10','12').cycle, 'advisory');
assert.equal(paint('12','10').cycle, 'lane');
assert.equal(paint('10','13'), undefined);
assert.equal(paintIndex(null)('10','12'), undefined);
assert.equal(paintIndex([[[1,2],null,'no',null]])('1','2'), undefined);
const local = { hw:'residential', lanes:2, maxspeed:30, width:7, u:'10', v:'12', pts:[[0,0],[80,0]] };
assert.ok(omitDivider(local));
assert.ok(!omitDivider({ ...local, turnLane:true }));
assert.ok(!omitDivider({ ...local, oneway:true }));
assert.ok(!omitDivider({ ...local, tags:paint('10','12') }));
assert.ok(omitDivider({ ...local, hw:'primary', tags:paint('12','13') }));

const street = [[[0,0],[60,0]]], zebra = [[[15,-.5],[18,-.5]],[[15,.5],[18,.5]]];
const tram = [[[39,-20],[39,20]]];
for (const lines of [finishLines(street,[],zebra,tram), finishLines([],street,zebra,tram)]) {
  assert.ok(lines.length >= 3);
  for (const l of lines) for (const [lo,hi] of [[14.3,18.7],[38,40]]) {
    assert.ok(l.at(-1)[0] <= lo || l[0][0] >= hi);
  }
}
assert.deepEqual(finishLines([[[0,0],[1,0],[12,0]]],[],[],[]), [[[0,0],[1,0],[3,0]],[[9,0],[12,0]]]);
const rect = (x,y,u,v) => [[[x,y],[u,y],[u,v],[x,v]]];
const road = [rect(0,-6,80,6)], bays = [rect(1,-5,9,-3)], bars = [[[17,-3],[20,-3]]];
const taper = (parking,tracks=[],surface=road) => bayTapers(surface, parking, bars, tracks, [], [], [0,-6,80,6]);
assert.ok(taper(bays).bars.length >= 3);
assert.deepEqual(taper(bays),taper([[bays[0][0].slice().reverse()]]));
assert.equal(taper([...bays,rect(11,-5,15,-3)]).bars.length,0);
assert.equal(taper(bays,[[[12,-8],[12,8]]]).bars.length,0);
assert.equal(taper(bays,[],[rect(0,-3,80,3)]).bars.length,0);
const e = { ...local, width:8, tags:paint('10','12') };
const bike = (edge, parking=[]) => cyclePaint([edge],road,parking,zebra,tram,[],[]);
assert.deepEqual(bike(local),{dividers:[],symbols:[]});
assert.deepEqual(bike(e,road),{dividers:[],symbols:[]});
const {dividers,symbols} = bike(e);
assert.ok(dividers.length && symbols.length);
assert.ok([...dividers,...symbols].flat().every(([x,y]) => y<0 && Math.abs(x-39)>1));
assert.ok(bike({...e,pts:e.pts.slice().reverse()}).symbols.flat().every(([,y]) => y>0));
const shared = bike({...e,tags:{cycle:'shared'}});
assert.ok(shared.symbols.length && !shared.dividers.length);

// A two-way street ends in two opposing carriageways. The last few metres
// of the incoming arm change lane count only inside the junction.
const edge = (u, v, pts, lanes=1) => ({u,v,pts,hw:'tertiary',lanes,oneway:true,width:3.5*lanes});
const stem = {...edge('a','b',[[-15,0],[0,0]],2),oneway:false};
const stub = edge('c','b',[[7,4],[0,0]],2);
const arms = [stem,stub,edge('b','d',[[0,0],[16,-5]]),edge('e','c',[[30,4],[7,4]])];
const outline = rect(-40,-20,40,20)[0], median = rect(8,-1.5,35,1.5)[0];
const split = (surface,rails=[]) => medianGuides(arms,[stem.pts,stub.pts],surface,[-40,-40,40,40],[],rails,[],[]);
const guided = split([[outline,median]]);
assert.ok(guided.guides.length > 10);
assert.ok(guided.replace.has(stem.pts) && guided.replace.has(stub.pts));
assert.equal(split([[outline]]).guides.length,0);
assert.equal(split([[outline,median]],[[[3,-20],[3,20]]]).guides.length,0);

// A wider crossing needs a kerb at each mapped end. An open junction
// still uses the nominal road width and normal slack.
globalThis.location = {search:''};
globalThis.self = globalThis;
const {zebras} = await import('../src/ground.ts');
const crossing = [[[-9,0],[0,0],[9,0]]], bounds = [-50,-50,50,50];
const approach = [{...local, pts:[[0,-35],[0,35]],hw:'tertiary'}];
assert.equal(zebras(crossing,approach,[rect(-9,-25,9,25)],bounds).length,17);
assert.equal(zebras(crossing,approach,[rect(-35,-25,35,25)],bounds).length,10);
console.log('Street marking checks passed');
