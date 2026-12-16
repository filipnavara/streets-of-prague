import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';

const bend: Point2[] = [
  [50.0755516, 14.3894124], [50.0754345, 14.3890955], [50.0754273, 14.389083],
  [50.0753886, 14.3890216], [50.0753365, 14.3889644], [50.0753194, 14.3889448],
  [50.0753041, 14.3889421], [50.0752564, 14.3889282], [50.0752052, 14.388945],
  [50.0751809, 14.3889646], [50.0751324, 14.3890597], [50.07511, 14.3891575],
  [50.0750994, 14.3893852], [50.0750995, 14.3896087],
];

export default {
  title: 'The bend between Na Hřebenkách and Švédská rides smoothly in both directions',
  async run(t) {
    await t.onFoot();
    for (const downhill of [true, false]) {
      const line = downhill ? bend : [...bend].reverse();
      await t.go(line[0], { heading: downhill ? 240 : 270 });
      t.empty();
      await t.drive('sedan');
      try {
        const ride = await t.follow(line, 25);
        t.check(downhill ? 'down to Švédská' : 'up to Na Hřebenkách',
          ride.arrived && ride.strayed < 4.5 && ride.kink < .16, ride);
      } finally {
        await t.onFoot();
      }
    }
  },
} satisfies Scenario;
