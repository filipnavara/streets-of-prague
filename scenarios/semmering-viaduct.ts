import type { Group } from 'three';
import type { Scenario } from '../src/testkit.ts';

// The Pražský Semmering's lower viaduct in Hlubočepy (assets/semmering-viaduct): stone
// arches and a steel span under the map's deck. The model was fitted to the deck as the
// map of 4 December 2026 has it; if the deck moves, the stone no longer meets it.
const ORIGIN = [-4938.3946, -2360.0015], TURN = 1.6116 * Math.PI / 180; // the frame, praha
const DECK: [number, number][] = [[-60, 227.15], [-22, 226.6], [12, 226.01], [36, 225.96]]; // u, m a.s.l.
export default {
  title: 'The Semmering\'s lower viaduct stands on stone arches under its deck, and its piers are in the way',
  async run(t) {
    await t.go([50.03842, 14.3966], { heading: 90 });
    for (let i = 0; i < 40; i++) await t.frames();
    const drive = window.__drive as { world: { landmarkModels: Map<string, Promise<Group | null>> }; walker: { x: number; y: number };
      teleport(x: number, y: number): void };
    let model: Group | null | undefined;
    for (let i = 0; i < 300 && !model?.parent; i++) { // (added with its tile, once the tile is built)
      model = await drive.world.landmarkModels.get('semmering-viaduct');
      if (!model?.parent) await t.frames();
    }
    t.check('the viaduct is loaded and drawn', !!model?.parent && !!model.getObjectByName('Pražský_Semmering_lower_viaduct'));
    const c = Math.cos(TURN), s = Math.sin(TURN);
    const at = (u: number, v: number): [number, number] => [ORIGIN[0] + u * c - v * s, ORIGIN[1] + u * s + v * c];
    // (Near enough here: a metre north or east as a fraction of a degree.)
    const ll = (u: number, v: number): [number, number] => [50.038412219 + (u * s + v * c) / 111320, 14.396665181 + (u * c - v * s) / 71540];
    const v = (x: number, y: number) => -(x - ORIGIN[0]) * s + (y - ORIGIN[1]) * c;
    const off = DECK.map(([u, h]) => {
      const deck = t.heights(ll(u, -1.6))[2];
      return deck === undefined ? NaN : +(deck + 180 - h).toFixed(2);
    });
    t.check('the map\'s deck is where the stone meets it (within 0.3 m)', off.every(d => Math.abs(d) < 0.3), { off });
    // From 12 m south, north into the pier between the first two eastern arches (u 2.8–5.8).
    drive.teleport(...at(4.3, -12));
    for (let i = 0; i < 20; i++) await t.frames();
    await t.wait(6, { move: 1, aim: { h: Math.PI / 2 + TURN, mag: 1 } });
    const w = drive.walker, stop = v(w.x, w.y);
    t.check('walking into a pier, you stop at its foot', stop < -5.5 && stop > -8, { v: +stop.toFixed(1) });
  },
} satisfies Scenario;
