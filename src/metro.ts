import { MetroStreetMarker } from './metroMarker.ts';
import { worn, POLE_WEAR, GALVANISED } from './wear.ts';
import { padLabels } from './gamepad.ts';
import * as THREE from 'three';
import type { Point2 } from './map/geo.ts';
import type { Clock } from './clock.ts';
import { t } from './i18n.ts';
import { TICKETS, validity, kc } from './money.ts';
import type { TicketKind } from './money.ts';

interface Fares { valid(): boolean; afford(kind: TicketKind): boolean; buy(kind: TicketKind): boolean }
import { Track, Underground, DEPTH, type RailTunnel } from './underground.ts';
import { SurfaceTrain, railPoses, trainPictogram, type CarPose } from './railTrain.ts';
import type { Tracked } from './tiles.ts';

export interface MetroLine {
  ref: string; colour: string;
  // A train on the inner ring (trains.json, from pipeline/build_trains.py) rather than
  // the metro: every line ref that runs it, where its trains are going either way (to
  // the first station's end, to the last one's), and the tunnels on its track (m along).
  kind?: 'metro' | 'train';
  refs?: string[];
  towards?: [string, string];
  tunnels?: [number, number][];
  // The track, first station to last, and how far along it each station is (m); data
  // from before build_metro.py wrote them has neither.
  path?: Point2[];
  stations: { name: string; at: Point2; t: number; d?: number; entrances: Point2[] }[];
  perHour: Record<'weekday' | 'saturday' | 'sunday', number[]>;
}
// A walk from a railway station to a metro station near it (s: seconds).
export interface MetroTransfer { train: string; metro: string; s: number }
interface Station { name: string; entrances: Point2[]; lines: { line: MetroLine; i: number }[]; onMap: boolean; train: boolean }
// A tab of the station list: a metro line's stations, or the railway's.
interface Tab { label: string; colour: string; line: MetroLine | null; names: string[] }
// `placed`: moved out onto the pavement (see place()); `gone`: another of the
// station's entrances ended up in the same spot.
interface Entrance { x: number; y: number; station: Station; mesh: THREE.Group; street?: MetroStreetMarker; facing: number; shown: boolean; placed: boolean; gone: boolean }
// `walk`: the leg starts with a walk from another station (a change between a train and
// the metro); `then`: the ride ends with a walk on to the station you picked.
interface MetroLeg { line: MetroLine; i: number; j: number; walk?: { from: string; s: number }; then?: { to: string; s: number } }
// A stretch of the ride: the wait for a train, a change of line, or the ride from
// station a to the next one, b. `from`/`to` in game seconds; `real`: how many seconds
// it takes to watch.
interface MetroStep { kind: 'change' | 'wait' | 'ride'; leg: MetroLeg; from: number; to: number; real: number; a: number; b: number }
// The view during a ride: where to look (m), how fast that moves (m/s), the ground
// above the train, the hole round it and how high to watch from.
export interface MetroView { x: number; y: number; vx: number; vy: number; ground: number; floor: number; r: number; height: number }

// The metro (data/<area>_now/metro.json, from pipeline/build_metro.py). It runs
// underground, so here it's a way across town: walk up to an entrance (the M signs)
// and press E, pick a station on any line, and watch the ride with time passing
// quickly. The view follows your train along the real track deep under the streets,
// seen through a hole in the ground as in a road tunnel (underground.ts), stopping at
// every station on the way. The clock moves on by the
// real wait for a train, the travel time and any change of line, and you come up at
// one of the station's entrances. E skips to the end of the ride.

const REACH = 5; // m from an entrance
const MERGE = 6; // m: a station's entrances closer than this show as one sign
const TRANSFER = 180; // s to walk between lines at a change
const SLOWEST = 60; // without a track: at least this many game seconds per real second…
const LONGEST = 16; // …and a ride takes at most this many real seconds
const SHOW_WAIT = 3; // real seconds to watch the wait for a train (it pulls in at the end)…
const SHOW_CHANGE = 1.6; // …or a change of line
const APPROACH = 120; // m the train comes in from
const LEG_SECONDS = 25; // a leg of the ride takes about this long to watch…
const SLOW = 70, FAST = 140; // …at this many metres a second or more, and no faster
const HOP = 3; // real seconds at least from one station to the next…
const DWELL = 0.8; // …and standing at each
const HOLE = 62; // m round the train, opened in the ground (the train is 97 m long)
const PORTAL = 30; // m out of a railway tunnel where its track's height is taken (clear of the hillside over the mouth)
const PORTAL_EASE = 0.1; // m a frame a tunnel's mouth's height moves to a newly loaded one
const BOGIE_STEP = 2; // m a train's bogie moves at most between looks at what it's on (a deck or the ground below)

