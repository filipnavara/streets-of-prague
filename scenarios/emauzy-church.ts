import { onPolygons, type Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Emauzy church and the surrounding cloister',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [west, south, east, north] = world.index.bbox_wgs84;
    const [lat, lon] = [50.072314494, 14.417161818];
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('the church lies outside this map', !world.landmarkModels.has('emauzy-church'));
      return;
    }
    await t.go([50.07233, 14.41675]);
    const church = await world.landmarkModels.get('emauzy-church');
    if (!t.check('the authored church loaded', !!church?.getObjectByName('Emauzy_abbey_church')) || !church) return;
    const c = Math.cos(church.rotation.y), s = Math.sin(church.rotation.y);
    const xy = (u: number, v: number): Point2 =>
      [church.position.x + c*u - s*v, -church.position.z + s*u + c*v];
    const roof = (u: number, v: number) => world.ref + world.rooftopAt(...xy(u, v));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof(25, -0.16)) && performance.now() < deadline) await t.frames(2);
    t.check('the nave meets the surveyed ridge', Math.abs(roof(25, -0.16) - 235.4) < 0.45, roof(25, -0.16));
    // Sample inside each gold point, above the 253.26 m concrete heads.
    for (const [label, u, v] of [['north', 5.70, 2.66], ['south', 4.35, -2.66]] as const) {
      const height = roof(u, v);
      t.check(`the ${label} gilded tip rises above its shell`, height > 254.8 && height < 257.5, height);
    }
    const marks = await world.landmarks;
    const placement = marks.find(m => m.name === 'emauzy-church')!;
    const covered = onPolygons(placement.polygons);
    t.check('the church footprint stops before the cloister and courtyard',
      covered(...xy(25, 0)) && !covered(...xy(25, -18)) && !covered(...xy(25, -35)));
    // The full-city map has a separate survey GLB. Older centre maps use their tile geometry here.
    const survey = marks.find(m => m.name === 'emauzy');
    if (survey) t.check('the cloister survey loads alongside the church',
      !!survey.file && !!(await world.landmarkModels.get('emauzy')), survey.file);
  },
} satisfies Scenario;
