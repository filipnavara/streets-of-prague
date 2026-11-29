import type { Scenario } from '../src/testkit.ts';
import type { Police } from '../src/police.ts';

export default {
  title: 'Police console logging explains witnessed crimes, reports and dispatch, and can be switched off',
  async run(t) {
    await t.go('karlak');
    t.empty();
    const g = window.__drive as { police: Police; walker: { x: number; y: number } };
    const P = g.police, w = g.walker;
    const checkbox = document.getElementById('dev-police-log') as HTMLInputElement | null;
    if (!t.check('the developer panel has a police log switch', !!checkbox)) return;
    const checked = checkbox!.checked, saved = localStorage.getItem('dev-police-log');
    const info = console.info, sees = P.sees, onlookers = P.onlookers, spawn = P.spawn, spawnT = P.spawnT;
    const entries: { message: string; details: Record<string, unknown> }[] = [];
    const toggle = (on: boolean) => { checkbox!.checked = on; checkbox!.dispatchEvent(new Event('change')); };
    console.info = (message, details) => { entries.push({ message: String(message), details: details ?? {} }); };
    try {
      toggle(true);
      P.spawnT = Infinity;
      P.spawn = () => false;
      P.dispatch(w.x + 5, w.y, 0);
      P.heat = 0;
      P.crime('wreck', w.x, w.y);
      const seen = entries.find((e) => e.message.includes('Crime witnessed by police'));
      t.check('a witnessed crash gives a star and logs the response', !!seen && seen.details.starsAfter === 1 && String(seen.details.reaction).includes('wanted'), seen);
      t.check('the record includes the nearby police observer and sight decision', Array.isArray(seen?.details.sight) && seen.details.sight.some((e) => e.visible && e.distanceM < 8), seen?.details.sight);
      P.reset();
      P.sees = () => false;
      P.onlookers = () => [[w.x, w.y]];
      P.crime('carjack', w.x, w.y);
      const report = P.reports[0];
      if (!t.check('a witness report is queued and logged', !!report && entries.some((e) => e.message.includes('Witness report queued')))) return;
      report.t = 0;
      P.sendT = null;
      await t.wait(0.05);
      t.check('the incoming report and dispatch delay are logged', entries.some((e) => e.message.includes('Witness report received')) && entries.some((e) => e.message.includes('Police dispatch scheduled')));
      P.onlookers = () => [];
      P.cool.wreck = 0;
      P.crime('wreck', w.x, w.y);
      t.check('a crime with no witnesses is explained', entries.some((e) => e.message.includes('Crime unreported: no witnesses')));
      toggle(false);
      const count = entries.length;
      P.crime('wreck', w.x, w.y);
      t.check('turning the switch off silences police records', entries.length === count);
    } finally {
      P.sees = sees; P.onlookers = onlookers; P.spawn = spawn; P.spawnT = spawnT;
      toggle(checked);
      if (saved === null) localStorage.removeItem('dev-police-log'); else localStorage.setItem('dev-police-log', saved);
      console.info = info;
      t.set({ stars: 0 });
    }
  },
} satisfies Scenario;
