import type { Walker } from '../src/people.ts';
import { HOSPITALS } from '../src/recovery.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Recover outside each hospital and cross the Motol footbridge',
  async run(t) {
    const { world, walker } = window.__drive as { world: TileWorld; walker: Walker };
    await t.onFoot();
    for (const site of HOSPITALS) {
      const [x, y] = t.toLocal([site.lat, site.lon]);
      const angle = (90 - site.heading) * Math.PI / 180;
      const dx = Math.cos(angle), dy = Math.sin(angle);
      // Start away from the door. A teleport onto the door itself could hide a failed recovery.
      await t.go([site.lat + dy * .00012, site.lon + dx * .00018]);
      t.empty();
      const ground = world.landingAt(walker.x, walker.y, Infinity).h;
      walker.jumpFromHelicopter({ x: walker.x, y: walker.y, h: 0, z: ground + 32, vz: 0, vx: 0, vy: 0 });
      await t.wait(7);
      await t.settled();
      const distance = Math.hypot(walker.x - x, walker.y - y);
      t.check(site.name, distance < .5 && t.where().mode === 'foot' && Math.cos(walker.h - angle) > .999
        && t.probe().health === 100, `${distance.toFixed(2)} m from exit, facing ${t.where().heading}°`);
      if (site.id === 'motol') {
        let crossed = false, lowest = Infinity;
        for (let i = 0; i < 25; i++) {
          await t.wait(.45, { move: 1 });
          crossed ||= walker.level === 1;
          lowest = Math.min(lowest, (walker.gz ?? 0) + world.ref);
          if ((walker.x - x) * dx + (walker.y - y) * dy > 34) break;
        }
        t.check('the adult entrance terrace connects to the far bank above parking',
          crossed && lowest > 307 && walker.level === 0 && (walker.x - x) * dx + (walker.y - y) * dy > 33);
      }
    }
  },
} satisfies Scenario;
