import { apart, Picker, type Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Blocked pickups and hospital grounds resolve to the street with traffic running',
  async run(t) {
    await t.go('staromak');
    t.time('14:00');
    t.clearJobs();
    const { missions: m } = window.__drive as { missions: Missions };
    const w = m['w'], pick = new Picker(w);
    const ambulance = m.defs.find(d => d.id === 'ambulance')!;
    const cab = await t.drive('ambulance');
    const pickup = w.location('Újezd', 14.4052, 50.0808)!;
    pick.spot = () => pickup;
    const before = t.probe().money;
    let runs = 0;
    for (const name of ['Nemocnice Motol', 'Nemocnice Bulovka', 'Ústřední vojenská nemocnice']) {
      const hospital = w.hospitals().find(h => h.name === name)!;
      pick.nearest = () => hospital;
      m.start(ambulance, ambulance.plan(w, pick), false);
      await t.toJob(4);
      for (let n = 0; n < 12 && t.job().step === 0; n++) await t.wait(1);
      if (!t.check('board at the Újezd kerb', m.run?.cargo === cab && apart(cab, pickup) > 10, t.job())) return;
      await t.toJob(4);
      const distance = apart(cab, hospital);
      t.check(name + ' guides to the road and preserves the hospital coordinates',
        distance > 30 && (t.job().away ?? Infinity) <= 30, { distance, job: t.job() });
      await t.wait(1.5);
      runs++;
      const job = t.job();
      if (!t.check(name + ' admits the patient and pays', job.done.ambulance === runs &&
        job.earned > 0 && t.probe().money - before === job.earned, job)) return;
    }
  },
} satisfies Scenario;
