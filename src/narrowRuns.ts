// Taking turns on narrow streets. Where two vehicles meeting on a two-way street would not
// get past each other (a car and a car on a street with 4 m left between the parked cars,
// a bus and a car on one of 5 m), the one that comes second waits before the street, at
// the last place with room, until the other is through. A car claims the whole stretch
// of such streets it is about to drive (a run: up to the next street it could wait on),
// and an oncoming one that couldn't pass it doesn't go in while it holds it.
// Traffic.update keeps the claims; this works out runs, who fits past whom, and who goes.
import { carriagewayWidth } from './laneMiddle.ts';
import { meets } from './network.ts';
import type { DriveEdge, Route } from './network.ts';

// m: the least room between two vehicles' sides for them to pass each other at a crawl.
export const MEET_GAP = 0.2;
// m: passing an oncoming vehicle with less room than this between them, both slow down.
export const MEET_SLOW = 0.6;
// m/s: and how slowly (12 km/h).
export const MEET_SPEED = 3.25;
// s: how long a car waits for a holder that stands still for no reason it can see (not at
// a light, a bus stop or behind something moving) before it squeezes past anyway.
export const PATIENCE = 20;

// A street and its other direction share one key.
export const streetKey = (e: DriveEdge) => (e.twin && e.twin.id < e.id ? e.twin.id : e.id);

// How far the side of a vehicle `w` wide keeps from the middle of street `e`, in its own
// lane (less than 0: across the middle). A vehicle too wide for its lane keeps over towards
// the middle, as Traffic.update has it.
function inner(e: DriveEdge, w: number) {
  return Math.min(e.laneOffset - e.middle, carriagewayWidth(e) / 2 - w / 2) - w / 2;
}

// The room left between a vehicle `wa` wide going along `e` and one `wb` wide coming the
// other way, as they pass.
export function meetRoom(e: DriveEdge, wa: number, wb: number) {
  return inner(e, wa) + inner(e.twin ?? e, wb);
}

// m: how far along a run a car claims at a time. In a grid of narrow streets a run could
// go on for a kilometre, and a car would hold streets it reaches minutes later; it claims
// this much, and the next part when it comes to the end of it (waiting there if need be).
export const RUN_AHEAD = 150;

// A street of a run, and the metres from the car's middle to where it would wait to go
// into it: the end of the street before, short of the turn (0 when the car is on it or
// turning into it already: too late to wait).
export interface RunEdge { id: string; key: string; edge: DriveEdge; at: number }
export interface Run {
  edges: RunEdge[];
  // Where it would wait for the first of them.
  wait: number;
}

// The run of streets two vehicles may not pass each other on that `route` comes to next,
// with any piece too short for a car `len` long to wait on between them, as far as
// RUN_AHEAD into it (and back out of a dead end). Null with none ahead.
export function runAhead(route: Route, len: number): Run | null {
  const legs = route.legs, edges: RunEdge[] = [];
  let d = 0, run = 0, pending: RunEdge[] = [];
  for (let i = 0; i < legs.length; i++) {
    const leg = legs[i], e = leg.edge, here = d;
    d += leg.s1 - (i === 0 ? route.s : leg.s0);
    if (!e) continue;
    const prev = legs[i - 1];
    const at = i === 0 || (i === 1 && !prev.edge) ? 0 : !prev.edge ? here - (prev.s1 - prev.s0) : here;
    const item = { id: e.id, key: streetKey(e), edge: e, at };
    if (meets(e)) {
      // (Never between a dead end and the way back out: two cars in one, the first
      // turning round, would meet with nowhere to wait.)
      if (edges.length && run >= RUN_AHEAD && e !== edges[edges.length - 1].edge.twin) break;
      edges.push(...pending, item);
      run += e.path.length;
      pending = [];
    } else if (!edges.length) continue;
    else if (e.path.length < len + 4) pending.push(item);
    else break;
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
      if (meetRoom(r.edge, w, h.w) < MEET_GAP) return { wait: 'holder' as const, by: h.by };
    }
    for (const q of waiters.get(r.key) ?? []) {
      if (q.by === self || q.id === r.id || meetRoom(r.edge, w, q.w) >= MEET_GAP) continue;
      if (!first || q.since < first.since) first = q;
    }
  }
  // (An oncoming car waiting while cars go this way: none more go in after them.)
  if (first && (same || first.since < since)) return { wait: 'waiter' as const, by: first.by };
  return null;
}
