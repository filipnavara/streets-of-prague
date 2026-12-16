import { Mesh, Raycaster, type Scene } from 'three';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Holečkova has a continuous kerb and an open pedestrian tunnel',
  async run(t) {
    await t.onFoot();
    await t.go([50.07638, 14.39910], { heading: 324 });
    t.empty();
    const road = t.heights([50.07638, 14.39910]);
    t.check('the stair tunnel stops before the road', Number.isFinite(road[0]) && road[-1] === undefined);
    const kerb = [[50.07639, 14.399117], [50.076399, 14.399108], [50.076403, 14.39912],
      [50.076409, 14.39913], [50.076415, 14.39914]] as const;
    const heights = kerb.map(([lat, lon]) => t.heights([lat, lon])[0]);
    t.check('pavement follows the road grade', heights.every(h => Math.abs(h - road[0]) < .24), heights);
    // A thin triangle across the opening can be visible even when
    // walking succeeds. Sweep the central four metres at eye height.
    const { scene } = window.__drive as { scene: Scene };
    const meshes: Mesh[] = [];
    // The overhead view intentionally fills the mouth to hide the sky.
    // Collect the meshes after rendering the pedestrian view instead.
    t.eyes = { yaw: 0, pitch: 0 };
    try {
      await t.picture(async () => {
        await t.frames(2);
        scene.traverseVisible(o => { if (o instanceof Mesh && !('isInstancedMesh' in o)) meshes.push(o); });
      });
    } finally { t.eyes = null; }
    const [x,y] = t.toLocal([50.0764115, 14.399074]);
    const heading = 324 * Math.PI / 180;
    const dx = Math.sin(heading), dy = Math.cos(heading);
    const ray = new Raycaster();
    ray.far = 5;
    ray.ray.direction.set(dx, 0, -dy);
    const blocked: number[] = [];
    for (let i = -100; i <= 100; i++) {
      const offset = i * .02;
      ray.ray.origin.set(x + dy*offset - 1.5*dx, road[0]+1.65, -y + dx*offset + 1.5*dy);
      if (ray.intersectObjects(meshes, false).length) blocked.push(offset);
    }
    t.check('the entrance is clear at eye height', !blocked.length, blocked);
    t.stand([50.076383, 14.399107]);
    const start = t.where();
    await t.wait(3, { move: 1 });
    const end = t.where();
    t.check('walk through the opening and uphill', end.y - start.y > 6 && start.x - end.x > 4, end);
  },
} satisfies Scenario;
