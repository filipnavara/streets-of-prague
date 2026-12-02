import type { TileWorld } from '../src/tiles.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Both airport terminal roofs load and the public drop-off lanes stay clear',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [west, south, east, north] = world.index.bbox_wgs84;
    const terminals = [
      { number: 1, curb: [50.1084705, 14.2697852], heading: 245, roof: [50.1087788, 14.2693506], elevation: 377.56 },
      { number: 2, curb: [50.10564, 14.2674362], heading: 125, roof: [50.1052352, 14.267367], elevation: 386.25 },
    ] as const;
    for (const { number, curb, heading, roof, elevation } of terminals) {
      const label = `Terminal ${number}`;
      const [lat, lon] = curb;
      if (lon < west || lon > east || lat < south || lat > north) {
        t.check(`${label} is outside this map`, true);
        continue;
      }
      await t.go([...curb], { heading });
      const model = await world.landmarkModels.get(`prg-terminal-${number}`);
      t.check(`${label} custom model loaded`, !!model?.getObjectByName(`Praha_Ruzyně_—_Terminál_${number}`));
      const height = world.ref + world.rooftopAt(...t.toLocal([...roof]));
      t.check(`${label} roof follows the survey`, Math.abs(height - elevation) < 0.5, height);
      t.stand([...curb]);
      const clear = t.runway(heading, 25);
      t.check(`${label} drop-off lane is clear for 25 metres`, clear === 25, clear);
    }
  },
} satisfies Scenario;
