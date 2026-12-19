import type { Scenario } from '../src/testkit.ts';
import { LINES, heading } from './reported-road-rides.ts';

export async function driveApproach(t: Parameters<Scenario['run']>[0], name: string, level: number, line: [number, number][]) {
  await t.go(line[0], { heading: heading(line[0], line[1]) });
  t.empty();
  const c = await t.drive('sedan');
  if (level) {
    const z = t.heights(line[0])[level];
    if (!Number.isFinite(z)) throw new Error(name + ' missing starting deck');
    [c.x, c.y] = t.toLocal(line[0]);
    // A clear spawn can be more than 12 m away on another level.
    // track() discards the old level after a teleport. Give it the
    // requested starting surface once, then let it follow the road.
    c.hint = level;
    c.level = level;
    c.gz = z;
  }
  t.eyes = { yaw: 0, pitch: 0 };
  const ride = await t.follow(line, 40).finally(() => { t.eyes = null; });
  t.check(name, ride.arrived && ride.strayed < 3.5 && ride.lift !== null &&
    ride.lift < .06 && ride.kink < .06 && ride.bend < .01, JSON.stringify(ride));
  t.exit();
}

// Identical cameras and routes on the control and the overlay. Use separate --out directories.
export default {
  title: 'Terrain V2 approach profiles',
  async run(t) {
    t.time('11:00');
    t.weather('clear');
    for (const [street, lat, lon] of [
      ['Sokolská', 50.06901, 14.42979],
      ['Legerova', 50.06909, 14.43078],
      ['Mozartova, the link from', 50.07265, 14.39862],
    ] as const) {
      const line = Object.entries(LINES).find(([name]) => name.startsWith(street))![1];
      const h = heading(line[0], line[2]);
      await driveApproach(t, street, 0, line);
      const p: [number, number] = [lat, lon];
      await t.go(p, { heading: h });
      t.empty();
      await t.look(p, { name: street.split(',')[0], heading: h, columns: 3, width: 580,
        views: ['top', {from: 180, dist: 14, eye: 1.6}, {from: 0, dist: 12, eye: 1.6}] });
    }
  },
} satisfies Scenario;
