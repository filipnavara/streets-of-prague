import type { Scenario } from '../src/testkit.ts';

// Enter Letenský tunel where the street changes level just before the
// retaining wall. The cutting should carry the car right through the face.
export default {
  title: 'The open cutting leads smoothly into Letenský tunel',
  async run(t) {
    t.time('13:00');
    t.weather('clear');
    const start: [number, number] = [50.09856, 14.42231];
    await t.go(start, { heading: 162 });
    t.empty();
    const car = await t.drive('sedan');
    t.check('starts on the surface', (car.level ?? 0) === 0, t.where());
    const got = await t.follow([start, [50.09814, 14.422546], [50.097858, 14.422687], [50.09771, 14.42279]], 35);
    t.check('passes between the retaining walls', got.arrived && got.strayed < 2, got);
    t.check('enters the bore', (car.level ?? 0) < 0, t.where());
    t.check('no step under the lintel', got.kink < .15, `${got.kink} m at ${got.kinkAt}`);
  },
} satisfies Scenario;
