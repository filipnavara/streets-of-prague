import * as THREE from 'three';
import { SIGN_WORDS } from './facadeFinishes.ts';

// Shop signs lettered with the shop's own name from OpenStreetMap (shops.json's "names",
// mappedFrontages.ts), each drawn once on a canvas in one of a few kinds Prague's streets
// are full of, and copied into a slot of one atlas texture the street facades read
// (webgpu/buildings.ts). Only on WebGPU: elsewhere signs keep their trade's word.
//
// A slot is SLOT[0] x SLOT[1] texels: its upper half the sign as it looks by day, its lower
// half what of it lights up after dark (white for full glow, black for none). Its first
// INFO columns carry, in red, the hour the shop closes, times 5 (closesAt), read at level 0.
// Slot 0 is never used: a sign without one keeps its word. The slots are shared by name and
// trade, counted by the walls that use them, and reused oldest first once no wall does.

export const ATLAS = 2048, SLOT = [512, 128] as const, INFO = 4;
const COLS = ATLAS / SLOT[0], ROWS = ATLAS / SLOT[1], SLOTS = COLS * ROWS;
// Mip levels written for each slot (512 x 128 down to 8 x 2); the shader reads no finer.
export const SIGN_LEVELS = 7;

export const signAtlas = new THREE.DataTexture(new Uint8Array(ATLAS * ATLAS * 4), ATLAS, ATLAS, THREE.RGBAFormat, THREE.UnsignedByteType);
signAtlas.colorSpace = THREE.SRGBColorSpace;
signAtlas.generateMipmaps = true;
signAtlas.minFilter = THREE.LinearMipmapLinearFilter;
signAtlas.magFilter = THREE.LinearFilter;
signAtlas.anisotropy = 4;
signAtlas.needsUpdate = true;

type Copier = { copyTextureToTexture(src: THREE.Texture, dst: THREE.Texture, region: THREE.Box2 | null, at: THREE.Vector2 | null, srcLevel?: number, dstLevel?: number): void };
let renderer: Copier | null = null;
// Set once the WebGPU renderer is up (configureRenderer in webgpu.ts); the window banners
// are drawn then.
export function setSignRenderer(r: Copier) {
  renderer = r;
  canvases();
  BANNERS.forEach((b, i) => { drawBanner(...b); place(i + 1); });
}
export const signsActive = () => !!renderer;

// When a trade closes when OSM doesn't say: bars and pubs late, cafés and restaurants at
// ten or eleven, shops at six.
const LATE: Record<string, number> = { BAR: 26, PIVNICE: 25, RESTAURACE: 23, 'KAVÁRNA': 21, BISTRO: 23, 'SMĚNÁRNA': 23, ZMRZLINA: 21, 'LÉKÁRNA': 19 };
export const closingHour = (closes: number, word: number) => closes >= 0 ? closes : LATE[SIGN_WORDS[word] ?? ''] ?? 18.5;

// ---- Drawing ----

const pickOf = (seed: number) => (salt: number) => {
  let h = Math.imul(seed ^ Math.imul(salt, 0x9e3779b1), 0x85ebca6b);
  h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
};
const hashName = (s: string) => { let h = 2166136261; for (let i = 0; i < s.length; i++) h = Math.imul(h ^ s.charCodeAt(i), 16777619); return h >>> 0; };
const choose = <T>(r: number, list: readonly T[]) => list[Math.min(list.length - 1, Math.floor(r * list.length))];

// Typefaces a sign painter, a plastics firm or a neon shop would use; each list falls back
// to what the device has.
const SERIF = ["Georgia, 'Times New Roman', serif", "'Didot', 'Bodoni 72', Georgia, serif", "'Palatino', 'Book Antiqua', serif"];
const SANS = ["'Arial Black', 'Helvetica Neue', Arial, sans-serif", "Futura, 'Trebuchet MS', sans-serif", "'Helvetica Neue', Helvetica, Arial, sans-serif", "Verdana, 'DejaVu Sans', sans-serif", "Impact, 'Arial Narrow', sans-serif"];
const SCRIPT = ["'Brush Script MT', 'Snell Roundhand', 'Segoe Script', cursive", "'Marker Felt', 'Comic Sans MS', cursive", "'Pacifico', 'Snell Roundhand', cursive"];
const BOARDS = ['#1f3a2b', '#4f1a1f', '#1b2640', '#141414', '#3a2a1c', '#e9e0c9', '#2b2b2b', '#5b4a2e'];
const GILT = ['#d9bf7a', '#efe6cf', '#ffffff', '#c9a45a'];
const PLASTIC: [string, string][] = [['#ffffff', '#c8102e'], ['#ffd200', '#111111'], ['#c8102e', '#ffffff'], ['#0b4ea2', '#ffffff'],
  ['#00843d', '#ffffff'], ['#ffffff', '#0b4ea2'], ['#111111', '#ffd200'], ['#e4007c', '#ffffff'], ['#ff6a00', '#ffffff'], ['#ffffff', '#111111']];
