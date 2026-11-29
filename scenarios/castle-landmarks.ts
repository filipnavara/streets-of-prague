import type { Group } from 'three';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The castle courtyards load the custom buildings and cathedral roof',
  async run(t) {
    await t.go([50.09055, 14.40020]);
    const { world, grid } = window.__drive as {
      grid: { at(x: number, y: number): number };
      world: { ref: number; landmarkModels: Map<string, Promise<Group | null>>; rooftopAt(x: number, y: number): number; terrainAt(x: number, y: number): number };
    };
    const sites = [
      ['vit', 'St_Vitus_Cathedral'], ['royal-palace', 'Old_and_New_Royal_Palaces'],
      ['castle-steps', 'Theatine_Monastery_and_Castle_Steps'],
      ['st-george', 'St_George_Basilica'], ['convent', 'St_George_Convent'],
      ['all-saints', 'All_Saints_Church'], ['rosenberg', 'Rosenberg_Palace'],
      ['lobkowicz', 'Lobkowicz_Palace'], ['golden-lane', 'Golden_Lane'],
      ['mihulka', 'Mihulka_Powder_Tower'], ['white-tower', 'White_Tower'],
      ['black-tower', 'Black_Tower'], ['daliborka', 'Daliborka'],
      ['old-provostry', 'Old_Provostry'], ['new-provostry', 'New_Provostry'],
      ['obelisk', 'Third_Courtyard_Obelisk'], ['deanery', 'Chapter_Deanery_and_Canon_Houses'],
      ['vikarska', 'Vicars_Lane'], ['jirska', 'Jirska_Courtyard_Houses'],
      ['burgraviate', 'Supreme_Burgraves_House'], ['little-lobkowicz', 'Little_Lobkowicz_Palace'],
      ['archbishop', 'Archbishops_Palace'], ['sternberg', 'Sternberg_Palace'],
      ['schwarzenberg', 'Schwarzenberg_Palace'], ['salm', 'Salm_Palace'],
      ['martinic', 'Martinic_Palace'], ['tuscan', 'Tuscan_Palace'],
      ['summer-palace', 'Queen_Annes_Summer_Palace'], ['ball-game-hall', 'Ball_Game_Hall'],
      ['riding-school', 'Castle_Riding_School'],
    ];
    // Sample the nave ridge and the open Third Courtyard in the active map grid.
    const nave = t.toLocal([50.09087, 14.40071]);
    const until = performance.now() + 15_000;
    while (!Number.isFinite(world.rooftopAt(...nave)) && performance.now() < until) await t.frames(2);
    const summit = world.rooftopAt(...nave) + world.ref;
    t.check('the surveyed nave has its high roof', summit > 295 && summit < 316, { summit });
    const courtyard = world.rooftopAt(...t.toLocal([50.09036, 14.40042]));
    t.check('the courtyard beside the cathedral is open above', !Number.isFinite(courtyard), { courtyard });
    // The OSM roof over the south entrance used to fill the space between the columns.
    t.check('the south balcony shelters an open landing', grid.at(...t.toLocal([50.090105, 14.400757])) === 0);
    await t.go([50.08936, 14.39990]);
    const foot = world.terrainAt(...t.toLocal([50.089373416, 14.399898628])) + world.ref;
    const garden = world.terrainAt(...t.toLocal([50.089420961, 14.399919736])) + world.ref;
    t.check('the staircase runs below the garden at the wall', foot > 240 && foot < 242 && garden-foot > 4, { foot, garden });
    await t.go([50.09173, 14.40394]);
    await t.go([50.08964, 14.39661]); // palaces on Hradčanské Square
    await t.go([50.09353, 14.40398]); // Royal Garden, beside the Belvedere
    for (const [id, mesh] of sites) {
      const group = await world.landmarkModels.get(id);
      t.check(id, !!group?.getObjectByName(mesh));
    }
  },
} satisfies Scenario;
