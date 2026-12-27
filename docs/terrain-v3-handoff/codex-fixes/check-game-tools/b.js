await t.go([50.0838,14.4349]);
const d=window.__drive,w=d.world,REF=w.ref;
const out={tiles:[...w.loaded.keys()].length, solvedTiles:[...w.loaded.values()].filter(t=>t.solved).length};
// things and their heights
const things=[];const KN={};
for(const [k,tl] of w.loaded){ if(!tl.solved) continue;
  for(const m of tl.furniture){ if(!m.isInstancedMesh) continue; const e=m.instanceMatrix.array; for(let i=0;i<m.count;i++){const x=e[i*16+12],z=e[i*16+13],y=-e[i*16+14]; things.push({k,kind:'f'+m.userData.kind,x,y,z});}}
  const tr=tl.source.trees; const e=tr.matrices; const bl=tr.count-tr.big-tr.shrubs-tr.conifers; for(let i=0;i<tr.count;i++) things.push({k,kind:i<bl+tr.big?'tree':'shrub',x:e[i*16+12],z:e[i*16+13],y:-e[i*16+14]});
}
const hist={},bad=[];
for(const o of things){const tl=w.tileAt(o.x,o.y); if(!tl?.solved) continue; const h=tl.solved.floors.get(0)?.at(o.x,o.y); const dz=o.z-h; const c=tl.grid.indexAt(o.x,o.y); const held=tl.solved.held(tl.grid,c);
 const b=dz!==dz?'none':Math.abs(dz)<.15?'<.15':Math.abs(dz)<.5?'<.5':Math.abs(dz)<1.5?'<1.5':'>1.5'; const key=(o.kind[0]=='f'?'furn':o.kind)+' '+b+(held?' held':''); hist[key]=(hist[key]||0)+1;
 if(held&&Math.abs(dz)>=.5) bad.push([o.kind,o.k,+o.x.toFixed(1),+o.y.toFixed(1),+dz.toFixed(2),[...tl.solved.floors].map(([l,f])=>[l,+(o.z-f.at(o.x,o.y)).toFixed(2)]).filter(a=>a[1]==a[1]).join('|')]);}
out.hist=hist;out.bad=bad.length;out.badlist=bad.slice(0,60);
// cells
const cells={};for(const [k,tl] of w.loaded) if(tl.solved){let held=0,steps=tl.solved.steps.size,firm=tl.solved.firm.size;for(let i=0;i<tl.grid.cells.length;i++) if(tl.grid.cells[i]===255&&!tl.solved.steps.has(i)&&!tl.solved.firm.has(i)) held++;cells[k]={held,steps,firm};}
out.cells=cells;
return JSON.stringify(out);
