import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The clock tower and both entrance staircases at St Procopius in Žižkov',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [west, south, east, north] = world.index.bbox_wgs84;
    const [lat, lon] = [50.084135089, 14.450274983];
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('the church lies outside this map', !world.landmarkModels.has('svaty-prokop'));
      return;
    }
    await t.go([50.08434, 14.45052]);
    const church = await world.landmarkModels.get('svaty-prokop');
    if (!t.check('the custom church loaded', !!church?.getObjectByName('Kostel_svatého_Prokopa')) || !church) return;
    const c = Math.cos(church.rotation.y), s = Math.sin(church.rotation.y);
    const xy = (u: number, v: number): Point2 =>
      [church.position.x + c*u - s*v, -church.position.z + s*u + c*v];
    const roof = (u: number, v: number) => world.ref + world.rooftopAt(...xy(u, v));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof(12, 0.6)) && performance.now() < deadline) await t.frames(2);
    t.check('the nave meets its surveyed ridge', Math.abs(roof(12, 0.6) - 271.11) < 0.6, roof(12, 0.6));
    t.check('the gilded cross rises above the bell tower', roof(0.05, 0.70) > 310.5, roof(0.05, 0.70));
    for (const [label, foot, landing] of [
      ['west', xy(-12.9, 0.70), xy(-4.65, 0.70)],
      ['north', xy(26.16, 23.88), xy(26.0, 16.65)],
    ] as const) {
      const street = world.ref + world.terrainAt(...foot);
      const door = world.ref + world.terrainAt(...landing);
      t.check(`the ${label} steps reach the portal threshold`, Math.abs(door - 243.64) < 0.05 && door - street > 3, { street, door });
      t.check(`the ${label} staircase is walkable from the square`, world.walkAccess(foot, landing, 0));
    }
  },
} satisfies Scenario;
