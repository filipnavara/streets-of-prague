import { Box3, Vector3, type Group } from 'three';
import type { Scenario } from '../src/testkit.ts';
import west from '../assets/old-town-square/west/placement.json';
import north from '../assets/old-town-square/north/placement.json';
import east from '../assets/old-town-square/east/placement.json';
import south from '../assets/old-town-square/south/placement.json';

export default {
  title: 'The Orloj and houses around Old Town Square load at their mapped positions',
  async run(t) {
    await t.go('staromak');
    const { world } = window.__drive as {
      world: { ref: number; landmarkModels: Map<string, Promise<Group | null>>; rooftopAt(x: number, y: number): number };
    };
    const hall = await world.landmarkModels.get('radnice');
    t.check('the custom Town Hall loaded', !!hall?.getObjectByName('Old_Town_Hall_and_Orloj'));
    for (const site of [...north, ...east, ...south, ...west]) {
      const group = await world.landmarkModels.get(site.name);
      const [x, y] = t.toLocal([site.origin[1], site.origin[0]]);
      if (!t.check(site.name + ' loaded', !!group?.children.length) || !group) continue;
      const bounds = new Box3().setFromObject(group).expandByScalar(8);
      // The cadastral edge can be a few metres beyond the survey. A ring in
      // city coordinates instead of model coordinates would hide distant roofs.
      const offset = new Vector3();
      const cutoutMatches = site.polygons.every(poly => poly.every(ring => ring.every(([u, v]) => {
        group.localToWorld(offset.set(u, 0, -v));
        return offset.x >= bounds.min.x && offset.x <= bounds.max.x &&
          offset.z >= bounds.min.z && offset.z <= bounds.max.z;
      })));
      t.check(site.name + ' placement', cutoutMatches &&
        Math.hypot(group.position.x - x, group.position.z + y) < 0.3 &&
        Math.abs(group.position.y + world.ref - site.elevation) < 0.1);
    }
    const tower = world.rooftopAt(...t.toLocal([50.087038, 14.420668])) + world.ref;
    t.check('the clock tower rises above the council houses', tower > 244 && tower < 264, { tower });
  },
} satisfies Scenario;
