// How loud each of the city's sound loops (public/audio/amb-*.m4a) plays, for where
// you are and when: the game's Ambience (src/audio.ts) sets its gains from this, and
// the sound-levels skill (.claude/skills/sound-levels) measures the mix offline with
// the same numbers, so keep it free of browser APIs and imports.
//
// People and their footsteps and voices on busy streets by day, traffic in the
// distance by day and a quieter hum by night, and birds where it's quiet (a blackbird
// at dawn and dusk, the small garden birds by day, a whole morning chorus early on),
// strongest on spring mornings, fewer in late summer, nearly silent in winter;
// none of them in rain or snow. (Two crowds of different lengths are layered, so
// together they repeat only every few minutes.)

// Each loop's gain at full strength. The loops are all evened out to about -20 dBFS
// by pipeline/build_audio.py, so these set their levels against each other.
export const AMBIENCE: Record<string, number> = { crowd: 0.25, crowd2: 0.25, traffic: 0.3, night: 0.3, blackbird: 0.07, garden: 0.07, morning: 0.06 };

// First-person steps are 3 dB softer than the original mix; third person is
// another 6 dB quieter. Apply this to landings and passage reflections too.
export function footfallGain(kind: 'step' | 'land', strength: number, third = false) {
  return (kind === 'land' ? .38 : .14 + .14 * strength) * (third ? .35 : .7);
}

const clamp = (v: number, a: number, b: number) => Math.max(a, Math.min(b, v));

// 0 outside [a, d], 1 within [b, c], smooth in between (hours, round midnight too).
export function span(h: number, a: number, b: number, c: number, d: number) {
  const x = (((h - a) % 24) + 24) % 24, len = (((d - a) % 24) + 24) % 24;
  const b1 = (((b - a) % 24) + 24) % 24, c1 = (((c - a) % 24) + 24) % 24;
  if (x > len) return 0;
  const up = b1 > 0 ? clamp(x / b1, 0, 1) : 1, down = len > c1 ? clamp((len - x) / (len - c1), 0, 1) : 1;
  const e = Math.min(up, down);
  return e * e * (3 - 2 * e);
}

// The existing season.ts curves, passed by reference from the game. Optional for
// older offline callers, which retain the original summer reference mix.
export interface BirdSeason { fresh: number; dry: number; cold: number }

export function birdActivity(hour: number, season?: BirdSeason) {
  if (!season) return 1;
  // The dry curve passes 0.2 just after mid-July: July 15 stays exactly familiar.
  const lateSummer = clamp((season.dry - 0.2) / 0.8, 0, 1);
  const springMorning = season.fresh * span(hour, 4, 5, 8, 10);
  return (1 + 0.4 * springMorning) * (1 - 0.65 * lateSummer) * (1 - 0.97 * season.cold);
}

// How loud each class of road is against a trunk road's roar, for roadNoise.
export const ROAD_NOISE: Record<string, number> = {
  motorway: 1, trunk: 1, primary: 1, motorway_link: 0.8, trunk_link: 0.8, primary_link: 0.8,
  secondary: 0.6, secondary_link: 0.5,
};
export const ROAD_NEAR = 40; // m: within this of a road it drowns the birds
export const ROAD_FAR = 150; // m: from this on it doesn't

// How near a big road is, 0–1: 1 within ROAD_NEAR of a trunk or primary road, nothing
// from ROAD_FAR, a smaller main road counting for less (ROAD_NOISE). The footfall map
// counts people, so a road with six lanes and no pavement (Barrandovský most) is
// as quiet to it as a field. `edges`: the streets for cars within ROAD_FAR.
export function roadNoise(edges: Iterable<{ hw: string; pts: [number, number][] }>, x: number, y: number) {
  let most = 0;
  for (const e of edges) {
    const w = ROAD_NOISE[e.hw] ?? 0;
    if (w <= most) continue;
    let d = Infinity;
    for (let i = 0; i < e.pts.length - 1; i++) {
      const [ax, ay] = e.pts[i], [bx, by] = e.pts[i + 1], dx = bx - ax, dy = by - ay, len = dx * dx + dy * dy;
      const s = len ? clamp(((x - ax) * dx + (y - ay) * dy) / len, 0, 1) : 0;
      d = Math.min(d, Math.hypot(ax + s * dx - x, ay + s * dy - y));
    }
    const near = clamp((ROAD_FAR - d) / (ROAD_FAR - ROAD_NEAR), 0, 1);
    most = Math.max(most, w * near * near * (3 - 2 * near));
  }
  return most;
}

