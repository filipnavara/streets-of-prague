// Taking turns on narrow streets. Where two vehicles meeting on a two-way street would not
// get past each other (a car and a car on a street with 4 m left between the parked cars,
// a bus and a car on one of 5 m), the one that comes second waits before the street, at
// the last place with room, until the other is through. A car claims the narrow streets
// it is about to drive (a run: up to the next street it could wait on), and an oncoming
// one that couldn't pass it doesn't go in while it holds them. A street narrow only part
// of the way along (network.ts, stretchesOf) is taken in turns as a whole, as narrow as
// its narrowest stretch: taking turns stretch by stretch, cars waiting partway along a
// street, locked each other out in a grid of narrow streets (docs/narrow-streets.md).
// Traffic.update keeps the claims; this works out runs, who fits past whom, and who goes.
import { MEET_WIDTH, stretchAt, stretchesOf, twoWay } from './network.ts';
import type { DriveEdge, EdgeStretch, Route } from './network.ts';

// m: the least room between two vehicles' sides for them to pass each other at a crawl.
export const MEET_GAP = 0.2;
// m: passing an oncoming vehicle with less room than this between them, both slow down.
export const MEET_SLOW = 0.6;
// m/s: and how slowly (12 km/h).
export const MEET_SPEED = 3.25;
// s: how long a car waits for a holder that stands still for no reason it can see (not at
// a light, a bus stop or behind something moving) before it squeezes past anyway.
export const PATIENCE = 20;


export const narrowStretch = (e: DriveEdge, t: EdgeStretch) => twoWay(e) && t.width < MEET_WIDTH;

// The places along a street taken in turns, each some of its stretches in a row (k to
// k1): the whole street, if it is narrow anywhere.
interface Place { k: number; k1: number; a: number; b: number; narrow: boolean }
const placeCache = new WeakMap<EdgeStretch[], Place[]>();
function placesOf(e: DriveEdge): Place[] {
  const st = stretchesOf(e);
  let out = placeCache.get(st);
  if (out) return out;
  out = [{ k: 0, k1: st.length - 1, a: 0, b: e.path.length, narrow: st.some((t) => narrowStretch(e, t)) }];
  placeCache.set(st, out);
  return out;
}
// Each narrow place has its own, both ways (`k` to `k1`: its stretches counted along `e`).
const keyOf = (e: DriveEdge, k: number, k1: number) => {
  const n = stretchesOf(e).length;
  return e.twin && e.twin.id < e.id ? `${e.twin.id}#${n - 1 - k1}` : `${e.id}#${k}`;
};
const runEdge = (e: DriveEdge, p: Place, at: number): RunEdge => ({ id: `${e.id}#${p.k}`, key: keyOf(e, p.k, p.k1), edge: e, k: p.k, k1: p.k1, a: p.a, b: p.b, at });

// How far the side of a vehicle `w` wide keeps from the middle of a stretch, in its own
// lane (less than 0: across the middle). A vehicle too wide for its lane keeps over towards
// the middle, as Traffic.update has it.
function inner(t: EdgeStretch, w: number) {
  return Math.min(t.rel, t.width / 2 - w / 2) - w / 2;
}

// The room left between a vehicle `wa` wide going along stretch `k` of `e` and one `wb`
// wide coming the other way, as they pass.
export function meetRoom(e: DriveEdge, k: number, wa: number, wb: number) {
  const st = stretchesOf(e), t = st[k], back = e.twin ? stretchesOf(e.twin) : null;
  const u = back && back.length === st.length ? back[st.length - 1 - k] : t;
  return inner(t, wa) + inner({ ...u, width: t.width }, wb);
}
// The same where `s` m along `e` is.
export function meetRoomAt(e: DriveEdge, s: number, wa: number, wb: number) {
  return meetRoom(e, stretchesOf(e).indexOf(stretchAt(e, s)), wa, wb);
}
// The least room anywhere along a narrow place, and how wide it is at its narrowest.
export function placeRoom(r: RunEdge, wa: number, wb: number) {
  let room = Infinity;
  for (let k = r.k; k <= r.k1; k++) room = Math.min(room, meetRoom(r.edge, k, wa, wb));
  return room;
}
export function placeWidth(r: RunEdge) {
  const st = stretchesOf(r.edge);
  let w = Infinity;
  for (let k = r.k; k <= r.k1; k++) w = Math.min(w, st[k].width);
  return w;
}
// The narrow place `s` m along `e` is in, or null.
export function narrowAt(e: DriveEdge, s: number): RunEdge | null {
  const p = placesOf(e).find((q) => q.narrow && s >= q.a && s < q.b);
  return p ? runEdge(e, p, 0) : null;
}
// All the narrow places of `e`, as a run to go into from its start.
export function narrowOf(e: DriveEdge): Run | null {
  const edges = placesOf(e).flatMap((p) => p.narrow ? [runEdge(e, p, 1)] : []);
  return edges.length ? { edges, wait: 1 } : null;
}

