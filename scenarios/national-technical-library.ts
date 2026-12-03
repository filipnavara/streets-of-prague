import type { Point2 } from '../src/map/geo.ts';
import type { TileWorld } from '../src/tiles.ts';
import type { Scenario } from '../src/testkit.ts';

const centre: Point2 = [50.103930592, 14.390640123];
const entrances: Point2[] = [
  [50.1036636, 14.3903270], [50.1041475, 14.3902455],
  [50.1041029, 14.3911205], [50.1036277, 14.3909165],
];

// Campus paving about five metres from the façade, in metres east/north.
const circuit: Point2[] = [
  [-1.47, 48.83], [-13.97, 44.63], [-22.79, 37.17], [-31.08, 29.09], [-38.22, 19.85], [-44.42, 10.4],
  [-48.93, -1.47], [-45.15, -13.97], [-37.38, -23], [-29.19, -30.98], [-20.16, -38.12], [-10.4, -44.42],
  [1.26, -48.83], [13.86, -44.84], [22.89, -37.49], [31.08, -29.3], [38.12, -20.06], [44.21, -10.29],
  [48.62, 1.47], [44.73, 13.97], [37.49, 23], [29.19, 31.19], [20.06, 38.22], [10.4, 44.52],
];

export default {
  title: 'Walk around the National Technical Library and up to each recessed entrance',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (centre[0] < south || centre[0] > north || centre[1] < west || centre[1] > east) {
      t.check('Dejvice is outside this map', !(await world.landmarks).some(l => l.name === 'national-technical-library'));
      return;
    }
    await t.go([50.10363524, 14.39005962]);
    const model = await world.landmarkModels.get('national-technical-library');
    if (!t.check('custom library loaded', !!model?.getObjectByName('Národní_technická_knihovna'))) return;
    const [cx, cy] = t.toLocal(centre);
    const roof = () => world.ref + world.rooftopAt(cx, cy);
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof()) && performance.now() < deadline) await t.frames(2);
    t.check('atrium skylight at its surveyed height', Math.abs(roof() - 243.41) < 0.25, roof());

    const path = circuit.map(([x, y]): Point2 => [cx + x, cy + y]);
    const blocked = path.findIndex((p, i) => !world.walkAccess(p, path[(i + 1) % path.length], 0));
    t.check('continuous walk around all four curved corners', blocked < 0, { blocked });
    for (const [i, door] of entrances.entries()) {
      const [x, y] = t.toLocal(door);
      const distance = Math.hypot(cx - x, cy - y);
      const dx = (cx - x) / distance, dy = (cy - y) / distance;
      const along = (m: number, aside = 0): Point2 => [x + m * dx + aside * dy, y + m * dy - aside * dx];
      // The garage ramp borders the Flemingovo náměstí approach. Follow the
      // level pavement around its lip before turning towards the third door.
      const aside = i === 2 ? -2.5 : 0;
      const approach = world.walkAccess(along(-6, aside), along(-4, aside), 0)
        && world.walkAccess(along(-4, aside), along(1.7), 0);
      t.check('open approach into NTK ' + (i + 1), approach);
      const inside = along(5.5);
      t.check('closed glass doors at NTK ' + (i + 1), world.cellAt(...inside, 0, world.terrainAt(...inside)) !== 0);
    }
  },
} satisfies Scenario;
