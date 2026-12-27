await t.go([50.0838,14.4349]);
{const w=window.__drive.world; for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(w.loaded.size>=11&&![...w.loaded.values()].some(x=>x.base)) break;}}
const d=window.__drive,w=d.world;t.time('12:00');t.weather('clear');const r1=v=>Math.round(v*100)/100;const out=[];const c=await t.drive('hatch');const used=new Set();
const cellsOf=(x,y,r)=>{let n=0,b=0;for(let i=-r;i<=r;i+=.25)for(let j=-r;j<=r;j+=.25){if(Math.hypot(i,j)>r)continue;n++;if(w.cellAt(x+i,y+j,0,w.terrainAt(x+i,y+j)))b++;}return r1(b/n);};
const go=async(kind,p,kmh)=>{if(!p||used.has(p.x+','+p.y))return false;used.add(p.x+','+p.y);const tl=w.tileAt(p.x,p.y);const b=cellsOf(p.x,p.y,.3);const h=Math.atan2(p.y-c.y,p.x-c.x);t.push(kmh);await t.wait(1.4,{});c.vx=c.vy=0;await t.wait(.2,{});out.push([kind,kmh,r1(p.x),r1(p.y),!!tl.solved,'down',kind==='sign'?!!p.down:t.treeDown(p.x,p.y),'blocked',b,'after',cellsOf(p.x,p.y,.3),'past',r1((c.x-p.x)*Math.cos(h)+(c.y-p.y)*Math.sin(h))]);return true;};
for(const ll of [[50.0838,14.4349],[50.0850,14.4330],[50.0815,14.4330],[50.0822,14.4375]]){await t.go(ll);for(let i=0;i<20;i++){await t.frames();await new Promise(r=>setTimeout(r,150));}
 for(let k=0;k<3;k++){try{const p=t.snappable(300,16,10,6,5);await go('tree',p,45);}catch(e){out.push('tree '+e.message)}
  try{const p=t.snappable(300,16,10,3);await go('shrub',p,45);}catch(e){out.push('shrub '+e.message)}
  try{const p=t.post(300,12,4,q=>q.r===.06&&!q.down);await go('sign',p,45);}catch(e){out.push('sign '+e.message)}}}
// sheds
const sheds=[];for(const [k,tl] of w.loaded)if(tl.solved&&!tl.base)for(const s of tl.source.t.sheds??[]){sheds.push([k,JSON.stringify(s).slice(0,120)]);}
return JSON.stringify({out,sheds:sheds.slice(0,5),ns:sheds.length});