// Whether a car `len` long could wait on street `e` to go into a narrow one after it: `e`
// is no narrow street itself, and has room for the car between the turns at its ends
// (taken as the widest an ordinary car's turn can be, Route.extend).
export function waitsOn(e: DriveEdge, len: number) {
  return !narrowOf(e) && e.path.length - 2 * Math.min(7, e.path.length / 3) >= len + 4;
}

// m: how far along a run a car claims at a time. In a grid of narrow streets a run could
// go on for a kilometre, and a car would hold streets it reaches minutes later; it claims
// this much, and the next part when it comes to the end of it (waiting there if need be).
export const RUN_AHEAD = 150;

// A street of a run (its stretches `k` to `k1`, from a to b m along it), and the metres
// from the car's middle to where it would wait to go into it: the end of the street
// before, short of the turn (0 when the car is on it or turning into it already: too late
// to wait).
export interface RunEdge { id: string; key: string; edge: DriveEdge; k: number; k1: number; a: number; b: number; at: number }
export interface Run {
  edges: RunEdge[];
  // Where it would wait for the first of them.
  wait: number;
}

// The run of stretches two vehicles may not pass each other on that `route` comes to next,
// with any stretch or street too short for a car `len` long to wait on between them, as
// far as RUN_AHEAD into it (and back out of a dead end). Null with none ahead.
export function runAhead(route: Route, len: number): Run | null {
  const legs = route.legs, edges: RunEdge[] = [];
  let d = 0, run = 0, pending: RunEdge[] = [];
  for (let i = 0; i < legs.length; i++) {
    const leg = legs[i], e = leg.edge, here = d, from = i === 0 ? route.s : leg.s0;
    d += leg.s1 - from;
    if (!e) continue;
    const prev = legs[i - 1];
    const into = i === 0 || (i === 1 && !prev.edge) ? 0 : !prev.edge ? here - (prev.s1 - prev.s0) : here;
    for (const t of placesOf(e)) {
      if (t.b <= from || t.a >= leg.s1) continue;
      const at = t.a <= 1 ? into : i === 0 && from >= t.a ? 0 : here + t.a - from;
      const item = runEdge(e, t, at);
      if (t.narrow) {
        // (Never between a dead end and the way back out: two cars in one, the first
        // turning round, would meet with nowhere to wait.)
        const last = edges[edges.length - 1]?.edge;
        if (last && run >= RUN_AHEAD && e !== last && e !== last.twin) return { edges, wait: edges[0].at };
        edges.push(...pending, item);
        run += t.b - Math.max(t.a, from);
        pending = [];
      } else if (!edges.length) continue;
      else if (Math.min(t.b, leg.s1) - Math.max(t.a, from) < len + 4) pending.push(item);
      else return { edges, wait: edges[0].at };
    }
  }
  return edges.length ? { edges, wait: edges[0].at } : null;
}

// A vehicle holding or waiting for part of a run: which way it drives along each street
// (its edge id), and how wide it is.
export interface Turn { id: string; w: number }

// Whether a vehicle `w` wide may go into `run` now: null if so, or what it waits for:
// 'holder', an oncoming one on the run it couldn't pass, or 'waiter', one waiting at the
// other end that goes first (it has waited longer, or this one would join a queue of cars
// going this way while it waits).
export function mayEnter<T>(run: Run, w: number, self: T, since: number,
  holders: Map<string, (Turn & { by: T })[]>, waiters: Map<string, (Turn & { by: T; since: number })[]>) {
  let same = false, first: (Turn & { by: T; since: number }) | null = null;
  for (const r of run.edges) {
    for (const h of holders.get(r.key) ?? []) {
      if (h.by === self) continue;
      if (h.id === r.id) { same = true; continue; }
      if (placeRoom(r, w, h.w) < MEET_GAP) return { wait: 'holder' as const, by: h.by };
    }
    for (const q of waiters.get(r.key) ?? []) {
      if (q.by === self || q.id === r.id || placeRoom(r, w, q.w) >= MEET_GAP) continue;
      if (!first || q.since < first.since) first = q;
    }
  }
  // (An oncoming car waiting while cars go this way: none more go in after them.)
  if (first && (same || first.since < since)) return { wait: 'waiter' as const, by: first.by };
  return null;
}
