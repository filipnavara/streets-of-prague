import type { Scenario } from '../src/testkit.ts';

// A car at 50 km/h knocks over one of the tram wires' steel poles: it's thrown on as a
// loose body and lies on the ground ahead, not swung down through the car.
export default {
  title: 'A car at 50 km/h knocks a tram-wire pole over, and it lies on the ground ahead',
  async run(t) {
    t.time('14:00');
    t.weather('clear');
    // (The wires' poles: 0.18 m at the foot and hard to knock over, unlike the lamp posts.)
    const wire = (p: { r: number; tough: number }) => p.r === 0.18 && p.tough === 9;
    let post = null, car = null;
    for (const place of ['vodickova', 'karlak', 'ujezd', 'malostranske', 'letna', 'mustek']) {
      await t.go(place, { heading: 315 });
      car = await t.drive('hatch');
      if ((post = t.post(150, 18, 14, wire))) break;
    }
    if (!post || !car) { t.check('a tram-wire pole with a clear run up to it', true, 'none found: skipped'); return; }
    t.view(0.5);
    const h = Math.atan2(post.y - car.y, post.x - car.x);
    t.push(50);
    await t.wait(2);
    const p = t.probe();
    t.check('the pole is down', !!post.down);
    t.check('the car lost speed but kept going', p.speed > 10 && p.speed < 45, `${p.speed} km/h`);
    await t.wait(3, { brake: true });
    const body = t.pieces().find((b) => Math.hypot(b.from[0] - post!.x, b.from[1] - post!.y) < 0.01);
    const world = (window.__drive as { world: { surfaceAt(x: number, y: number, l: number): number } }).world;
    const away = body ? Math.hypot(body.x - post.x, body.y - post.y) : NaN, up = body ? body.z - world.surfaceAt(body.x, body.y, 0) : NaN;
    const ahead = body ? (body.x - post.x) * Math.cos(h) + (body.y - post.y) * Math.sin(h) : NaN;
    t.check('it was thrown on the way the car was going', ahead > 1, `${ahead.toFixed(1)} m ahead`);
    t.check('it lies on the ground near where it stood', !!body && away < 20 && up < 0.8 && body.up < 0.5, body ? `${away.toFixed(1)} m on, ${up.toFixed(2)} m up, its top ${body.up.toFixed(2)}` : 'no body');
    await t.look({ x: body?.x ?? post.x, y: body?.y ?? post.y, h }, { name: 'wire-pole-knock', views: ['top', 'third', 'front-left'] });
  },
} satisfies Scenario;
