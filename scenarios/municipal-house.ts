import { Mesh, Raycaster, Vector3 } from 'three';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Walk through the Powder Gate and beneath the Municipal House entrance canopy',
  async run(t) {
    const { world, walker, grid } = window.__drive as {
      world: TileWorld; walker: Walker; grid: { at(x: number, y: number): number };
    };
    const celetna: [number, number] = [50.087281876, 14.427559520];
    await t.go(celetna);
    const model = await world.landmarkModels.get('obecni');
    const exterior = model?.getObjectByName('Municipal_House_and_Powder_Gate');
    if (!t.check('the custom gate and hall loaded', !!exterior) || !model || !exterior) return;
    const panes = exterior.children.filter(
      mesh => mesh instanceof Mesh && mesh.material.transparent && !mesh.material.depthWrite);
    t.check('the canopy has a separate translucent pane mesh', panes.length === 1);
    const pos = (east: number, north: number) => model.localToWorld(new Vector3(east, 0, -north));
    const distanceTo = (east: number, north: number) => {
      const p = pos(east, north);
      return Math.hypot(walker.x - p.x, walker.y + p.z);
    };
    const overhead = (x: number, y: number) => {
      const eye = new Vector3(x, world.terrainAt(x, y) + 1.65, -y);
      return new Raycaster(eye, new Vector3(0, 1, 0), 0, 18).intersectObject(model, true)[0]?.distance ?? Infinity;
    };
    const northPier = pos(0, 5.5);
    t.check('the stone pier beside the passage is solid', grid.at(northPier.x, -northPier.z) === 255);
    t.stand(celetna); t.empty(); t.eyes = { yaw: 0, pitch: 0 };
    try {
      walker.h = model.rotation.y - 17.4 * Math.PI / 180;
      await t.wait(4.3, { move: 1 });
      t.check('walked into the middle of the gateway from Celetná', distanceTo(0, -.3) < 1.5);
      const vault = overhead(walker.x, walker.y);
      t.check('the walker passes beneath the stone vault', vault > 4 && vault < 9, { vault });
      await t.wait(3.0, { move: 1 });
      t.check('emerged on the east side of the tower', distanceTo(10, -3.4) < 1.5);

      const link = pos(5, 9.7);
      const gallery = overhead(link.x, -link.z);
      t.check('the connecting gallery spans an open pavement', grid.at(link.x, -link.z) === 0 && gallery > 2 && gallery < 14, { gallery });

      const square: [number, number] = [50.087546465, 14.428403293];
      t.stand(square);
      walker.h = model.rotation.y + Math.atan2(.449, -.894);
      await t.wait(2.55, { move: 1 });
      t.check('approached the entrance between its supports', distanceTo(38.1, 37.6) < 1.4);
      const canopy = overhead(walker.x, walker.y);
      t.check('the entrance canopy is overhead', canopy > 1.3 && canopy < 9, { canopy });
    } finally { t.eyes = null; }
  },
} satisfies Scenario;
