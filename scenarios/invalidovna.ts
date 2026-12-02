import type { TileWorld } from '../src/tiles.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Walk from the Invalidovna park through the vaulted entrance to the courtyard',
  async run(t) {
    const { world } = window.__drive as { world: TileWorld };
    const start: [number, number] = [50.09554970, 14.46142332]; // 12 m in front of the arch
    await t.go(start, { heading: 162 });
    const model = await world.landmarkModels.get('invalidovna');
    if (!t.check('the custom quadrangle loaded', !!model?.getObjectByName('Invalidovna')) || !model) return;
    const c = Math.cos(model.rotation.y), s = Math.sin(model.rotation.y);
    const project = (u: number, v: number) => {
      return [model.position.x + c*u - s*v, -model.position.z + s*u + c*v] as const;
    };
    const solid = (u: number, v: number) => {
      const [x, y] = project(u, v);
      return world.cellAt(x, y, 0, world.terrainAt(x, y));
    };
    const h = (u: number, v: number) => world.ref + world.rooftopAt(...project(u, v));
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(h(-34.3, -15)) && performance.now() < deadline) await t.frames(2);
    t.check('the west wing reaches its surveyed ridge', Math.abs(h(-34.3, -15) - 206.2) < 1, { roof: h(-34.3, -15) });
    t.check('the fountain basin is solid and the garden paths are open',
      !!solid(8.3, 1.65) && !solid(8.3, 6) && !solid(2, 1.65) && !Number.isFinite(h(2, 1.65)));
    for (const [label, u, v] of [
      ['park approach', 8.45, 70], ['under the vault', 8.45, 49], ['courtyard exit', 8.45, 32],
      ['west path', -51, 15], ['east path', 66, -8],
    ] as const) {
      t.check(label + ' is open', solid(u, v) === 0, { cell: solid(u, v) });
    }
    t.check('the portal shoulders stop the player', !!solid(5.5, 49) && !!solid(11.4, 49));
    t.stand(start);
    t.eyes = { yaw: 0, pitch: 0 };
    try { await t.wait(10, { move: 1, run: true }); } finally { t.eyes = null; }
    const [ex, ey] = project(8.45, 38.8), position = t.where();
    const intoCourt = (position.x-ex)*s - (position.y-ey)*c;
    t.check('the player emerges inside the courtyard', intoCourt > 3, { metresPastExit: intoCourt });
  },
} satisfies Scenario;
