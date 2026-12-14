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