const NEON = ['#ff3ea5', '#ff2a1a', '#3d7bff', '#29ff7a', '#ffae1a', '#b04bff', '#2ee6ff'];

const W = SLOT[0], H = SLOT[1] / 2;
// (Made when the renderer is set, not on import: the facade checks run without a page.)
let base: HTMLCanvasElement, g: CanvasRenderingContext2D;

// The largest size of `font` (a CSS font with {size}) at which `text` fits `width`.
function fit(text: string, font: string, width: number, size: number, least = 12) {
  for (; size > least; size -= 2) { g.font = font.replace('{size}', `${size}px`); if (g.measureText(text).width <= width) return size; }
  g.font = font.replace('{size}', `${least}px`);
  return least;
}
// `glow`: how bright what lights up glows, 0-1 (the shader scales it).
function letters(text: string, font: string, colour: string, x: number, y: number, width: number, size: number, glow: number, stroke = 0) {
  fit(text, font, width, size);
  g.textAlign = 'center'; g.textBaseline = 'middle';
  for (const [dy, fill] of [[0, colour], [H, glow ? `rgba(255,255,255,${glow})` : '#000']] as const) {
    if (stroke) { g.lineWidth = stroke; g.lineJoin = 'round'; g.strokeStyle = fill; g.strokeText(text, x, y + dy, width); }
    else { g.fillStyle = fill; g.fillText(text, x, y + dy, width); }
  }
}
function panel(colour: string, glow: number) {
  g.fillStyle = colour; g.fillRect(0, 0, W, H);
  g.fillStyle = glow ? `rgba(255,255,255,${glow})` : '#000'; g.fillRect(0, H, W, H);
}

export type SignKind = 'painted' | 'lightbox' | 'neon' | 'channel' | 'exchange';
const NEON_TRADES = new Set(['BAR', 'PIVNICE', 'KAVÁRNA', 'BISTRO', 'VINOTÉKA', 'ZMRZLINA', 'CUKRÁRNA']);
function kindOf(word: string, r: (s: number) => number): SignKind {
  if (word === 'SMĚNÁRNA') return 'exchange';
  if (NEON_TRADES.has(word) && r(1) < .55) return 'neon';
  if (word === 'LÉKÁRNA' || word === 'BANKA' || word === 'POTRAVINY' || word === 'ELEKTRO' || word === 'DROGERIE') return r(2) < .8 ? 'lightbox' : 'channel';
  return choose(r(3), ['painted', 'painted', 'lightbox', 'lightbox', 'lightbox', 'channel', 'channel', 'neon'] as const);
}

// Draws the sign into `base`. `word`: the trade's index in SIGN_WORDS (or -1).
function draw(name: string, word: number, closes: number) {
  const trade = SIGN_WORDS[word] ?? '', r = pickOf(hashName(name + '|' + trade));
  const kind = kindOf(trade, r);
  g.clearRect(0, 0, SLOT[0], SLOT[1]);
  const second = trade && trade !== name.toUpperCase() ? trade : '';
  if (kind === 'painted') {
    const board = choose(r(4), BOARDS), light = board === '#e9e0c9';
    panel(board, 0);
    g.strokeStyle = light ? '#3a2a1c' : choose(r(5), GILT); g.lineWidth = 2; g.strokeRect(6, 5, W - 12, H - 10);
    letters(name, `${r(6) < .3 ? 'italic ' : ''}bold {size} ${choose(r(7), SERIF)}`, light ? '#2b1d12' : choose(r(8), GILT), W / 2, H / 2 + 1, W - 40, 40, .55);
  } else if (kind === 'lightbox' || kind === 'exchange') {
    const [bg, ink] = kind === 'exchange' ? ['#ffd200', '#111111'] as const : trade === 'LÉKÁRNA' ? ['#00843d', '#ffffff'] as const : choose(r(9), PLASTIC);
    panel(bg, .5);
    const font = `bold {size} ${choose(r(10), SANS)}`;
    if (kind === 'exchange') {
      letters('SMĚNÁRNA · EXCHANGE', font, ink, W / 2, 20, W - 24, 26, .55);
      letters(r(11) < .5 ? '0 % PROVIZE · NO COMMISSION' : name, font, '#c8102e', W / 2, 47, W - 40, 18, .55);
    } else if (second && r(12) < .55) {
      letters(name, font, ink, W / 2, 25, W - 28, 34, .6);
      letters(second, font, ink, W / 2, 52, W - 120, 15, .6);
    } else letters(name, font, ink, W / 2, H / 2 + 1, W - 28, 42, .6);
    // A plastic box's darker rim.
    g.strokeStyle = 'rgba(0,0,0,.35)'; g.lineWidth = 4; g.strokeRect(2, 2, W - 4, H - 4);
    g.strokeStyle = '#000'; g.strokeRect(2, H + 2, W - 4, H - 4);
  } else if (kind === 'channel') {
    panel(choose(r(13), ['#2a2a2a', '#151515', '#3b3b3b', '#d8d4cb']), 0);
    letters(name.toUpperCase(), `bold {size} ${choose(r(14), SANS)}`, choose(r(15), ['#ffffff', '#ffffff', '#e9d7a0', '#d8352a']), W / 2, H / 2 + 1, W - 30, 42, .85);
  } else {
    panel('#121212', 0);
    const tube = choose(r(16), NEON), font = `${r(17) < .6 ? choose(r(18), SCRIPT) : `bold ${choose(r(19), SANS)}`}`;
    letters(name, `{size} ${font}`, tube, W / 2, H / 2 + 2, W - 36, 44, 1, 3.2);
  }
  // The hour it closes, for the shader (closesAt).
  g.fillStyle = `rgb(${Math.round(Math.min(255, closingHour(closes, word) * 5))},0,0)`; g.fillRect(0, 0, INFO, SLOT[1]);
}