// Each loop's gain: `busy` how busy the streets within 150 m are, 0 (the edge of town)
// to 1 (the Old Town, from the footfall map), `hour` 0–24, `wet` how hard it rains or
// snows, 0–1, `road` how near a big road is (roadNoise).
export function ambienceGains(busy: number, hour: number, wet: number, season?: BirdSeason, road = 0): Record<string, number> {
  // Birds only well away from the centre: none from 0.1 up (the inner city, even
  // Vinohrady's side streets), all of them below 0.006 (the suburbs), on a log scale
  // (half the city is under 0.01). The parks in town, at 0.03–0.06, get a little.
  // And none beside a big road, whatever the footfall.
  const far = clamp((-1 - Math.log10(Math.max(busy, 1e-4))) / 1.2, 0, 1);
  const quiet = far * far * (3 - 2 * far) * (1 - road), dry = 1 - wet;
  const birds = quiet * dry * birdActivity(hour, season);
  const awake = 0.15 + 0.85 * span(hour, 5.5, 8, 21, 24); // how many people are about
  const night = 1 - span(hour, 5, 6.5, 22, 23.5);
  const level: Record<string, number> = {
    // The crowd is the Old Town's: full only on the busiest squares, well down on a
    // side street (0.36 about -12 dB, 0.09 about -27 dB), and muffled there too (see
    // ambienceMuffle).
    crowd: busy ** 1.3 * awake,
    crowd2: busy ** 1.3 * awake,
    traffic: (0.35 + 0.65 * busy) * (1 - night),
    night: (0.5 + 0.5 * busy) * night,
    blackbird: birds * Math.max(span(hour, 3.5, 4.5, 7, 9), 0.8 * span(hour, 18, 19.5, 21, 22), 0.25 * span(hour, 9, 10, 17, 18)),
    garden: birds * Math.max(span(hour, 6, 8, 17, 19.5), 0.5 * span(hour, 4.5, 5.5, 6, 8)),
    morning: birds * span(hour, 4, 5, 8, 10),
  };
  return Object.fromEntries(Object.entries(AMBIENCE).map(([name, full]) => [name, (level[name] ?? 0) * full]));
}

// How muffled each loop is (a lowpass, Hz; missing: not at all). The crowd, heard from
// a side street, is round the corner: its highs go, on a log scale, from none at
// busy 0.6 and up to about 1.4 kHz at 0.09 (Vinohrady's side streets) and 700 Hz
// at 0.05 and below.
export function ambienceMuffle(busy: number): Record<string, number> {
  const hz = Math.min(20000, 700 * Math.max(1, busy / 0.05) ** 1.26);
  return { crowd: hz, crowd2: hz };
}

// The sirens of emergency vehicles (src/audio.ts): how loud one is at `d` metres, up to
// SIREN_RANGE, where it's gone. An engine is a little louder than a police car.
export const SIREN_RANGE = 450;
export const SIREN_LEVEL: Record<string, number> = { fire: 0.12, police: 0.1, ambulance: 0.11 };
export function sirenGain(kind: string, d: number) {
  return (SIREN_LEVEL[kind] ?? 0.05) * (25 / (25 + d)) * clamp(1 - d / SIREN_RANGE, 0, 1);
}

// The cars around you (src/audio.ts, PassingVoice): the nearest few can be heard, a soft
// engine and the tyres' whoosh, gone at `range` m. `engine` and `whoosh` are
// the levels right next to one at 50 km/h; a lorry or bus is `heavy` times as loud.
export const PASSING = { voices: 4, range: 60, near: 8, engine: 0.035, whoosh: 0.07, heavy: 1.6 };
export type PassingKind = 'car' | 'heavy' | 'moto' | 'electric';
// How loud a passing car is at `d` m: halved by `near` m, gone at the range.
export function passingFalloff(d: number) {
  return (PASSING.near / (PASSING.near + d)) * clamp(1 - d / PASSING.range, 0, 1);
}
// Its revs from its speed (m/s): up through the gears as it speeds up, dropping back at each shift.
const GEARS: Record<PassingKind, { band: number; idle: number; top: number; cylinders: number }> = {
  car: { band: 7, idle: 850, top: 2600, cylinders: 4 },
  electric: { band: 7, idle: 850, top: 2600, cylinders: 4 },
  heavy: { band: 4, idle: 600, top: 1700, cylinders: 6 },
  moto: { band: 9, idle: 1300, top: 5500, cylinders: 2 },
};
export function passingNote(kind: PassingKind, v: number) {
  const g = GEARS[kind], gear = Math.min(Math.floor(v / g.band), 4);
  const share = clamp((v - gear * g.band) / g.band, 0, 1), low = gear === 0 ? g.idle : g.top * 0.6;
  return ((low + (g.top - low) * share) / 60) * (g.cylinders / 2);
}
// The engine's and the tyres' levels at speed `v`, before the falloff: the engine
// ticking over standing and a little fuller moving; the whoosh growing with the speed.
export function passingLevels(kind: PassingKind, v: number) {
  const k = kind === 'heavy' ? PASSING.heavy : 1;
  const engine = kind === 'electric' ? 0 : PASSING.engine * k * (0.6 + 0.4 * clamp(v / 14, 0, 1.3));
  const whoosh = PASSING.whoosh * k * clamp(v / 14, 0, 1.5) ** 2;
  return { engine, whoosh };
}

