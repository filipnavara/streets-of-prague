import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'A car at 45 km/h knocks a traffic light pole over',
  async run(t) {
    // Žitná at Ječná: lights at every corner.
    await t.go([50.0774, 14.4249]);
    t.time('14:00');
    t.weather('clear');
    await t.drive('hatch');
    const pole = t.post(150, 16, 6, 'signal');
    if (!t.check('a traffic light pole with a clear run up to it', !!pole)) return;
    t.push(45);
    await t.wait(2);
    t.check('the pole is down', !!pole!.down);
    await t.wait(3, { brake: true });
    const body = t.pieces().find((b) => Math.hypot(b.from[0] - pole!.x, b.from[1] - pole!.y) < 0.01);
    const world = (window.__drive as { world: { surfaceAt(x: number, y: number, l: number): number } }).world;
    const away = body ? Math.hypot(body.x - pole!.x, body.y - pole!.y) : NaN, up = body ? body.z - world.surfaceAt(body.x, body.y, 0) : NaN;
    t.check('it lies on the ground near where it stood', !!body && away < 15 && up < 0.8 && body.up < 0.5, body ? `${away.toFixed(1)} m on, ${up.toFixed(2)} m up, its top ${body.up.toFixed(2)}` : 'no body');
    await t.shot('signal-knock');
  },
} satisfies Scenario;
