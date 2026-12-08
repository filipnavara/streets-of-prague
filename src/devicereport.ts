// What a feedback message says about the device (feedback.ts), beyond the browser's own
// description of itself: that is frozen in Chrome ("Android 10; K", "Mac OS X 10_15_7")
// and names no phone, so Chromium browsers are asked for the real system version, the
// model and their full version (client hints; Safari and Firefox don't answer). With them:
// memory and processor cores as the browser rounds them, the WebGPU adapter as it describes
// itself, the processor load Chrome reports (high when the phone is hot or busy), the
// JavaScript memory in use, and when the graphics device or WebGL context was lost, with the
// browser's reason and the graphics memory the game had asked for at that moment.
import { gpuMemoryReport } from './gpumemory.ts';

type Hints = { platform?: string; platformVersion?: string; model?: string; architecture?: string; bitness?: string; fullVersionList?: { brand: string; version: string }[] };
type UAData = { getHighEntropyValues?(hints: string[]): Promise<Hints> };

let adapter = '';
// The WebGPU adapter's own words (renderer.ts).
export function setAdapter(info: { vendor?: string; architecture?: string; device?: string; description?: string } | undefined) {
  if (info) adapter = [info.vendor, info.architecture, info.device, info.description].filter(Boolean).join(', ');
}

const lost: string[] = [];
let webgpu = false;
export function usingWebGPU(on: boolean) { webgpu = on; }
// The graphics device (WebGPU) or context (WebGL) lost, and why.
export function graphicsLost(why: string) {
  const memory = webgpu ? ` · graphics memory then: ${gpuMemoryReport(true)}` : '';
  lost.push(`${Math.round(performance.now() / 1000)} s: ${why.slice(0, 200)}${memory}`);
  if (lost.length > 3) lost.shift();
}

// Chrome's processor load ('nominal', 'fair', 'serious', 'critical'), as it changes.
const pressure: string[] = [];
let watching = false;
export function watchDevice() {
  if (watching) return;
  watching = true;
  try {
    const Observer = (window as unknown as { PressureObserver?: new (cb: (records: { state: string }[]) => void) => { observe(source: string): Promise<void> } }).PressureObserver;
    if (!Observer) return;
    let last = '';
    void new Observer((records) => {
      const state = records[records.length - 1]?.state;
      if (!state || state === last) return;
      last = state;
      pressure.push(`${Math.round(performance.now() / 1000)} s ${state}`);
      if (pressure.length > 8) pressure.splice(1, 1);
    }).observe('cpu').catch(() => {});
  } catch {}
}

function windowsName(version: string) {
  const major = Number(version.split('.')[0]);
  return major >= 13 ? '11' : major > 0 ? '10' : version;
}

// The device's own lines, asked for when the form opens: the client hints may take a moment.
export async function deviceReport(): Promise<string[]> {
  const lines: string[] = [];
  try {
    const data = (navigator as { userAgentData?: UAData }).userAgentData;
    const hints = data?.getHighEntropyValues && await Promise.race([
      data.getHighEntropyValues(['platformVersion', 'model', 'architecture', 'bitness', 'fullVersionList']),
      new Promise<null>((resolve) => setTimeout(() => resolve(null), 1000)),
    ]);
    if (hints) {
      const brands = (hints.fullVersionList ?? []).filter((b) => !/not.?a.?brand/i.test(b.brand));
      const named = brands.filter((b) => b.brand !== 'Chromium');
      const system = hints.platform === 'Windows' ? `Windows ${windowsName(hints.platformVersion ?? '')}` : `${hints.platform ?? ''} ${hints.platformVersion ?? ''}`.trim();
      lines.push(`Device: ${hints.model || 'no model given'} · ${system} · ${(named.length ? named : brands).map((b) => `${b.brand} ${b.version}`).join(', ')}${hints.architecture ? ` · ${hints.architecture}${hints.bitness ? ` ${hints.bitness}-bit` : ''}` : ''}`);
    }
  } catch {}
  const nav = navigator as { deviceMemory?: number; hardwareConcurrency?: number };
  const heap = (performance as { memory?: { usedJSHeapSize: number; jsHeapSizeLimit: number } }).memory;
  const hardware = [
    nav.deviceMemory && `memory ${nav.deviceMemory} GB${nav.deviceMemory >= 8 ? ' or more' : ''}`,
    nav.hardwareConcurrency && `${nav.hardwareConcurrency} processor cores`,
    heap && `JavaScript memory ${Math.round(heap.usedJSHeapSize / 2 ** 20)} MB of ${Math.round(heap.jsHeapSizeLimit / 2 ** 20)}`,
  ].filter(Boolean);
  if (hardware.length) lines.push(`Hardware: ${hardware.join(' · ')}`);
  if (adapter) lines.push(`WebGPU adapter: ${adapter}`);
  if (webgpu) lines.push(`Graphics memory the game asked for: ${gpuMemoryReport(true)}`);
  if (pressure.length) lines.push(`Processor load (Chrome's estimate): ${pressure.join(', ')}`);
  lines.push(lost.length ? `Graphics lost (seconds since the page opened):\n${lost.map((l) => `  ${l}`).join('\n')}` : 'Graphics never lost');
  return lines;
}
