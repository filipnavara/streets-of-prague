import fs from 'fs';const p='$S/codex/check-game/m1.js';let s=fs.readFileSync(p,'utf8');
s=s.replace("if(tl?.solved&&tl.solved.held(tl.grid,tl.grid.indexAt(p.x,p.y)))inb++;","if(tl&&d.grid.at(p.x,p.y)!==0&&tl.grid.cells[tl.grid.indexAt(p.x,p.y)]===255){inb++;st[p.state]=(st[p.state]||0)+1;}").replace("inb=0;for","inb=0;const st={};for").replace("inHeld:inb","inHeld:inb,st");
s=s.replace("const c=await t.drive('hatch');","await t.go([50.0838,14.4460]);let c;try{c=await t.drive('hatch');}catch(e){await t.go('staromak');c=await t.drive('hatch');}");
s=s.replace("const s=t.shelter(400,14,6);","let s=null;try{s=t.shelter(400,14,6);}catch(e){out.shelter.push(e.message);}");
fs.writeFileSync(p,s);
