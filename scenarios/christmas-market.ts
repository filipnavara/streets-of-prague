import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'The Old Town Square\'s Christmas market has its sellers and customers, and shuts at ten',
  async run(t) {
    const date = t.probe().date;
    try {
      t.season('12-15');
      t.time('13:00');
      t.weather('clear');
      await t.go([50.08731, 14.42171], { heading: 350 });
      for (let i = 0; i < 20; i++) await t.frames();
      await t.wait(60);
      const m = t.markets()[0];
      if (!t.check('the market trades', !!m && m.stalls >= 8, m ? `${m.stalls} stalls` : 'none near')) return;
      t.check('a seller stands in each stall', m.sellers === m.stalls, `${m.sellers} of ${m.stalls}`);
      const at = m.people.filter((p) => p.at).length;
      t.check('customers stand at the counters', at >= 5, `${at} at a counter, ${m.people.length} with those on their way`);
      await t.shot('christmas-market');
      t.time('21:59');
      await t.wait(150);
      t.check('it shuts at ten', t.markets().length === 0, `${t.markets().length} trading at ${t.probe().time}`);
    } finally {
      t.season(date);
    }
  },
} satisfies Scenario;
