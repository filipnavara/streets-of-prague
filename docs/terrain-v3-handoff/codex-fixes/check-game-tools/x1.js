const d=window.__drive,w=d.world;const r1=v=>Math.round(v*100)/100;await t.onFoot();t.time('12:00');const out=[];
for(const [n,ll] of [['vaclavak',[50.0829,14.4253]],['mir',[50.07542,14.43626]]]){await t.go(ll);for(let q=0;q<60;q++){await t.frames();await new Promise(r=>setTimeout(r,300)); if(![...w.loaded.values()].some(x=>x.base&&x.shown)) break;}
 const c=w.christmasTrees.map(c=>c).sort((a,b)=>Math.hypot(a.x-d.walker.x,a.y-d.walker.y)-Math.hypot(b.x-d.walker.x,b.y-d.walker.y))[0];const tl=w.tileAt(c.x,c.y);
 const frac=(x,y,R)=>{let n=0,b=0;for(let i=-R;i<=R;i+=.25)for(let j=-R;j<=R;j+=.25){if(Math.hypot(i,j)>R)continue;n++;if(w.cellAt(x+i,y+j,0,w.terrainAt(x+i,y+j)))b++;}return r1(b/n);};
 const st=c.stalls.map(([e,nn])=>[frac(c.x+e,c.y+nn,.8)]);
 out.push([n,tl.k,!!tl.solved,'tree',frac(c.x,c.y,1.2),'stalls',st.flat().join(' '),'date',location.search.match(/date=[^&]*/)?.[0]]);
 for(let q=0;q<10;q++){await t.frames(3);await new Promise(r=>setTimeout(r,200));}await t.wait(20,{});out.push(JSON.stringify(t.markets()).slice(0,700));}
return JSON.stringify(out);
