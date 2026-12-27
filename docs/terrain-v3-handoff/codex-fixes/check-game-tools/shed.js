const d=window.__drive,w=d.world;const r1=v=>Math.round(v*100)/100;await t.onFoot();if(d.car)await t.exit();await t.go([50.08706,14.44612]);for(let n=0;n<60;n++){await t.frames();await new Promise(r=>setTimeout(r,300)); if(![...w.loaded.values()].some(x=>x.base&&x.shown)) break;}
const me=d.walker,out=[];for(const [x,y,a,W,D] of [[-1402,3040.39,0.572,2.8,2.4,2.2],[-1394.89,3059.13,0.143,3.7,2.6,2.3],[-1362.22,3052.6,-1.72,2.4,2.5,2.3],[-1328.57,3059.62,-0.051,2.9,2.7,2.4]]){const tl=w.tileAt(x,y);let n=0,b=0;for(let i=-.8;i<=.8;i+=.2)for(let j=-.8;j<=.8;j+=.2){n++;if(w.cellAt(x+i,y+j,0,w.terrainAt(x+i,y+j)))b++;}
 let dir=null;for(let q=0;q<16&&dir===null;q++){const h=q/16*2*Math.PI;let ok=true;for(let s=3;s<5.5&&ok;s+=.25)if(d.grid.at(x-Math.cos(h)*s,y-Math.sin(h)*s))ok=false;if(ok)dir=h;}
 let min=null;if(dir!==null){me.x=x-Math.cos(dir)*5;me.y=y-Math.sin(dir)*5;me.level=0;me.gz=w.terrainAt(me.x,me.y);min=9;for(let s=0;s<20;s++){await t.wait(.2,{aim:{h:dir,mag:1}});min=Math.min(min,Math.hypot(me.x-x,me.y-y));}}
 out.push([tl.k,!!tl.solved,'solid',r1(b/n),'walker closest',min&&r1(min),'ground',r1(w.terrainAt(x,y))]);}
return JSON.stringify(out);
