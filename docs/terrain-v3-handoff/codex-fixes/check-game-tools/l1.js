const d=window.__drive,w=d.world,lf=d.looseFurniture;const r1=v=>Math.round(v*10)/10;const res={};const sh={};
for(const ll of [[50.0838,14.4349],[50.0838,14.4460],[50.0800,14.4349],[50.0870,14.4349]]){await t.go(ll);for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(![...w.loaded.values()].some(x=>x.base&&x.shown)) break;}
 for(const [k,l] of lf.byTile)for(const s of l){let held=0,all=0;const R=Math.hypot(s.hx,s.hy);for(let i=-s.hx;i<=s.hx+.01;i+=Math.max(.1,s.hx/2))for(let j=-s.hy;j<=s.hy+.01;j+=Math.max(.1,s.hy/2)){const x=s.x+Math.cos(s.angle)*i-Math.sin(s.angle)*j,y=s.y+Math.sin(s.angle)*i+Math.cos(s.angle)*j;const tl=w.tileAt(x,y);if(!tl)continue;all++;const c=tl.grid.indexAt(x,y);if(tl.grid.cells[c]===255)held++;}
  res[[s.kind,s.x.toFixed(2),s.y.toFixed(2)]]={k,own:s.cells.length,held:r1(held/all)};}
 const me=d.walker;for(const [k,tl] of w.loaded){}}
return JSON.stringify(res);
