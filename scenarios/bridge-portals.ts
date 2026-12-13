import type { Scenario } from '../src/testkit.ts';

// Two separate bridges into one bore, plus the street passing under
// them. Keep these at the same speed to compare vehicle height changes.
const routes: { name: string; heading: number; level: number; enters: boolean; line: [number, number][] }[] = [
  {
    name: 'slip road', heading: 102, level: 0, enters: true,
    line: [
      [50.0714822, 14.3973149], [50.0714711, 14.3973969], [50.07146, 14.3974789],
      [50.0714489, 14.3975609], [50.0714378, 14.3976429], [50.0714267, 14.3977249],
      [50.0714072, 14.3978031], [50.0713795, 14.3978749], [50.07134, 14.3979317],
      [50.0712955, 14.397979], [50.0712448, 14.3980071], [50.071191, 14.3980075],
      [50.0711683, 14.3980069], [50.0711042, 14.3980003], [50.0710503, 14.3979964],
      [50.0709965, 14.3979925], [50.0709426, 14.3979886], [50.0708887, 14.3979847],
      [50.0708681, 14.3979832], [50.0708153, 14.3979656], [50.0707626, 14.3979479],
      [50.0707099, 14.3979303], [50.0706571, 14.3979127], [50.0706044, 14.3978951],
      [50.0705516, 14.3978775], [50.0704989, 14.3978599], [50.0704461, 14.3978433],
      [50.0703927, 14.3978304], [50.0703394, 14.3978176],
    ],
  },
  {
    name: 'viaduct', heading: 182, level: 1, enters: true,
    line: [
      [50.0719932, 14.3983422], [50.0719393, 14.3983396], [50.0718856, 14.3983318],
      [50.0718319, 14.398324], [50.0717782, 14.3983162], [50.0717245, 14.3983084],
      [50.071672, 14.3982891], [50.0716195, 14.3982699], [50.071567, 14.3982506],
      [50.0715145, 14.3982314], [50.071462, 14.3982121], [50.0714097, 14.3981916],
      [50.0713574, 14.3981708], [50.0713052, 14.39815], [50.0712529, 14.3981292],
      [50.0712007, 14.3981084], [50.071159, 14.3980918], [50.0710963, 14.3980685],
      [50.0710438, 14.3980489], [50.0709914, 14.3980293], [50.0709389, 14.3980097],
      [50.0708865, 14.3979901], [50.0708681, 14.3979832], [50.0708153, 14.3979656],
      [50.0707626, 14.3979479], [50.0707099, 14.3979303], [50.0706571, 14.3979127],
      [50.0706044, 14.3978951], [50.0705516, 14.3978775], [50.0704989, 14.3978599],
      [50.0704461, 14.3978433], [50.0703927, 14.3978304], [50.0703394, 14.3978176],
    ],
  },
  {
    name: 'lower street', heading: 100, level: 0, enters: false,
    line: [
      [50.0713145, 14.3978413], [50.0713052, 14.3979239], [50.0712959, 14.3980065],
      [50.0712867, 14.398089], [50.0712774, 14.3981716], [50.0712681, 14.3982541],
      [50.0713209, 14.3982717], [50.0713736, 14.3982892], [50.0714264, 14.3983067],
      [50.0714791, 14.3983242], [50.0715319, 14.3983417], [50.0715846, 14.3983592],
      [50.0716374, 14.3983767], [50.0716901, 14.3983942], [50.0717432, 14.3984093],
    ],
  },
];

export default {
  title: 'Mrázovka approaches, tunnel merge and street below',
  async run(t) {
    for (const { name, line, heading, level, enters } of routes) {
      await t.go(line[0], { heading });
      t.empty();
      const c = await t.drive('sedan');
      if (level) {
        // The default spawn at this point is on the road underneath.
        const h = t.heights(line[0]);
        t.check('separate upper approach', h[level] > h[0] + 4, h);
        [c.x, c.y] = t.toLocal(line[0]);
        c.level = level;
        c.gz = h[level];
      }
      // Chase view enables the physical suspension and wheel contacts.
      t.eyes = { yaw: 0, pitch: 0 };
      const ride = await t.follow(line, 30).finally(() => { t.eyes = null; });
      t.check(`${name} stays on course`, ride.arrived && ride.strayed < 3.5, ride);
      t.check(`${name} ends on the right level`, enters ? (c.level ?? 0) < 0 : c.level === 0, c.level);
      t.check(`${name} has no sudden step`, ride.kink < .35, ride);
      t.check(`${name} keeps the car on the road`, ride.lift !== null && ride.lift < .5, ride);
    }
  },
} satisfies Scenario;
