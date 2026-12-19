import { Mesh, Raycaster, Vector3, type Scene } from 'three';
import type { TileWorld } from '../src/tiles.ts';
import type { Point2 } from '../src/map/geo.ts';
import type { Scenario } from '../src/testkit.ts';

// Keep the steering line on the curved, one-way road over the footpath.
const bend: Point2[] = [
  [50.078427, 14.386379], [50.078437, 14.386628], [50.078439, 14.386685],
  [50.078431, 14.38674], [50.078415, 14.38679], [50.078396, 14.386824],
  [50.078373, 14.386852], [50.078346, 14.386876], [50.078324, 14.386888],
  [50.078299, 14.386894], [50.078281, 14.386892], [50.078263, 14.386885],
  [50.078239, 14.386872], [50.078218, 14.386852], [50.078198, 14.386827],
  [50.078178, 14.38679], [50.078164, 14.386747], [50.078155, 14.3867],
  [50.07813, 14.386395],
];

export default {
  title: 'The stadium walkway, both Zátopkova gates and the Motoristická bridge over the footpath',
  async run(t) {
    await t.onFoot();
    // The first crossing has no collision wall even when IPR renders
    // shopfronts through the street. Probe the actual rendered surfaces.
    await t.go([50.08058, 14.385213], { heading: 178 });
    t.empty();
    t.weather('clear');
    const { scene, world } = window.__drive as { scene: Scene; world: TileWorld };
    const [gx, gy] = t.toLocal([50.080446, 14.385219]);
    const floorZ = world.heightAt(gx, gy);
    const buildings: Mesh[] = [];
    scene.traverseVisible(o => {
      if (o instanceof Mesh && o.geometry.attributes.facade) buildings.push(o);
    });
    const ray = new Raycaster();
    const hit = (x: number, height: number, side: number) => {
      ray.set(new Vector3(gx + x, floorZ + height, -gy - side * 6), new Vector3(0, 0, side));
      ray.far = 12;
      return ray.intersectObjects(buildings, false).length > 0;
    };
    for (const side of [-1, 1]) {
      t.check('stadium walkway remains overhead', hit(0, 6, side));
      t.check('first gate clear across both lanes', [-2, 0, 2].every(x => !hit(x, 1.5, side) && !hit(x, 3.8, side)));
    }
    t.check('no duplicate deck on the asphalt', t.heights([50.080446, 14.385219])[1] === undefined);
    const coupe = t.car('coupe', { ahead: 0, at: [50.08058, 14.385213], heading: 178 });
    await t.enter(coupe);
    await t.wait(2.1, { move: 1 });
    t.check('drive under the stadium walkway', coupe.y < gy - 6 && coupe.damage === 0);
    await t.onFoot();

    await t.go([50.079108, 14.385452]);
    t.empty();
    t.weather('clear');
    const [x, y] = t.toLocal([50.079108, 14.385452]);
    for (const sign of [-1, 1]) {
      const h = Math.atan2(-6.9, sign * 9);
      const car = t.car('coupe', {
        ahead: 0, at: [50.079135, 14.385452 - sign * .000055], heading: 90 - h * 180 / Math.PI,
      });
      await t.enter(car);
      await t.wait(1.8, { move: 1 });
      const dx = car.x - x, south = y - car.y;
      t.check(sign < 0 ? 'west gate' : 'east gate', sign * dx > 11 && south > 8 && car.damage === 0,
        { dx, south, damage: car.damage });
      await t.onFoot();
    }
    await t.go(bend[0], { heading: 90 });
    t.empty();
    const crossing = t.heights([50.078288, 14.38689]);
    t.check('footpath clears the road deck', crossing[1] - crossing[0] > 3.5);
    const floor = Array.from({ length: 17 }, (_, i) =>
      t.heights([50.078288 + (i - 8) * .0000024, 14.38689 + (i - 8) * .000014])[0]);
    t.check('no road-height ridge across the path', Math.max(...floor) - Math.min(...floor) < .75);
    await t.drive('coupe');
    try {
      t.eyes = { yaw: 0, pitch: 0 };
      await t.frames(4);
      const ride = await t.follow(bend, 22);
      t.check('downhill turn stays on the deck', ride.arrived && ride.kink < .3 && ride.lift !== null && ride.lift < .3, ride);
    } finally {
      t.eyes = null;
      await t.onFoot();
    }
  },
} satisfies Scenario;
