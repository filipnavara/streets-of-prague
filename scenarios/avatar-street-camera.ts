import type { Scenario } from '../src/testkit.ts';
import type { Object3D } from 'three';
import { CAST_LAYER } from '../src/figures.ts';

interface Shell { avatars?: { on: boolean; live: Map<string, { self: boolean; root: Object3D }> } | null }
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
      t.cam = null;
      t.eyes = { yaw: 0, pitch: -75 };
      const player = () => [...(avatars()?.live.values() ?? [])].find(p => p.self)?.root;
      const deadline = performance.now() + 30000;
      while (!player() && performance.now() < deadline) await t.frames(5);
      const head: Object3D[] = [];
      player()?.traverse(o => { if (o.userData.head) head.push(o); });
      t.check('first person keeps the head only in shadow', head.length > 0 &&
        head.every(o => !o.layers.isEnabled(0) && o.layers.isEnabled(CAST_LAYER)));
      t.eyes = { yaw: 0, pitch: 0, third: true };
      await t.frames(3);
      t.check('third person restores the head', head.length > 0 && head.every(o => o.layers.isEnabled(0)));
    } finally { t.eyes = eyes; t.cam = camera; }
  },
} satisfies Scenario;