// Banners shops tape inside their windows, in the first slots, the same for every shop
// (webgpu/buildings.ts windowFilm): sales, a shop just opened, one to let. [text, small
// text, background, ink]
export const BANNERS: [string, string, string, string][] = [
  ['SLEVA AŽ -50 %', 'NA VYBRANÉ ZBOŽÍ', '#d7141a', '#ffffff'], ['VÝPRODEJ', 'VŠE MUSÍ PRYČ', '#ffd200', '#d7141a'],
  ['AKCE 1+1 ZDARMA', '', '#e30613', '#ffef00'], ['NOVĚ OTEVŘENO', '', '#00843d', '#ffffff'],
  ['PRONAJMU', 'tel. 777 000 000', '#ffffff', '#c8102e'],
];
export const LET_BANNER = BANNERS.length; // the last: a window to let
function drawBanner(text: string, small: string, bg: string, ink: string) {
  g.clearRect(0, 0, SLOT[0], SLOT[1]);
  panel(bg, 0);
  const font = `bold {size} ${SANS[0]}`;
  if (small) { letters(text, font, ink, W / 2, 25, W - 30, 36, 0); letters(small, font, ink, W / 2, 53, W - 120, 14, 0); }
  else letters(text, font, ink, W / 2, H / 2 + 1, W - 30, 42, 0);
  g.fillStyle = '#000'; g.fillRect(0, 0, INFO, SLOT[1]);
}

// ---- Slots ----

let levels: { c: HTMLCanvasElement; g: CanvasRenderingContext2D; t: THREE.CanvasTexture }[] = [];
function canvases() {
  base = document.createElement('canvas'); base.width = SLOT[0]; base.height = SLOT[1];
  g = base.getContext('2d')!;
  levels = Array.from({ length: SIGN_LEVELS }, (_, k) => {
    const c = document.createElement('canvas'); c.width = SLOT[0] >> k; c.height = SLOT[1] >> k;
    const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.flipY = false; t.generateMipmaps = false;
    t.minFilter = t.magFilter = THREE.LinearFilter;
    return { c, g: c.getContext('2d')!, t };
  });
}
const key = new Map<string, number>(), owner: (string | null)[] = Array(SLOTS).fill(null), uses = new Int32Array(SLOTS), last = new Float64Array(SLOTS);

// A slot showing `name` for trade `word` closing at `closes` (-1 not known), counted as
// used until release(); 0 when there's none free or signs aren't on.
export function acquire(name: string, word: number, closes: number): number {
  if (!renderer || !name) return 0;
  const k = `${name}|${word}|${closes}`;
  let slot = key.get(k);
  if (slot === undefined) {
    let best = -1;
    for (let s = BANNERS.length + 1; s < SLOTS; s++) if (!uses[s] && (best < 0 || last[s] < last[best])) best = s;
    if (best < 0) return 0;
    if (owner[best]) key.delete(owner[best]!);
    slot = best; owner[slot] = k; key.set(k, slot);
    draw(name, word, closes);
    place(slot);
  }
  uses[slot]++; last[slot] = performance.now();
  return slot;
}
// Copies what `base` holds into `slot` and its smaller levels.
function place(slot: number) {
  const x = (slot % COLS) * SLOT[0], y = Math.floor(slot / COLS) * SLOT[1];
  for (const [i, l] of levels.entries()) {
    l.g.clearRect(0, 0, l.c.width, l.c.height);
    l.g.imageSmoothingQuality = 'high';
    l.g.drawImage(base, 0, 0, l.c.width, l.c.height);
    l.t.needsUpdate = true;
    renderer!.copyTextureToTexture(l.t, signAtlas, null, new THREE.Vector2(x >> i, y >> i), 0, i);
  }
}
export function release(slot: number) {
  if (slot > 0 && uses[slot] > 0) { uses[slot]--; last[slot] = performance.now(); }
}
