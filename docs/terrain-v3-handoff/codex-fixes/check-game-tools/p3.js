await t.go([50.0838,14.4349]);
{const w=window.__drive.world; for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(w.loaded.size>=11&&![...w.loaded.values()].some(x=>x.base)) break;}}
await t.onFoot();if(window.__drive.car)await t.exit();const d=window.__drive,w=d.world;t.time('12:00');t.weather('clear');const r1=v=>Math.round(v*100)/100;const out={trees:[],deck:[],walk:[],snap:[]};
// decks over held cells
let nd=0;for(const [k,tl] of w.loaded){if(!tl.solved)continue;const g=tl.grid;for(let i=0;i<g.cells.length;i++){if(!tl.solved.held(g,i)||tl.solved.firm.has(i))continue;const col=i%g.w,row=(i-col)/g.w,x=(col+.5)/g.res-g.ox,y=g.H-(row+.5)/g.res-g.oy;for(const [l,f] of tl.solved.floors){if(!l)continue;const z=f.at(x,y);if(z===z&&z-tl.solved.floors.get(0).at(x,y)>2){nd++;const c=[w.cellAt(x,y,l,z,true),w.cellAt(x,y,l,z,false),w.cellAt(x,y,0,tl.solved.floors.get(0).at(x,y),false)];if(out.deck.length<6)out.deck.push([k,r1(x),r1(y),l,r1(z),c]);if(c[0]||c[1])out.deckBlocked=(out.deckBlocked||0)+1;}}}}
out.nd=nd;
// walk into trunks
const me=d.walker;const stems=new Map();for(const [k,tl] of w.loaded)if(tl.solved&&!tl.base)for(const q of tl.trunkCells.values())if(!stems.has(q))stems.set(q,k);
let n=0;for(const [q,k] of stems){if(n>=10)break;const {x,y,radius}=q.stem;const tl=w.tileAt(x,y);if(!tl?.solved)continue;const h0=w.terrainAt(x,y);let dir=null;for(let a=0;a<16&&dir===null;a++){const h=a/16*2*Math.PI;let ok=true;for(let s=radius+.6;s<4.5&&ok;s+=.25){const X=x-Math.cos(h)*s,Y=y-Math.sin(h)*s;if(d.grid.at(X,Y)||Math.abs(w.terrainAt(X,Y)-h0)>.5)ok=false;}if(ok)dir=h;}if(dir===null)continue;n++;
 me.x=x-Math.cos(dir)*4;me.y=y-Math.sin(dir)*4;me.level=0;me.gz=w.terrainAt(me.x,me.y);let min=9;for(let s=0;s<20;s++){await t.wait(.2,{aim:{h:dir,mag:1}});min=Math.min(min,Math.hypot(me.x-x,me.y-y));}
 out.trees.push([k,r1(x),r1(y),r1(radius),'closest',r1(min)]);}
// snap a tree
return JSON.stringify(out);
