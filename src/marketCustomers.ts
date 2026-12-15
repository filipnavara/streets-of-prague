// People stopping at the Christmas markets' stalls (christmasMarket.ts): while a market is
// near the view and its stalls are trading, a few passers-by walk over to a counter, stand
// there facing it for half a minute or so, and walk on; then someone else comes. More at
// the busy hours, fewer on lower graphics settings, as the crowd is.
//
// They're people of the crowd (src/people.ts) in its 'hold' state, as those waiting at a
// tram stop are (src/stopWaiting.ts): one walks over from nearby, or, where nobody would
// see it, someone from out of sight is put there. Frightened off or knocked over, they
// drop out by themselves.
//
// Each stall also has its seller, standing inside behind the counter and facing out. A
// stall is solid, so nobody can walk in: a seller is put there (someone from out of sight
// where there is anyone), and when the market shuts walks off through the back.
import type { Crowd, Pedestrian } from './people.ts';
import { STALL_DEPTH, type Stall } from './christmasMarket.ts';

export const CUSTOMERS = {
  each: 1.1, // at a stall, at the busiest
  stay: [18, 70], // s at the counter
  reach: 40, // m: how far off someone walks over from, in view
  walk: 14, // s: someone still not at the counter after their walk and this gives up
  staffed: 2, // × how busy: the share of stalls with a seller in (all of them from half busy)
  again: 60, // s before a seller who ran off is replaced
};

export interface Market { x: number; y: number; stalls: Stall[] }
export interface MarketWorld {
  crowd: () => Crowd;
  markets: () => readonly Market[];
  share: () => number; // 0 to 1: how busy the stalls are now (0: shut, or not the season)
  near: (x: number, y: number) => boolean; // near enough the view to bother
  offscreen: (x: number, y: number) => boolean;
  rng: () => number;
}

interface Spot { x: number; y: number; h: number; taken: boolean }
interface Customer { p: Pedestrian; hold: { x: number; y: number; h: number }; spot: Spot; until: number; by: number }
interface Post extends Spot { from: number }
interface Seller { p: Pedestrian; hold: { x: number; y: number; h: number }; post: Post }
interface Trade { spots: Spot[]; customers: Customer[]; next: number; posts: Post[]; sellers: Seller[] }

export class MarketCustomers {
  private trades = new Map<Market, Trade>();
  private clock = 0;

  constructor(private w: MarketWorld) {}

  update(dt: number) {
    this.clock += dt;
    const crowd = this.w.crowd();
    if (!crowd.walk.edges.length) return;
    const share = this.w.share();
    for (const m of this.w.markets()) {
      let t = this.trades.get(m);
      if (share <= 0 || !m.stalls.length || !this.w.near(m.x, m.y)) {
        if (t) {
          for (const c of [...t.customers]) this.release(t, c);
          for (const v of t.sellers) this.back(v.p, v.hold);
          this.trades.delete(m);
        }
        continue;
      }
      if (!t) this.trades.set(m, t = { spots: this.spots(m), customers: [], next: this.clock, posts: this.posts(m), sellers: [] });
      for (const v of [...t.sellers]) {
        if (crowd.people[v.p.i] === v.p && v.p.state === 'hold' && v.p.hold === v.hold) continue;
        Object.assign(v.post, { taken: false, from: this.clock + CUSTOMERS.again });
        t.sellers.splice(t.sellers.indexOf(v), 1);
      }
      const staffed = Math.round(m.stalls.length * Math.min(1, share * CUSTOMERS.staffed));
      while (t.sellers.length < staffed && this.staff(t));
      for (const c of [...t.customers]) {
        // (Run off, knocked down or taken by something else: no longer ours.)
        if (crowd.people[c.p.i] !== c.p || c.p.state !== 'hold' || c.p.hold !== c.hold) { c.spot.taken = false; t.customers.splice(t.customers.indexOf(c), 1); }
        else if (this.clock > c.until) this.release(t, c);
        // (Caught behind something on the way: someone else will come.)
        else if (this.clock > c.by && Math.hypot(c.p.x - c.hold.x, c.p.y - c.hold.y) > 0.5) this.release(t, c);
      }
      const want = Math.min(t.spots.length, Math.round(m.stalls.length * CUSTOMERS.each * share));
      if (t.customers.length < want && this.clock >= t.next) {
        this.bring(t);
        t.next = this.clock + 0.4 + this.w.rng() * 2.5;
      }
    }
  }

