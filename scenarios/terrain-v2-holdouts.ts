import type { Scenario } from '../src/testkit.ts';
import { driveApproach } from './terrain-v2.ts';
import { stations } from './terrain-v2-lanes.ts';
import { scan } from './terrain-v2-crossings.ts';

type Point = [number, number];

// The generator only gets the geographic windows. These independent routes
// follow the unmodified December map, including the short span over Na Veselí.
function waypoints(line: Point[], spacing: number): Point[] {
  const points: Point[] = [line[0]];
  for (let i = 1; i < line.length; i++) {
    const [a,b] = line[i-1], [c,d] = line[i];
    const count = Math.ceil(Math.hypot((c-a)*111320, (d-b)*71500)/spacing);
    for (let j = 1; j < count; j++) points.push([a+(c-a)*j/count, b+(d-b)*j/count]);
    points.push(line[i]);
  }
  return points;
}

export default {
  title: 'Unseen Terrain V2 routes',
  async run(t) {
    t.time('11:00');
    t.weather('clear');
    const routes: [string, Point[]][] = [];
    for (const [name, lat, lon, heading, level, half, ids] of [
      ['Italska', 50.08243, 14.43964, 12, 0, 2.5, ['1449046826>2245320227', '2245320227>2245320230']],
      ['Dobrovolskeho', 50.03516, 14.50886, 46, 0, 1, ['46818140>666516985']],
      ['Bridge', 50.05469, 14.43899, 320, 1, 4.5, ['1357861435>3676806158', '3676806158>3676806160', '3676806160>259739996']],
    ] as const) {
      const centre: Point = [lat, lon];
      await t.go(level ? [50.05419, 14.43961] : centre, {heading});
      t.empty();
      const axes = ids.map(id => t.carriageway(id+'>0', 'mapped'));
      const approach = (axis: Point[]) => stations(axis, 60).filter((_, i) => i%8 === 0).map(row => row(0));
      const line = level ? [...approach(axes[0].reverse()).reverse(), ...axes[1].slice(1), ...approach(axes[2]).slice(1)]
        : axes.flatMap((axis, i) => axis.slice(i ? 1 : 0));
      scan(t, name, line, level, half);
      const [x,y] = t.toLocal(centre);
      const h = t.heights(centre);
      if (level) t.check('Na Veselí below the deck', h[1]-h[-1] > 4, JSON.stringify(h));
      await t.look({x,y,gz:h[level]}, {name, heading, columns:2, width:720,
        views:['top','high',{from:180,dist:12,eye:1.6},{from:0,dist:12,eye:1.6}]});
      routes.push([name, line]);
      await driveApproach(t, name, 0, line);
    }
    // Preserve the original check. Re-drive the same polyline and turns
    // with shorter steering intervals to diagnose excursions at sparse bends.
    for (const [name, line] of routes) {
      await driveApproach(t, name + ' at 4 m spacing', 0, waypoints(line, 4));
    }
  },
} satisfies Scenario;
