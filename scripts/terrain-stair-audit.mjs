// Replay routes from terrain_stair_audit.py in the actual game, in both directions.
import { readFileSync, writeFileSync, mkdirSync, existsSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';

async function measure(t, sites) {
  const rows = [];
  const w = globalThis.__drive.walker;
  const distance = (a,b) => Math.hypot(a[0]-b[0], a[1]-b[1]);
  const bearing = (a,b) => Math.atan2(b[1]-a[1], b[0]-a[0]);
  const compass = angle => 90-angle*180/Math.PI;
  const ground = p => t.heights(p)[0];
  const walk = async (path, start, fromTunnel, toTunnel) => {
    // go() streams the scene and finds a generous five-cell spawn. In
    // courtyards this can be on a different street. Pin only the start
    // of each trial, then use normal input and collision the whole way.
    t.stand(start);
    w.vx = w.vy = w.speed = 0;
    w.level = undefined;
    if (fromTunnel) w.hint = 'tunnel';
    w.sync();
    const startLevel = w.level;
    const blockedStart = w.blocked(w.x,w.y);
    const position = () => [w.x, w.y];
    const length = path.slice(1).reduce((l,p,i) => l+distance(path[i],p), 0);
    const trace = [];
    let j = 1, peak = 0, last = fromTunnel ? w.gz : ground(start), stray = 0;
    // Keep the first height used for the score. It may differ from the
    // walker's synced height on a deck. Leave the movement trace unchanged.
    const origin = [w.x, w.y, last, w.level];
    const spawnHeight = w.gz;
    // Leave the live clock paused between calls to wait. Without this,
    // a slow frame can add an uncontrolled step after each sample.
    const paused = t.paused;
    t.paused = true;
    t.eyes = {yaw:0, pitch:0};
    try {
      for (let k=0; k<(length+4)*5; k++) {
        const pos = position();
        if (distance(pos,path.at(-1)) < .42) break;
        while (j < path.length-1 && distance(pos,path[j]) < .65) j++;
        w.h = bearing(pos,path[j]);
        // Six ticks per observation, rendering once per second as in
        // t.wait(1). Keep every frame in an interactive replay.
        if (t.watch || k%10 === 9) await t.wait(.1, { move:1 });
        else for (let tick = 0; tick < 6; tick++) globalThis.__drive.simulate(1/60, { move:1 });
        peak = Math.max(peak,Math.abs(w.gz-last));
        last = w.gz;
        trace.push([w.x,w.y,w.gz,w.level]);
        stray = Math.max(stray,Math.min(...path.map(p => distance(p,position()))));
        if (trace.length>12 && distance(position(),trace.at(-12)) < .06) break;
      }
    } finally { t.eyes = null; t.paused = paused; }
    const gap = distance(position(),path.at(-1));
    const reachedLevel = (!fromTunnel || startLevel < 0) && (!toTunnel || w.level < 0);
    return { arrived:!blockedStart && gap<.42 && reachedLevel, startLevel, blockedStart, reachedLevel,
      endLevel:w.level, origin, spawnHeight, gap, peak, stray, trace };
  };
  t.time('11:00');
  t.weather('clear');
  for (const {id,line,cross,tunnelStart} of sites) {
    const path = line.map(p => t.toLocal(p));
    const a = path[0], b = path.at(-1);
    await t.go(line[0], {heading:compass(bearing(a,path[1]))});
    t.empty();
    const spawnOffset = distance(a,[w.x,w.y]);
    const z = line.map(ground), grid = cross.map(r => r.map(ground));
    if (![...z,...grid.flat()].every(Number.isFinite) || z.every(h => h === 0))
      throw Error('Missing ground on '+id);
    // Include the walker's collision radius. Report what occupies the
    // surface independently of whether a player can slide around it.
    const obstacles = [];
    function probe(x,y,i,h) {
      for (const [a,b] of [[0,0],[.3,0],[-.3,0],[0,.3],[0,-.3]]) {
        const px = x+a, py = y+b, world = w.world;
        const cell = world.cellAt(px,py,0,h);
        if (cell) obstacles.push({ i, x:px, y:py, cell,
          tree:!!w.ground.trunkAt?.(px,py), door:world.facades.stepAt(px,py) });
      }
    }
    path.forEach(([x,y],i) => {
      probe(x,y,i,z[i]);
      if (!i) return;
      // The approaches are longer than a collision cell. Check between
      // stations too so a short wall across the landing is visible.
      const [u,v] = path[i-1];
      const n = Math.ceil(Math.hypot(x-u,y-v)/.1);
      for (let j=1; j<n; j++) {
        const t = j/n;
        probe(u+t*(x-u),v+t*(y-v),i-1+t,z[i-1]+t*(z[i]-z[i-1]));
      }
    });
    const spread = Math.max(...grid.map(r => Math.max(...r)-Math.min(...r)));
    const jump = Math.max(...z.slice(2,-1).map((v,i) => Math.abs(v-z[i+1])));
    const mid = Math.floor(path.length/2), [x,y] = path[mid];
    const height = z[mid];
    // Aim at the middle of the steps. Use the actual ground under each
    // eye, including the one standing below the centre of a steep flight.
    const base = Math.min(...z)-1;
    const eye = (p,label) => ({
      label, from:bearing([x,y],p)*180/Math.PI, dist:Math.max(1.8,distance([x,y],p)-.55),
      eye:1.6, at:[0,0,height-base],
    });
    // Keep the avatar behind the camera when it stands on a short stair.
    const angle = bearing([x,y],a);
    w.x = a[0]+5*Math.cos(angle);
    w.y = a[1]+5*Math.sin(angle);
    w.sync();
    const shot = await t.look({x,y,gz:base}, { name:id, heading:90, columns:4, width:520,
      size:{H:1}, settle:2, views:[{top:100+height-base,label:'Overhead'},
        {top:Math.max(10,distance(a,b)*1.5)+height-base,label:'Detail'},eye(a,'Uphill'),eye(b,'Downhill')] });
    const up = await walk(path,line[0],tunnelStart,false);
    const down = await walk(path.toReversed(),line.at(-1),false,tunnelStart);
    rows.push({id,guide:{line,tunnelStart:!!tunnelStart},z,grid,spread,jump,spawnOffset,obstacles,up,down,views:shot.views});
  }
  return rows;
}

const [routes,overlay,out,...ids] = process.argv.slice(2);
if (!out) throw Error('Usage: node scripts/terrain-stair-audit.mjs <routes.json> <overlay> <output> [IDs...]');
mkdirSync(out,{recursive:true});
const sites = JSON.parse(readFileSync(routes)).filter(r => !ids.length || ids.includes(r.id));
if (!sites.length) throw Error('No matching stair routes');
for (let i=0; i<sites.length; i+=6) {
  const group = sites.slice(i,i+6).filter(r => !existsSync(resolve(out,r.id+'.json')));
  if (!group.length) continue;
  const input = 'return await ('+measure.toString()+')(t,'+JSON.stringify(group)+');';
  const args = ['scripts/scene.mjs','eval','--stdin','--fresh','--size','1024x640','--out',out,'--map',resolve(overlay)];
  if (process.env.SCENE_URL) args.push('--url',process.env.SCENE_URL);
  const result = spawnSync(process.execPath,args,{input,maxBuffer:64*1024*1024,encoding:'utf8',stdio:['pipe','pipe','inherit']});
  if (result.status !== 0) throw result.error || Error(result.stdout);
  const rows = JSON.parse(result.stdout.split('\n  screenshot:')[0]);
  for (const r of rows) {
    console.log(r.id, r.up.arrived, r.down.arrived, r.up.peak.toFixed(3), r.down.peak.toFixed(3));
    writeFileSync(resolve(out, r.id+'.json'), JSON.stringify(r));
  }
}
