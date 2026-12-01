import { Raycaster, Vector3 } from 'three';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Petřín tower, open steelwork and pavilion terrace',
  async run(t) {
    await t.go([50.083506877, 14.395094403]);
    const world = (window.__drive as { world: TileWorld }).world;
    const model = await world.landmarkModels.get('petrin-tower');
    const tower = model?.getObjectByName('Petrin_lookout_tower');
    if (!t.check('the custom Petřín tower loaded', !!tower) || !tower || !model) return;
    const pos = (x: number, y: number, z = 0) => model.localToWorld(new Vector3(x, z, -y));
    const ray = new Raycaster();
    let open = 0, steel = 0;
    for (const z of [10.5, 12.35, 14, 16.25, 17.8]) {
      for (const x of [3.15, 3.8, 4.55]) {
        ray.set(pos(x, -10, z), new Vector3(0, 0, -1));
        ray.far = 20;
        if (ray.intersectObject(tower, true).length) steel++;
        else open++;
      }
    }
    t.check('the lower lattice has both steel members and clear sightlines', open > 1 && steel > 1, { open, steel });
    const heightAt = (x: number) => {
      const p = pos(x, 0);
      return world.rooftopAt(p.x, -p.z) - p.y;
    };
    const top = heightAt(0);
    t.check('the antenna rises above the 58.7 m iron pyramid', top > 58.7 && top < 67, top);
    const [upperRoof, lowerRoof, lowerDeck] = [2.85, 4.8, 6.08].map(heightAt);
    t.check('roof heights follow the upper cabin and the lower gallery terrace',
      upperRoof > 54 && upperRoof < 57 && lowerRoof > 22 && lowerRoof < 25 &&
      lowerDeck > 20 && lowerDeck < 22, { upperRoof, lowerRoof, lowerDeck });
    const cell = (x: number, y: number) => {
      const p = pos(x, y);
      return world.cellAt(p.x, -p.z, 0, world.terrainAt(p.x, -p.z));
    };
    const cells = { terrace: cell(0, -9.12), pavilion: cell(0, -6.5), foot: cell(10.27, 3.43) };
    t.check('the south terrace is walkable and the pavilion and stone foot are solid',
      cells.terrace === 0 && cells.pavilion !== 0 && cells.foot !== 0, cells);
  },
} satisfies Scenario;
