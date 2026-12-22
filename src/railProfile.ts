import type { Point2 } from './map/geo.ts';
import { segDist } from './network.ts';
import type { Tracked } from './tiles.ts';
import type { Track } from './underground.ts';

export type RailSurface = (who: Tracked, x: number, y: number, angle: number) => number;

const ALONG_TRACK = Math.cos(12 * Math.PI / 180);

// A rail bridge can cross another railway, or cross it again on a different
// level. Only a centreline coincident with the train's path and tangent can
// identify its deck. Track ways may be digitised in either direction.
export function trainDeck(decks: { level: number; pts: Point2[] }[], x: number, y: number, angle: number,
  present: (level: number) => boolean) {
  if (!Number.isFinite(angle)) return undefined;
  const ux = Math.cos(angle), uy = Math.sin(angle);
  let found: number | undefined;
  for (const { level, pts } of decks) {
    if (level === found) continue;
    for (let i = 1; i < pts.length; i++) {
      const a = pts[i - 1], b = pts[i];
      if (segDist(x, y, a, b) > 0.3) continue; // centreline rounding, well inside one rail gauge
      const dx = b[0] - a[0], dy = b[1] - a[1], length = Math.hypot(dx, dy);
      if (!length || Math.abs(ux * dx + uy * dy) < ALONG_TRACK * length) continue;
      if (!present(level)) break;
      if (found !== undefined) return undefined;
      found = level;
      break;
    }
  }
  return found;
}

const BOGIE_STEP = 2; // m a train's bogie moves at most between looks at what it's on (a deck or the ground below)
const PROFILE_STEP = 4; // m between a railway track's height samples
const GRADE = 0.035; // the steepest a railway climbs
const REACH_ALONG = 60; // m either way a height sample can hold the track up

// A train's track's heights, sampled every PROFILE_STEP m as the map loads by a probe
// walked along it in short steps, so it keeps to the level it's on (a bridge's deck
// over a river or a street). The ground under a railway varies far more than the
// track does (a viaduct's arches, the street beside an embankment), so the track's
// height follows the upper envelope of nearby samples at the allowed grade.
export class RailProfile {
  raw: Float32Array;
  probe: Tracked = { x: 0, y: 0 };
  last = -1; // the sample the probe is at
  track: Track;
  skip: (d: number) => boolean;
  constructor(track: Track, skip: (d: number) => boolean) {
    this.track = track;
    this.skip = skip;
    this.raw = new Float32Array(Math.ceil(track.length / PROFILE_STEP) + 1).fill(NaN);
  }

  // Samples from `from` to `to` m along (going `dir`) where the map has loaded.
  fill(from: number, to: number, dir: number, ready: (x: number, y: number) => boolean, surface: RailSurface) {
    const n = this.raw.length, clamp = (d: number) => Math.max(0, Math.min(n - 1, Math.round(d / PROFILE_STEP)));
    const a = clamp(from), b = clamp(to), step = dir < 0 ? -1 : 1;
    for (let i = a; i !== b + step; i += step) {
      // A cached height doesn't move the probe. Its level still belongs to
      // the last point actually walked, even if tiles arrived out of order.
      if (!Number.isNaN(this.raw[i])) continue;
      const d = i * PROFILE_STEP, p = this.track.point(d);
      if (!ready(p.x, p.y) || this.skip(d)) { this.last = -1; continue; }
      // Carry on from the sample before, or start afresh 20 m back.
      const resume = this.last >= 0 && this.last === i - step;
      const start = resume ? d - step * PROFILE_STEP : d - step * 20;
      if (!resume) this.probe.level = undefined;
      const k = Math.ceil(Math.abs(d - start) / BOGIE_STEP);
      let z = 0;
      for (let j = 1; j <= k; j++) {
        const q = this.track.point(start + (d - start) * j / k);
        this.probe.x = q.x;
        this.probe.y = q.y;
        z = surface(this.probe, q.x, q.y, q.ang);
      }
      this.raw[i] = z;
      this.last = i;
    }
  }

  // The track's height `d` m along, or null with no samples near.
  height(d: number) {
    const reach = Math.ceil(REACH_ALONG / PROFILE_STEP), at = d / PROFILE_STEP, c = Math.round(at);
    let best = -Infinity, first = Infinity, last = -Infinity;
    for (let i = Math.max(0, c - reach); i <= Math.min(this.raw.length - 1, c + reach); i++) {
      const z = this.raw[i];
      if (Number.isNaN(z)) continue;
      first = Math.min(first, i);
      last = i;
      best = Math.max(best, z - GRADE * Math.abs(i * PROFILE_STEP - d));
    }
    if (best === -Infinity) return null;
    // Two compatible samples describe a slope, not a dip of up to 7 cm
    // halfway between them. Keep the envelope over isolated low outliers.
    const i = Math.floor(at), a = this.raw[i], b = this.raw[i + 1];
    if (Math.abs(b - a) <= GRADE * PROFILE_STEP) {
      return Math.max(best, a + (b - a) * (at - i));
    }
    // At a streaming boundary all probes may be on one side. The grade
    // envelope alone then invents a downhill ramp at maximum grade into
    // the missing tile. Carry the last measured elevation across that
    // unsampled distance until the rest loads. Keep tunnel portals and
    // the ends of the line on their normal profile.
    if (d >= 0 && d <= this.track.length && !this.skip(d)) {
      if (at < first) return Math.max(best, this.raw[first]);
      if (at > last) return Math.max(best, this.raw[last]);
    }
    return best;
  }
}
