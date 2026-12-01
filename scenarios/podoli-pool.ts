import { Mesh, Raycaster, Vector3, type Scene } from 'three';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'The Podolí stadium stands above its outdoor pools with a clear entrance from Podolská',
  async run(t) {
    const { world, scene } = window.__drive as { world: TileWorld; scene: Scene };
    const entrance: [number, number] = [50.05162089, 14.41709122];
    if (!world.available.has(world.keyAt(...t.toLocal(entrance)))) {
      t.check('this map ends before the Podolí stadium', true);
      return;
    }
    await t.go(entrance);
    const model = await world.landmarkModels.get('podoli-pool');
    const stadium = model?.getObjectByName('Podoli_swimming_stadium');
    if (!t.check('the stadium loads at Podolí', !!stadium) || !stadium || !model) return;
    const point = (x: number, y: number, z: number) => model.localToWorld(new Vector3(x, z, -y));
    const ray = new Raycaster();
    const down = new Vector3(0, -1, 0);
    const roofs = (x: number, y: number) => {
      const p = point(x, y, 35);
      ray.set(p, down); ray.far = 40;
      return ray.intersectObject(stadium, true)[0]?.point.y ?? -Infinity;
    };
    const crest = roofs(8, 26) - model.position.y, lowerStand = roofs(26, 26) - model.position.y;
    t.check('the seating descends at least eight metres toward the outdoor pools',
      crest > 18.5 && crest < 20 && lowerStand > 7 && crest - lowerStand > 8, { crest, lowerStand });
    for (const [label, y] of [['competition pool', 61], ['diving basin', 17]] as const) {
      const p = point(49, y, 0), h = roofs(49, y), gap = h - world.terrainAt(p.x, -p.z);
      t.check('the surface of the ' + label + ' is above the mapped ground at pool-deck level',
        h - model.position.y > 4.49 && h - model.position.y < 4.65 && gap > .02 && gap < 1, { gap });
    }
    const ordinary: Mesh[] = [];
    scene.traverseVisible(o => {
      if (o instanceof Mesh && !Array.isArray(o.material) && o.material.customProgramCacheKey?.() === 'buildings-procedural')
        ordinary.push(o);
    });
    const eye = point(-24, 53.3, 1.65), door = point(-14.76, 53.3, 1.65);
    ray.set(eye, door.sub(eye).normalize()); ray.far = 13;
    const entry = ray.intersectObject(stadium, true)[0]?.distance ?? Infinity;
    t.check('the mapped Podolská approach reaches the entrance glazing', entry > 6 && entry < 11, entry);
    const hits = ray.intersectObjects(ordinary, false);
    t.check('the original block does not stand across the entrance', !hits.length, hits[0]?.distance);
    const duplicates = [[8, 24], [24, 45], [-9, 64], [0, -40]].filter(([x, y]) => {
      ray.set(point(x, y, 23), down); ray.far = 25;
      return ray.intersectObjects(ordinary, false).length > 0;
    });
    t.check('the hall, stands, foyer and changing rooms replace their ordinary buildings', !duplicates.length, duplicates);
  },
} satisfies Scenario;
