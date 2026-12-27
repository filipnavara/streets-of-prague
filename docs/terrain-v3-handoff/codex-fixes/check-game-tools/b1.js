const d=window.__drive,w=d.world;const r1=v=>Math.round(v*10)/10;
const inP=(x,y,rings)=>{let c=false;for(const r of rings)for(let i=0,j=r.length-1;i<r.length;j=i++){const[a,b]=r[i],[e,f]=r[j];if((b>y)!==(f>y)&&x<(e-a)*(y-b)/(f-b)+a)c=!c;}return c;};
const out={};let cells=0;
for(const ll of [[50.0838,14.4349],[50.0838,14.4460],[50.0800,14.4349],[50.0870,14.4349]]){await t.go(ll);for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(![...w.loaded.values()].some(x=>x.base&&x.shown)) break;}
for(const [k,tl] of w.loaded){if(tl.base)continue;const drawn=new Set(tl.source.extrude.map(b=>b.id));const sh=tl.source.t.buildings;
 for(const b of sh){const xs=b.rings[0].map(p=>p[0]),ys=b.rings[0].map(p=>p[1]);let n=0,bl=0;const x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);if((x1-x0)*(y1-y0)>40000)continue;const st=Math.max(.5,Math.sqrt((x1-x0)*(y1-y0))/20);for(let x=x0+st/2;x<x1;x+=st)for(let y=y0+st/2;y<y1;y+=st){if(!inP(x,y,b.rings))continue;const q=w.tileAt(x,y);if(q!==tl)continue;n++;if(w.cellAt(x,y,0,w.terrainAt(x,y)))bl++;}
 if(n)out[b.id+'@'+k]={kind:b.kind,h:b.h,min:b.min??b.base??0,noIpr:!!b.noIpr,part:!!b.part,shelter:!!b.shelter,drawn:drawn.has(b.id),area:r1(n*st*st),bl:r1(bl/n),at:[r1(xs[0]),r1(ys[0])]};}}}
return JSON.stringify(out);
