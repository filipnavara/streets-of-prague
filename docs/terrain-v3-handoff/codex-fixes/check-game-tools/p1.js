await t.go([50.0838,14.4349]);
{const w=window.__drive.world; for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(w.loaded.size>=11&&![...w.loaded.values()].some(x=>x.base)) break;}}
const d=window.__drive,w=d.world,lf=d.looseFurniture;t.time('12:00');t.weather('clear');
const out=[];const c=await t.drive('hatch');c.damage=0;
const cand=[];for(const [k,l] of lf.byTile)for(const s of l){const tl=w.tileAt(s.x,s.y);if(!tl?.solved||!s.cells.length)continue;const h=tl.solved.floors.get(0).at(s.x,s.y);if(Math.abs(h-s.spot.z)<.4)cand.push(s);}
const byKind={};for(const s of cand)(byKind[s.kind]??=[]).push(s);
for(const [kind,l] of Object.entries(byKind)){let done=0;for(const s of l){if(done>=2)break;if(lf.byTile.get(s.tile)?.indexOf(s)<0)continue;
  c.level=0;if(!t.aimAt(s,12))continue;const cells=s.cells.map(q=>[q.cell,s.grid.cells[q.cell]]);const before=w.cellAt(s.x,s.y,0,s.spot.z);const alone=s.cells.every(q=>q.standing.size===1);
  // slow first, no loosening
  const n0=lf.knocks;t.push(45);const v0=Math.hypot(c.vx,c.vy);await t.wait(1.6,{});const gone=!lf.byTile.get(s.tile)?.includes(s);const h=w.terrainAt(s.x,s.y);
  out.push({kind,at:[+s.x.toFixed(1),+s.y.toFixed(1)],before,gone,knocks:lf.knocks-n0,alone,after:w.cellAt(s.x,s.y,0,h),cells:cells.map(([i,v])=>v+'>'+s.grid.cells[i]).join(' '),carPast:+(((c.x-s.x)*Math.cos(c.h)+(c.y-s.y)*Math.sin(c.h))).toFixed(1)});done++;c.vx=c.vy=0;}}
return JSON.stringify({kinds:Object.fromEntries(Object.entries(byKind).map(([k,l])=>[k,l.length])),out});
