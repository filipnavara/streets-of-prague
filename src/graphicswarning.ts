// A warning on the start screen when the game can't draw the way it's made to: the browser
// draws without the graphics card (hardware acceleration off, a missing driver, a virtual
// machine), or WebGPU didn't start and the game fell back to the old WebGL renderer, which
// is no longer kept up to date. Either can mean a game that runs at a few frames a second
// with no error anywhere, so the player hears why and what to try: where the reason is
// known (Chrome keeps WebGPU off on Samsung's Xclipse chips; Firefox, older Safari and
// older iOS don't have it), the warning says that instead of advice that wouldn't help. A
// graphics chip whose players mostly ended up on Lowest (graphics.ts, autoStart) gets a
// note that the game will probably be slow. renderer.ts and graphics.ts report it;
// ?renderer=webgl asks for WebGL on purpose and gets no warning.
import { onLang, t } from './i18n.ts';

export type Trouble = 'software' | 'webgl' | 'weak';
const RANK: Record<Trouble, number> = { weak: 0, webgl: 1, software: 2 }; // the worse stays

// Software renderers by the names browsers give them: Windows' WARP, Chrome's SwiftShader,
// Mesa's llvmpipe/softpipe/lavapipe, Apple's software renderer.
const SOFTWARE = /basic render|swiftshader|llvmpipe|softpipe|lavapipe|software/i;
export const isSoftware = (gpu: string) => SOFTWARE.test(gpu);

const TEXT = {
  software: 'This browser isn\'t using the graphics card, so the game will run very slowly. Turn on hardware acceleration in the browser\'s settings and restart the browser. If that doesn\'t help, update the graphics card driver.',
  webgl: 'This browser didn\'t start the game\'s usual graphics (WebGPU), so the game is using an older mode it isn\'t made for: it may run slowly or look wrong. The latest Chrome or Edge works best.',
  xclipse: 'Chrome doesn\'t yet offer the game\'s usual graphics (WebGPU) on phones with Samsung\'s own graphics chip, like this one, so the game is using an older mode it isn\'t made for: it may run slowly or look wrong. Updating the browser won\'t change that for now.',
  firefox: 'Firefox doesn\'t offer the game\'s usual graphics (WebGPU) on this system yet, so the game is using an older mode it isn\'t made for: it may run slowly or look wrong. The latest Chrome or Edge works best.',
  safari: 'This version of Safari doesn\'t have the game\'s usual graphics (WebGPU), so the game is using an older mode it isn\'t made for: it may run slowly or look wrong. Updating the system to version 26 or later adds it.',
  ios: 'Browsers on this version of iOS don\'t have the game\'s usual graphics (WebGPU), so the game is using an older mode it isn\'t made for: it may run slowly or look wrong. Updating to iOS 26 or later adds it.',
  weak: 'Most players with this graphics chip end up on the lowest graphics settings, so the game will probably run slowly here.',
};

let trouble: Trouble | null = null;
let gpuName = '';
const listeners: (() => void)[] = [];

// `gpu`: the graphics chip's name as the browser gives it, for a warning that names the reason.
export function reportTrouble(kind: Trouble, gpu = '') {
  if (trouble && RANK[trouble] > RANK[kind]) return;
  trouble = kind;
  if (gpu) gpuName = gpu;
  for (const f of listeners) f();
}

