// Browser-only diagnostics. No telemetry: these records stay in the console.
const KEY = 'dev-police-log';
const host = typeof location === 'undefined' ? '' : location.hostname;
export const localPoliceDebug = host === 'localhost' || host.endsWith('.localhost') || host === '127.0.0.1' || host === '[::1]';
export let policeDebugOn = localPoliceDebug;
try {
  const saved = localStorage.getItem(KEY);
  if (saved !== null) policeDebugOn = saved === 'true';
} catch { /* storage is unavailable */ }

export function setPoliceDebug(on: boolean) {
  policeDebugOn = on;
  try { localStorage.setItem(KEY, String(on)); } catch { /* storage is unavailable */ }
  console.info(`[Police] Console log ${on ? 'enabled' : 'disabled'}`);
}

export function policeDebug(event: string, details: Record<string, unknown>) {
  if (policeDebugOn) console.info(`[Police] ${event}`, { seconds: +(performance.now() / 1000).toFixed(2), ...details });
}

// Continuous rubbing should produce one record a second per other car, not 60.
const contacts = new WeakMap<object, number>();
export function policeCollision(other: object, details: Record<string, unknown>) {
  if (!policeDebugOn) return;
  const now = performance.now();
  if (now - (contacts.get(other) ?? -Infinity) < 1000) return;
  contacts.set(other, now);
  policeDebug('Vehicle collision', details);
}
