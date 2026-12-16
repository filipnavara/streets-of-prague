import type { Scenario } from '../src/testkit.ts';

type P = { x: number; y: number };

// At a tram stop without an island (Vítězná, Újezd D: line 9 out of the centre) the
// passengers step off into the cars' lane, which is painted with a zigzag and TRAM
// (src/tramStopPaint.ts). While a tram stands there, the cars stop behind it and none
// drives past its doors.
export default {
  title: 'Cars stop behind a tram standing at a stop without an island',
  async run(t) {
    await t.go([50.08051, 14.40463], { heading: 270 });
    t.time('13:00');
    t.weather('clear');
    const g = window.__drive as {
      world: { tramHalts: Promise<(P & { ang: number })[]>; tramLanes: Map<string, P & { ang: number; far: number }> };
      trams: { list: { speed: number; dwell: number; parts: P[] }[] };
      traffic: { agents: { car: P; speed: number }[] };
    };
    const h = (await g.world.tramHalts).find((s) => Math.hypot(s.x + 4325, s.y - 2398) < 5);
    if (!t.check('the stop on Vítězná', !!h)) return;
    const fx = Math.cos(h!.ang), fy = Math.sin(h!.ang);
    const along = (o: P) => (o.x - h!.x) * fx + (o.y - h!.y) * fy, out = (o: P) => (o.x - h!.x) * fy - (o.y - h!.y) * fx;
    const lane = [...g.world.tramLanes.values()].find((l) => Math.hypot(l.x - h!.x, l.y - h!.y) < 2);
    if (!t.check('its lane is painted', !!lane, lane && { far: +lane.far.toFixed(2) })) return;
    const atStop = (v: { parts: P[] }) => v.parts.every((p) => Math.abs(out(p)) < 1 && along(p) < 8 && along(p) > -45);
    let tram: { speed: number; dwell: number; parts: P[] } | undefined;
    for (let i = 0; i < 1200 && !tram; i++) { await t.wait(0.25); tram = g.trams.list.find((v) => v.speed < 0.3 && v.dwell > 0 && atStop(v)); }
    if (!t.check('a tram stops there', !!tram)) return;
    // Kept at the stop for a minute and a half, with the cars coming up behind it.
    let past = 0, came = 0;
    const was = new Map<P, number>();
    for (let i = 0; i < 360; i++) {
      tram!.dwell = Math.max(tram!.dwell, 5);
      await t.wait(0.25);
      for (const a of g.traffic.agents) {
        const s = along(a.car), d = out(a.car), before = was.get(a.car);
        was.set(a.car, s);
        if (d > -1 && d < 6 && s > -70 && s < 15 && before !== undefined && before < 0 && s >= 0) past++;
      }
      came = Math.max(came, g.traffic.agents.filter((a) => out(a.car) > 1 && out(a.car) < 6 && along(a.car) < 0 && along(a.car) > -70 && a.speed < 0.3).length);
    }
    const behind = g.traffic.agents.filter((a) => out(a.car) > -1 && out(a.car) < 6 && along(a.car) < 0 && along(a.car) > -70);
    // (How many cars come up in that time is up to the traffic: `waited` says.)
    t.check('no car drives past the standing tram', past === 0, { past, waited: came, behind: behind.map((a) => Math.round(along(a.car))) });
  },
} satisfies Scenario;
