import type { Group } from 'three';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The castle courtyards load the custom buildings and cathedral roof',
  async run(t) {
    await t.go([50.09055, 14.40020]);
    const { world } = window.__drive as {
      world: { ref: number; landmarkModels: Map<string, Promise<Group | null>>; rooftopAt(x: number, y: number): number };
    };
    const sites = [
      ['vit', 'St_Vitus_Cathedral'], ['royal-palace', 'Old_and_New_Royal_Palaces'],
      ['st-george', 'St_George_Basilica'], ['convent', 'St_George_Convent'],
      ['all-saints', 'All_Saints_Church'], ['rosenberg', 'Rosenberg_Palace'],
      ['lobkowicz', 'Lobkowicz_Palace'], ['golden-lane', 'Golden_Lane'],
      ['mihulka', 'Mihulka_Powder_Tower'], ['white-tower', 'White_Tower'],
      ['black-tower', 'Black_Tower'], ['daliborka', 'Daliborka'],
    ];
    // Sample the nave ridge and the open Third Courtyard in the active map grid.
    const nave = t.toLocal([50.09087, 14.40071]);
    const until = performance.now() + 15_000;
    while (!Number.isFinite(world.rooftopAt(...nave)) && performance.now() < until) await t.frames(2);
    const summit = world.rooftopAt(...nave) + world.ref;
    t.check('the surveyed nave has its high roof', summit > 295 && summit < 316, { summit });
    const courtyard = world.rooftopAt(...t.toLocal([50.09036, 14.40042]));
    t.check('the courtyard beside the cathedral is open above', !Number.isFinite(courtyard), { courtyard });
    await t.go([50.09173, 14.40394]);
    for (const [id, mesh] of sites) {
      const group = await world.landmarkModels.get(id);
      t.check(id, !!group?.getObjectByName(mesh));
    }
  },
} satisfies Scenario;
