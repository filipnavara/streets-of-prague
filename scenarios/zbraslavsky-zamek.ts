import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

export default {
  title: 'Through the Zbraslav sala terrena from the park into the château courtyard',
  async run(t) {
    const park: [number, number] = [49.977439887, 14.392199351]; // Five metres south of the central arch.
    await t.go(park, { heading: 339.7 });
    const { world } = window.__drive as { world: TileWorld };
    const model = await world.landmarkModels.get('zbraslavsky-zamek');
    if (!t.check('the authored château loaded', !!model?.getObjectByName('Zbraslavský_zámek')) || !model) return;
    const c = Math.cos(model.rotation.y), s = Math.sin(model.rotation.y);
    const xy = (u: number, v: number): [number, number] =>
      [model.position.x + c*u - s*v, -model.position.z + s*u + c*v];
    const roof = (u: number, v: number) => world.ref + world.rooftopAt(...xy(u, v));
    const cell = (u: number, v: number) => {
      const [x, y] = xy(u, v);
      return world.cellAt(x, y, 0, world.terrainAt(x, y));
    };
    const deadline = performance.now() + 15000;
    while (!Number.isFinite(roof(3.5, 29)) && performance.now() < deadline) await t.frames(2);
    const heights = [roof(-21, 1), roof(3.5, 29), roof(27, 1), roof(3, -39.6)];
    t.check('the two tall wing pavilions, King’s Hall and lower sala terrena have their surveyed roofs',
      heights.every((z, i) => i === 3 ? z > 209 && z < 212 : z > 221 && z < 225), heights);
    for (const [label, u, v] of [
      ['courtyard', 6, 8], ['park', 2, -54], ['west garden', -41, 5],
    ] as const) {
      t.check(`${label} is open to the sky and walkable`, !Number.isFinite(roof(u, v)) && cell(u, v) === 0);
    }
    for (const [i, x] of [-7, -2, 3.5, 9, 14].entries()) {
      let blocked: number | undefined;
      for (let v = -48; v <= -30; v += 0.25) {
        if (cell(x, v) !== 0) { blocked = v; break; }
      }
      t.check(`park and courtyard connect through arcade bay ${i + 1}`, blocked === undefined, blocked);
    }
    t.check('the arcade piers and convent wings remain solid',
      cell(0.9, -45.5) !== 0 && cell(-21, -19) !== 0 && cell(29, 14) !== 0);
    t.empty();
    t.stand(park);
    t.eyes = { yaw: 0, pitch: 0 };
    try { await t.wait(6, { move: 1, run: true }); } finally { t.eyes = null; }
    const end = t.where(), [ex, ey] = xy(3.55, -32);
    const intoCourt = -(end.x - ex)*s + (end.y - ey)*c;
    t.check('the player emerges from the centre arch into the courtyard', intoCourt > 1, { intoCourt });
  },
} satisfies Scenario;
