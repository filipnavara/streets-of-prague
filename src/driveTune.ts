import type { CarSpec } from './car.ts';

// Handling multipliers for the car you drive, set from the developer panel (dev.ts):
// each scales that value of whatever vehicle you're in (TYPES and VARIANTS in car.ts),
// in the top-down handling, the realistic one and the physical one. 1 everywhere is the game as it ships
// (with BASE below).
export const DRIVE_TUNE = {
  accel: 1, vmax: 1, brake: 1, grip: 1, fade: 1, radius: 1, turn: 1, response: 1, drag: 1, weather: 1,
};
export type DriveTuneKey = keyof typeof DRIVE_TUNE;
export const DRIVE_TUNE_DEFAULT: Readonly<typeof DRIVE_TUNE> = { ...DRIVE_TUNE };

// Built into the car you drive whatever the sliders say (1× on the slider is this):
// steering that answers fifteen times as fast as the cars' specs give, and turning
// circles 1.65 times as wide, both tuned on the sliders in November 2026.
const BASE: Partial<Record<DriveTuneKey, number>> = { response: 15, radius: 1.65 };
const factor = (k: DriveTuneKey) => DRIVE_TUNE[k] * (BASE[k] ?? 1);

// The value each spec field falls back to when a type leaves it out (see CarSpec).
const UNSET: Partial<Record<DriveTuneKey, number>> = { brake: 16, fade: 0.45, radius: 3.6, response: 9, drag: 0.6, weather: 1 };

let seen = '', cache = new WeakMap<object, Partial<CarSpec>>();
export function drivingSpec<T extends Partial<CarSpec>>(spec: T): T {
  const key = Object.values(DRIVE_TUNE).join();
  if (key !== seen) { seen = key; cache = new WeakMap(); }
  let out = cache.get(spec) as T | undefined;
  if (!out) {
    out = { ...spec };
    for (const k of Object.keys(DRIVE_TUNE) as DriveTuneKey[]) if (factor(k) !== 1) (out as Partial<CarSpec>)[k] = (spec[k] ?? UNSET[k] ?? 0) * factor(k);
    cache.set(spec, out);
  }
  return out;
}

// Extra lateral tyre grip blends in between 50 and 100 km/h.
export function corneringGrip(s: CarSpec, speed: number) {
  if (!s.fastCornerGrip) return 1;
  const blend = Math.min(1, Math.max(0, (speed * 3.6 - 50) / 50));
  return 1 + s.fastCornerGrip * blend;
}
