// How smoothly the game has been running, for a feedback message (feedback.ts). A frame
// rate averaged over a second hides the stutters players complain about, so this keeps
// each frame of the last minute of play: the time since the frame before, the main
// thread's work on it and the GPU's (WebGPU only, reported a little later), and with them
// the session's frame times, the latest stutters with what caused them (hitches.ts) and
// where Auto moved the graphics level. Frames behind the settings, the map or the feedback
// form, and gaps of a tab coming back, aren't play and aren't kept.

const WINDOW = 60_000; // ms of play kept frame by frame
const MOST = 60 * 240; // frames kept, for screens up to 240 Hz
const HITCH = 100, STALL = 250, PAUSE = 2000; // ms, as telemetry.ts

const at = new Float64Array(MOST), interval = new Float32Array(MOST), work = new Float32Array(MOST), gpu = new Float32Array(MOST);
let head = 0, kept = 0, current = -1;
const session = { histogram: new Uint32Array(STALL + 1), frames: 0, hitches: 0, stalls: 0, ms: 0 };
const stutters: { at: number; ms: number; cause: string }[] = [];
const levels: { at: number; tier: string }[] = [];

// The start of a frame, `ms` after the one before; `playing`: the game is running, not paused.
export function frameBegan(ms: number, playing: boolean) {
  current = -1;
  if (!playing || !(ms > 0) || ms > PAUSE) return;
  current = head;
  at[head] = performance.now(); interval[head] = ms; work[head] = NaN; gpu[head] = NaN;
  head = (head + 1) % MOST;
  kept = Math.min(kept + 1, MOST);
  session.frames++; session.ms += ms;
  session.histogram[Math.min(STALL, Math.round(ms))]++;
  if (ms > STALL) session.stalls++; else if (ms > HITCH) session.hitches++;
}

// The main thread's part of the frame. Returns what `frameGpu` needs to find it again.
export function frameEnded(ms: number) {
  if (current < 0) return null;
  work[current] = ms;
  return { slot: current, at: at[current] };
}
// The GPU's part (from handing the frame over to the GPU saying it's done).
export function frameGpu(frame: { slot: number; at: number } | null, ms: number) {
  if (frame && at[frame.slot] === frame.at) gpu[frame.slot] = ms;
}

// A frame over 100 ms and its cause, once hitches.ts has decided it.
export function stutter(atMs: number, ms: number, cause: string) {
  stutters.push({ at: atMs, ms, cause });
  if (stutters.length > 8) stutters.shift();
}

// The graphics level each frame; only changes are kept.
export function level(tier: string) {
  if (levels[levels.length - 1]?.tier === tier) return;
  levels.push({ at: performance.now(), tier });
  if (levels.length > 8) levels.splice(1, 1); // (the first, where it started, stays)
}

const sec = (ms: number) => `${Math.round(ms / 1000)} s`;
const ms1 = (ms: number) => (ms < 10 ? ms.toFixed(1) : String(Math.round(ms)));
function spread(values: number[]) {
  values.sort((a, b) => a - b);
  const p = (q: number) => values[Math.min(values.length - 1, Math.floor(values.length * q))];
  return { median: p(0.5), p95: p(0.95), p99: p(0.99), most: values[values.length - 1] };
}
function sessionPercentile(q: number) {
  let n = 0;
  for (let ms = 0; ms <= STALL; ms++) if ((n += session.histogram[ms]) >= session.frames * q) return ms;
  return STALL;
}

// The lines for a feedback message, taken when the form opens.
export function frameReport() {
  const now = performance.now(), recent: number[] = [], works: number[] = [], gpus: number[] = [];
  let hitches = 0, stalls = 0;
  for (let i = 0; i < kept; i++) {
    const s = (head - 1 - i + MOST) % MOST;
    if (now - at[s] > WINDOW) break;
    recent.push(interval[s]);
    if (interval[s] > STALL) stalls++; else if (interval[s] > HITCH) hitches++;
    if (!Number.isNaN(work[s])) works.push(work[s]);
    if (!Number.isNaN(gpu[s])) gpus.push(gpu[s]);
  }
  if (!session.frames) return ['Frame times: no play yet'];
  const lines: string[] = [];
  if (recent.length) {
    const r = spread(recent);
    lines.push(`Frame times, last minute of play (${recent.length} frames): median ${ms1(r.median)} ms, 95% within ${ms1(r.p95)}, 99% within ${ms1(r.p99)}, slowest ${ms1(r.most)} · ${hitches} over 100 ms, ${stalls} over 250 ms`);
    const parts = [];
    if (works.length) { const w = spread(works); parts.push(`main thread median ${ms1(w.median)} ms, 95% within ${ms1(w.p95)}`); }
    if (gpus.length) { const g = spread(gpus); parts.push(`GPU median ${ms1(g.median)} ms, 95% within ${ms1(g.p95)}`); }
    if (parts.length) lines.push(`  Work per frame: ${parts.join(' · ')}`);
  } else lines.push('Frame times, last minute: no play');
  lines.push(`Whole session (${sec(session.ms)} of play, ${session.frames} frames): median ${sessionPercentile(0.5)} ms, 95% within ${sessionPercentile(0.95)} · ${session.hitches} over 100 ms, ${session.stalls} over 250 ms`);
  if (stutters.length) lines.push(`Latest stutters (when, how long, cause): ${stutters.slice().reverse().map((s) => `${sec(s.at)} ${s.ms} ms ${s.cause}`).join(' · ')}`);
  if (levels.length > 1) lines.push(`Graphics level: ${levels.map((l, i) => (i ? `${sec(l.at)} ${l.tier}` : `${l.tier} at first`)).join(', ')}`);
  return lines;
}
