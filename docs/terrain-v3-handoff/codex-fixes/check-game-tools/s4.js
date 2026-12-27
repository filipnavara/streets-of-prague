const d=window.__drive,w=d.world;const {VERTS}=await import('/src/map/fences.ts');
const at=async(ll)=>{await t.go(ll);for(let n=0;n<90;n++){await t.frames();await new Promise(r=>setTimeout(r,400)); if(![...w.loaded.values()].some(x=>x.base&&x.shown)) break;}
 const res={};const all=[];
 for(const [k,tl] of w.loaded){if(tl.base)continue;const kinds={};const meshes=new Map();const o0=tl.fixtures.findIndex((m,i)=>i>0&&tl.fixtures.slice(i,i+5).length===5&&['fence','hedge','rail','railing','chain'].every((q,j)=>{const c=tl.fixtures[i+j].geometry?.getAttribute?.('position')?.count;return c!==undefined&&c%VERTS[q]===0&&!tl.fixtures[i+j].isInstancedMesh;}));['fence','hedge','rail','railing','chain'].forEach((q,j)=>{if(o0>0)meshes.set(tl.fixtures[o0+j],q);});for(const s of tl.fences){meshes.set(s.mesh,s.kind);all.push(s);}
  // the five fence meshes are the fixtures in a row after walls/handrails
  let drawnNo=0,noDraw=0,total=0,ok=0;const ex=[];
  for(const m of tl.fixtures){const p=m.geometry?.getAttribute?.('position');if(!p||m.isInstancedMesh)continue;const kind=['fence','hedge','rail','railing','chain'].find(q=>m.name===q||m.userData.kind===q)??meshes.get(m);if(!kind)continue;
   const V=VERTS[kind],regs=new Map(tl.fences.filter(s=>s.mesh===m).map(s=>[s.first,s]));
   for(let i=0;i<p.count;i+=V){total++;let ext=0;for(let q=1;q<V;q++)ext=Math.max(ext,Math.abs(p.getX(i+q)-p.getX(i))+Math.abs(p.getY(i+q)-p.getY(i))+Math.abs(p.getZ(i+q)-p.getZ(i)));const dr=ext>.02,re=regs.has(i);if(dr&&!re){drawnNo++;if(ex.length<3)ex.push([kind,p.getX(i),-p.getZ(i)]);}else if(!dr&&re)noDraw++;else ok++;}}
  let midIn=0;for(const s of tl.fences){const o=w.tileAt((s.x1+s.x2)/2,(s.y1+s.y2)/2);if(o?.solved&&s.kind!=='hedge')midIn++;}
  res[k]={S:!!tl.solved,total,ok,drawnNo,noDraw,reg:tl.fences.length,nonHedgeOnSolved:midIn,ex};}
 return {me:[d.walker.x,d.walker.y],res};};
return JSON.stringify([await at([50.0838,14.4349]),await at([50.0838,14.4460]),await at([50.0838,14.4525])]);
