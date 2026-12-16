import { activities } from '../src/sideJobs.ts';
import type { Missions } from '../src/missions.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Campaign offers, retries, branch decisions, reputation and save compatibility',
  async run(t) {
    await t.go('ujezd');
    t.time('23:00');
    await t.wait(1);
    const { missions: m, bags } = window.__drive as { missions: Missions; bags: { worn: string | null } };
    t.clearJobs();
    for (const def of m.defs.filter(d => d.id !== 'prague-marathon' && d.once || d.encounter || activities.some(a => a.id === d.id))) {
      const { id } = def;
      const prereqs = def.after ?? [];
      if (prereqs.length || def.requiresChoice) t.check(id + ' starts locked', !t.offerJob(id));
      for (const pre of prereqs) m.progress.done[pre] = 1;
      if (def.requiresChoice) m.progress.choices = { [def.requiresChoice[0]]: def.requiresChoice[1] };
      if (!t.check(id + ' has a route', t.offerJob(id))) { t.clearJobs(); continue; }
      const plan = m.offered!.plan;
      if (!plan.steps.some(step => step.limit)) t.check(id + ' quotes no time bonus', t.job().pay === plan.pay);
      t.startJob(id);
      m.onBusted();
      t.check(id + ' can be retried', m.progress.failed === 1 && t.offerJob(id) && !bags.worn);
      t.clearJobs();
    }
    const buyers = ['pubs', 'taxis', 'couriers'];
    const followups = ['keep-the-change', 'off-the-meter', 'paper-trail'];
    for (let i = 0; i < 3; i++) {
      t.clearJobs();
      t.startJob('last-delivery');
      await t.toJob(4);
      await t.wait(.2);
      t.check('briefcase collected', !!bags.worn && t.job().step === 1, t.job());
      for (let n = 0; n < i; n++) t.pressK();
      await t.toJob(4);
      await t.wait(.2);
      const j = t.job();
      t.check('sale to ' + buyers[i], j.earned === 2200 + 300 * i && j.rep[buyers[i]] > 0 && !bags.worn, j);
      t.check('only their follow-up opens', followups.every((id, n) => t.offerJob(id) === (i === n)));
      t.clearJobs();
    }
  },
} satisfies Scenario;
