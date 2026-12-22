// What the game draws round a site, for terrain3_compare.drawn: plain JSON, for scene.mjs eval --stdin.
// A site other than the first: put `const AT=[lat,lon],TILES=[...],BOX=[x0,y0,x1,y1];` before it.
const at=typeof AT!='undefined'?AT:[50.105183,14.480077],tiles=typeof TILES!='undefined'?TILES:['73_72','73_71','74_72','74_71'];
await t.go(at);
const W=__drive.world, out=[];
for(let i=0;i<100 && !tiles.every(k=>W.loaded.get(k)?.drawn);i++) await t.wait(.2);
const b64=a=>{const u=new Uint8Array(a.buffer,a.byteOffset,a.byteLength);let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode(...u.subarray(i,i+32768));return btoa(s)};
const box=typeof BOX!='undefined'?BOX:[985,4900,1200,5130];
for(const k of tiles){const tl=W.loaded.get(k);if(!tl?.drawn){out.push({k,missing:true});continue}
 tl.drawn.group.traverse(o=>{if(!o.isMesh||o.isInstancedMesh)return;const p=o.geometry?.attributes?.position;if(!p)return;
  const ix=o.geometry.index?.array,n=ix?ix.length:p.count,keep=[];
  for(let q=0;q<n;q+=3){const v=[0,1,2].map(d=>ix?ix[q+d]:q+d);const x=v.map(i=>p.getX(i)),y=v.map(i=>-p.getZ(i));
   if(Math.max(...x)<box[0]||Math.min(...x)>box[2]||Math.max(...y)<box[1]||Math.min(...y)>box[3])continue;
   for(const i of v)keep.push(p.getX(i),-p.getZ(i),p.getY(i)+W.ref)}
  if(keep.length)out.push({k,name:o.name,ud:Object.fromEntries(Object.entries(o.userData||{}).filter(([a,b])=>typeof b!='object').slice(0,8)),mat:o.material?.name||o.material?.type,order:o.renderOrder,vis:o.visible,n:keep.length/9,p:b64(new Float32Array(keep))})})}
return {ref:W.ref,out};
