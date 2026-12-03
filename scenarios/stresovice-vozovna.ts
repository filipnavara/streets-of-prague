import type { Point2 } from '../src/map/geo.ts';
import { segDist } from '../src/network.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The four Střešovice shed roofs meet the tracks at the museum',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const apron: Point2 = [50.09417, 14.38910];
    const [west, south, east, north] = world.index.bbox_wgs84;
    if (apron[1] < west || apron[1] > east || apron[0] < south || apron[0] > north) {
      t.check('the depot lies outside this map', !world.landmarkModels.has('stresovice-vozovna'));
      return;
    }
    await t.go(apron);
    const depot = await world.landmarkModels.get('stresovice-vozovna');
    if (!t.check('the authored sheds loaded', !!depot?.getObjectByName('Vozovna_Střešovice')) || !depot) return;
    const c = Math.cos(depot.rotation.y), s = Math.sin(depot.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [depot.position.x + c*u - s*v, -depot.position.z + s*u + c*v];
    const ridge = (u: number) => world.ref + world.rooftopAt(...point(u, 5));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(ridge(-33.5)) && performance.now() < deadline) await t.frames(2);
    const heights = [-33.5, -14.5, 4.9, 23.1].map(ridge);
    const survey = [279.26, 279.04, 277.81, 277.73];
    t.check('the four ridges retain their surveyed elevations',
      heights.every((z, i) => Math.abs(z - survey[i]) < 0.25), heights);

    // Bay 1 is the visitor entrance. Sample the live tram network in front of bays 2–20.
    const doors = [-37.07, -33.60, -30.08, -26.84, -21.36, -18.18, -14.63, -11.09, -7.87,
      -2.21, 1, 4.53, 7.95, 11.27, 17.09, 20.28, 23.49, 26.71, 29.92];
    const missed: number[] = [], blocked: number[] = [];
    for (const [i, u] of doors.entries()) {
      const [x, y] = point(u, -4);
      const rails = world.tileAt(x, y)?.source.t.rails ?? [];
      if (!rails.some(r => r.kind === 'tram' && r.pts.some((p, j) =>
        j > 0 && segDist(x, y, r.pts[j-1], p) < 0.45))) missed.push(i + 2);
      if (Number.isFinite(world.rooftopAt(x, y)) || world.cellAt(x, y, 0, world.terrainAt(x, y))) blocked.push(i + 2);
    }
    t.check('each rail approach lines up with its numbered door', !missed.length, missed);
    t.check('the approaches are open in front of all nineteen tracks', !blocked.length, blocked);
  },
} satisfies Scenario;
