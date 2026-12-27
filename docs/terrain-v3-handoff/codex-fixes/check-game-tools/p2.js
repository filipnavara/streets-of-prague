await t.go([50.0838,14.4349]);
{const w=window.__drive.world; for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(w.loaded.size>=11&&![...w.loaded.values()].some(x=>x.base)) break;}}
const d=window.__drive,w=d.world,lf=d.looseFurniture;t.time('12:00');t.weather('clear');
const out=[];const c=await t.drive('hatch');
const all=[];for(const [k,l] of lf.byTile)for(const s of l){if(!s.cells.length)continue;all.push(s);} all.sort((a,b)=>a.x-b.x||a.y-b.y);
let n=0;for(const s of all.filter((s,i)=>i%3===0)){if(n>=90)break;if(!lf.byTile.get(s.tile)?.includes(s))continue;c.level=0;c.damage=0;
 // a fixed set of directions, same for both runs
 let ok=null;for(let a=0;a<16&&ok===null;a++){const h=a/16*2*Math.PI;let good=true;for(let q=2.5;q<=16&&good;q+=.5)for(const o of [-1.1,0,1.1]){const x=s.x-Math.cos(h)*q-Math.sin(h)*o,y=s.y-Math.sin(h)*q+Math.cos(h)*o;if(d.grid.at(x,y)!==0||Math.abs(w.terrainAt(x,y)-w.terrainAt(s.x,s.y))>1.5){good=false;break;}}if(good)ok=h;}
 if(ok===null)continue;n++;
 for(const v of [6,45]){if(!lf.byTile.get(s.tile)?.includes(s))break;
 c.x=s.x-Math.cos(ok)*10;c.y=s.y-Math.sin(ok)*10;c.h=ok;c.level=0;c.gz=w.terrainAt(c.x,c.y);const others=d.loose.filter?0:0;t.push(v);if(v===6){c.x=s.x-Math.cos(ok)*4;c.y=s.y-Math.sin(ok)*4;}
 await t.wait(v===6?3:1.5,{});
 out.push([s.kind,+s.x.toFixed(1),+s.y.toFixed(1),+ok.toFixed(2),v,!lf.byTile.get(s.tile)?.includes(s),+(((c.x-s.x)*Math.cos(ok)+(c.y-s.y)*Math.sin(ok))).toFixed(1)]);c.vx=c.vy=0;}}
return JSON.stringify(out);
