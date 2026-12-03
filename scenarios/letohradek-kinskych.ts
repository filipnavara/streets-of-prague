import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Both porticos of Letohrádek Kinských open onto the garden walks',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    await t.go([50.07705, 14.39907]);
    const villa = await world.landmarkModels.get('letohradek-kinskych');
    if (!t.check('the custom villa loaded', !!villa?.getObjectByName('Letohrádek_Kinských')) || !villa) return;
    const c = Math.cos(villa.rotation.y), s = Math.sin(villa.rotation.y);
    const point = (u: number, v: number): Point2 =>
      [villa.position.x + c*u - s*v, -villa.position.z + s*u + c*v];
    const roof = () => world.ref + world.rooftopAt(...point(7, 12.96));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof()) && performance.now() < deadline) await t.frames(2);
    t.check('the main roof follows the surveyed ridge', Math.abs(roof() - 236.92) < 0.35, roof());
    const height = (v: number) => world.ref + world.terrainAt(...point(0, v));
    const walk = (a: number, b: number) => world.walkAccess(point(0, a), point(0, b), 0);
    t.check('the lower path reaches the doors between the Doric columns', walk(-8, -0.75));
    t.check('the uphill path reaches the doors between the Ionic columns', walk(37, 29.8));
    t.check('the two landings follow the different garden levels',
      Math.abs(height(-1.7) - 222.556) < 0.09 && Math.abs(height(31) - 225.936) < 0.09,
      { garden: height(-1.7), uphill: height(31) });
    t.check('the walls behind both porches stop the player', !walk(-1, 2) && !walk(31, 26));
    const blocked = (u: number, v: number) => {
      const [x,y] = point(u,v);
      return world.cellAt(x,y,0,world.terrainAt(x,y)) !== 0;
    };
    t.check('the garden basin has a clear route around its rim', blocked(-0.49,-19.1)
      && world.walkAccess(point(6,-25),point(6,-9),0));
  },
} satisfies Scenario;
