import type { Scenario } from '../src/testkit.ts';

export default {
  title: 'Terrain V2 station garage entrance on foot',
  async run(t) {
    t.time('11:00');
    t.weather('clear');
    const start: [number, number] = [50.08198658, 14.4342902];
    await t.go(start, { heading: 21 });
    t.empty();
    const { walker } = (globalThis as unknown as {
      __drive: { walker: { x: number; y: number; h: number; gz: number; level?: number } }
    }).__drive;
    const distance = () => (walker.x + 2237)*.36013 + (walker.y - 2495.24)*.9329;
    let last = t.heights(start)[0];
    t.eyes = { yaw: 0, pitch: 0 };
    try {
      for (const dir of [1, -1]) {
        if (dir < 0) walker.h += Math.PI;
        const name = dir > 0 ? 'Garage in' : 'Garage out';
        let jump = 0, changes = 0, level = dir > 0 ? 0 : -1;
        let captured = false;
        for (let i = 0; i < 50 && dir*distance() < 11; i++) {
          await t.wait(.2, { move: 1 });
          jump = Math.max(jump, Math.abs(walker.gz-last));
          last = walker.gz;
          if (level !== walker.level) { changes++; level = walker.level ?? 0; }
          if (!captured && dir*distance() > -5) {
            await t.shot(name);
            captured = true;
          }
        }
        t.check(name, captured && dir*distance() >= 11 && jump < .1 &&
          changes === 1 && level === (dir > 0 ? -1 : 0),
          JSON.stringify({ distance: distance(), jump, changes, level }));
      }
    } finally { t.eyes = null; }
  },
} satisfies Scenario;
