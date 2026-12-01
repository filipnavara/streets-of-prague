import type { Group } from 'three';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The tower, exhibition palace and waterworks load at their surveyed locations',
  async run(t) {
    const { world } = window.__drive as {
      world: { ref: number; landmarkModels: Map<string, Promise<Group | null>>; rooftopAt(x: number, y: number): number };
    };
    const sites = [
      { id: 'zizkov', mesh: 'Žižkov_Television_Tower', at: [50.081035, 14.451140], offset: [-5.62, -1.89], top: 475.4 },
      { id: 'prumyslovy-palac', mesh: 'Průmyslový_palác', at: [50.106573, 14.429849], offset: [12.6, -29], top: 240 },
      { id: 'podolska-vodarna', mesh: 'Podolská_vodárna', at: [50.056498, 14.419838], offset: [-4.1, -26.1], top: 237.2 },
    ] as const;
    for (const site of sites) {
      const where: [number, number] = [...site.at];
      await t.go(where);
      const model = await world.landmarkModels.get(site.id);
      t.check(site.id, !!model?.getObjectByName(site.mesh));
      const [x, y] = t.toLocal(where);
      const summit = () => world.ref + world.rooftopAt(x + site.offset[0], y + site.offset[1]);
      const until = performance.now() + 15_000;
      while (!Number.isFinite(summit()) && performance.now() < until) await t.frames(2);
      t.check(site.id + ' rooftop', Math.abs(summit() - site.top) < 2, { elevation: summit() });
    }
  },
} satisfies Scenario;
