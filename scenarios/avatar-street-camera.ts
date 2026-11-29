import type { Scenario } from '../src/testkit.ts';

interface Shell { avatars?: { on: boolean; live: Map<string, unknown> } | null }
const avatars = () => (window.__drive as { lifeSize: Shell }).lifeSize.avatars;

export default {
  title: 'Detailed avatars follow street-height test cameras',
  async run(t) {
    const eyes = t.eyes, camera = t.cam ? { ...t.cam } : null;
    try {
      await t.go('staromak');
      t.eyes = null;
      await t.camera({ at: 'staromak', height: 4, tilt: 70, heading: 0 });
      const end = performance.now() + 30000;
      while (!(avatars()?.on && avatars()!.live.size > 0) && performance.now() < end) await t.frames(5);
      t.check('street-height cameras show detailed avatars', !!avatars()?.on && (avatars()?.live.size ?? 0) > 0);
      await t.camera({ height: 100, tilt: 0 });
      await t.frames(4);
      t.check('overhead cameras retain the original figures', !avatars()?.on && (avatars()?.live.size ?? 0) === 0);
    } finally { t.eyes = eyes; t.cam = camera; }
  },
} satisfies Scenario;
