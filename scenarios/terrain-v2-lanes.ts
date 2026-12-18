import type { Scenario } from '../src/testkit.ts';
import { LINES } from './reported-road-rides.ts';
import { routes as bridges } from './terrain-v2-edges.ts';
import { routes as station } from './terrain-v2-station.ts';

type Point = [number, number];
// Level to prefer where present, and offsets to the left and right wheel
// tracks. The ground beneath a flyover is a separate road in its own right.
const sections: Record<string, [number, number, number]> = {
  'Nusle S': [2, 4.5, 4.5], 'Nusle N': [2, 4.5, 4.5],
  'Vy S': [2, 3.65, 5.3], 'Vy N': [2, 2.85, 5.3],
  Merge: [2, 2.9, 2.9], Opposite: [3, 5.9, 5.9],
  Through: [3, 2.7, 2.7], 'Exit ramp': [3, 2.7, 2.7],
  Lower: [0, 2, 3], Exit: [0, 3.2, 3],
  'Wilson N': [1, 4.5, 4.5], 'Wilson S': [1, 4.5, 4.5],
  Sokolská: [2, 4.5, 4.5], Legerova: [2, 4.5, 4.5], Mozartova: [0, 3.6, 2.2],
};

// Approximate local metres per degree over the pilot. Sample at uniform
// distances and smooth the tangent through polyline vertices. A jump in
// the offset itself would register as a road defect on a banked curve.
export function stations(line: Point[], limit = Infinity, smoothing = 2) {
  const x = 71500, y = 111320;
  const d = [0];
  for (let i = 1; i < line.length; i++) {
    d.push(d[i-1] + Math.hypot((line[i][0]-line[i-1][0])*y, (line[i][1]-line[i-1][1])*x));
  }
  const length = Math.min(limit, d.at(-1)!);
  function at(s: number): Point {
    const i = Math.max(1, d.findIndex(v => v >= Math.min(d.at(-1)!, s)));
    const u = Math.min(1, Math.max(0, (s-d[i-1])/(d[i]-d[i-1])));
    return [line[i-1][0]*(1-u)+line[i][0]*u, line[i-1][1]*(1-u)+line[i][1]*u];
  }
  const count = Math.ceil(length*2);
  return Array.from({length: count+1}, (_, i) => {
    const s = i*length/count, a = at(s-smoothing), b = at(s+smoothing), p = at(s);
    const dx = (b[1]-a[1])*x, dy = (b[0]-a[0])*y, len = Math.hypot(dx, dy);
    return (offset: number): Point => [p[0]-offset*dx/len/y, p[1]+offset*dy/len/x];
  });
}

export default {
  title: 'Terrain V2 wheel tracks across the fitted carriageways',
  async run(t) {
    const routes: [string, Point[]][] = [...bridges, ...station].map(([name,, line]) => [name, line]);
    for (const street of ['Sokolská', 'Legerova', 'Mozartova, the link from']) {
      routes.push([street.split(',')[0], Object.entries(LINES).find(([name]) => name.startsWith(street))![1]]);
    }
    for (const [name, line] of routes) {
      const [deck, left, right] = sections[name];
      await t.go(line[Math.floor(line.length/2)]);
      // At the flared approaches the surveyed centre is offset from
      // the routing line. Use the same width on the resolved axis.
      let path = line;
      if (name === 'Legerova') {
        const north = t.carriageway('8809993>3321572761>0');
        path = [...line.filter(p => p[0] < north[0][0]-.00001), ...north];
      }
      if (name === 'Wilson N') {
        const nodes = ['1544957845', '297601918', '8810012', '5636130151', '8415357343'];
        path = nodes.slice(1).flatMap((v, i) => t.carriageway(nodes[i]+'>'+v+'>0').slice(i ? 1 : 0));
      }
      const rows = stations(path);
      let rise = 0, kink = 0, cross = 0, samples = 0;
      let at: Point | undefined, across: Point | undefined;
      const n = Math.ceil((left+right)*2);
      const grid = rows.map(row => Array.from({length: n+1}, (_, k) => {
        const p = row((left+right)*k/n-left);
        const h = t.heights(p), z = h[deck] ?? h[0];
        if (!Number.isFinite(z)) throw new Error(name+' missing road at '+p);
        samples++;
        return {p,z};
      }));
      grid.forEach((row,i) => row.forEach(({p,z},k) => {
        if (i) rise = Math.max(rise, Math.abs(z-grid[i-1][k].z));
        if (i && i+1 < grid.length) {
          const v = Math.abs(grid[i-1][k].z-2*z+grid[i+1][k].z);
          if (v>kink) { kink=v; at=p; }
        }
        if (k && k<n) {
          const v = Math.abs(row[k-1].z-2*z+row[k+1].z);
          if (v>cross) { cross=v; across=p; }
        }
      }));
      t.check(name, rise < .06 && kink < .025 && cross < .025,
        JSON.stringify({samples, rise, kink, cross, at, across}));
    }
  },
} satisfies Scenario;
