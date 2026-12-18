import type { Scenario } from '../src/testkit.ts';
import { LINES } from './reported-road-rides.ts';
import { driveApproach } from './terrain-v2.ts';
import { stations } from './terrain-v2-lanes.ts';

type Point = [number, number];

export function scan(t: Parameters<Scenario['run']>[0], name: string, line: Point[], level: number, half: number, limit = .06) {
  const rows = stations(line);
  let rise = 0, kink = 0, cross = 0, at: Point | undefined;
  const grid = rows.map(row => Array.from({length: 4*half+1}, (_, k) => {
    const p = row(k/2-half);
    const h = t.heights(p);
    return {p, z: h[level] ?? h[0]};
  }));
  grid.forEach((row,i) => row.forEach(({p,z},k) => {
    if (i) rise = Math.max(rise, Math.abs(z-grid[i-1][k].z));
    if (i && i+1 < grid.length) {
      const v = Math.abs(grid[i-1][k].z-2*z+grid[i+1][k].z);
      if (v>kink) { kink=v; at=p; }
    }
    if (k && k+1<row.length) cross = Math.max(cross, Math.abs(row[k-1].z-2*z+row[k+1].z));
  }));
  t.check(name+' surface', rise < limit && kink < .025 && cross < .025,
    JSON.stringify({samples: rows.length*grid[0].length, rise, kink, cross, at}));
}

export default {
  title: 'Terrain V2 at Sekaninova, the Radlická link and Průmyslová',
  async run(t) {
    t.time('11:00');
    t.weather('clear');
    const mapped = (id: string) => t.carriageway(id+'>0', 'mapped');
    for (const [name, lat, lon, heading, level, half] of [
      ['Sekaninova', 50.06564, 14.42358, 300, 1, 2],
      ['Radlicka', 50.07164, 14.39722, 355, 0, 3],
      ['Prumyslova S', 50.09818, 14.53047, 193, 1, 3],
      ['Prumyslova N', 50.0979, 14.53049, 12, 1, 3],
    ] as const) {
      const centre: Point = [lat, lon];
      // A player below a deck triggers the game's cutaway.
      const deckView = name === 'Sekaninova';
      await t.go(deckView ? [50.065902, 14.424602] : centre, {heading});
      t.empty();
      let line: Point[];
      if (name === 'Prumyslova S' || name === 'Prumyslova N') {
        const south = name === 'Prumyslova S';
        const approach = mapped(south ? '21303853>21303857' : '21383538>373214738');
        const deck = mapped(south ? '21303857>3189077122' : '30576181>21383538');
        const section = (axis: Point[], reverse: boolean, metres: number) => {
          const points = stations(reverse ? axis.reverse() : axis, metres).filter((_, i) => i%10 === 0).map(at => at(0));
          return reverse ? points.reverse() : points;
        };
        const road = section(approach, south, 85), bridge = section(deck, !south, 50);
        line = south ? [...road, ...bridge.slice(1)] : [...bridge, ...road.slice(1)];
      } else {
        line = LINES[name === 'Sekaninova' ? 'Sekaninova westbound over the deck' : 'Mozartova, the link to Radlická'];
      }
      scan(t, name, line, level, half);
      const [x, y] = t.toLocal(centre);
      await t.look(deckView ? {x, y, gz: t.heights(centre)[1]} : centre, { name, heading, columns: 2, width: 720,
        views: ['top','high',{from:180,dist:17,eye:1.6},{from:0,dist:18,eye:1.6}] });
      await driveApproach(t, name, name === 'Prumyslova N' ? 1 : 0, line);
    }

    // Follow both arms across the actual junction. Under the ramp the
    // service road descends at 12%, so measure it on its own level.
    const spot: Point = [50.07164, 14.39722];
    await t.go(spot);
    t.empty();
    const exit = mapped('29901182>653434564');
    const end = stations(exit.reverse(), 44).filter((_,i) => i%8 === 0).map(row => row(0)).reverse();
    const down = [...end, ...mapped('653434564>31781805').slice(1)];
    const incoming = mapped('21312471>653434556');
    const up = [...incoming, ...stations(mapped('653434556>8041773715'), 20)
      .filter((_,i) => i>0 && i%8 === 0).map(row => row(0))];
    const low = mapped('1484954328>1484954306');
    const service = stations(low, 68).filter((_,i) => i%8 === 0).map(row => row(0));
    scan(t, 'Exit joint', down, 3, 3);
    scan(t, 'Uphill', up, 3, 1.5);
    scan(t, 'Service', service, 0, 1, .075);
    const under = t.heights(service[14]);
    t.check('Clearance above the service road', under[3]-under[0] > 5, JSON.stringify(under));
    for (const [name, point, heading, level] of [
      ['Upper', end.at(-1)!, 280, 3], ['Lower', service[6], 275, 0],
    ] as const) {
      const [x,y] = t.toLocal(point);
      const h = t.heights(point);
      await t.look({x,y,gz:h[level] ?? h[0]}, {name,heading,columns:2,width:720,
        views:['top','high',{from:180,dist:12,eye:1.6},{from:0,dist:12,eye:1.6}]});
    }
    await driveApproach(t, 'Exit joint', 3, down);
    await driveApproach(t, 'Uphill', 0, up);
    await driveApproach(t, 'Service', 0, service);
  },
} satisfies Scenario;
