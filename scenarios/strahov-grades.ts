import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';

// Three points on the downhill lane, 4 m apart. A steady descent
// gives zero deviation from the chord between the outer samples.
const grades: [string, Point2, Point2, Point2][] = [
  ['Na Hřebenkách', [50.0769871, 14.3915335], [50.0769933, 14.3915885], [50.0770007, 14.3916432]],
  ['Zapova', [50.0741127, 14.3892927], [50.0740789, 14.3893117], [50.0740457, 14.3893329]],
];

export default {
  title: 'The downhill lanes from Strahov keep a continuous grade',
  async run(t) {
    await t.onFoot();
    for (const [street, before, at, after] of grades) {
      await t.go(at);
      const a = t.heights(before)[0], b = t.heights(at)[0], c = t.heights(after)[0];
      const deviation = b - (a + c) / 2;
      t.check(street, a > b && b > c && Math.abs(deviation) < .09, { a, b, c, deviation });
    }
  },
} satisfies Scenario;
