await t.go([50.0838,14.4349]);
{const w=window.__drive.world; for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(w.loaded.size>=11&&![...w.loaded.values()].some(x=>x.base)) break;}}
const d=window.__drive,w=d.world,r2=v=>Math.round(v*100)/100;
const {byLevel}=await import('/src/roadLevels.ts');
const what=(tl,x,y)=>{const c=tl.grid.indexAt(x,y);const own=[];const tr=tl.trunkCells.get(c);if(tr)own.push('trunk r'+r2(tr.stem.radius));const sh=d.looseFurniture.shared.get(tl.grid)?.get(c);if(sh)for(const o of sh.standing){if(o<1e5&&!own.length||true){const l=d.looseFurniture.byTile.get(tl.k)?.find(s=>s.spotIndex===o);own.push(l?'kind'+l.kind+' z'+r2(l.spot.z):'owner'+o);}}return own.join(',');};
const run=(edges,walking,lane)=>{const out=[];const seen=new Set();let tot=0;
 for(const e of edges){ if(seen.has(e.id)) continue; seen.add(e.id);
  const paths=lane?[[e.path.pts,0],[e.path.pts,.9],[e.path.pts,-.9]].map(([p,o])=>({pts:p,level:e.level,o,e})):byLevel(e).map(p=>({...p,o:0}));
  for(const p of paths){const pts=p.pts;
   for(let i=1;i<pts.length;i++){const [a,b]=[pts[i-1],pts[i]],len=Math.hypot(b[0]-a[0],b[1]-a[1])||1e-9,n=Math.max(1,Math.ceil(len/0.5));
    for(let j=0;j<n;j++){const f=(j+.5)/n,x=a[0]+(b[0]-a[0])*f-(b[1]-a[1])/len*p.o,y=a[1]+(b[1]-a[1])*f+(b[0]-a[0])/len*p.o; const tl=w.tileAt(x,y); if(!tl?.solved||tl.base) continue; tot+=len/n;
     const L=p.level??0,z=w.levelAt(x,y,L),lvl=Number.isFinite(z)?L:0,zz=Number.isFinite(z)?z:w.terrainAt(x,y);
     const c=w.cellAt(x,y,lvl,zz,walking); if(!c) continue; const h=tl.solved.held; tl.solved.held=()=>false; const c0=w.cellAt(x,y,lvl,zz,walking); delete tl.solved.held; 
     if(!c0) out.push([e.id,r2(x),r2(y),L,r2(tl.solved.floors.get(0).at(x,y)),r2(len/n),what(tl,x,y),p.o]);}}}}
 return {tot,m:out.reduce((s,r)=>s+r[5],0),out};};
return JSON.stringify({drive:run(d.drive.edges,false),lane:run(d.drive.edges,false,true),walk:run(d.walk.edges,true)});