// Why WebGPU isn't there, where it can be told: only when the browser has none or offers no
// adapter (a WebGPU that failed to start gets the general advice).
function webglText() {
  if (!/no WebGPU/.test(webglReason)) return TEXT.webgl;
  const ua = navigator.userAgent;
  if (/Android/.test(ua) && /xclipse/i.test(gpuName)) return TEXT.xclipse;
  if (/Firefox\//.test(ua)) return TEXT.firefox;
  if (/iPhone|iPad/.test(ua)) return TEXT.ios; // (every browser there is Safari's engine)
  const safari = /Version\/(\d+)[\d.]* (Mobile\/\S+ )?Safari/.exec(ua);
  if (safari && !/Chrome|CriOS|FxiOS|EdgiOS/.test(ua) && Number(safari[1]) < 26) return TEXT.safari;
  return TEXT.webgl;
}
const troubleText = () => (trouble === 'webgl' ? webglText() : trouble ? TEXT[trouble] : '');

// For the feedback form: why the game is on WebGL, and whether it's drawn without the
// graphics card.
let webglReason = '';
export const whyWebGL = (why: string) => { webglReason = why; };
export function graphicsReport() {
  return [
    webglReason && `WebGL because ${webglReason}`,
    trouble === 'software' && 'Software rendering: the browser isn\'t using the graphics card',
    trouble === 'weak' && 'Warned before play: players with this graphics chip mostly end up on Lowest',
  ].filter(Boolean).join('\n');
}

// A line hidden until there's something to warn about.
export function graphicsWarning(parent: HTMLElement, cls: string) {
  const line = document.createElement('p');
  line.className = cls;
  line.hidden = true;
  line.setAttribute('role', 'status');
  parent.appendChild(line);
  const show = () => {
    line.hidden = !trouble;
    if (trouble) line.textContent = t(troubleText());
  };
  listeners.push(show);
  onLang(show);
  return line;
}

// In the game, once per device: the game is still slow on Lowest (Auto has gone all the way
// down, or the player chose it), or slow on a level the player chose. A card under the corner
// buttons that stays until it's closed. On Lowest it says what may help, for a phone or
// tablet or for a computer; on a chosen level, that Auto would lower the settings, with a
// button that switches to it (`toAuto`, graphics.ts). Without the graphics card it repeats
// that warning instead, as the one thing likely to help.
export type Slow = 'lowest' | 'level';
const SLOW_KEYS: Record<Slow, string> = { lowest: 'slow-hint', level: 'slow-hint-level' };
const SLOW_TEXT = {
  computer: 'The game is running slowly even at the lowest graphics settings. It draws a whole city in 3D, so it needs a fairly recent computer. It can help to plug in a laptop, close other tabs and apps, or make the window smaller.',
  phone: 'The game is running slowly even at the lowest graphics settings. It draws a whole city in 3D, so it needs a fairly recent phone or tablet. It can help to close other apps, turn off battery saver, and let the device cool down if it\'s warm.',
  level: 'The game is running slowly at these graphics settings. Auto lowers them until the game runs smoothly.',
};
const shown = new Set<Slow>();

export function slowHint(kind: Slow = 'lowest', toAuto?: () => void) {
  if (shown.has(kind)) return;
  shown.add(kind);
  try { if (localStorage.getItem(SLOW_KEYS[kind]) === 'seen') return; localStorage.setItem(SLOW_KEYS[kind], 'seen'); } catch { /* storage blocked: once per visit */ }
  const touch = matchMedia('(pointer: coarse)').matches;
  const offer = kind === 'level' && trouble !== 'software' && !!toAuto;
  const card = document.createElement('div');
  card.className = 'panel slow-hint';
  card.setAttribute('role', 'status');
  const text = document.createElement('p');
  const buttons = document.createElement('div');
  buttons.className = 'slow-hint-buttons';
  const button = (cls: string) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = cls;
    buttons.appendChild(b);
    return b;
  };
  const keep = button(offer ? 'news-go quiet' : 'news-go');
  const auto = offer ? button('news-go') : null;
  card.append(text, buttons);
  const label = () => {
    text.textContent = t(trouble === 'software' ? TEXT.software : kind === 'level' ? SLOW_TEXT.level : touch ? SLOW_TEXT.phone : SLOW_TEXT.computer);
    keep.textContent = t(offer ? 'Keep these settings' : 'Got it');
    if (auto) auto.textContent = t('Switch to Auto');
  };
  onLang(label);
  keep.addEventListener('click', () => card.remove());
  auto?.addEventListener('click', () => { card.remove(); toAuto?.(); });
  document.querySelector('.slow-hint')?.remove();
  document.body.appendChild(card);
}
