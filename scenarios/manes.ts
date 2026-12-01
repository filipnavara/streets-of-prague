import { Raycaster, Vector3 } from 'three';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The five channels beneath Mánes remain open beside the Šítkov water tower',
  async run(t) {
    await t.go([50.07740, 14.41422]);
    const { world } = window.__drive as { world: TileWorld };
    const model = await world.landmarkModels.get('manes');
    const exterior = model?.getObjectByName('Manes_gallery_and_Sitkov_water_tower');
    if (!t.check('the combined gallery and tower loaded', !!exterior) || !model || !exterior) return;
    model.updateWorldMatrix(true, true);
    const point = (east: number, north: number, height: number) => model.localToWorld(new Vector3(east, height, -north));
    const ray = new Raycaster();
    const flow = point(4.1, -32.4, 0).sub(point(0, 0, 0)).normalize();
    const up = new Vector3(0, 1, 0);
    for (let bay = 0; bay < 5; bay++) {
      const t0 = (bay + 0.5) / 5;
      const inlet = point(-9.2 + 32.4 * t0, 16.2 + 4.1 * t0, 2.5).addScaledVector(flow, -1.6);
      ray.set(inlet, flow);
      ray.far = 30;
      t.check(`bay ${bay + 1} is clear at boat height`, ray.intersectObject(exterior, true).length === 0);
      ray.set(inlet.clone().addScaledVector(flow, 8), up);
      const soffit = ray.intersectObject(exterior, true)[0]?.distance ?? NaN;
      t.check(`bay ${bay + 1} carries the gallery floor`, soffit > 1.8 && soffit < 2.3, { soffit });
    }
    ray.set(point(2.17, -20.84, 58), new Vector3(0, -1, 0));
    ray.far = 30;
    const roof = 58 - (ray.intersectObject(exterior, true)[0]?.distance ?? NaN);
    t.check('the water tower rises south of the gallery', roof > 45 && roof < 55, { roof });
  },
} satisfies Scenario;
