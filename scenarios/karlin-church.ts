import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The park steps at Saints Cyril and Methodius lead to all three portals',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const [west, south, east, north] = world.index.bbox_wgs84;
    const lat = 50.091604091, lon = 14.447915260;
    const sites = (await world.landmarks).filter(site => site.name === 'karlin-church');
    if (lon < west || lon > east || lat < south || lat > north) {
      t.check('the church lies outside this map', sites.length === 0);
      return;
    }
    await t.go([50.09174, 14.44783]);
    const church = await world.landmarkModels.get('karlin-church');
    if (!t.check('the city loader placed the authored church once', sites.length === 1 &&
      !!church?.getObjectByName('Kostel_svatých_Cyrila_a_Metoděje')) || !church) return;
    const c = Math.cos(church.rotation.y), s = Math.sin(church.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [church.position.x + c*u - s*v, -church.position.z + s*u + c*v];
    const roof = (u: number, v: number) => world.ref + world.rooftopAt(...point(u, v));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof(0, 25)) && performance.now() < deadline) await t.frames(2);
    for (const [label, u, v] of [['east', -12.49, 51.47], ['west', 11.81, 51.72]] as const) {
      const summit = roof(u, v);
      t.check(label + ' spire reaches the cross above the choir', summit > 262 && summit < 266, summit);
    }
    const ridge = roof(0, 25), apse = roof(-.4, 69);
    t.check('the apse ends below the nave ridge', ridge > 221 && ridge < 224 && apse > 211 && apse < 216,
      { ridge, apse });
    for (const u of [-11.1, 0, 11]) {
      const ground = (v: number) => world.terrainAt(...point(u, v));
      const tops = Array.from({ length: 8 }, (_, i) => ground(-6.14 + i*.39));
      const landing = ground(-1.5);
      t.check('the park approach rises to the portal at ' + u + ' m', tops.every((z, i) =>
        i === 0 || (z >= tops[i-1] - .015 && z <= tops[i-1] + .23)) &&
        landing - ground(-8) > .85 && Math.abs(landing + world.ref - 187.96) < .06 &&
        world.walkAccess(point(u, -8), point(u, -.8), 0), { tops, landing });
    }
  },
} satisfies Scenario;