const chars: Record<string, string> = { '&': 'amp', '<': 'lt', '>': 'gt', '"': 'quot' };
const esc = (s: string) => String(s).replace(/[&<>"]/g, (c) => `&${chars[c]};`);
const mins = (s: number) => t('{n} min', { n: Math.max(1, Math.round(s / 60)) });

const isTrain = (line: MetroLine) => line.kind === 'train';
const PROFILE_STEP = 4; // m between a railway track's height samples
const GRADE = 0.035; // the steepest a railway climbs
const REACH_ALONG = 60; // m either way a height sample can hold the track up

// A train's track's heights, sampled every PROFILE_STEP m as the map loads by a probe
// walked along it in short steps, so it keeps to the level it's on (a bridge's deck
// over a river or a street). The ground under a railway varies far more than the
// track does (a viaduct's arches, the street beside an embankment), so the track's
// height is the highest it could be from the samples round it, climbing no steeper
// than GRADE: it rides on top of embankments and viaducts and never steps.
class RailProfile {
  raw: Float32Array;
  probe: Tracked = { x: 0, y: 0 };
  last = -1; // the sample the probe is at
  constructor(public track: Track, public skip: (d: number) => boolean) {
    this.raw = new Float32Array(Math.ceil(track.length / PROFILE_STEP) + 1).fill(NaN);
  }

  // Samples from `from` to `to` m along (going `dir`) where the map has loaded.
  fill(from: number, to: number, dir: number, ready: (x: number, y: number) => boolean, surface: (who: Tracked, x: number, y: number) => number) {
    const n = this.raw.length, clamp = (d: number) => Math.max(0, Math.min(n - 1, Math.round(d / PROFILE_STEP)));
    const a = clamp(from), b = clamp(to), step = dir < 0 ? -1 : 1;
    for (let i = a; i !== b + step; i += step) {
      if (!Number.isNaN(this.raw[i])) { this.last = i; continue; }
      const d = i * PROFILE_STEP, p = this.track.point(d);
      if (!ready(p.x, p.y) || this.skip(d)) { this.last = -1; continue; }
      // Carry on from the sample before, or start afresh 20 m back.
      const start = this.last === i - step ? d - step * PROFILE_STEP : d - step * 20;
      if (this.last !== i - step) this.probe.level = undefined;
      const k = Math.ceil(Math.abs(d - start) / BOGIE_STEP);
      let z = 0;
      for (let j = 1; j <= k; j++) {
        const q = this.track.point(start + (d - start) * j / k);
        this.probe.x = q.x;
        this.probe.y = q.y;
        z = surface(this.probe, q.x, q.y);
      }
      this.raw[i] = z;
      this.last = i;
    }
  }

  // The track's height `d` m along, or null with no samples near.
  height(d: number) {
    const reach = Math.ceil(REACH_ALONG / PROFILE_STEP), c = Math.round(d / PROFILE_STEP);
    let best = -Infinity;
    for (let i = Math.max(0, c - reach); i <= Math.min(this.raw.length - 1, c + reach); i++) {
      const z = this.raw[i];
      if (!Number.isNaN(z)) best = Math.max(best, z - GRADE * Math.abs(i * PROFILE_STEP - d));
    }
    return best === -Infinity ? null : best;
  }
}
const TRAIN_COLOUR = '#251E62'; // PID's colour for its trains
const short = (name: string) => name.replace(/^Praha[- ]/, ''); // for sorting the railway's stations

// The sign over an entrance: a white M on the line's colour, or a train for the
// railway's stations, seen from above.
const signs = new Map<string, THREE.MeshBasicMaterial>();
function signMaterial(colour: string, train = false) {
  const key = `${colour}${train ? ':train' : ''}`;
  if (!signs.has(key)) {
    const c = document.createElement('canvas');
    c.width = c.height = 64;
    const g = c.getContext('2d');
    if (!g) throw new Error('Cannot create metro sign canvas');
    g.fillStyle = colour;
    g.beginPath();
    g.roundRect(2, 2, 60, 60, 12);
    g.fill();
    if (train) trainPictogram(g, 32, 32, 46, '#fff', colour);
    else {
      g.fillStyle = '#fff';
      g.font = 'bold 46px system-ui, sans-serif';
      g.textAlign = 'center';
      g.textBaseline = 'middle';
      g.fillText('M', 32, 35);
    }
    const tex = new THREE.CanvasTexture(c);
    tex.colorSpace = THREE.SRGBColorSpace;
    signs.set(key, new THREE.MeshBasicMaterial({ map: tex, transparent: true }));
  }
  return signs.get(key)!;
}
const signGeometry = new THREE.PlaneGeometry(2.2, 2.2).rotateX(-Math.PI / 2);
const postGeometry = new THREE.BoxGeometry(0.16, 2.8, 0.16).translate(0, 1.4, 0);
const postMaterial = worn(new THREE.MeshLambertMaterial({ color: GALVANISED }), POLE_WEAR);
postMaterial.customProgramCacheKey = () => 'metro-post';

export class Metro {
  onTravelTime?: (seconds:number) => void;
  el: HTMLElement;
  scene: THREE.Scene;
  clock: Clock;
  inMap: (x: number, y: number) => boolean;
  ready: (x: number, y: number) => boolean;
  standAt: (x: number, y: number) => Point2;
  onArrive: (x: number, y: number, name: string, byTrain: boolean) => void | Promise<void>;
  onStation: (name: string) => void;
  lines: MetroLine[];
  tracks = new Map<MetroLine, Track>();
  stations: Map<string, Station>;
  entrances: Entrance[];
  active: boolean;
  phase: 'ticket' | 'pick' | 'ride' | 'arriving' | null;
  dodging = false; // going without a ticket, on this trip
  choice = 1; // the ticket screen's pick: a ticket (0 to 3, by TICKETS), or 4 to go in without
  fares: Fares | null;
  tab = 0;
  sel = 0;
  from: Station | null = null;
  dest: Station | null = null;
  note = '';
  steps: MetroStep[] = [];
  total = 0;
  t = 0; // game seconds into the ride
  k = 0; // the step it's at…
  r = 0; // …and real seconds into that
  pace = 1; // slower while the map ahead is still loading
  shown = '';
  // The tunnels and the train (see underground.ts), and the ground above them.
  under: Underground;
  ground = 0;
  terrain: (x: number, y: number) => number;
  announced = -1; // the step whose station has been announced
  tabs: Tab[] = [];
  walks = new Map<string, { to: string; s: number }[]>(); // between railway and metro stations
  byTrain = false; // the ride has a train in it (the police don't lose you on those)
  // A train on the inner ring: out in the open (railTrain.ts), the height of the track
  // under the view, and each bogie's place on the levels (a bridge's deck or the ground).
  rail: SurfaceTrain;
  surface: (who: Tracked, x: number, y: number) => number;
  trackZ = 0;
  private profiles = new Map<MetroLine, RailProfile>();
  private portals = new Map<string, number>(); // a railway tunnel's mouth's height, as shown (see tunnelsOf)

  // `inMap(x, y)`: whether a spot is on the map (you can only come up there);
  // `ready(x, y)`: whether the map there has loaded (or never will);
  // `terrain(x, y)`: the height of the ground there (once loaded); `standAt(x, y)`:
  // the nearest spot there where you can stand (once loaded);
  // `onArrive(x, y, name)`: take the player there; `onStation(name)`: the train
  // stops at a station on the way.
  // `surface(who, x, y)`: the height of whatever `who` is on there (a bridge's deck or
  // the ground; see World.groundFor), for a train in the open. `onArrive`'s `byTrain`:
  // a train was part of the ride.
  constructor(data: { lines: MetroLine[]; transfers?: MetroTransfer[] }, scene: THREE.Scene, el: HTMLElement, { clock, inMap, ready, terrain, surface, standAt, onArrive, onStation, fares }: {
    clock: Clock; inMap: (x: number, y: number) => boolean; ready: (x: number, y: number) => boolean;
    terrain: (x: number, y: number) => number; standAt: (x: number, y: number) => Point2;
    surface?: (who: Tracked, x: number, y: number) => number;
    onArrive: (x: number, y: number, name: string, byTrain: boolean) => void | Promise<void>; onStation: (name: string) => void;
    fares?: Fares;
  }) {
    this.fares = fares ?? null;
    this.el = el; this.scene = scene; this.clock = clock; this.inMap = inMap; this.ready = ready; this.terrain = terrain; this.standAt = standAt;
    this.surface = surface ?? ((_, x, y) => terrain(x, y));
    this.onArrive = onArrive; this.onStation = onStation;
    this.under = new Underground(scene);
    this.rail = new SurfaceTrain(scene);
    this.lines = data.lines;
    for (const line of this.lines) {
      if (line.path && line.path.length > 1 && line.stations.every((s) => typeof s.d === 'number')) this.tracks.set(line, new Track(line.path));
    }
    this.stations = new Map(); // name → { name, entrances, lines: [{ line, i }] }
    this.entrances = [];
    for (const line of this.lines) {
      line.stations.forEach((s, i) => {
        if (!this.stations.has(s.name)) this.stations.set(s.name, { name: s.name, entrances: s.entrances, lines: [], onMap: false, train: isTrain(line) });
        this.stations.get(s.name)!.lines.push({ line, i });
      });
    }
    for (const st of this.stations.values()) {
      st.onMap = st.entrances.some(([x, y]) => inMap(x, y));
      for (const [x, y] of st.entrances) {
        const mesh = new THREE.Group();
        const post = new THREE.Mesh(postGeometry, postMaterial);
        post.castShadow = true;
        const sign = new THREE.Mesh(signGeometry, signMaterial(st.lines[0].line.colour, st.train));
        sign.position.y = 2.85;
        mesh.add(post, sign);
        this.entrances.push({ x, y, station: st, mesh, facing: 0, shown: false, placed: false, gone: false });
      }
    }
    // The tabs: each metro line's stations, then the railway's stations together (the
    // trains' lines overlap too much to list them one by one).
    for (const line of this.lines) if (!isTrain(line)) this.tabs.push({ label: line.ref, colour: line.colour, line, names: line.stations.map((s) => s.name) });
    const rail = [...this.stations.values()].filter((s) => s.train).map((s) => s.name);
    if (rail.length) this.tabs.push({ label: '', colour: TRAIN_COLOUR, line: null, names: rail.sort((a, b) => short(a).localeCompare(short(b), 'cs')) });
    for (const w of data.transfers ?? []) {
      if (!this.stations.has(w.train) || !this.stations.has(w.metro)) continue;
      for (const [a, b] of [[w.train, w.metro], [w.metro, w.train]]) {
        if (!this.walks.has(a)) this.walks.set(a, []);
        this.walks.get(a)!.push({ to: b, s: w.s });
      }
    }
    this.active = false; // the metro screen is up
    this.phase = null; // 'pick' or 'ride'
    el.addEventListener('pointerdown', (e) => {
      const b = e.target instanceof Element ? e.target.closest<HTMLElement>('[data-act]') : null;
      if (!b) return;
      e.preventDefault();
      e.stopPropagation();
      const [act, arg] = (b.dataset.act ?? '').split(':');
      if (act === 'close') this.close();
      if (act === 'tab') { this.tab = +arg; this.sel = 0; this.render(); }
      if (act === 'buy') this.ticket(Number(arg));
      if (act === 'nobuy') this.ticket(null);
      if (act === 'go') this.go(this.tabs[this.tab].names[+arg]);
      if (act === 'skip') this.skip();
    });
  }

  // The station whose entrance you're standing at, if any.
  near(x: number, y: number) {
    let best: Station | null = null, bestD = REACH;
    for (const en of this.entrances) {
      if (en.gone) continue;
      const d = Math.hypot(en.x - x, en.y - y);
      if (d < bestD) { best = en.station; bestD = d; }
    }
    return best;
  }

  // Signs near the view, on the ground. Only those are in the scene: hidden ones
  // would still be gone through every frame, all 331 of them.
  sync(x: number, y: number, r: number, height: (x: number, y: number) => number, street = false) {
    for (const en of this.entrances) {
      const near = Math.abs(en.x - x) < r && Math.abs(en.y - y) < r;
      if (near && !en.placed) this.place(en);
      const show = near && !en.gone;
      if (show !== en.shown) {
        en.shown = show;
        if (show) this.scene.add(en.mesh);
        else { en.street?.detail(Infinity); this.scene.remove(en.mesh); }
      }
      if (show) {
        en.mesh.position.set(en.x, height(en.x, en.y), -en.y);
        en.mesh.children[0].visible = en.mesh.children[1].visible = !street;
        if (street && !en.street) {
          en.street = new MetroStreetMarker(en.station, en.facing);
          en.mesh.add(en.street);
        }
        if (en.street) {
          en.street.visible = street;
          en.street.detail(street ? (en.x - x) ** 2 + (en.y - y) ** 2 : Infinity);
        }
      }
    }
  }

  // Many entrances open from an arcade or a passage through a house, and the
  // timetable puts them inside it, where you can't walk: out onto the pavement in
  // front, once the map there has loaded. Two of a station's entrances that end up
  // together make one sign.
  private place(en: Entrance) {
    if (!this.ready(en.x, en.y)) return;
    const [oldX, oldY] = [en.x, en.y];
    [en.x, en.y] = this.standAt(oldX, oldY);
    const stop = en.station.lines[0], centre = stop.line.stations[stop.i].at;
    const moved = Math.hypot(en.x - oldX, en.y - oldY) > .3;
    en.facing = Math.atan2(en.x - (moved ? oldX : centre[0]), (moved ? oldY : centre[1]) - en.y);
    if (en.street) en.street.rotation.y = en.facing;
    en.placed = true;
    en.gone = this.entrances.some((o) => o !== en && o.station === en.station && o.placed && !o.gone && Math.hypot(o.x - en.x, o.y - en.y) < MERGE);
  }

  // Trips per hour on a line now, and the hour its trains start again when it's shut.
  perHour(line: MetroLine, clock = this.clock) { return line.perHour[clock.kind][clock.hour]; }
  opens(line: MetroLine) {
    for (let h = 1; h <= 24; h++) if (line.perHour[this.clock.kind][(this.clock.hour + h) % 24] > 0) return (this.clock.hour + h) % 24;
    return null;
  }

  shutNote(line: MetroLine) {
    return isTrain(line) ? t('No trains run from here now: the first leave after {hour}:00', { hour: this.opens(line) ?? 4 })
      : t('The metro isn’t running now: the first trains leave after {hour}:00', { hour: this.opens(line) ?? 4 });
  }

  open(station: Station) {
    this.from = station;
    this.active = true;
    this.dodging = false;
    const shut = station.lines.every(({ line }) => this.perHour(line) === 0) ? station.lines[0] : undefined;
    this.phase = this.fares && !this.fares.valid() && !shut ? 'ticket' : 'pick';
    this.choice = 1;
    this.note = shut ? this.shutNote(shut.line) : '';
    this.tab = Math.max(0, this.tabs.findIndex((tab) => (station.train ? !tab.line : tab.line === station.lines[0].line)));
    this.sel = Math.max(0, this.tabs[this.tab]?.names.indexOf(station.name) ?? 0);
    this.el.hidden = false;
    this.render();
  }

  close() {
    this.active = false;
    this.phase = null;
    this.el.hidden = true;
    this.el.classList.remove('riding');
    this.under.hide();
    this.rail.place(null);
  }

  // The ticket screen: buy one (if you can), or go in without.
  private ticket(pick: number | null) {
    if (this.phase !== 'ticket') return;
    if (pick !== null && !this.fares?.buy(TICKETS[pick])) return;
    this.dodging = pick === null;
    this.phase = 'pick';
    this.render();
  }

  // Keyboard, while the metro screen is up.
  key(code: string, repeat = false) {
    if (this.phase === 'ride' && !repeat && ['KeyE', 'Enter', 'Space'].includes(code)) this.skip();
    if (this.phase === 'ticket') {
      if (code === 'Escape' || code === 'Backspace') this.close();
      else if (/^Digit[1-4]$/.test(code)) this.ticket(Number(code.slice(5)) - 1);
      else if (code === 'Digit5') this.ticket(null);
      else if (['KeyW', 'ArrowUp'].includes(code)) { this.choice = (this.choice + TICKETS.length) % (TICKETS.length + 1); this.render(); }
      else if (['KeyS', 'ArrowDown'].includes(code)) { this.choice = (this.choice + 1) % (TICKETS.length + 1); this.render(); }
      else if (code === 'KeyE' || code === 'Enter' || code === 'Space') this.ticket(this.choice < TICKETS.length ? this.choice : null);
      return;
    }
    if (this.phase !== 'pick' || !this.tabs.length) return;
    const tabs = this.tabs.length, n = () => this.tabs[this.tab].names.length;
    if (code === 'Escape' || code === 'Backspace') this.close();
    else if (code === 'KeyA' || code === 'ArrowLeft') { this.tab = (this.tab + tabs - 1) % tabs; this.sel = Math.min(this.sel, n() - 1); }
    else if (code === 'KeyD' || code === 'ArrowRight') { this.tab = (this.tab + 1) % tabs; this.sel = Math.min(this.sel, n() - 1); }
    else if (code === 'KeyW' || code === 'ArrowUp') this.sel = (this.sel + n() - 1) % n();
    else if (code === 'KeyS' || code === 'ArrowDown') this.sel = (this.sel + 1) % n();
    else if (code === 'KeyE' || code === 'Enter' || code === 'Space') { this.go(this.tabs[this.tab].names[this.sel]); return; }
    this.render();
  }

  // The quickest way from here to a station, by the timetable: on any lines, metro or
  // train, changing where they meet or walking between a railway station and the metro
  // beside it. Waits count as half the time between trains, and each change TRANSFER
  // more. `open`: only lines running now.
  plan(to: string, open = true): MetroLeg[] | null {
    const from = this.from;
    if (!from || !this.stations.has(to)) return null;
    // On foot at a station (line -1), or on a line's train at its station i.
    interface Node { key: string; cost: number; station: string; line: number; i: number; prev: Node | null; walk?: number }
    const best = new Map<string, number>(), queue: Node[] = [];
    const push = (n: Node) => {
      if ((best.get(n.key) ?? Infinity) <= n.cost) return;
      best.set(n.key, n.cost);
      queue.push(n);
    };
    push({ key: from.name, cost: 0, station: from.name, line: -1, i: -1, prev: null });
    while (queue.length) {
      let m = 0;
      for (let k = 1; k < queue.length; k++) if (queue[k].cost < queue[m].cost) m = k;
      const n = queue.splice(m, 1)[0];
      if (n.cost > (best.get(n.key) ?? Infinity)) continue;
      if (n.line < 0 && n.station === to) return this.legs(n);
      if (n.line < 0) {
        for (const { line, i } of this.stations.get(n.station)!.lines) {
          const k = this.lines.indexOf(line), often = this.perHour(line);
          if (open && often === 0) continue;
          push({ key: `${n.station}|${k}`, cost: n.cost + 1800 / Math.max(often, 0.5) + (n.prev ? TRANSFER : 0), station: n.station, line: k, i, prev: n });
        }
        // One walk at a time, and none from where you start straight to where you're
        // going (that's just a walk).
        if (!n.walk) {
          for (const w of this.walks.get(n.station) ?? []) {
            if (w.to !== to || n.prev) push({ key: w.to, cost: n.cost + w.s, station: w.to, line: -1, i: -1, prev: n, walk: w.s });
          }
        }
      } else {
        const line = this.lines[n.line];
        push({ key: n.station, cost: n.cost, station: n.station, line: -1, i: -1, prev: n });
        for (const j of [n.i - 1, n.i + 1]) {
          const st = line.stations[j];
          if (st) push({ key: `${st.name}|${n.line}`, cost: n.cost + Math.abs(st.t - line.stations[n.i].t), station: st.name, line: n.line, i: j, prev: n });
        }
      }
    }
    return null;
  }

  // The legs of a way plan() found: each stretch on one line, with the walk before it.
  private legs(end: { station: string; line: number; i: number; prev: unknown; walk?: number }): MetroLeg[] | null {
    type Node = typeof end;
    const chain: Node[] = [];
    for (let n: Node | null = end; n; n = n.prev as Node | null) chain.unshift(n);
    const legs: MetroLeg[] = [];
    let walk: MetroLeg['walk'];
    chain.forEach((n, k) => {
      if (n.walk) walk = { from: chain[k - 1].station, s: n.walk };
      if (n.line < 0) return;
      if (chain[k - 1].line !== n.line) { legs.push({ line: this.lines[n.line], i: n.i, j: n.i, walk }); walk = undefined; }
      else legs[legs.length - 1].j = n.i;
    });
    if (walk && legs.length) legs[legs.length - 1].then = { to: end.station, s: walk.s };
    return legs.length ? legs : null;
  }

  go(to: string) {
    const dest = this.stations.get(to);
    if (!dest || dest === this.from || !dest.onMap) return;
    const legs = this.plan(to);
    if (!legs) {
      const shut = this.plan(to, false)?.find((l) => this.perHour(l.line) === 0);
      if (shut) {
        this.note = this.shutNote(shut.line);
        this.render();
      }
      return;
    }
    // The ride as a timeline: wait for the train, ride station by station, (change,
    // wait, ride). Game seconds by the timetable; the real seconds it takes to watch go
    // by the distance, where the track is known.
    let t = 0;
    const steps: MetroStep[] = [];
    legs.forEach((leg, n) => {
      const { line, i, j } = leg, st = line.stations, dir = j > i ? 1 : -1, tracked = this.tracks.has(line);
      if (n || leg.walk) steps.push({ kind: 'change', leg, from: t, to: (t += (n ? TRANSFER : 0) + (leg.walk?.s ?? 0)), real: SHOW_CHANGE * (leg.walk ? 1.5 : 1), a: i, b: i });
      const wait = Math.random() * (3600 / this.perHour(line));
      steps.push({ kind: 'wait', leg, from: t, to: (t += wait), real: SHOW_WAIT, a: i, b: i });
      const speed = Math.min(FAST, Math.max(SLOW, Math.abs((st[j].d ?? 0) - (st[i].d ?? 0)) / LEG_SECONDS));
      for (let a = i; a !== j; a += dir) {
        const b = a + dir, time = Math.abs(st[b].t - st[a].t);
        steps.push({ kind: 'ride', leg, from: t, to: (t += time), real: tracked ? Math.max(HOP, Math.abs(st[b].d! - st[a].d!) / speed) + DWELL : 0, a, b });
      }
    });
    const last = legs[legs.length - 1];
    if (last.then) steps.push({ kind: 'change', leg: last, from: t, to: (t += last.then.s), real: SHOW_CHANGE * 1.5, a: last.j, b: last.j });
    // Without a track, the whole ride in at most LONGEST seconds, as before.
    const rate = Math.max(SLOWEST, t / LONGEST);
    for (const s of steps) if (!s.real) s.real = (s.to - s.from) / rate;
    this.steps = steps;
    this.total = t;
    this.t = this.r = this.k = 0;
    this.pace = 1;
    this.announced = -1;
    this.byTrain = legs.some((l) => isTrain(l.line));
    this.portals.clear();
    const first = this.state();
    if (first) this.ground = this.trackZ = this.terrain(first.x, first.y);
    this.dest = dest;
    this.phase = 'ride';
    this.note = '';
    this.el.classList.add('riding');
    this.render();
  }

  // Every frame: the ride moves on, and so does the clock.
  update(dt: number) {
    if (this.phase !== 'ride') return;
    // Held back while the map along the track ahead is still loading.
    const ahead = this.loadedAhead();
    this.pace += ((ahead ? 1 : 0.15) - this.pace) * Math.min(1, dt * (ahead ? 2 : 6));
    this.r += dt * this.pace;
    while (this.k < this.steps.length && this.r >= this.steps[this.k].real) this.r -= this.steps[this.k++].real;
    const s = this.steps[this.k];
    this.moveTo(s ? s.from + (s.to - s.from) * (this.r / s.real) : this.total);
    // The train stands at a station: say which.
    if (s?.kind === 'ride' && this.tracks.has(s.leg.line) && this.r >= s.real - DWELL && this.announced !== this.k) {
      this.announced = this.k;
      this.onStation(s.leg.line.stations[s.b].name);
    }
    this.draw(dt);
    if (!s) this.arrive();
    else this.render();
  }

  // Straight to the end of the ride, the clock too.
  skip() {
    if (this.phase !== 'ride') return;
    this.k = this.steps.length;
    this.r = 0;
    this.moveTo(this.total);
    this.arrive();
  }

  private moveTo(t: number) {
    this.onTravelTime?.(Math.max(0,t-this.t));
    this.clock.advance(Math.max(0, t - this.t));
    this.t = Math.max(this.t, t);
  }

  private arrive() {
    this.phase = 'arriving';
    const dest = this.dest;
    if (!dest) return;
    const [x, y] = dest.entrances.find(([ex, ey]) => this.inMap(ex, ey)) || dest.entrances[0];
    this.render();
    Promise.resolve(this.onArrive(x, y, dest.name, this.byTrain)).finally(() => this.close());
  }

  // Where the ride is: the station or the train to watch (m along the track, and x, y),
  // how fast that moves (m per real second), where the train is (its middle, m along;
  // null while it hasn't come in yet) and which way it goes along the track.
  private state() {
    if (this.phase !== 'ride' && this.phase !== 'arriving') return null;
    const step = this.steps[Math.min(this.k, this.steps.length - 1)];
    const track = step && this.tracks.get(step.leg.line);
    if (!step || !track) return null;
    const { line, i, j } = step.leg, st = line.stations, da = st[step.a].d!, db = st[step.b].d!;
    const dir = Math.sign(st[j].d! - st[i].d!) || 1, f = Math.min(1, this.r / step.real);
    let d = da, v = 0, train: number | null = da;
    if (this.phase === 'arriving') d = train = step.kind === 'ride' ? db : da;
    else if (step.kind === 'change') train = null;
    else if (step.kind === 'wait') {
      // The train comes in at the end of the wait, slowing to a stop.
      const u = (f - 0.35) / 0.65;
      train = u < 0 ? null : da - dir * APPROACH * (1 - u) ** 2;
    } else {
      // Pulling away from a station and slowing into the next, then standing there.
      const g = Math.min(1, this.r / (step.real - DWELL));
      d = train = da + (db - da) * (1 - Math.cos(Math.PI * g)) / 2;
      v = g < 1 ? ((db - da) * Math.PI / 2) * Math.sin(Math.PI * g) / (step.real - DWELL) * this.pace : 0;
    }
    const cruise = step.kind === 'ride' ? Math.abs(db - da) / (step.real - DWELL) : SLOW;
    const p = track.point(d);
    return { step, track, line, d, v, train, dir, cruise, x: p.x, y: p.y, ang: p.ang };
  }

  // Whether the map along the track has loaded for the next couple of seconds' ride.
  loadedAhead() {
    const s = this.state();
    if (!s) return true;
    for (let k = 0; k <= Math.max(200, s.cruise * 2.5); k += 100) {
      const p = s.track.point(s.d + s.dir * k);
      if (!this.ready(p.x, p.y)) return false;
    }
    return true;
  }

  // Where the view should be during the ride: over the train, going its way. Null
  // while choosing a station, or with no track to follow. A train in the open is
  // watched from above with no hole in the ground; in a tunnel, as the metro is.
  view(): MetroView | null {
    const s = this.state();
    if (!s) return null;
    const v = { x: s.x, y: s.y, vx: Math.cos(s.ang) * s.v, vy: Math.sin(s.ang) * s.v, height: 130 + s.cruise * 0.6 };
    if (isTrain(s.line)) {
      const deep = !!this.tunnelAt(s.line, s.d);
      return { ...v, ground: deep ? this.ground : this.trackZ, floor: this.trackZ, r: deep ? HOLE : 0 };
    }
    return { ...v, ground: this.ground, floor: this.ground - DEPTH, r: HOLE };
  }

  // Whether the ride is out of sight of the street (the metro, or a train in a tunnel):
  // the street's sounds go quiet.
  quiet() {
    if (!this.active) return false;
    const s = this.state();
    return !s || !isTrain(s.line) || !!this.tunnelAt(s.line, s.d);
  }

  // The railway tunnel `d` m along a train's line, if it's in one.
  private tunnelAt(line: MetroLine, d: number) {
    return line.tunnels?.find(([a, b]) => d >= a && d <= b) ?? null;
  }

  // A train's line's tunnels with the track's height PORTAL m out of each mouth. Until
  // the map has loaded at one, it's as high as the other (or as the track here), and a
  // height that changes as more loads eases to the new one, PORTAL_EASE m a frame.
  private tunnelsOf(line: MetroLine, track: Track): RailTunnel[] {
    const known = (d: number) => { const z = this.railAt(line, track, d); return Number.isNaN(z) ? null : z; };
    const ease = (key: string, z: number) => {
      const was = this.portals.get(key) ?? z, now = was + Math.max(-PORTAL_EASE, Math.min(PORTAL_EASE, z - was));
      this.portals.set(key, now);
      return now;
    };
    return (line.tunnels ?? []).map(([a, b]) => {
      const ka = known(a - PORTAL), kb = known(b + PORTAL), ha = ka ?? kb ?? this.trackZ, hb = kb ?? ha;
      return { a, b, ha: ease(`${line.ref}:${a}`, ha), hb: ease(`${line.ref}:${b}`, hb) };
    });
  }

  private profileOf(line: MetroLine, track: Track) {
    let p = this.profiles.get(line);
    if (!p) this.profiles.set(line, (p = new RailProfile(track, (d) => !!line.tunnels?.some(([a, b]) => d >= a - PORTAL && d <= b + PORTAL))));
    return p;
  }

  // The height of a train's track `d` m along: in a tunnel (and the cutting either side
  // of it), straight between its portals; in the open, from the track's profile (see
  // RailProfile); NaN where that isn't known yet.
  private railAt(line: MetroLine, track: Track, d: number, tunnels?: RailTunnel[]): number {
    const tun = tunnels?.find((x) => d >= x.a - PORTAL && d <= x.b + PORTAL);
    if (tun) return tun.ha + (tun.hb - tun.ha) * (d - tun.a + PORTAL) / (tun.b - tun.a + 2 * PORTAL);
    return this.profileOf(line, track).height(d) ?? NaN;
  }

  // The tunnels and the train where the ride is, under the ground (once it's loaded
  // there: until then, as deep as before); or a train on the surface.
  private draw(dt: number) {
    const s = this.state();
    if (!s) { this.rail.place(null); return this.under.hide(); }
    if (this.ready(s.x, s.y)) this.ground += (this.terrain(s.x, s.y) - this.ground) * Math.min(1, dt * 3);
    if (isTrain(s.line)) {
      // The track's heights round the train, as far as the map has loaded.
      // (Behind it as far as the train comes in from, and ahead past the far end of the
      // longest tunnel, so both its portals' heights are known in it.)
      this.profileOf(s.line, s.track).fill(s.d - s.dir * (APPROACH + 150), s.d + s.dir * 1600, s.dir, this.ready, this.surface);
      const tunnels = this.tunnelsOf(s.line, s.track);
      const z = this.railAt(s.line, s.track, s.d, tunnels);
      if (!Number.isNaN(z)) this.trackZ += (z - this.trackZ) * Math.min(1, dt * 4);
      const poses: CarPose[] | null = s.train === null ? null : railPoses(s.track, s.train, s.dir,
        (_x, _y, _k, d) => this.railAt(s.line, s.track, d, tunnels), (d) => !this.tunnelAt(s.line, d));
      this.rail.place(poses);
      if (tunnels.length) {
        this.under.showRail(s.track, tunnels);
        this.under.placeRail(this.ground, poses);
      } else this.under.hide();
      return;
    }
    this.rail.place(null);
    this.under.show(s.track, s.line.colour, s.line.stations.map((x) => x.d!));
    this.under.place(this.ground, s.train, s.dir);
  }

  // What a railway station has in the list: the lines that stop there, and the metro
  // a walk away.
  private trainNote(st: Station) {
    const refs = [...new Set(st.lines.flatMap(({ line }) => line.refs ?? [line.ref]))];
    const metro = [...new Set((this.walks.get(st.name) ?? []).flatMap((w) => this.stations.get(w.to)?.lines.map((x) => x.line.ref) ?? []))];
    return [refs.join(' · '), metro.length ? t('Metro {lines}', { lines: metro.join(', ') }) : ''].filter(Boolean).join(' — ');
  }

  render() {
    if (!this.phase) return;
    const pill = (line: MetroLine) => `<span class="ride-ref" style="background:${esc(line.colour)}">${esc(line.ref)}</span>`;
    const from = this.from;
    if (!from) return;
    const title = esc(from.train ? t('Train · {name}', { name: from.name }) : t('Metro · {name}', { name: from.name }));
    let html;
    if (this.phase === 'ticket' && this.fares) {
      html = `<div class="metro-head"><div class="metro-title">${title}</div><button data-act="close" class="metro-close" aria-label="${esc(t('Back to the street'))}">×</button></div>
        <div class="metro-note">${esc(t('Going in without a ticket?'))}</div>
        <ol class="metro-stations" style="--line:var(--accent)">
          ${TICKETS.map((k, i) => { const can = this.fares!.afford(k); return `<li><button data-act="buy:${i}" class="${this.choice === i ? 'sel' : ''}"${can ? '' : ' disabled'}><span>${esc(t('Ticket for {validity}', { validity: validity(k.minutes) }))}</span><small>${esc(can ? kc(k.price) : t('Not enough money ({price})', { price: kc(k.price) }))}</small></button></li>`; }).join('')}
          <li><button data-act="nobuy" class="${this.choice === TICKETS.length ? 'sel' : ''}"><span>${esc(t('Go in without a ticket'))}</span></button></li>
        </ol>
        <div class="metro-keys">${padLabels(t('<b>W</b>/<b>S</b> choose · <b>E</b> confirm · <b>1</b>–<b>4</b> buy · <b>Esc</b> back to the street'))}</div>`;
    } else if (this.phase === 'pick') {
      const tab = this.tabs[this.tab], line = tab?.line;
      if (!tab) return;
      // A line that doesn't stop here: where to change onto it.
      const here = line ? line.stations.findIndex((s) => s.name === from.name) : 0;
      const change = line && here < 0 ? line.stations.find((s) => from.lines.some((a) => a.line.stations.some((x) => x.name === s.name)))?.name : null;
      const tabs = this.tabs.map((x, k) => `<button data-act="tab:${k}" class="metro-tab${k === this.tab ? ' on' : ''}" style="--line:${esc(x.colour)}">${esc(x.line ? x.label : t('Trains'))}</button>`).join('');
      const rows = tab.names.map((name, k) => {
        const st = this.stations.get(name), mine = name === from.name;
        if (!st) return '';
        const note = mine ? t('You’re here') : !st.onMap ? t('Off the map') : line ? (st.lines.length > 1 ? t('Change for {lines}', { lines: st.lines.filter((x) => x.line !== line).map((x) => x.line.ref).join(', ') }) : '') : this.trainNote(st);
        return `<li><button data-act="go:${k}" class="${k === this.sel ? 'sel' : ''}"${mine || !st.onMap ? ' disabled' : ''}>`
          + `<span>${esc(name)}</span>${note ? `<small>${esc(note)}</small>` : ''}</button></li>`;
      }).join('');
      html = `<div class="metro-head"><div class="metro-title">${title}</div><button data-act="close" class="metro-close" aria-label="${esc(t('Back to the street'))}">×</button></div>
        <div class="metro-tabs">${tabs}</div>
        ${change ? `<div class="metro-note">${esc(t('Change at {name}', { name: change }))}</div>` : ''}
        ${this.note ? `<div class="metro-note">${esc(this.note)}</div>` : ''}
        <ol class="metro-stations" style="--line:${esc(tab.colour)}">${rows}</ol>
        <div class="metro-keys">${padLabels(t('<b>W</b>/<b>S</b> choose · <b>A</b>/<b>D</b> line · <b>E</b> go · <b>Esc</b> back to the street'))}</div>`;
    } else {
      const s = this.steps[Math.min(this.k, this.steps.length - 1)];
      if (!s || !this.dest) return;
      const { line, i, j } = s.leg, dir = j > i ? 1 : -1;
      const towards = line.towards?.[dir > 0 ? 1 : 0] ?? line.stations[dir > 0 ? line.stations.length - 1 : 0].name;
      // The station the train is at or has last left.
      let pos = s.a, status;
      if (this.phase === 'arriving') { pos = j; status = t('Arriving at {name}…', { name: this.dest.name }); }
      else if (s.kind === 'wait') status = t('Next train to {towards} in {time}', { towards, time: mins(s.to - this.t) });
      else if (s.kind === 'change' && s.leg.then && s === this.steps[this.steps.length - 1]) status = t('Walking to {name}', { name: s.leg.then.to });
      else if (s.kind === 'change') {
        status = s.leg.walk ? t('Walking to {name} for line {line}', { line: line.ref, name: line.stations[i].name })
          : t('Changing to line {line} at {name}', { line: line.ref, name: line.stations[i].name });
      }
      else status = s.b === j ? t('Arriving at {name}', { name: line.stations[j].name }) : t('Next: {name}', { name: line.stations[s.b].name });
      const list = [];
      for (let k = i; ; k += dir) {
        list.push(`<li class="${(k - pos) * dir < 0 ? 'past' : k === pos ? 'now' : ''}${k === j ? ' end' : ''}">${esc(line.stations[k].name)}</li>`);
        if (k === j) break;
      }
      html = `<div class="metro-head"><div class="metro-title">${pill(line)} ${esc(t('to {name}', { name: towards }))}</div></div>
        <div class="metro-bar"><div style="width:${((100 * this.t) / this.total).toFixed(1)}%;background:${esc(line.colour)}"></div></div>
        <div class="metro-status">${esc(status)}</div>
        <ol class="metro-ride" style="--line:${esc(line.colour)}">${list.join('')}</ol>
        ${this.phase === 'ride' ? `<button data-act="skip" class="metro-skip">${esc(t('Skip to {name}', { name: this.dest.name }))}</button><div class="metro-keys">${padLabels(t('<b>E</b> skip · scroll to zoom'))}</div>` : ''}`;
    }
    if (html !== this.shown) {
      this.el.innerHTML = this.shown = html;
      this.el.querySelector('.sel, .now')?.scrollIntoView({ block: 'nearest' });
    }
  }
}
