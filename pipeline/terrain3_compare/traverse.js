// Walks or drives each route both ways, on whichever map the scene server has. traverse.py puts
// RT, MODE, WANT, TILE and START before it. A walk's or drive's own car, left behind, can be in
// the next one's way: `crashes` tells.
const W=__drive.world,o=[];await t.go(START);
for(let i=0;i<100&&!W.loaded.get(TILE)?.drawn;i++)await t.wait(.2);
if(!!W.loaded.get(TILE).solved!==WANT)throw new Error('wrong map: solved='+!!W.loaded.get(TILE).solved);
const ll=p=>{const q=t.toLocal([50.1,14.48]),r=t.toLocal([50.101,14.48]),s=t.toLocal([50.1,14.481]);
 let lat=50.1,lon=14.48;for(let k=0;k<4;k++){const [x,y]=t.toLocal([lat,lon]);const a=r[0]-q[0],b=s[0]-q[0],c=r[1]-q[1],d=s[1]-q[1],D=a*d-b*c,ex=p[0]-x,ey=p[1]-y;lat+=.001*(d*ex-b*ey)/D;lon+=.001*(a*ey-c*ex)/D;}return [lat,lon];};
const lvl=(x,y,z)=>{let best=0,e=1e9;for(const l of [0,1,2,-1,-2]){const h=W.levelAt(x,y,l,false);if(Number.isFinite(h)&&Math.abs(h-z)<e){e=Math.abs(h-z);best=l;}}return [best,e];};
// The route's height at the place on it nearest to a point near its point `b`.
const on=(P,b,x,y)=>{let best=P[b][2],d=1e9;for(const [p,q] of [[P[b-1],P[b]],[P[b],P[b+1]]]){if(!p||!q)continue;const u=[q[0]-p[0],q[1]-p[1]],v=Math.max(0,Math.min(1,((x-p[0])*u[0]+(y-p[1])*u[1])/(u[0]*u[0]+u[1]*u[1]||1))),e=Math.hypot(p[0]+u[0]*v-x,p[1]+u[1]*v-y);if(e<d){d=e;best=p[2]+(q[2]-p[2])*v;}}return best;};
const seen=[];
for(const r of RT)for(const back of [false,true]){
 const P=back?[...r.pts].reverse():r.pts;
 // The floor nearest the solved height all along (a sweep, both servers alike).
 if(!back){const e=P.map(p=>{const [l,d]=lvl(p[0],p[1],p[2]-W.ref);return [l,+d.toFixed(2)];});seen.push({name:r.name,sweep:e.map(v=>v[1]).sort((a,b)=>a-b).filter((_,i,a)=>i===a.length>>1||i===a.length-1),levels:[...new Set(e.map(v=>v[0]))]});}
 if(MODE==='walk'){
  await t.go(ll(P[0]));await t.onFoot();t.empty();const me=__drive.walker;me.x=P[0][0];me.y=P[0][1];const [l0]=lvl(P[0][0],P[0][1],P[0][2]-W.ref);me.level=l0||undefined;me.gz=P[0][2]-W.ref;
  let k=1,stuck=0,far=0,off=0,step=0,offAt=null,prev=null,stepAt=null;const lv=new Set();
  for(let n=0;n<900&&k<P.length&&stuck<20;n++){
   const p=P[Math.min(P.length-1,k+1)];const x=me.x,y=me.y;
   await t.wait(1/6,{aim:{h:Math.atan2(p[1]-y,p[0]-x),mag:1},run:true});
   stuck=Math.hypot(me.x-x,me.y-y)<.15?stuck+1:0;
   let b=k,bd=1e9;for(let j=Math.max(0,k-1);j<Math.min(P.length,k+5);j++){const d=Math.hypot(P[j][0]-me.x,P[j][1]-me.y);if(d<bd){bd=d;b=j;}}k=Math.max(k,b);if(k>=P.length-2&&bd<2.5)k=P.length;
   far=Math.max(far,bd);const h=W.levelAt(me.x,me.y,me.level??0,false),want=on(P,Math.min(P.length-1,b),me.x,me.y)-W.ref;lv.add(me.level??0);
   const ins=BUILT.some(([a,b,c,d])=>me.x>a+1&&me.x<c-1&&me.y>b+1&&me.y<d-1);if(ins&&Math.abs(h-want)>off){off=Math.abs(h-want);offAt=[+me.x.toFixed(1),+me.y.toFixed(1)];}
   if(prev!==null&&Math.abs(h-prev)>step){step=Math.abs(h-prev);stepAt=[+me.x.toFixed(1),+me.y.toFixed(1)];}prev=h;}
  o.push({name:r.name+(back?' reverse':''),arrived:k>=P.length,at:[+me.x.toFixed(1),+me.y.toFixed(1)],strayed:+far.toFixed(2),offHeight:+off.toFixed(2),offAt,step:+step.toFixed(2),stepAt,levels:[...lv]});
 }else if(r.mode==='road'){
  await t.go(ll(P[0]));t.empty();let c;
  // (Any clear ground will do to get into it: it is put on the route after that.)
  try{c=await t.drive('sedan');}catch{await t.go(START);t.empty();c=await t.drive('sedan');}
  [c.x,c.y]=P[0];c.h=Math.atan2(P[2][1]-P[0][1],P[2][0]-P[0][0]);const [l]=lvl(P[0][0],P[0][1],P[0][2]-W.ref);c.level=l||undefined;c.gz=W.levelAt(c.x,c.y,l,false);
  t.eyes={yaw:0,pitch:0};const log=t.watchCrashes();let q;try{q=await t.follow(P.map(ll),30);}catch(e){q={error:String(e)};}t.eyes=null;log.stop();q.crashes=log.filter(e=>e.mine).length;
  o.push({name:r.name+(back?' reverse':''),...q,level:c.level??0,at:[+c.x.toFixed(1),+c.y.toFixed(1)],dz:+(c.gz-(P[P.length-1][2]-W.ref)).toFixed(2)});t.exit?.();
 }}
return {o,seen};
