import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The Congress Centre keeps its terrace, covered footway and hotel approach open',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [lon, lat] = [14.428590585, 50.062071498];
    const [west, south, east, north] = world.index.bbox_wgs84;
    const sites = (await world.landmarks).filter(site => site.name === 'congress-centre');
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('the Congress Centre is outside this map', sites.length === 0);
      return;
    }
    await t.go([50.06290, 14.42830]);
    const model = await world.landmarkModels.get('congress-centre');
    if (!t.check('one custom Congress Centre loads in Nusle',
      sites.length === 1 && !!model?.getObjectByName('Kongresové_centrum_Praha')) || !model) return;

    const c = Math.cos(model.rotation.y), s = Math.sin(model.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [model.position.x + c * u - s * v, -model.position.z + s * u + c * v];
    const height = (u: number, v: number) => world.ref + world.rooftopAt(...point(u, v));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(height(25, 16)) && performance.now() < deadline) await t.frames(2);
    // The solar racks stand up to 45 cm above the two surveyed roof decks.
    for (const [label, u, v, deck] of [
      ['congress hall', 25, 16, 280.43], ['lower hall', -26, -21, 274.83],
    ] as const) {
      const actual = height(u, v);
      t.check(label + ' roof is at its surveyed height', actual >= deck - .1 && actual < deck + .55, actual);
    }
    const walk = (points: Point2[]) => points.slice(1).every((p, i) =>
      world.walkAccess(point(...points[i]), point(...p), 0));
    t.check('the southeast footway runs the length of the colonnade',
      walk([[-2.65,-62.28], [83.95,-3.66], [89.45,-.62]]));
    t.check('the north terrace approach stays open',
      walk([[67.6,77.2], [10.9,69.5], [-27.3,48.5], [-37.8,51.5]]));
    const linkHeight = height(-82.73, -35.45);
    t.check('the enclosed hotel link spans the west approach', Math.abs(linkHeight - 259.2) < .1, linkHeight);
    t.check('the west approach passes beneath the hotel link',
      walk([[-100, -18.4], [-87,-31.2], [-76,-42.1]]));
    const inside = point(0, 0);
    t.check('the foyer walls enclose the building', world.cellAt(...inside, 0, world.terrainAt(...inside)) !== 0);
  },
} satisfies Scenario;
