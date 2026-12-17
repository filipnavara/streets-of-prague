import type { Scenario } from '../src/testkit.ts';
import type { Missions } from '../src/missions.ts';
import type { Walker } from '../src/people.ts';
import type { TramRide } from '../src/ride.ts';

export default {
  title: 'The tram heist follows one service, then pays only after leaving it with the case',
  async run(t) {
    await t.go('ujezd');
    t.time('14:00');
    await t.wait(1);
    t.clearJobs();
    const id = 'tram-heist';
    const { ride, bags, missions, walker } = window.__drive as { ride: TramRide; missions: Missions; walker: Walker; bags: { worn: string | null } };
    t.startJob(id);
    t.jobTime(.01);
    await t.wait(.1);
    t.check('failure allows another offer', t.job().failed === 1 && t.offerJob(id));
    t.startJob(id);
    await t.toJob();
    for (let i = 0; i < 180 && !t.job().objective.startsWith('Board'); i++) await t.wait(2);
    if (!t.check('the actual service stops at the marker', t.job().objective.startsWith('Board'), t.job())) return;
    // Waiting traffic can nudge the player away from the door. Walk back
    // to the marked door once the tram stops, with collisions still active.
    const door = missions.target()!;
    for (let i = 0; i < 20 && !ride.boardable(walker.x, walker.y); i++) {
      walker.h = Math.atan2(door.y - walker.y, door.x - walker.x);
      await t.wait(.1, { move: 1, run: true });
    }
    t.press();
    await t.wait(.1);
    if (!t.check('boarding reveals the case', ride.on && !t.job().at, t.job())) return;
    t.press();
    await t.wait(.1);
    t.check('taking it keeps you aboard', ride.on && !!bags.worn && t.job().step === 1);
    t.press();
    await t.wait(.25);
    t.check('police arrive on exit', !ride.on && t.probe().stars >= 2 && !t.job().at);
    t.set({ stars: 0 });
    await t.wait(.25);
    await t.toJob(4);
    await t.wait(.25);
    t.check('the case is handed in and the job retires', !bags.worn && t.job().earned >= 1400 && !t.offerJob(id), t.job());
    t.clearJobs();
  },
} satisfies Scenario;
