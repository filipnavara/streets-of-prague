const d=window.__drive,w=d.world;const r1=v=>Math.round(v*100)/100;const out=[];
const probe=(x,y)=>{const tl=w.tileAt(x,y);const c=tl.grid.indexAt(x,y);return [r1(x),r1(y),tl.k,'grid',tl.grid.cells[c],'firm',tl.solved?.firm.has(c),'step',tl.solved?.steps.has(c),'held',tl.solved?.held(tl.grid,c),'floors',tl.solved?[...tl.solved.floors].map(([l,f])=>l+':'+r1(f.at(x,y))).join(' '):'','cell',w.cellAt(x,y,0,w.terrainAt(x,y),true)].join(' ');};
await t.go([50.08266,14.4343]);await t.frames();const me=d.walker;out.push('wilsonova me '+[me.x,me.y]);
const g=t.nav&&null;
const [px,py]=[me.x,me.y];for(let dy=-8;dy<=8;dy+=1){let s='';for(let dx=-14;dx<=14;dx+=1){const x=px+dx,y=py-dy;const tl=w.tileAt(x,y);if(!tl){s+='?';continue;}const f=tl.solved?.floors;let z=null;for(const [l,q] of f??[]){const h=q.at(x,y);if(h===h&&Math.abs(h-(me.gz??0))<1.5)z=[l,h];}s+=z===null?'x':w.cellAt(x,y,z[0],z[1],false)?'#':String(z[0]).slice(-1);}out.push(s);}
return JSON.stringify(out);
