// Compare the original and fitted contact surfaces on identical ground
// footways. A smooth carriageway can still have erased a pavement above it.
// Run the resulting candidates in the game to test collision and level choice.
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { terrainGround } from './terrain-access-ground.mjs';

const [overlay, source = 'public/data'] = process.argv.slice(2);
if (!overlay) throw Error('Usage: node scripts/check-terrain-paths.mjs <overlay> [base data root]');
const base = join(source,'praha_now');
const original = terrainGround(source, base), revised = terrainGround(overlay, base);
const { dir, keyAt } = revised;
const keys = readdirSync(join(dir,'tiles')).filter(f => f.endsWith('.json')).map(f => f.slice(0,-5));
const included = new Set(keys);
const surfaces = new Map(), seen = new Set(), changed = [], jumps = [];

function surface(key) {
  if (!included.has(key)) return;
  if (!surfaces.has(key)) {
    const read = ({dir,readers}) => readers(key, JSON.parse(readFileSync(join(dir,'tiles',key+'.json')))).ground;
    if (surfaces.size >= 96) surfaces.delete(surfaces.keys().next().value);
    surfaces.set(key, [read(original),read(revised)]);
  }
  return surfaces.get(key);
}

function* stations(pts) {
  yield pts[0];
  let d = .5;
  for (let k=1; k<pts.length; k++) {
    const [x,y] = pts[k-1], dx = pts[k][0]-x, dy = pts[k][1]-y;
    const length = Math.hypot(dx,dy);
    if (!length) continue;
    for (; d<length; d+=.5) yield [x+d*dx/length,y+d*dy/length];
    d -= length;
  }
  yield pts.at(-1);
}

const group = () => ({paths:0, stations:0, before:0, after:0, resolved:0, added:0, displaced:0});
const result = {footways:group(),steps:group(), changed, jumps};
for (const key of keys.sort((a,b) => {
  const [x,y]=a.split('_').map(Number), [u,v]=b.split('_').map(Number);
  return x-u || y-v;
})) {
  const tile = JSON.parse(readFileSync(join(dir,'tiles',key+'.json')));
  for (const w of tile.walk) {
    if (!['footway','path','pedestrian','steps','cycleway'].includes(w.hw) ||
        w.bridge || w.tunnel || w.level || w.levels?.some(([,level]) => level) ||
        w.pts.length<2 || seen.has(w.id)) continue;
    seen.add(w.id);
    const stats = w.hw==='steps' ? result.steps : result.footways;
    let count = 0, last, before = 0, after = 0, where, max = 0, at;
    for (const [x,y] of stations(w.pts)) {
      const pair = surface(keyAt(x,y));
      if (!pair) { last=undefined; continue; }
      const a=pair[0](x,y)+original.ref, b=pair[1](x,y)+revised.ref;
      if (!Number.isFinite(a+b)) throw Error('Missing ground on '+w.id);
      if (Math.abs(b-a)>max) { max=Math.abs(b-a); at=[x,y,a,b]; }
      if (last) {
        before=Math.max(before,Math.abs(a-last[2]));
        if (Math.abs(b-last[3])>after) { after=Math.abs(b-last[3]); where=[...last,x,y,a,b]; }
      }
      last=[x,y,a,b];
      count++;
    }
    if (count<2) continue;
    stats.paths++;
    stats.stations+=count;
    if (max>1) {
      stats.displaced++;
      changed.push({id:w.id,hw:w.hw,at});
    }
    if (before>.35) stats.before++;
    if (after>.35) stats.after++;
    if (before>.35 && after<=.35) stats.resolved++;
    if (before<=.35 && after>.35) {
      stats.added++;
      jumps.push({id:w.id,hw:w.hw,before,after,where});
    }
  }
}
process.stdout.write(JSON.stringify(result)+'\n');
