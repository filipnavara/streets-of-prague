import type { Point2 } from './map/geo.ts';
import { RaceStraight } from './streetEvent.ts';
import type { Clock } from './clock.ts';
import type { Wallet } from './money.ts';
import type { Spot } from './missions.ts';

export const marathonId = 'prague-marathon';
export const hotel = { name: 'Hotel Orion · Holešovice', lon: 14.43462, lat: 50.10465 };
export const meeting = { name: 'Na Bělidle · Smíchov', lon: 14.40586, lat: 50.07166 };
export function sundayMorning(clock: Clock) {
  return clock.day === 6 && clock.hour >= 8 && clock.hour < 12;
}

// Skip calendar time only. Never feed an entire week into the physics,
// property income or traffic simulation. Expire tickets before week wrap.
export function waitForSunday(clock: Clock, wallet: Wallet) {
  if (sundayMorning(clock)) return;
  const week = 7 * 86400;
  const seconds = (6 * 86400 + 8 * 3600 - clock.t + week) % week;
  if (wallet.ticketLeft(clock.t) <= seconds) wallet.held = null;
  clock.advance(seconds);
}

export function site(at: typeof hotel, project: (lon: number, lat: number) => [number, number]): Spot {
  const [x,y] = project(at.lon, at.lat);
  return { name: at.name, x, y };
}

// Survey offsets in local metres along the three closed race straights.
// The east end of Strojnická stays open for the pickup.
export function marathonCourse(project: (lon: number, lat: number) => Point2) {
  function leg(name: string, lon: number, lat: number, a: Point2, b: Point2, width: number) {
    const [x,y] = project(lon,lat);
    return new RaceStraight(name, [x+a[0],y+a[1]], [x+b[0],y+b[1]], width);
  }
  return [
    leg('Strojnická',14.4302,50.1062,[267,-183],[183,-224],6),
    leg('Masarykovo nábřeží',14.4139,50.0779,[20,83],[32,-52],7),
    leg('Na Bělidle',14.4036,50.0712,[76,39],[236,62],3.7),
  ];
}

export interface Marathon {
  clock: Clock;
  open(): boolean;
  elapsed: number;
  event: import('./streetEvent.ts').StreetEvent;
  guest: {x:number;y:number;h:number;walking:boolean} | null;
  riding(): boolean;
  set(on:boolean): void;
  clearRoute(): void;
}
