import { Picker, type Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The Staroměstská fare pays at the Újezd kerb with traffic running',
  async run(t) {
    await t.go('staromak', { heading: 0 });
    t.time('14:00');
    t.clearJobs();
    const cab = await t.drive('taxi');
    const { missions, traffic } = window.__drive as { missions: Missions; traffic: { agents: unknown[] } };
    const w = missions['w'];
    const taxi = missions.defs.find(d => d.id === 'taxi')!;
    // Several stops share the name Újezd. This one is 26 m from the road.
    const dest = w.location('Újezd', 14.4052, 50.0808)!;
    const stops = [w.location('Staroměstská', 14.415513, 50.088469)!, dest];
    const pick = new Picker(w);
    pick.spot = () => stops.shift()!;
    missions.start(taxi, taxi.plan(w, pick), false);
    await t.toJob(6);
    for (let n = 0; n < 12 && t.job().step === 0; n++) await t.wait(1);
    if (!t.check('passenger aboard', missions.run?.cargo === cab, t.job())) return;
    const before = t.probe().money;
    await t.toJob(4);
    const distance = Math.hypot(cab.x - dest.x, cab.y - dest.y);
    t.check('road stop is within reach of the updated marker', distance > 14 && t.job().away! <= 14, { distance, job: t.job() });
    // Teleporting reloads traffic. Roll towards the stop until cars are back.
    t.push(12);
    await t.wait(.6);
    t.check('still carrying the fare in traffic', traffic.agents.length > 0 && missions.run?.cargo === cab && cab.speed > 1.2,
      { cars: traffic.agents.length, speed: cab.speed, job: t.job() });
    await t.wait(1.5, { brake: true });
    const job = t.job();
    t.check('stopping settles the fare once', job.done.taxi === 1 &&
      job.earned > 0 && t.probe().money - before === job.earned, job);
  },
} satisfies Scenario;
