// A close-up doorway can arrive after the player has already stood on its steps.
// Let their next movement leave that overlap, without crossing any other obstacle.
export function leaveStepOverlap(x: number, y: number, vx: number, vy: number,
  stepAt: (x: number, y: number) => boolean, blocked: (x: number, y: number) => boolean,
  wallAt: (x: number, y: number) => boolean) {
  const speed = Math.hypot(vx, vy);
  if (speed < 0.1 || !stepAt(x, y)) return null;
  let left = false;
  for (let i = 1; i <= 16; i++) {
    const xx = x + vx / speed * i * .05, yy = y + vy / speed * i * .05;
    if (wallAt(xx, yy)) return null;
    const step = stepAt(xx, yy);
    if (left && step) return null;
    left ||= !step;
    if (!blocked(xx, yy)) return [xx, yy] as const;
  }
  return null;
}