// Helicopters (src/audio.ts, RotorVoice): the blades' thud at `slap` a second when the
// rotor is up to speed, the turbine's whine and a low rumble. `level` is the whole
// sound inside the one you fly; another is `outside` times that, halved by `near` m
// and gone at `range`. Measured: inside -38.9 LUFS (your car with the pedal down
// -37.8), a police helicopter 55 m overhead -44.7, 200 m off -58.6.
export const ROTORS = { voices: 2, range: 450, near: 30, level: 0.24, outside: 2, slap: 19, whine: 4200 };
export function rotorFalloff(d: number) {
  return (ROTORS.near / (ROTORS.near + d)) * clamp(1 - d / ROTORS.range, 0, 1);
}

// Crashes (src/crashsound.ts makes them, Sound.crash plays them): a car into a wall, a
// post, a fence, another car or a tram, or into someone. How hard it hit (m/s, closing
// speed) sets what's in it: a soft knock and a thud for a bump at walking pace, a crunch
// of metal from about 10 km/h, glass breaking and pieces falling from about 30 km/h,
// all of it bigger up to about 55 km/h. Halved by `near` m, gone at `range`. A car
// isn't heard again within `cooldown` s unless it hits harder (1.5 times), so a car
// pressed against a wall or grinding along it doesn't rattle off a crash every frame;
// at most `voices` play at once. `duck`: the most the engine, tyres, traffic, city and
// radio are turned down (a share of their level) under the hardest crash right by you,
// so the crash has room to sound big.
export const CRASH = { near: 20, range: 150, cooldown: 0.3, voices: 6, duck: 0.5 };

// What each thing hit adds: `thud` the low blow, `crunch` crumpling metal and plastic,
// `ring` the metal ringing after (`hz` its lowest note, `decay` s), `glass` breaking
// windows and lamps, `rustle` leaves, branches or clothes; `dull` keeps the thud low
// (a body, not a panel).
export const CRASH_KINDS = {
  wall: { thud: 1.2, crunch: 0.9, ring: 0.35, hz: 520, decay: 0.25, glass: 0.8, rustle: 0, dull: false },
  post: { thud: 0.7, crunch: 0.5, ring: 1.3, hz: 260, decay: 1.1, glass: 0.5, rustle: 0, dull: false }, // a hollow steel pole
  fence: { thud: 0.45, crunch: 0.8, ring: 0.5, hz: 900, decay: 0.3, glass: 0.15, rustle: 0.5, dull: false },
  rail: { thud: 0.6, crunch: 1, ring: 1, hz: 380, decay: 0.6, glass: 0.3, rustle: 0, dull: false }, // a crash barrier
  hedge: { thud: 0.3, crunch: 0.15, ring: 0, hz: 0, decay: 0, glass: 0, rustle: 0.8, dull: true },
  car: { thud: 1, crunch: 1.1, ring: 0.7, hz: 640, decay: 0.35, glass: 1, rustle: 0, dull: false },
  tram: { thud: 1.3, crunch: 1, ring: 1.1, hz: 330, decay: 0.7, glass: 0.9, rustle: 0, dull: false },
  person: { thud: 0.65, crunch: 0.1, ring: 0, hz: 0, decay: 0, glass: 0, rustle: 0.25, dull: true },
  // Street furniture knocked loose (src/looseFurniture.ts): a steel bin with its rubbish,
  // a big hollow steel container, a timber bench on cast legs, a glass bell full of
  // bottles (breaking from a walking pace, `glassFrom` m/s), a poster case's glass and
  // aluminium.
  bin: { thud: 0.5, crunch: 0.5, ring: 0.9, hz: 480, decay: 0.5, glass: 0, rustle: 0.3, dull: false },
  container: { thud: 0.9, crunch: 0.6, ring: 0.7, hz: 170, decay: 0.6, glass: 0, rustle: 0.2, dull: false },
  timber: { thud: 0.55, crunch: 0.45, ring: 0.15, hz: 300, decay: 0.3, glass: 0, rustle: 0, dull: true },
  bottles: { thud: 0.6, crunch: 0.3, ring: 0.2, hz: 320, decay: 0.3, glass: 2.4, glassFrom: 2, rustle: 0, dull: false },
  panel: { thud: 0.45, crunch: 0.6, ring: 0.5, hz: 720, decay: 0.4, glass: 1.4, glassFrom: 4, rustle: 0, dull: false },
} as const;
export type CrashKind = keyof typeof CRASH_KINDS;

