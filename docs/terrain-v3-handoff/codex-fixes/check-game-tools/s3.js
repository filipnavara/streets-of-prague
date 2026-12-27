await t.go([50.0838,14.4349]);
{const w=window.__drive.world; for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(w.loaded.size>=11&&![...w.loaded.values()].some(x=>x.base)) break;}}
const d=window.__drive,w=d.world,r2=v=>Math.round(v*100)/100;const out=[];let n=0;
const RES=2;
for(const [k,tl] of w.loaded){if(!tl.solved||tl.base)continue;const g=tl.grid,b=tl.box;
 for(let i=0;i<g.cells.length;i++){if(!tl.solved.held(g,i)||tl.solved.firm.has(i))continue;const col=i%g.w,row=(i-col)/g.w,x=(col+.5)/g.res-g.ox,y=g.H-(row+.5)/g.res-g.oy;if(x<b[0]||x>=b[2]||y<b[1]||y>=b[3])continue;n++;
  const tr=tl.trunkCells.get(i);const sh=d.looseFurniture.shared.get(g)?.get(i);let o='?';if(tr)o='trunk@'+r2(tr.stem.x)+','+r2(tr.stem.y);else if(sh)o=[...sh.standing].map(s=>s>=2**21?'t'+s:s>=2**20?'p'+s:'f'+(d.looseFurniture.byTile.get(k)?.find(q=>q.spotIndex===s)?.kind)).join('+');
  out.push([k,r2(x),r2(y),o,[...tl.solved.floors].map(([l,f])=>[l,r2(f.at(x,y))]).filter(a=>a[1]===a[1])]);}}
return JSON.stringify({n,out});
