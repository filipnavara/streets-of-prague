import { Missions, type MissionWorld } from '../src/missions.ts';
import { findTram, tramHeist } from '../src/tramHeist.ts';
import type { Scenario } from '../src/testkit.ts';
import type { Trams, TramVehicle } from '../src/trams.ts';

// Use a copy so forcing a departure never changes the city's service.
export default {
  title: 'The tram tip survives a missed stop and a vehicle leaving service',
  async run(t) {
    await t.go('ujezd');
    t.time('14:00');
    await t.wait(1);
    const { trams, walker } = window.__drive as { trams: Trams; walker: { x: number; y: number } };
    const me = { x: walker.x, y: walker.y, h: 0 };
    let aboard: TramVehicle | null = null, carrying = false;
    const world = {
      me: () => me, car: () => null, tram: () => null, onFoot: () => !aboard, riding: () => aboard,
      inspecting: () => false, inMap: () => true, trams: () => trams.list, rng: () => .5,
      parcel: (on: boolean) => { carrying = on; }, banner() {},
      places: () => [{ x: me.x + 1500, y: me.y, name: 'Yard' }],
    } as unknown as MissionWorld;
    const service = trams.list.map(v => ({ ...v, line: { ...v.line, trams: [] as TramVehicle[] } }));
    for (const v of service) v.line.trams.push(v);
    world.trams = () => service;
    let tip = findTram(world);
    while (tip && tip.first + 1 >= tip.stops.length) {
      service.splice(service.indexOf(tip.tram), 1);
      tip = findTram(world);
    }
    if (!tip) throw new Error('No service with two stops');
    const m = new Missions(world, [tramHeist]);
    m.auto = false;
    m.start(tramHeist, undefined, false);
    const { tram, first, stops } = tip;
    const next = stops[first + 1];
    tram.halt = next.halt;
    m.update(.1);
    t.check('marker advances', m.target()?.x === next.x && m.target()?.y === next.y);
    aboard = { ...tram };
    t.check('another vehicle on the same line cannot give you the case', !m.exchange());
    aboard = null;
    tram.line.trams.length = 0;
    m.update(.1);
    t.check('the last platform is still marked for a minute', m.target()?.x === next.x && m.run?.left === 60);
    Object.assign(me, next);
    t.check('the case can be recovered on foot', m.exchange() && carrying);
    m.giveUp();
    t.check('giving up removes it', !carrying);
  },
} satisfies Scenario;