export interface CrashMix {
  kind: CrashKind; // what was hit, which picks the recording
  hit: number; // the recorded hit's level, right by it
  thud: number; crunch: number; ring: number; glass: number; rustle: number; // levels, right by it
  hz: number; decay: number; dull: boolean;
  length: number; // s over which the crunch and the falling pieces spread
  hard: number; // 0 (a bump) to 1 (a smash): how many grains, how long things ring
  pitch: number; // under 1 for a lorry or a bus, over 1 for a bicycle
  duck: number; // the share the other sounds are turned down by, right by it
}

// The levels of a crash `speed` m/s hard into a `kind`, the heaviest car in it `mass` kg.
export function crashMix(speed: number, kind: CrashKind, mass = 1400): CrashMix {
  const k = CRASH_KINDS[kind] ?? CRASH_KINDS.wall;
  const hard = clamp((speed - 1.2) / 13.8, 0, 1); // 1.2 m/s (4 km/h) to 15 m/s (54 km/h)
  const crunch = clamp((speed - 2.5) / 8, 0, 1) ** 1.2; // from about 10 km/h
  const ring = clamp((speed - 2) / 10, 0, 1);
  const glassFrom = 'glassFrom' in k ? k.glassFrom : 8; // from about 30 km/h, all of it by 50
  const glass = clamp((speed - glassFrom) / 6, 0, 1);
  // A bicycle is lighter and higher; a bus or a tram deeper, and its blows heavier.
  const pitch = clamp((1400 / Math.max(60, mass)) ** 0.15, 0.7, 1.45);
  const weight = clamp((mass / 1400) ** 0.2, 0.6, 1.4);
  return {
    kind: CRASH_KINDS[kind] ? kind : 'wall',
    hit: (0.3 + 0.7 * hard ** 0.8) * weight,
    thud: (0.12 + 0.5 * hard ** 0.7) * k.thud * weight,
    crunch: 0.55 * crunch * k.crunch * weight,
    ring: 0.12 * ring * k.ring,
    glass: 0.35 * glass * k.glass,
    rustle: (0.08 + 0.3 * hard) * k.rustle,
    hz: k.hz * pitch, decay: k.decay * (0.6 + 0.7 * hard), dull: k.dull,
    length: 0.15 + 0.75 * hard,
    hard, pitch,
    duck: CRASH.duck * clamp((hard - 0.25) / 0.6, 0, 1),
  };
}
// How loud a crash is at `d` m: halved by `near`, gone at `range`.
export function crashFalloff(d: number) {
  return (CRASH.near / (CRASH.near + d)) * clamp(1 - d / CRASH.range, 0, 1);
}

// In a street view the ears turn with the camera. A source straight ahead or
// overhead stays centred. The near radius softens a pass through the listener.
export interface EarRight { x: number; z: number }
export function sourcePan(dx: number, dy: number, distance: number, width: number, right: EarRight | null, limit = 0.85) {
  const pos = right ? (right.x * dx - right.z * dy) / Math.max(3, distance) * limit : dx / width;
  return clamp(pos, -limit, limit);
}

// A covered passage cuts the direct hiss and the sharp hits on the pavement.
// Levels are ratios of the same sounds on the open street, before the user's mixer.
export const PASSAGE_SOUND = {
  rainHiss: .42, rainPatter: .20, wind: .34, city: .68, cityCutoff: 2300,
  reflections: [[.031, .21, -.3], [.074, .13, .3]] as const,
};
