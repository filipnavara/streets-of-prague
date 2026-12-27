const fs=require('fs');const a=JSON.parse(fs.readFileSync('$S/codex/check-game/s3.json')).out,h=JSON.parse(fs.readFileSync('$S/codex/check-game/n3.json'));
let same=0,offs=[],deck=[],notblocked=0;a.forEach((r,i)=>{const [oh,oc]=h[i];if(!oc)notblocked++;const f=new Map(r[4]);const d0=f.get(0)===undefined?NaN:oh-f.get(0);const on=[...f].find(([l,z])=>l&&Math.abs(z-oh)<.6);if(Math.abs(d0)<=.6)same++;else if(on)deck.push([...r,oh]);else offs.push([...r,oh,+d0.toFixed(2)]);});
console.log('held cells',a.length,'same height',same,'thing drawn on a deck level',deck.length,'other',offs.length,'free in nosolved',notblocked);
const g=(l)=>{const m={};for(const r of l){const q=m[r[0]+' '+r[3]]??={n:0,r};q.n++;}return Object.entries(m).sort((x,y)=>y[1].n-x[1].n)};
const G=g(offs);console.log('offs groups',G.length);G.slice(0,25).forEach(([k,q])=>console.log(k,q.n,JSON.stringify(q.r.slice(1))));
const b={};for(const r of offs){const k=r[6]!==r[6]?'no floor':r[6]>3?'>3 above':r[6]>1?'1-3 above':r[6]>0?'.6-1 above':r[6]<-3?'>3 below':r[6]<-1?'1-3 below':'.6-1 below';b[k]=(b[k]||0)+1;}console.log(b);
console.log('deck groups');g(deck).slice(0,30).forEach(([k,q])=>console.log(k,q.n,JSON.stringify(q.r.slice(1))));
console.log('---- |d|>2');g(offs.filter(r=>Math.abs(r[6])>2)).forEach(([k,q])=>console.log(k,q.n,JSON.stringify(q.r.slice(1))));
console.log('free in nosolved');a.forEach((r,i)=>{if(!h[i][1])console.log(JSON.stringify(r),h[i])});
