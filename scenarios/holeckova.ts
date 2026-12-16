import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Holečkova has a continuous kerb and an open pedestrian tunnel',
  async run(t) {
    await t.onFoot();
    await t.go([50.07638, 14.39910], { heading: 324 });
    t.empty();
    const road = t.heights([50.07638, 14.39910]);
    t.check('the stair tunnel stops before the road', Number.isFinite(road[0]) && road[-1] === undefined);
    const kerb = [[50.07639, 14.399117], [50.076399, 14.399108], [50.076403, 14.39912],
      [50.076409, 14.39913], [50.076415, 14.39914]] as const;
    const heights = kerb.map(([lat, lon]) => t.heights([lat, lon])[0]);
    t.check('pavement follows the road grade', heights.every(h => Math.abs(h - road[0]) < .24), heights);
    t.stand([50.076383, 14.399107]);
    const start = t.where();
    await t.wait(3, { move: 1 });
    const end = t.where();
    t.check('walk through the opening and uphill', end.y - start.y > 6 && start.x - end.x > 4, end);
  },
} satisfies Scenario;