  // Places to stand at each counter: three abreast, half a metre to a metre out from it,
  // turned to the stall.
  private spots(m: Market): Spot[] {
    const r = this.w.rng, crowd = this.w.crowd(), out: Spot[] = [];
    for (const [east, north, facing] of m.stalls) {
      const a = facing * Math.PI / 180, nx = Math.sin(a), ny = Math.cos(a);
      for (const across of [-0.9, 0, 0.9]) {
        const o = STALL_DEPTH / 2 + 0.6 + r() * 0.45, l = across + (r() - 0.5) * 0.35;
        const x = m.x + east + nx * o + ny * l, y = m.y + north + ny * o - nx * l;
        if (!crowd.blocked(x, y)) out.push({ x, y, h: Math.atan2(-ny, -nx) + (r() - 0.5) * 0.5, taken: false });
      }
    }
    // (In no order: the next customer goes to any stall.)
    for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [out[i], out[j]] = [out[j], out[i]]; }
    return out;
  }

  // Where each stall's seller stands: inside, half a metre behind the counter.
  private posts(m: Market): Post[] {
    const r = this.w.rng;
    return m.stalls.map(([east, north, facing]) => {
      const a = facing * Math.PI / 180, nx = Math.sin(a), ny = Math.cos(a), o = STALL_DEPTH / 2 - 0.55 - r() * 0.2, l = (r() - 0.5) * 1.4;
      return { x: m.x + east + nx * o + ny * l, y: m.y + north + ny * o - nx * l, h: Math.atan2(ny, nx) + (r() - 0.5) * 0.6, taken: false, from: 0 };
    });
  }

  private staff(t: Trade) {
    const post = t.posts.find((s) => !s.taken && this.clock >= s.from);
    if (!post) return false;
    const people = this.w.crowd().people, r = this.w.rng;
    const free = (p: Pedestrian) => p.state === 'walk' && !p.kept && p.hurt === undefined && p.route === undefined;
    let p: Pedestrian | null = null;
    for (let k = 0; k < 80 && !p; k++) {
      const o = people[Math.floor(r() * people.length)];
      if (o && free(o) && (k >= 40 || this.w.offscreen(o.x, o.y))) p = o;
    }
    if (!p) return false;
    const hold = { x: post.x, y: post.y, h: post.h };
    Object.assign(p, { state: 'hold', hold, pause: 0, stuck: 0, vx: 0, vy: 0, x: post.x, y: post.y, h: post.h, pace: 0 });
    post.taken = true;
    t.sellers.push({ p, hold, post });
    return true;
  }

  private bring(t: Trade) {
    const spot = t.spots.find((s) => !s.taken);
    if (!spot) return;
    const crowd = this.w.crowd(), people = crowd.people, r = this.w.rng, hidden = this.w.offscreen(spot.x, spot.y);
    const free = (p: Pedestrian) => p.state === 'walk' && !p.kept && p.hurt === undefined && p.route === undefined;
    let p: Pedestrian | null = null;
    if (hidden) {
      for (let k = 0; k < 40 && !p; k++) {
        const o = people[Math.floor(r() * people.length)];
        if (o && free(o) && this.w.offscreen(o.x, o.y)) p = o;
      }
    } else {
      // The nearest who can walk straight over: nothing solid (a stall's back, the tree's
      // fence, a wall) between them and the counter.
      const near = people.filter((o) => free(o) && Math.hypot(o.x - spot.x, o.y - spot.y) < CUSTOMERS.reach)
        .sort((a, b) => Math.hypot(a.x - spot.x, a.y - spot.y) - Math.hypot(b.x - spot.x, b.y - spot.y));
      p = near.find((o) => {
        const d = Math.hypot(o.x - spot.x, o.y - spot.y), n = Math.ceil(d / 0.4);
        for (let k = 1; k < n; k++) if (crowd.blocked(o.x + (spot.x - o.x) * k / n, o.y + (spot.y - o.y) * k / n)) return false;
        return true;
      }) ?? null;
    }
    if (!p) return;
    const hold = { x: spot.x, y: spot.y, h: spot.h };
    Object.assign(p, { state: 'hold', hold, pause: 0, stuck: 0, vx: 0, vy: 0 });
    if (hidden) Object.assign(p, { x: spot.x, y: spot.y, h: spot.h, pace: 0 });
    spot.taken = true;
    const walk = hidden ? 0 : Math.hypot(p.x - spot.x, p.y - spot.y) / 1.1;
    t.customers.push({ p, hold, spot, by: this.clock + walk + CUSTOMERS.walk, until: this.clock + walk + CUSTOMERS.stay[0] + r() * (CUSTOMERS.stay[1] - CUSTOMERS.stay[0]) });
  }

  // Back to walking about: out of sight straight onto a path, in sight walking to one.
  private release(t: Trade, c: Customer) {
    c.spot.taken = false;
    t.customers.splice(t.customers.indexOf(c), 1);
    this.back(c.p, c.hold);
  }

  private back(p: Pedestrian, hold: Customer['hold']) {
    const crowd = this.w.crowd();
    if (crowd.people[p.i] !== p || p.state !== 'hold' || p.hold !== hold) return;
    p.hold = undefined;
    const n = crowd.nearest(p.x, p.y);
    if (!n) { p.state = 'walk'; return; }
    if (this.w.offscreen(p.x, p.y)) {
      Object.assign(p, { state: 'walk', e: n.e, s: n.s });
      crowd.place(p);
    } else {
      const at = n.e.path.at(n.s);
      Object.assign(p, { state: 'rejoin', target: { e: n.e, s: n.s, x: at.x, y: at.y }, t: 0 });
    }
  }

  // For the tests: each market trading now, how many stand at its stalls and where.
  report() {
    return [...this.trades.entries()].map(([m, t]) => ({
      x: m.x, y: m.y, stalls: m.stalls.length, spots: t.spots.length, sellers: t.sellers.length,
      people: t.customers.map((c) => ({ x: c.p.x, y: c.p.y, at: Math.hypot(c.p.x - c.hold.x, c.p.y - c.hold.y) < 0.4 })),
    }));
  }
}
