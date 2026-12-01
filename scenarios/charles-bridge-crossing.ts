import type { Point2 } from '../src/map/geo.ts';
import type { Walker } from '../src/people.ts';
import type { Scenario } from '../src/testkit.ts';
import type { TileWorld } from '../src/tiles.ts';

// Vertices of the mapped walk from Křižovnické náměstí through Karlův most
// and onto Mostecká. Geographic coordinates cover both local projections.
const route: Point2[] = [
  // Start and finish on the square, beyond the eastern tip of the deck mask.
  [50.08608319, 14.41423224], [50.08614136, 14.41383088], [50.08618663, 14.41353489],
  [50.08637040, 14.41236739], [50.08666713, 14.40980414],
  [50.08675801, 14.40920376], [50.08684032, 14.40875625],
  [50.08703616, 14.40773766], [50.08710281, 14.40743129],
  [50.08717387, 14.40714503], [50.08722572, 14.40691832],
  [50.08723014, 14.40678054], [50.08724609, 14.40666846],
];

export default {
  title: 'Walk continuously from Křižovnické náměstí across Charles Bridge to Mostecká',
  async run(t) {
    const { world, walker } = window.__drive as { world: TileWorld; walker: Walker };
    const wasPaused = t.paused, previousEyes = t.eyes;
    await t.onFoot();
    await t.go(route[0]);
    const east = await world.landmarkModels.get('mostecka');
    if (!t.check('the custom Old Town gateway is visible from the starting square',
      !!east?.getObjectByName('Old_Town_Bridge_Tower'))) return;
    try {
      t.paused = true;
      t.eyes = { yaw: 0, pitch: 0 };
      t.stand(route[0]);
      await t.settled();
      const [x1, y1] = t.toLocal(route[1]);
      walker.h = Math.atan2(y1 - walker.y, x1 - walker.x);
      await t.wait(.15, { move: 1 }); // establish the walker’s footing after initial placement
      for (const westbound of [true, false]) {
        const path = westbound ? route : [...route].reverse();
        const direction = westbound ? 'To Mostecká' : 'To Křižovnické náměstí';
        let walked = 0, onDeck = 0, samples = 0, missingDeck = 0, worstStep = 0, worstAt = '';
        let highest = -Infinity, lowest = Infinity;
        for (let i = 1; i < path.length; i++) {
          const [tx, ty] = t.toLocal(path[i]);
          let stalled = 0, elapsed = 0;
          while (Math.hypot(tx - walker.x, ty - walker.y) > 0.75 && elapsed < 125 && stalled < 3) {
            const x = walker.x, y = walker.y, h = walker.gz ?? world.terrainAt(x, y);
            const dt = Math.min(.60, Math.hypot(tx - x, ty - y) / 2.7);
            walker.h = Math.atan2(ty - y, tx - x);
            await t.wait(dt, { move: 1 });
            elapsed += dt;
            const distance = Math.hypot(walker.x - x, walker.y - y);
            walked += distance;
            stalled = distance < .05 ? stalled + dt : 0;
            const z = walker.gz ?? world.terrainAt(walker.x, walker.y);
            const jump = Math.abs(z - h);
            if (jump > worstStep) {
              worstStep = jump;
              worstAt = JSON.stringify({ leg: i, point: t.where(), from: h, to: z, level: walker.level });
            }
            // These vertices span the river and Kampa. Both mapped bank joins
            // themselves are tested by the height-change check across every step.
            const leg = westbound ? i : route.length - i;
            if (leg >= 3 && leg <= 9 && distance > .05) {
              const deck = world.lowestBridge(walker.x, walker.y);
              samples++;
              if (!deck || walker.level !== deck.level || Math.abs(z - deck.h) > .25) missingDeck++;
              else { onDeck += distance; highest = Math.max(highest, z); lowest = Math.min(lowest, z); }
            }
          }
          const remaining = Math.hypot(tx - walker.x, ty - walker.y);
          if (remaining > .75) {
            t.check(direction + ': the pedestrian can reach the next mapped bend', false,
              { leg: i, remaining, point: t.where(), level: walker.level, walked });
            return;
          }
        }
        t.check(direction + ': crossed the river on its physical deck', onDeck > 450 && samples > 200 && missingDeck === 0,
          { metres: Math.round(onDeck), samples, missingDeck, lowest, highest });
        t.check(direction + ': both bank joins preserve the walker’s elevation', worstStep < .65, { worstStep, worstAt });
        const id = westbound ? 'lesser-town-bridge-towers' : 'mostecka';
        const node = westbound ? 'Lesser_Town_Bridge_Towers' : 'Old_Town_Bridge_Tower';
        const gateway = await world.landmarkModels.get(id);
        t.check(direction + ': walked out through the gateway onto the opposite bank',
          !!gateway?.getObjectByName(node) && walked > 550 && walker.level === 0,
          { metres: walked, endpoint: t.where(), level: walker.level });
      }
    } finally { t.eyes = previousEyes; t.paused = wasPaused; }
  },
} satisfies Scenario;
