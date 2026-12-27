await t.go([50.0838,14.4349]);
{const w=window.__drive.world; for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(w.loaded.size>=11&&![...w.loaded.values()].some(x=>x.base)) break;}}
const d=window.__drive,w=d.world,r2=v=>Math.round(v*100)/100;
const {byLevel}=await import('/src/roadLevels.ts');
const {fences}=window.__fences?{fences:window.__fences}:{fences:null};
const tiles=[...w.loaded].map(([k,x])=>k+(x.base?'b':'')+(x.solved?'S':'')+' loose '+(d.looseFurniture.byTile.get(k)?.length??0)+' trunkcells '+x.trunkCells.size);
// lines: every edge's stretches
const run=(edges,walking)=>{const out=[];const seen=new Set();
 for(const e of edges){ if(seen.has(e.id)) continue; seen.add(e.id);
  const parts=byLevel(e); for(const p of parts){const L=p.level??0; const pts=p.pts; 
   for(let i=1;i<pts.length;i++){const [a,b]=[pts[i-1],pts[i]],len=Math.hypot(b[0]-a[0],b[1]-a[1]),n=Math.max(1,Math.ceil(len/0.5));
    for(let j=0;j<n;j++){const f=(j+.5)/n,x=a[0]+(b[0]-a[0])*f,y=a[1]+(b[1]-a[1])*f; const tl=w.tileAt(x,y); if(!tl||tl.base) continue;
     const who={x,y,level:L,onFoot:walking}; const z=w.levelAt(x,y,L); const lvl=Number.isFinite(z)?L:0, zz=Number.isFinite(z)?z:w.terrainAt(x,y);
     const c=w.cellAt(x,y,lvl,zz,walking); out.push([e.id,r2(x),r2(y),L,r2(zz),c?1:0,r2(len/n)]);}}}}
 return out;};
return JSON.stringify({tiles,drive:run(d.drive.edges.values?[...d.drive.edges.values()]:d.drive.edges,false),walk:run(d.walk.edges.values?[...d.walk.edges.values()]:d.walk.edges,true)});
