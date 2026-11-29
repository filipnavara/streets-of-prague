import { carHandling, firstPersonOptions, setCarHandling, setFirstPersonOptions, vrSupported, type CarHandling, type FirstPersonOptions, type PlayerView } from './streetView.ts';
import { LANGS, getLang, onLang, setLang, t } from './i18n.ts';
import type { Lang } from './i18n.ts';
import type { Graphics, Choice, Reflections, Custom } from './graphics.ts';
import { MOST_FACTOR } from './graphics.ts';
import type { Bus } from './audio.ts';
import { BUSES } from './audio.ts';
import type { Kind } from './weather.ts';
import { describe } from './save.ts';
import type { Slot, SaveData } from './save.ts';
import * as telemetry from './telemetry.ts';
import { mapData } from './data.ts';
import { newsletterLink, newsletterOpen } from './newsletter.ts';
import { creditsOpen } from './credits.ts';
import { updateNotice } from './update.ts';
import { hapticsOn, setHaptics } from './haptics.ts';
import { touchDrive, setTouchDrive } from './touch.ts';
import { minimapOn, setMinimap } from './minimap.ts';
import { motionBlurOn, setMotionBlur } from './post.ts';
import { crashSlowMoOn, setCrashSlowMo } from './crashCam.ts';
import type { TouchDrive } from './touch.ts';
import { TUNNEL_VIEWS, tunnelView, setTunnelView } from './tunnelView.ts';
import type { TunnelView } from './tunnelView.ts';
import { feedbackLink, feedbackOpen } from './feedback.ts';
import { testVersionButton } from './testversion.ts';
import { apple, install, installWay, onInstallChange } from './install.ts';
import { LEVELS, difficulty, setDifficulty } from './difficulty.ts';
import type { Level } from './difficulty.ts';
import { STATIONS } from './radio.ts';
import { stationAllowed, setStationAllowed, stationDistribution, setStationDistribution } from './radio-preferences.ts';

declare const __APP_VERSION__: string; // set by vite.config.js
declare const __APP_BUILT__: string;
declare const __DATA_VERSION__: string;

// Two buttons in the top right corner: sound on or off, always in view, and the
// settings in a panel like the start screen's. The panel is a modal dialog, so keys
// don't reach the game while it's open; Escape, the cross or a click beside it closes
// it. M, G and P still work, and the buttons follow them. On a phone the credits move
// in here from that corner.
//
// The settings are split into tabs, so no list is long: the game itself (saves,
// difficulty, weather, language), what you see, how you control it, what you hear, and
// the rest. The panel opens on the tab it was left on.

const TABS = [
  { id: 'game', label: 'Game' },
  { id: 'display', label: 'Display' },
  { id: 'controls', label: 'Controls' },
  { id: 'sound', label: 'Sound' },
  { id: 'more', label: 'More' },
] as const;
type Tab = typeof TABS[number]['id'];

