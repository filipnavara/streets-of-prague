import type { Scenario } from '../src/testkit.ts';

type Test = Parameters<Scenario['run']>[0];
type State = ReturnType<Test['metroState']>;

// Until the last ride has come up at its station (its arrival closes the screen).
async function settle(t: Test) {
  // Arrival loads the destination asynchronously. Wait for that move before
  // opening another trip, whose screen the previous arrival would otherwise close.
  await t.settled();
  for (let k = 0; k < 400 && t.metroState().phase; k++) await t.frames(3);
  if (t.metroState().phase) throw new Error('The previous transit trip has not finished arriving');
}

// Rides a trip to its end in the live game, sampling how it stands every few frames.
async function ride(t: Test, from: string, to: string, shoot?: (s: State) => string | null) {
  await settle(t);
  const plan = t.metroRide(from, to);
  const samples: State[] = [];
  const shots = new Set<string>();
  for (let k = 0; k < 4000; k++) {
    await t.frames(3);
    const s = t.metroState();
    if (s.phase !== 'ride') break;
    samples.push(s);
    const name = shoot?.(s);
    if (name && !shots.has(name)) { shots.add(name); await t.shot(name); }
  }
  await settle(t);
  return { plan, samples };
}

export default {
  title: 'Trains on the inner ring: over the Vltava on its bridge, through the Vinohrady tunnel, mixed with the metro',
  async run(t) {
    await t.go([50.0831, 14.4352]); // hlavní nádraží
    t.time('11:00');
    t.weather('clear');
    const loaded = !!t.metroRide('Praha hlavní nádraží', 'Praha-Smíchov')?.legs;
    if (!t.check('the trains are loaded', loaded, loaded ? '' : 'no trains.json')) return;
    t.metroSkip();

    // Over Železniční most: the cars stay on the deck, well above the river, and don't jump.
    t.set({ stars: 2 });
    const bridge = await ride(t, 'Praha hlavní nádraží', 'Praha-Smíchov', (s) => (s.view && s.view.at[1] < 14.416 && s.view.at[1] > 14.412 ? 'train-bridge' : null));
    // Over the river (a deck over ground below 10 m: the Vltava is at about 7 m there), how high the train rides above the water.
    const river = bridge.samples.filter((s) => s.ground && Object.keys(s.ground).length > 1 && s.ground[0] < 10);
    const above = river.flatMap((s) => (s.cars ?? []).flatMap((c) => (c ? [c.z - s.ground![0]] : [])));
    const jumps = bridge.samples.map((s, i) => Math.max(0, ...(s.cars ?? []).map((c, k) => {
      const was = bridge.samples[i - 1]?.cars?.[k];
      return c && was ? Math.abs(c.z - was.z) : 0;
    })));
    t.check('hlavní nádraží to Smíchov by train', !!bridge.plan?.legs?.every((l) => l.kind === 'train'), JSON.stringify(bridge.plan));
    t.check('the train crosses the river on the bridge’s deck', above.length > 0 && Math.min(...above) > 7, `${above.length} samples over it, lowest ${Math.min(...above).toFixed(1)} m above the water`);
    const worst = jumps.indexOf(Math.max(...jumps)), at = bridge.samples[worst];
    t.check('the train doesn’t jump', jumps[worst] < 3, `biggest step ${jumps[worst].toFixed(2)} m at ${at?.view?.at.map((v) => v.toFixed(5)).join(', ')}`);
    t.check('a train ride keeps the wanted stars', t.probe().stars === 2, `stars ${t.probe().stars}`);

    // The Vinohrady tunnel: the hole opens in it and the street goes quiet, not in the open.
    const tunnel = await ride(t, 'Praha hlavní nádraží', 'Praha-Vršovice', (s) => ((s.view?.r ?? 0) > 30 ? 'train-tunnel' : null));
    const deep = tunnel.samples.filter((s) => (s.view?.r ?? 0) > 0);
    t.check('the Vinohrady tunnel is shown through a hole', deep.length > 0 && deep.every((s) => s.quiet), `${deep.length} of ${tunnel.samples.length} samples in it`);
    t.check('out of the tunnel the train is in the open', tunnel.samples.some((s) => s.view?.r === 0 && !s.quiet && s.cars?.some((c) => c?.open)));

    // Masarykovo to Libeň, over the Negrelli viaduct and through Vítkov.
    const negrelli = await ride(t, 'Praha Masarykovo nádraží', 'Praha-Libeň');
    t.check('Masarykovo to Libeň', !!negrelli.plan?.legs && negrelli.samples.length > 0, JSON.stringify(negrelli.plan));

    // The metro and a train in one trip, and a metro-only ride still loses the police.
    await settle(t);
    const mixed = t.metroRide('Můstek', 'Praha-Dejvice');
    t.metroSkip();
    await settle(t);
    t.check('Můstek to Dejvice station mixes the metro and the railway', !!mixed?.legs?.some((l) => l.kind === 'metro')
      && !!mixed.legs.some((l) => l.kind === 'train' || l.then || l.walk), JSON.stringify(mixed));
    t.set({ stars: 2 });
    t.metroRide('Můstek', 'Florenc');
    t.metroSkip();
    await settle(t);
    t.check('a metro ride still clears the stars', t.probe().stars === 0, `stars ${t.probe().stars}`);
  },
} satisfies Scenario;
