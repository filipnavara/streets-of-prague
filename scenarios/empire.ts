import { properties, type Empire } from '../src/empire.ts';
import type { Missions } from '../src/missions.ts';
import type { SaveData } from '../src/save.ts';
import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Real purchases, control changes, income, automatic save data and district services',
  async run(t) {
    await t.go('staromak');
    const g = window.__drive as { empire: Empire; capture(): SaveData; resume(s: SaveData): Promise<void>; missions: Missions };
    const { empire } = g;
    const original = g.capture();
    const box = document.querySelector<HTMLDialogElement>('#portfolio')!;
    const press = (selector: string) => {
      const button = document.querySelector<HTMLElement>(selector);
      if (!button) throw new Error('Missing control ' + selector);
      button.click();
    };
    try {
      empire.restore();
      t.clearJobs();
      t.set({ money: 10000, stars: 0 });
      const garage = properties[1], name = empire.district(garage);
      if (!name) throw new Error('Needs the central districts');
      t.check('the studio needs four businesses', !empire.invest(properties[6]));
      press('#money');
      press('button[data-site=garage]');
      press('[data-action=buy]');
      t.check('the first click only quotes the deed', box.open && t.probe().money === 10000);
      press('[data-action=buy]');
      t.check('the purchase is charged once', t.probe().money === 4500 && empire.level(garage) === 1);
      press('[data-action=buy]');
      press('[data-action=buy]');
      t.check('an upgrade costs less than the first purchase', t.probe().money === 1200 && empire.level(garage) === 2);
      t.check('you cannot overdraw', !empire.invest(garage));
      press('[data-action=go]');
      t.check('the garage sends a destination to satnav', !!t.nav().to);
      const base = empire.income;
      const defence = g.missions.defs.find(d => d.id === 'business-defence')!;
      g.missions.onDone!(defence, 0);
      t.check('winning the district boosts income', empire.control(name).owner === 'player' && empire.income === Math.round(base * 1.5));
      empire.tick(299);
      const save = t.upgradeSave(JSON.parse(JSON.stringify(g.capture())));
      if (!save) throw new Error('Portfolio failed to load');
      t.check('reject impossible property levels', !t.upgradeSave({ ...save, empire: { ...save.empire, sites: { garage: 5 } } }));
      t.check('old saves still open', !!t.upgradeSave({ ...save, empire: undefined }));
      empire.restore();
      await g.resume(save);
      t.check('deed and territory restored', empire.level(garage) === 2 && empire.control(name).owner === 'player');
      const balance = t.probe().money;
      await t.wait(1.1);
      t.check('the saved clock pays exactly once', t.probe().money === balance + empire.income && empire.data.earned === empire.income, empire.data);
      for (let i = 0; i < 7; i++) g.missions.onFail!(defence);
      t.check('rivals can take control back', empire.control(name).owner === 'patra' && empire.income < Math.round(base * 1.5));
      await t.go([garage.lat, garage.lon]);
      const car = await t.drive('sedan');
      car.damage = 32;
      press('#money');
      press('button[data-site=garage]');
      press('[data-action=use]');
      t.check('garage repairs the stopped car', car.damage === 0);
      await t.shot('empire-garage');
    } finally {
      box.close();
      t.navTo();
      await g.resume(original);
    }
  },
} satisfies Scenario;