const GRAPHICS: { id: Choice; label: string }[] = [
  { id: 'auto', label: 'Auto' }, { id: 'ultra', label: 'Ultra' }, { id: 'high', label: 'High' }, { id: 'medium', label: 'Medium' }, { id: 'low', label: 'Low' }, { id: 'lowest', label: 'Lowest' }, { id: 'custom', label: 'Custom' },
];
// Custom's settings, one list each: what the player sees, and what it sets (graphics.ts).
// Some go past Ultra: the full pixel ratio, an 8192 shadow map and the furthest detail.
type Option = [string, Partial<Custom>];
// (A row with a key of its own also takes any factor up to MOST_FACTOR: "Other" shows a
// number field.)
type Free = 'crowd' | 'traffic';
const on = (yes: Partial<Custom>, no: Partial<Custom>): Option[] => [['On', yes], ['Off', no]];
const CUSTOM: [string, Option[], Free?][] = [
  ['Sharpness', [['Up to 0.75×', { maxRatio: 0.75 }], ['Up to 1×', { maxRatio: 1 }], ['Up to 1.5×', { maxRatio: 1.5 }], ['Up to 2×', { maxRatio: 2 }], ['The screen’s own, up to 3× (demanding)', { maxRatio: 3 }]]],
  ['View distance from the street', [['250 m', { view: 250 }], ['300 m', { view: 300 }], ['400 m', { view: 400 }], ['500 m', { view: 500 }], ['700 m (demanding)', { view: 700 }], ['1000 m (demanding)', { view: 1000 }]]],
  ['Texture filtering', [['Off', { aniso: 0 }], ['Half', { aniso: 0.5 }], ['As made', { aniso: 1 }], ['Double', { aniso: 2 }], ['Most (16×)', { aniso: 16 }]]],
  ['Texture resolution (from the next start)', [['Half', { textures: 'half' }], ['Full', { textures: 'full' }]]],
  ['Ground mesh in new tiles', [['Coarse (4 m)', { ground: 4 }], ['Normal (2 m)', { ground: 2 }], ['Fine (1 m, demanding)', { ground: 1 }]]],
  ['Street models from above', [['Off', { above: false }], ['When zoomed in (demanding)', { above: true }]]],
  ['Smooth edges (MSAA)', [['Off', { samples: 0 }], ['4×', { samples: 4 }]]],
  ['Sun shadows', [['Very coarse (512)', { shadowSize: 512 }], ['Coarse (1024)', { shadowSize: 1024 }], ['Normal (2048)', { shadowSize: 2048 }], ['Sharp (4096)', { shadowSize: 4096 }], ['Sharpest (8192, demanding)', { shadowSize: 8192 }]]],
  ['Shadow edges', [['Crisp', { shadowBlur: 1, softShadows: false }], ['Soft', { shadowBlur: 2, softShadows: false }], ['Softer further off', { shadowBlur: 2, softShadows: true }]]],
  ['Sun shadow updates', [['About 40 times a second', { sunEveryFrame: false }], ['Every frame (demanding)', { sunEveryFrame: true }]]],
  ['People’s shadows', [['Their own shape', { people: 'full' }], ['Simple', { people: 'simple' }]]],
  ['Shadows in lamplight', [['None', { cars: 0 }], ['Soft under cars', { cars: 1 }], ['Cars', { cars: 2 }], ['Cars, people, trams and posts', { cars: 3 }]]],
  ['Lamp shadow detail', [['Normal (1024)', { lampMap: 1024 }], ['Sharp (2048)', { lampMap: 2048 }]]],
  ['Light beams and glints', on({ lights: true }, { lights: false })],
  ['Glow round bright lights', on({ post: true }, { post: false })],
  ['AO (shade in corners and under cars)', [['Off', { ao: 0 }], ['Light', { ao: 1 }], ['Medium', { ao: 2 }], ['Strong', { ao: 3 }]]],
  ['Cars mirror the street', on({ probe: true }, { probe: false })],
  ['Grime, leaves and weathering', on({ look: true }, { look: false })],
  ['Detailed roofs', on({ roofs: true }, { roofs: false })],
  ['Chimneys and roof clutter', on({ clutter: true }, { clutter: false })],
  ['Leaves on tree crowns', on({ canopy: true }, { canopy: false })],
  ['Hedges and grass up close', on({ streetDetail: true }, { streetDetail: false })],
  ['Relief on kerbs, steps and rails', on({ closeRelief: true }, { closeRelief: false })],
  ['Detailed models up close', [['Lowest', { street: 'lowest' }], ['Low', { street: 'low' }], ['Medium', { street: 'medium' }], ['High', { street: 'high' }], ['Ultra', { street: 'ultra' }], ['Furthest (demanding)', { street: 'max' }]]],
  ['People in the streets', [['A quarter', { crowd: 0.25 }], ['Half', { crowd: 0.5 }], ['Three quarters', { crowd: 0.75 }], ['As usual', { crowd: 1 }], ['1.5× (demanding)', { crowd: 1.5 }], ['Double (demanding)', { crowd: 2 }]], 'crowd'],
  ['Moving cars', [['A quarter', { traffic: 0.25 }], ['Half', { traffic: 0.5 }], ['Three quarters', { traffic: 0.75 }], ['As usual', { traffic: 1 }], ['1.5× (demanding)', { traffic: 1.5 }], ['Double (demanding)', { traffic: 2 }]], 'traffic'],
];
const WEATHER: Record<Kind, string> = { clear: 'Clear', cloudy: 'Cloudy', rain: 'Rain', storm: 'Thunderstorm', mist: 'Mist', snow: 'Snow' };

const TUNNEL_LABEL: Record<TunnelView, string> = { normal: 'Usual view', wide: 'Wider view', full: 'Whole tunnel' };

const LEVEL: Record<Level, string> = { easy: 'Easy', normal: 'Normal', hard: 'Hard' };

const MIX: Record<Bus, string> = { engine: 'Engine', tyres: 'Tyres', traffic: 'Traffic around you', horns: 'Horns and sirens', trams: 'Trams', city: 'City and birds', weather: 'Rain and wind', radio: 'Car radio', bangs: 'Bangs' };

const STATISTICS = 'Anonymous statistics';

const SPEAKER = '<path d="M4 9h4l5-4v14l-5-4H4z" fill="currentColor"/>';
const WAVES = '<path d="M16 8.5a5 5 0 0 1 0 7M18.5 6a8.5 8.5 0 0 1 0 12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square"/>';
const CROSS = '<path d="M16 9l6 6M22 9l-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square"/>';
const SLIDERS = '<path d="M3 7h10M19 7h2M3 17h4M13 17h8" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square"/><path d="M16 4.5v5M10 14.5v5" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="square"/>';
const BUBBLE = '<path d="M4 5h16v11h-9l-4 4v-4H4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="miter"/>';
const EXPAND = '<path d="M4 9V4h5M15 4h5v5M20 15v5h-5M9 20H4v-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square"/>';
const SHRINK = '<path d="M9 4v5H4M20 9h-5V4M15 20v-5h5M4 15h5v5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="square"/>';
const icon = (paths: string) => `<svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true">${paths}</svg>`;

