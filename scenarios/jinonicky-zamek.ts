import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Jinonice château gates, courtyard and surrounding streets',
  async run(t) {
    const street: [number, number] = [50.0530649134, 14.3569104196]; // Na Vidouli opposite the clock portal
    await t.go(street, { heading: 276 });
    const { world } = window.__drive as { world: TileWorld };
    const model = await world.landmarkModels.get('jinonicky-zamek');
    if (!t.check('Jinonický zámek loaded', !!model?.getObjectByName('Jinonický_zámek')) || !model) return;
    const project = (u: number, v: number): [number, number] => {
      const c = Math.cos(model.rotation.y), s = Math.sin(model.rotation.y);
      return [model.position.x + u * c - v * s, -model.position.z + u * s + v * c];
    };
    const cell = (u: number, v: number) => {
      const [x, y] = project(u, v);
      return world.cellAt(x, y, 0, world.terrainAt(x, y));
    };
    const tower = () => world.ref + world.rooftopAt(...project(33.35, -24.85));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(tower()) && performance.now() < deadline) await t.frames(2);
    t.check('the clock turret rises above the gate wing', tower() > 328 && tower() < 330, tower());
    t.check('the fountain has a solid basin beside open courtyard ground',
      cell(-9.27, 11.5) !== 0 && cell(-4, 10) === 0 && !Number.isFinite(world.rooftopAt(...project(-4, 10))));
    t.check('the gate shoulders are solid', cell(34, -20) !== 0 && cell(13, 26) !== 0);

    const routes: [string, [number, number][]][] = [
      ['Na Vidouli gate to the lower court', [[43, -25.72], [25, -23.90]]],
      ['vault between the two courts', [[7.95, 17.4], [9.83, 35.8]]],
      ['west and south public footpath', [[-47.61, 22.13], [-49.93, -5.15], [-49.45, -14.19],
        [-43.32, -25.20], [-42.27, -36.9], [-35.15, -51.01], [18.08, -58.84]]],
      ['Na Vidouli to the junction', [[49.09, 25.45], [42.69, -20.94], [42.62, -25.35],
        [43.82, -30.61], [46.46, -35.38], [48.44, -39.28]]],
      ['Karlštejnská alongside the château', [[53.2, -45.98], [27.16, -61.34]]],
    ];
    for (const [label, route] of routes) {
      let blocked: [number, number] | undefined;
      for (let i = 1; i < route.length && !blocked; i++) {
        const [a, b] = route[i - 1], [c, d] = route[i];
        const steps = Math.ceil(Math.hypot(c - a, d - b) / 0.45);
        for (let j = 0; j <= steps; j++) {
          const u = a + (c - a) * j / steps, v = b + (d - b) * j / steps;
          if (cell(u, v) !== 0) { blocked = [u, v]; break; }
        }
      }
      t.check(label, !blocked, blocked);
    }
    t.empty();
    t.stand(street);
    t.eyes = { yaw: 0, pitch: 0 };
    try { await t.wait(4, { move: 1, run: true }); } finally { t.eyes = null; }
    const end = t.where(), [exitX, exitY] = project(27.2, -24.1);
    t.check('the player emerges inside the lower court', end.x < exitX - 1 && Math.abs(end.y - exitY) < 3);
  },
} satisfies Scenario;
