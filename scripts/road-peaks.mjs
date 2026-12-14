// For one measure on one way, keep the strongest sample in each radius.
// Moving the centre as a stronger reading arrives can swallow an entire
// street of increasing lean and report the unchanged start as new once
// the far end improves. Each sample is [signed value, x, y] in map metres.
export function distinctPeaks(samples, radius) {
  const kept = [];
  for (const p of samples.sort((a, b) => Math.abs(b[0]) - Math.abs(a[0]))) {
    if (!kept.some(q => Math.hypot(q[1] - p[1], q[2] - p[2]) <= radius)) kept.push(p);
  }
  return kept;
}
