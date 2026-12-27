const d=window.__drive,w=d.world; const r=await w.furnitureReserved, m=await w.furnitureMapped;
const f={};for(const [k,tl] of w.loaded){f[k]=tl.furniture.map(m=>m.userData.kind+(m.isInstancedMesh?'i':'')+':'+m.count).join(' ')+' s'+(tl.signs?.userData.ranges?.length??0)+' f'+tl.fences.length;}
return JSON.stringify([r&&r.length,m&&m.length,f,location.href]);