const el = (tag: string, cls: string, parent: HTMLElement, text = '') => {
  const e = document.createElement(tag);
  e.className = cls;
  if (text) e.textContent = text;
  parent.appendChild(e);
  return e;
};

const storedTab = (): Tab => {
  try {
    const saved = localStorage.getItem('settingsTab');
    if (TABS.some((tab) => tab.id === saved)) return saved as Tab;
  } catch { /* no storage: the first tab */ }
  return 'game';
};

export function setupSettings({ sound, graphics, weather, saves, cameraChoice }: {
  sound: { on: boolean; volumes: Record<Bus, number>; setVolume: (b: Bus, v: number) => void; toggle: () => void; radioOn: boolean; setRadio: (on: boolean) => void; anc: boolean; setAnc: (on: boolean) => void };
  graphics: Graphics;
  cameraChoice: { get: () => PlayerView; set: (view: PlayerView) => void };
  weather: { kinds: Kind[]; get: () => Kind | 'auto'; set: (k: Kind | 'auto') => void };
  // Saved games: the list, saving the game as a new one, loading one (which restarts
  // the page, see main.ts), deleting one and starting again from the beginning.
  saves: { list: () => { slot: Slot; data: SaveData | null }[]; save: () => boolean | 'busy'; load: (slot: Slot) => boolean; remove: (slot: Slot) => boolean; newGame: () => boolean; exit: () => boolean };
}) {
  const corner = el('div', 'corner', document.body);
  // Full screen, where the browser allows it. In a phone's landscape it also locks the
  // screen that way, as far as the browser lets it. An iPhone's browser has no full
  // screen, so there the button points to the settings' Add to Home Screen instead;
  // the installed app opens full screen anyway, so on a phone or tablet it needs no
  // button. A computer always gets it: there the window can be in full screen with the
  // browser's toolbar still showing (Chrome on a Mac), and the button hides that too.
  const full = el('button', 'corner-btn', corner) as HTMLButtonElement;
  full.type = 'button';
  const fullHidden = () => matchMedia('(display-mode: fullscreen) and (pointer: coarse)').matches || !(document.fullscreenEnabled || installWay() === 'share');
  full.hidden = fullHidden();
  const orientation = screen.orientation as ScreenOrientation & { lock?: (o: string) => Promise<void> };
  full.addEventListener('click', async () => {
    full.blur();
    if (!document.fullscreenEnabled) {
      show('more');
      appBox.scrollIntoView({ block: 'center' });
      return;
    }
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else {
        await document.documentElement.requestFullscreen({ navigationUI: 'hide' });
        await orientation.lock?.('landscape').catch(() => {});
      }
    } catch { /* the browser said no */ }
  });
  document.addEventListener('fullscreenchange', () => {
    if (!document.fullscreenElement) orientation.unlock?.();
    update();
  });
  const mute = el('button', 'corner-btn', corner) as HTMLButtonElement;
  const open = el('button', 'corner-btn', corner) as HTMLButtonElement;
  mute.type = open.type = 'button';
  open.innerHTML = icon(SLIDERS);

  const box = el('dialog', 'settings', document.body) as HTMLDialogElement;
  const head = el('div', 'settings-head', box);
  const title = el('h2', '', head);
  const close = el('button', 'settings-close', head) as HTMLButtonElement;
  close.type = 'button';
  close.textContent = '×';

  // Text that follows the language, and the chips that follow the game's state.
  const relabel: (() => void)[] = [];
  const refresh: (() => void)[] = [];

  // The tabs, in the sticky head, and a panel for each below it.
  const tabBar = el('div', 'settings-tabs', head);
  tabBar.setAttribute('role', 'tablist');
  const panels = {} as Record<Tab, HTMLElement>;
  const tabButtons = {} as Record<Tab, HTMLButtonElement>;
  let tab: Tab = storedTab();
  const pickTab = (id: Tab) => {
    tab = id;
    try { localStorage.setItem('settingsTab', id); } catch { /* not kept */ }
    for (const { id: other } of TABS) {
      const on = other === id;
      tabButtons[other].setAttribute('aria-selected', String(on));
      tabButtons[other].tabIndex = on ? 0 : -1;
      panels[other].hidden = !on;
    }
    box.scrollTop = 0;
  };
  for (const { id, label } of TABS) {
    const b = el('button', 'settings-tab', tabBar) as HTMLButtonElement;
    b.type = 'button';
    b.id = `settings-tab-${id}`;
    b.setAttribute('role', 'tab');
    b.setAttribute('aria-controls', `settings-panel-${id}`);
    relabel.push(() => { b.textContent = t(label); });
    b.addEventListener('click', () => pickTab(id));
    tabButtons[id] = b;
    const p = el('div', 'settings-rows', box);
    p.id = `settings-panel-${id}`;
    p.setAttribute('role', 'tabpanel');
    p.setAttribute('aria-labelledby', b.id);
    panels[id] = p;
  }
  // Left and right (and Home, End) move between the tabs, as in any tab list.
  tabBar.addEventListener('keydown', (e) => {
    const i = TABS.findIndex((x) => x.id === tab);
    const to = e.key === 'ArrowRight' ? i + 1 : e.key === 'ArrowLeft' ? i - 1 : e.key === 'Home' ? 0 : e.key === 'End' ? TABS.length - 1 : null;
    if (to === null) return;
    e.preventDefault();
    const next = TABS[(to + TABS.length) % TABS.length].id;
    pickTab(next);
    tabButtons[next].focus();
  });
  // An update ready to load shows whichever tab is open.
  updateNotice(box, 'settings-update');

  // Rows go into the panel named here.
  let rows = panels.game;

  function row<T extends string>(label: string, items: { id: T; label: () => string }[], current: () => T, pick: (id: T) => void) {
    const r = el('div', 'settings-row', rows);
    const name = el('span', 'settings-label', r);
    relabel.push(() => { name.textContent = t(label); });
    const chips = el('div', 'settings-chips', r);
    const buttons = items.map((it) => {
      const b = el('button', 'settings-chip', chips) as HTMLButtonElement;
      b.type = 'button';
      relabel.push(() => { b.textContent = it.label(); });
      b.addEventListener('click', () => { pick(it.id); if (label !== STATISTICS) telemetry.setting(label, it.id); update(); });
      return { b, id: it.id, label: it.label };
    });
    refresh.push(() => { for (const { b, id, label } of buttons) { b.setAttribute('aria-pressed', String(id === current())); b.textContent = label(); } });
    return r;
  }
  const onOff = (label: string, current: () => boolean, set: (on: boolean) => void) =>
    row(label, [{ id: 'on', label: () => t('On') }, { id: 'off', label: () => t('Off') }], () => (current() ? 'on' : 'off'), (id) => set(id === 'on'));

  const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
  const fixed = (s: string) => () => s;

  // ---- Game: the saved games, difficulty, weather and language.

  // The saved games: as many as you like. Loading one, deleting one and starting again
  // take a second press within 3 s, so progress isn't lost by accident.
  const savesBox = el('div', 'settings-row', rows);
  const savesName = el('span', 'settings-label', savesBox);
  relabel.push(() => { savesName.textContent = t('Saved games'); });
  let saveError = '';
  const saveStatus = el('p', 'settings-note', savesBox);
  saveStatus.setAttribute('role', 'status');
  refresh.push(() => { saveStatus.textContent = saveError ? t(saveError) : ''; saveStatus.hidden = !saveError; });
  // (`keep`: relabelled on a language change; the list's buttons aren't, since the list
  // is made again then.)
  const sure = (b: HTMLButtonElement, label: () => string, act: () => void, keep = true) => {
    let timer = 0;
    const reset = () => { clearTimeout(timer); timer = 0; b.textContent = label(); };
    b.addEventListener('click', () => {
      if (timer) { reset(); act(); update(); return; }
      b.textContent = t('Sure?');
      timer = window.setTimeout(reset, 3000);
    });
    if (keep) relabel.push(reset);
    reset();
  };
  const buttons = el('div', 'settings-chips', savesBox);
  const add = el('button', 'settings-chip', buttons) as HTMLButtonElement;
  add.type = 'button';
  relabel.push(() => { add.textContent = t('Save game'); });
  add.addEventListener('click', () => {
    const saved = saves.save();
    saveError = saved === 'busy' ? 'You can’t save the game right now. Try again once you’re back on your feet.'
      : saved ? '' : 'The browser couldn’t save your game. Keep this page open and try again.';
    update();
  });
  const again = el('button', 'settings-chip', buttons) as HTMLButtonElement;
  again.type = 'button';
  sure(again, () => t('New game'), () => {
    saveError = saves.newGame() ? '' : 'The browser couldn’t change your saved games. Your current game is still open. Try again.';
  });
  const leave = el('button', 'settings-chip', buttons) as HTMLButtonElement;
  leave.type = 'button';
  sure(leave, () => t('Exit to main menu'), () => {
    saveError = saves.exit() ? '' : 'The browser couldn’t save your game. Keep this page open and try again.';
  });
  const list = el('div', 'settings-saves', savesBox);
  // Made again only when what it shows has changed (a save, the language, the minutes
  // since), so a Load or Delete waiting on "Sure?" isn't undone by another setting.
  let shown = '';
  refresh.push(() => {
    const now = saves.list().map(({ slot, data }) => ({ slot, data, text: data ? describe(data) : t('A saved game this version can’t open') }));
    const key = JSON.stringify(now.map(({ slot, text }) => [slot, text, t('Load'), t('Delete')]));
    if (key === shown) return;
    shown = key;
    list.textContent = '';
    for (const { slot, data, text } of now) {
      const line = el('div', 'settings-slot', list);
      el('span', 'settings-slot-text', line, text);
      const load = el('button', 'settings-chip', line) as HTMLButtonElement;
      const del = el('button', 'settings-chip', line) as HTMLButtonElement;
      load.type = del.type = 'button';
      load.hidden = !data;
      sure(load, () => t('Load'), () => {
        saveError = saves.load(slot) ? '' : 'The saved game couldn’t be loaded. Your current game is still open. Try again.';
      }, false);
      sure(del, () => t('Delete'), () => {
        saveError = saves.remove(slot) ? '' : 'The browser couldn’t change your saved games. Your current game is still open. Try again.';
      }, false);
    }
  });

  row<Level>('Difficulty', LEVELS.map((l) => ({ id: l, label: () => t(LEVEL[l]) })), difficulty, setDifficulty);
  row<Kind | 'auto'>('Weather', [{ id: 'auto', label: () => t('Changing') }, ...weather.kinds.map((k) => ({ id: k, label: () => t(WEATHER[k]) }))], weather.get, weather.set);
  row<Lang>('Language', LANGS.map((l) => ({ id: l.id, label: fixed(l.label) })), getLang, setLang);

  // ---- Display: how the city is drawn, and what's shown over it.
  rows = panels.display;

  row<Choice>('Graphics', GRAPHICS.map((g) => ({ id: g.id, label: () => (g.id === 'auto' ? t('Auto ({tier})', { tier: t(cap(graphics.tier)).toLowerCase() }) : t(g.label)) })), () => graphics.choice, (id) => graphics.set(id));
  // Custom's own settings, under the row while it is chosen.
  const customBox = el('details', 'settings-radio', rows.lastElementChild as HTMLElement) as HTMLDetailsElement;
  customBox.open = true;
  const customSummary = el('summary', '', customBox);
  relabel.push(() => { customSummary.textContent = t('Custom graphics'); });
  const customNote = el('p', 'settings-note', customBox);
  relabel.push(() => { customNote.textContent = t('Starts from the level you were on. Settings marked demanding go past Ultra and need a fast graphics card.'); });
  refresh.push(() => { customBox.hidden = graphics.choice !== 'custom'; });
  for (const [label, options, free] of CUSTOM) {
    const line = el('label', 'settings-radio-station', customBox);
    const name = el('span', '', line), pick = el('select', 'settings-chip', line) as HTMLSelectElement;
    pick.dataset.custom = label;
    const items = options.map((_, i) => { const o = new Option('', String(i)); pick.add(o); return o; });
    // "Other": any factor, typed in (0 to MOST_FACTOR, in tenths).
    const other = free ? new Option('', 'other') : null;
    if (other) pick.add(other);
    const factor = free ? el('input', 'settings-chip settings-factor', line) as HTMLInputElement : null;
    if (factor) Object.assign(factor, { type: 'number', min: '0', max: String(MOST_FACTOR), step: '0.1', inputMode: 'decimal' });
    // (The crowd past what the page made room for at load.)
    const reload = free === 'crowd' ? el('p', 'settings-note', customBox) : null;
    relabel.push(() => {
      name.textContent = t(label); options.forEach(([text], i) => { items[i].textContent = t(text); });
      if (other) other.textContent = t('Other…');
      if (factor) factor.title = factor.ariaLabel = t('Times the usual');
      if (reload) reload.textContent = t('Reload the page for more people than this: the game made room for {n}× at the start.', { n: String(graphics.crowdRoom) });
    });
    pick.onchange = () => {
      if (pick.value === 'other') { update(); factor?.focus(); return; }
      graphics.setCustom(options[Number(pick.value)][1]); telemetry.setting('Custom: ' + label, options[Number(pick.value)][0]); update();
    };
    if (factor && free) factor.onchange = () => {
      const v = Math.round(Math.min(MOST_FACTOR, Math.max(0, Number(factor.value) || 0)) * 10) / 10;
      graphics.setCustom({ [free]: v }); telemetry.setting('Custom: ' + label, `${v}×`); update();
    };
    refresh.push(() => {
      const now = graphics.custom;
      const i = now ? options.findIndex(([, set]) => Object.entries(set).every(([k, v]) => now[k as keyof Custom] === v)) : -1;
      // (A typed factor that isn't one of the choices shows as Other, with its number.)
      if (other && (i < 0 || pick.value === 'other')) pick.value = 'other'; else pick.value = String(Math.max(0, i));
      if (factor && free) { factor.hidden = pick.value !== 'other'; if (document.activeElement !== factor) factor.value = String(now?.[free] ?? 1); }
      if (reload && free) reload.hidden = !((now?.[free] ?? 1) > graphics.crowdRoom);
    });
  }
  row<Reflections>('Wet streets', [{ id: 'none', label: () => t('No reflections') }, { id: 'lights', label: () => t('Lights reflect') }, { id: 'mirror', label: () => t('Full mirror (demanding)') }], () => graphics.reflections, (id) => graphics.setReflections(id));
  row('Water', [{ id: 'waves', label: () => t('Waves and reflections') }, { id: 'plain', label: () => t('Plain') }], () => (graphics.water ? 'waves' : 'plain'), (id) => graphics.setWater(id === 'waves'));
  onOff('Motion blur when driving', motionBlurOn, setMotionBlur);
  onOff('Minimap', minimapOn, setMinimap);
  row<TunnelView>('Tunnels', TUNNEL_VIEWS.map((v) => ({ id: v, label: () => t(TUNNEL_LABEL[v]) })), tunnelView, setTunnelView);

  // ---- Controls: the camera, the cars, and the touch screen.
  rows = panels.controls;

  const viewRow = row<PlayerView>('Camera view', [
    { id: 'overhead', label: () => t('From above') },
    { id: 'first', label: () => t('First person') },
    { id: 'third', label: () => t('Third person') },
    { id: 'vr', label: () => t('VR') },
  ], cameraChoice.get, cameraChoice.set);
  // VR only where the phone can show it (Chrome on Android, in a Cardboard-style headset).
  const vrChip = viewRow.querySelectorAll('button')[3] as HTMLButtonElement;
  vrChip.hidden = true;
  void vrSupported().then((ok) => { vrChip.hidden = !ok && cameraChoice.get() !== 'vr'; });
  const lookNote = el('p', 'settings-note', viewRow);
  const updateLookNote = () => {
    const view = cameraChoice.get();
    lookNote.hidden = view === 'overhead';
    lookNote.textContent = view === 'vr'
      ? t('Put the phone in a VR headset. You walk the way you look: steer with a gamepad, or look straight down for a moment to start or stop walking.')
      : t('Click the street and move the mouse to look around, swipe on a touchscreen, or use the right stick.');
  };
  refresh.push(updateLookNote);
  const walkSettings = el('details', 'settings-radio', viewRow);
  const walkSummary = el('summary', '', walkSettings);
  relabel.push(() => { walkSummary.textContent = t('First-person controls'); });
  refresh.push(() => { walkSettings.hidden = cameraChoice.get() !== 'first'; });
  const ranges = [
    ['fov', 'Field of view', 45, 80, 1, '°'],
    ['sensitivity', 'Look sensitivity', 25, 200, 5, '%'],
  ] as const;
  for (const [key, label, low, high, step, unit] of ranges) {
    const line = el('label', 'settings-mix', walkSettings);
    const name = el('span', '', line), slider = el('input', '', line) as HTMLInputElement;
    slider.type = 'range'; slider.min = String(low); slider.max = String(high); slider.step = String(step);
    slider.dataset.camera = key;
    const reading = el('span', 'settings-mix-pct', line);
    relabel.push(() => { name.textContent = t(label); });
    const read = () => { slider.value = String(firstPersonOptions[key]); reading.textContent = slider.value + unit; };
    slider.oninput = () => { setFirstPersonOptions({ [key]: Number(slider.value) }); read(); };
    refresh.push(read);
  }
  const motionLine = el('label', 'settings-radio-station', walkSettings);
  const motionTitle = el('span', '', motionLine), motion = el('select', 'settings-chip', motionLine) as HTMLSelectElement;
  motion.dataset.camera = 'motion';
  const motions = [['device', 'Use device setting'], ['gentle', 'Gentle movement'], ['steady', 'Keep steady']] as const;
  for (const [id,label] of motions) {
    const option = new Option('',id); motion.add(option);
    relabel.push(() => { option.textContent = t(label); });
  }
  relabel.push(() => { motionTitle.textContent = t('Walking camera'); });
  motion.onchange = () => setFirstPersonOptions({ motion: motion.value as FirstPersonOptions['motion'] });
  refresh.push(() => { motion.value = firstPersonOptions.motion; });
  const vrDistance = onOff('Shorter view in VR', () => firstPersonOptions.vrShortView, (on) => setFirstPersonOptions({ vrShortView: on }));
  const vrDistanceNote = el('p', 'settings-note', vrDistance);
  relabel.push(() => { vrDistanceNote.textContent = t('Limits the view to 120 m and adds haze to help VR run faster. Off keeps the usual 400 m view.'); });
  refresh.push(() => { vrDistance.hidden = cameraChoice.get() !== 'vr'; });
  const handlingRow = row<CarHandling>('Car handling', [
    { id: 'classic', label: () => t('Classic') },
    { id: 'realistic', label: () => t('Advanced') },
    { id: 'physical', label: () => t('Physical') },
  ], () => carHandling[cameraChoice.get()], handling => setCarHandling(cameraChoice.get(), handling));
  const handlingNote = el('p', 'settings-note', handlingRow);
  relabel.push(() => { handlingNote.textContent = t('Each camera view keeps its own handling.') + ' ' + t('Advanced handling gives cars, vans and pickups more gradual acceleration, longer stops and body roll.') + ' ' + t('Physical handling drives them as a body on four sprung wheels: they slide, go up on two wheels, jump and roll over as the forces have it.'); });
  // A big crash, a car in the air or over a bridge's edge, slowed and seen from the side (src/crashCam.ts).
  const slowRow = onOff('Crash slow motion', crashSlowMoOn, setCrashSlowMo);
  const slowNote = el('p', 'settings-note', slowRow);
  relabel.push(() => { slowNote.textContent = t('A hard crash, a car thrown into the air or over a bridge’s edge plays in slow motion, seen from the side. In the street views only.'); });
  // How the on-screen controls drive a car (src/touch.ts): with the pedals, or one-handed.
  if (matchMedia('(pointer: coarse)').matches || new URLSearchParams(location.search).has('touch')) {
    const r = row<TouchDrive>('Driving', [{ id: 'pedals', label: () => t('Stick and pedals') }, { id: 'stick', label: () => t('Stick only') }], touchDrive, setTouchDrive);
    const note = el('p', 'settings-note', r);
    relabel.push(() => { note.textContent = t('With the stick only, you drive with one thumb: push further to go faster, point behind the car to brake and turn round, let go to coast.'); });
  }
  // Only on a touch screen: a computer can't buzz.
  if (matchMedia('(pointer: coarse)').matches) onOff('Vibration', hapticsOn, setHaptics);

  // ---- Sound: on or off, the radio, and the mixer.
  rows = panels.sound;

  onOff('Sound', () => sound.on, (on) => { if (on !== sound.on) sound.toggle(); });
  const radioRow = onOff('Car radio', () => sound.radioOn, (on) => sound.setRadio(on));
  const radioDetails = el('details', 'settings-radio', radioRow);
  const radioSummary = el('summary', '', radioDetails);
  relabel.push(() => { radioSummary.textContent = t('Radio settings'); });
  const distributionLabel = el('label', 'settings-radio-station', radioDetails);
  const distributionName = el('span', '', distributionLabel);
  const distributionSelect = el('select', 'settings-chip', distributionLabel) as HTMLSelectElement;
  const equal = new Option('', 'random'), audience = new Option('', 'audience');
  distributionSelect.add(equal);
  distributionSelect.add(audience);
  relabel.push(() => {
    distributionName.textContent = t('Stations in new cars');
    equal.textContent = t('Equal chance');
    audience.textContent = t('By listener numbers');
  });
  distributionSelect.addEventListener('change', () => { setStationDistribution(distributionSelect.value === 'audience' ? 'audience' : 'random'); update(); });
  refresh.push(() => { distributionSelect.value = stationDistribution(); });
  const distributionNote = el('p', 'settings-note', radioDetails);
  const distributionText = () => {
    distributionNote.textContent = stationDistribution() === 'random'
      ? t('Each selected station has an equal chance. Cars you have already used keep their station.')
      : t('Stations with more daily listeners appear more often, using audience figures published in May 2026. Stations without comparable figures get the same small chance. Cars you have already used keep their station.');
  };
  relabel.push(distributionText);
  refresh.push(distributionText);
  const radioNote = el('p', 'settings-note', radioDetails);
  relabel.push(() => { radioNote.textContent = t('Choose the stations you want to hear. Unchecked stations are skipped in every car.'); });
  for (const station of STATIONS) {
    const label = el('label', 'settings-radio-station', radioDetails);
    const checkbox = el('input', '', label) as HTMLInputElement;
    checkbox.type = 'checkbox';
    el('span', '', label, station.name);
    checkbox.addEventListener('change', () => { setStationAllowed(station.id, checkbox.checked); update(); });
    refresh.push(() => { checkbox.checked = stationAllowed(station.id); });
  }
  const radioEmpty = el('p', 'settings-note', radioDetails);
  relabel.push(() => { radioEmpty.textContent = t('No stations selected. Select a station to hear the radio again.'); });
  refresh.push(() => { radioEmpty.hidden = STATIONS.some((station) => stationAllowed(station.id)); });
  onOff('Noise cancelling', () => sound.anc, (on) => sound.setAnc(on));

  // The mixer: one slider per group of sounds, from silent to twice as loud.
  const mixer = el('div', 'settings-row', rows);
  const mixName = el('span', 'settings-label', mixer);
  relabel.push(() => { mixName.textContent = t('Mixer'); });
  for (const b of BUSES) {
    const line = el('label', 'settings-mix', mixer);
    const name = el('span', '', line);
    const slider = el('input', '', line) as HTMLInputElement;
    const pct = el('span', 'settings-mix-pct', line);
    slider.type = 'range';
    slider.min = '0'; slider.max = '200'; slider.step = '5';
    slider.addEventListener('input', () => { sound.setVolume(b, Number(slider.value) / 100); pct.textContent = `${slider.value} %`; });
    slider.addEventListener('keydown', (e) => e.stopPropagation());
    relabel.push(() => { name.textContent = t(MIX[b]); });
    refresh.push(() => { slider.value = String(Math.round(sound.volumes[b] * 100)); pct.textContent = `${slider.value} %`; });
  }

  // ---- More: the app, statistics, feedback, the newsletter, credits and the version.
  rows = panels.more;

  // Installing the game as an app (src/install.ts), where the browser can.
  const appBox = el('div', 'settings-row', rows);
  const appName = el('span', 'settings-label', appBox);
  const appChips = el('div', 'settings-chips', appBox);
  const appGo = el('button', 'settings-chip', appChips) as HTMLButtonElement;
  appGo.type = 'button';
  appGo.addEventListener('click', () => { telemetry.did('installed the app'); install(); });
  const appNote = el('p', 'settings-note', appBox);
  const appText = () => {
    const way = installWay();
    appBox.hidden = !way;
    appGo.hidden = way !== 'prompt';
    appName.textContent = t('Play as an app');
    appGo.textContent = t('Install');
    appNote.textContent = way === 'share'
      ? t(apple && !document.fullscreenEnabled
        ? 'To play full screen on an iPhone, tap the Share button in the browser, then Add to Home Screen, and start the game from its icon.'
        : 'Tap the Share button in the browser, then Add to Home Screen. Started from its icon, the game opens full screen, without the browser’s bars.')
      : t('Puts the game on your home screen or desktop. It then opens full screen, without the browser’s bars.');
  };
  relabel.push(appText);
  refresh.push(appText);
  onInstallChange(() => { appText(); full.hidden = fullHidden(); });

  // Only where the game sends statistics at all (src/telemetry.ts).
  if (telemetry.available) {
    const r = onOff(STATISTICS, () => telemetry.enabled(), (on) => telemetry.setEnabled(on));
    const note = el('p', 'settings-note', r);
    relabel.push(() => { note.textContent = t('Tells us how well the game runs for you, which errors come up and what gets played. Nothing in it identifies you.'); });
  }

  const links = el('div', 'settings-links', rows);
  const feedback = feedbackLink(links, 'settings-news', { before: () => box.close(), extra: () => `Graphics: ${graphics.choice}${graphics.choice === 'auto' ? ` (${graphics.tier} now)` : ''} · ${graphics.api}` });
  newsletterLink(links, 'settings-news', { before: () => box.close() });
  // While the game is in beta, feedback is also one press away, beside the corner buttons.
  if (feedback) {
    const ask = el('button', 'corner-btn corner-feedback', corner) as HTMLButtonElement;
    ask.type = 'button';
    corner.prepend(ask);
    relabel.push(() => { ask.innerHTML = `${icon(BUBBLE)}<span>${t('Feedback')}</span>`; ask.title = ask.ariaLabel = t('Send feedback'); });
    ask.addEventListener('click', () => { ask.blur(); feedback(); });
  }

  testVersionButton(corner);

  // On a phone the credits live here (their corner has these buttons now).
  const credits = el('button', 'settings-credits', links) as HTMLButtonElement;
  credits.type = 'button';
  relabel.push(() => { credits.textContent = t('Credits, licences and privacy'); });
  credits.addEventListener('click', () => {
    box.close();
    document.getElementById('credits')?.click();
  });

  const version = el('p', 'settings-version', rows);
  // The map's version where it has one (Cloudflare), else the day it was built, which
  // is known once the map has loaded.
  const versionLine = () => { version.textContent = `${t('Version')} ${__APP_VERSION__} · ${__APP_BUILT__} · ${t('map data')} ${__DATA_VERSION__ || mapData.built.slice(0, 10) || 'local'}`; };
  relabel.push(versionLine);

  pickTab(tab);

  function update() {
    mute.innerHTML = icon(SPEAKER + (sound.on ? WAVES : CROSS));
    mute.setAttribute('aria-pressed', String(!sound.on));
    mute.title = mute.ariaLabel = sound.on ? t('Sound on (M)') : t('Sound off (M)');
    open.title = open.ariaLabel = t('Settings');
    const on = !!document.fullscreenElement;
    full.innerHTML = icon(on ? SHRINK : EXPAND);
    full.title = full.ariaLabel = on ? t('Leave full screen') : t('Full screen');
    title.textContent = t('Settings');
    close.ariaLabel = t('Close');
    versionLine();
    for (const f of refresh) f();
  }
  onLang(() => { for (const f of relabel) f(); update(); });

  mute.addEventListener('click', () => {
    mute.blur(); // or Space, the handbrake, would press it again
    sound.toggle();
    update();
  });
  // Opens on the tab it was left on, or on the one asked for.
  const show = (on?: Tab) => {
    update();
    if (on) pickTab(on);
    telemetry.did('opened the settings');
    box.showModal();
  };
  open.addEventListener('click', () => { open.blur(); show(); });
  close.addEventListener('click', () => box.close());
  // While it's open, keys don't reach the game (Escape still closes it).
  box.addEventListener('keydown', (e) => e.stopPropagation());
  box.addEventListener('click', (e) => {
    const r = box.getBoundingClientRect();
    if (e.target === box && (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom)) box.close();
  });
  // The game stays paused when settings hand over to another modal panel.
  const api = { get open() { return box.open || feedbackOpen() || newsletterOpen() || creditsOpen(); }, show: () => show() };
  // M, G and P change these from the keyboard: look again once the game has.
  window.addEventListener('keydown', (e) => { if (['KeyM', 'KeyG', 'KeyP'].includes(e.code)) setTimeout(update); });
  return api;
}
