import { AVATARS } from './rocketboxClips.ts';
import { t } from './i18n.ts';

// Who you are in the street: one of the life-size avatars (rocketboxClips.ts), picked on
// the start screen (startscreen.ts) and remembered, or someone new each game. The picker
// is a poster like the loading screen's: the dark wedge with the cast's heads on it at the
// left, and the one in view large at the right, snipped from a print over the red band.
// The portraits are drawn from the avatars as the game shows them
// (assets/portraits/avatars/), so the clothes are their own, before any dye.

// What each one wears, to tell them apart in words (and for a screen reader).
const LOOKS: Record<string, string> = {
  'female-adult-01': 'Pink shirt and jeans',
  'female-adult-03': 'Red summer top',
  'female-adult-05': 'Tan blazer and blue shirt',
  'female-adult-08': 'Olive T-shirt and jeans',
  'female-adult-11': 'Brown jumper and pleated skirt',
  'female-adult-14': 'Grey wrap cardigan',
  'business-female-02': 'Burgundy suit and glasses',
  'male-adult-01': 'Striped polo shirt',
  'male-adult-04': 'Black jacket over a hoodie',
  'male-adult-07': 'Navy overshirt',
  'male-adult-10': 'Burgundy track jacket',
  'male-adult-13': 'Argyle zip cardigan',
  'male-adult-17': 'Cap and colour-block hoodie',
  'business-male-03': 'Dark suit and tie',
};

// An avatar by its place in AVATARS, or null for someone new each game.
export type Character = number | null;

export const lookOf = (c: number) => t(LOOKS[AVATARS[c][0]] ?? AVATARS[c][0]);
export const headOf = (c: number) => `portraits/avatars/${AVATARS[c][0]}-head.webp`;
const bigOf = (c: number) => `portraits/avatars/${AVATARS[c][0]}.webp`;

// The one picked last time (by name, so a changed list doesn't swap who you are).
export function savedCharacter(): Character {
  let name: string | null = null;
  try { name = localStorage.getItem('character'); } catch { /* none */ }
  const i = AVATARS.findIndex(([id]) => id === name);
  return i < 0 ? null : i;
}
export function saveCharacter(c: Character) {
  try {
    if (c === null) localStorage.removeItem('character');
    else localStorage.setItem('character', AVATARS[c][0]);
  } catch { /* not kept */ }
}

let box: HTMLDialogElement | null = null;

// Opens the picker over the start screen. Resolves with the one chosen (null: someone
// new each game), or undefined if it was closed without choosing (Esc, B, the cross).
// The cast's heads preview the one under the pointer or the focus; a click picks, and a
// second click on the picked one (or the button) takes it.
export function pickCharacter(root: HTMLElement, current: Character): Promise<Character | undefined> {
  const d = box ??= build();
  if (d.parentElement !== root) root.appendChild(d);
  const part = <T extends HTMLElement>(cls: string) => d.querySelector(`.${cls}`) as T;
  const big = part<HTMLImageElement>('cp-big'), unknown = part('cp-unknown'), look = part('cp-look');
  const go = part<HTMLButtonElement>('cp-go'), close = part<HTMLButtonElement>('cp-close'), grid = part('cp-grid');
  // The same skyline as the poster behind.
  const sky = root.querySelector<HTMLElement>('.ls-sky')?.style.backgroundImage;
  part('cp-sky').style.backgroundImage = sky ?? '';
  part('cp-title').textContent = t('Who do you want to be?');
  d.setAttribute('aria-label', t('Who do you want to be?'));
  close.setAttribute('aria-label', t('Close'));
  go.textContent = t('Choose');
  grid.setAttribute('aria-label', t('Character'));
  const tiles = [...grid.querySelectorAll<HTMLButtonElement>('.cp-tile')];
  const charOf = (b: HTMLElement): Character => b.dataset.c === 'random' ? null : Number(b.dataset.c);
  for (const b of tiles) {
    const c = charOf(b);
    b.setAttribute('aria-label', c === null ? t('Someone new each game') : lookOf(c));
  }

  let picked = current, shown: Character | undefined;
  const show = (c: Character) => {
    if (c === shown) return;
    shown = c;
    look.textContent = c === null ? t('Someone new each game') : lookOf(c);
    unknown.hidden = c !== null;
    big.hidden = c === null;
    if (c === null) return;
    big.classList.remove('in');
    big.onload = () => big.classList.add('in');
    big.src = bigOf(c);
    if (big.complete && big.naturalWidth) big.classList.add('in');
  };
  const mark = () => { for (const b of tiles) b.setAttribute('aria-checked', String(charOf(b) === picked)); };
  mark();
  show(picked);
  d.showModal();
  tiles.find((b) => charOf(b) === picked)?.focus();

  return new Promise((resolve) => {
    let chosen = false;
    const preview = (e: Event) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>('.cp-tile');
      show(b ? charOf(b) : picked);
    };
    const leave = () => { if (!grid.contains(document.activeElement)) show(picked); };
    const onClick = (e: Event) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>('.cp-tile');
      if (!b) return;
      const c = charOf(b);
      // (Armed: clicked once already while open, so this click takes it.)
      if (c === picked && b.dataset.armed) return finish(true);
      for (const o of tiles) delete o.dataset.armed;
      b.dataset.armed = '1';
      picked = c;
      mark();
      show(c);
    };
    const finish = (take: boolean) => {
      chosen = take;
      d.close();
    };
    const onClose = () => {
      grid.removeEventListener('pointerover', preview);
      grid.removeEventListener('focusin', preview);
      grid.removeEventListener('pointerleave', leave);
      grid.removeEventListener('click', onClick);
      d.removeEventListener('close', onClose);
      go.onclick = close.onclick = null;
      for (const o of tiles) delete o.dataset.armed;
      resolve(chosen ? picked : undefined);
    };
    grid.addEventListener('pointerover', preview);
    grid.addEventListener('focusin', preview);
    grid.addEventListener('pointerleave', leave);
    grid.addEventListener('click', onClick);
    d.addEventListener('close', onClose);
    go.onclick = () => finish(true);
    close.onclick = () => finish(false);
  });
}

function build() {
  const d = document.createElement('dialog');
  d.className = 'cp';
  d.innerHTML = `<div class="cp-sky"></div><div class="cp-wedge"></div>
    <div class="cp-hero"><div class="cp-cut"><img class="cp-big" alt="" decoding="async"><div class="cp-unknown" hidden>?</div></div></div>
    <div class="cp-stripe"></div><div class="cp-band"></div>
    <div class="cp-side">
      <h2 class="cp-title"></h2>
      <div class="cp-grid" role="radiogroup"></div>
      <div class="cp-bar"><span class="cp-look"></span><button type="button" class="cp-go"></button></div>
    </div>
    <button type="button" class="cp-close">×</button>`;
  const grid = d.querySelector('.cp-grid')!;
  const tile = (c: Character) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = 'cp-tile';
    b.setAttribute('role', 'radio');
    b.dataset.c = c === null ? 'random' : String(c);
    if (c === null) b.innerHTML = '<span class="cp-q">?</span>';
    else {
      const img = document.createElement('img');
      img.alt = '';
      img.decoding = 'async';
      img.src = headOf(c);
      b.appendChild(img);
    }
    grid.appendChild(b);
  };
  tile(null);
  AVATARS.forEach((_, i) => tile(i));
  return d;
}
