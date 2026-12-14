import { FACTIONS } from './factions.ts';
import type { Wallet } from './money.ts';

// All sites are fictional. The district comes from the same boundary layer
// as the street HUD so a job on the next block counts on the correct side.
export const properties = [
  { id: 'flat', name: 'U Zvonu', type: 'Safehouse', lon: 14.4064, lat: 50.0821, cost: 3300, rent: 65, needs: 0 },
  { id: 'garage', name: 'Dílna 24', type: 'Garage', lon: 14.4180, lat: 50.0851, cost: 5500, rent: 145, needs: 0 },
  { id: 'pub', name: 'U Jarky', type: 'Pub', lon: 14.4506, lat: 50.0849, cost: 7400, rent: 245, needs: 1 },
  { id: 'depot', name: 'Fofr Express', type: 'Dispatch office', lon: 14.4485, lat: 50.0924, cost: 8800, rent: 310, needs: 1 },
  { id: 'cab', name: 'Vltava Taxi', type: 'Taxi fleet', lon: 14.4041, lat: 50.0718, cost: 11200, rent: 430, needs: 2 },
  { id: 'club', name: 'Noční směna', type: 'Music club', lon: 14.4468, lat: 50.1030, cost: 15000, rent: 610, needs: 3 },
  { id: 'studio', name: 'Kino Praha', type: 'Film studio', lon: 14.4323, lat: 50.0807, cost: 21000, rent: 940, needs: 4 },
] as const;
export type Property = typeof properties[number];
const owners = ['player', 'pubs', 'couriers', 'taxis', 'patra'] as const;
export type Owner = typeof owners[number];
export interface Territory { owner: Owner; strength: number }
export interface Portfolio {
  sites: Record<string, number>;
  districts: Record<string, Territory>;
  seconds: number;
  earned: number;
}
const record = (v: unknown): v is Record<string, unknown> => !!v && typeof v === 'object' && !Array.isArray(v);
const validInt = (n: unknown, min: number, max: number) => typeof n === 'number' && Number.isSafeInteger(n) && n >= min && n <= max;
export function validPortfolio(v: unknown): v is Portfolio {
  return record(v) && record(v.sites) && record(v.districts)
    && Object.entries(v.sites).every(([id, n]) => properties.some(p => p.id === id) && validInt(n, 1, 3))
    && Object.entries(v.districts).every(([name, d]) => name.length > 0 && name.length < 100 && !Object.hasOwn(Object.prototype, name)
      && record(d) && owners.some(o => o === d.owner) && validInt(d.strength, 1, 100))
    && typeof v.seconds === 'number' && v.seconds >= 0 && v.seconds < 300 && validInt(v.earned, 0, Number.MAX_SAFE_INTEGER);
}

export class Empire {
  data: Portfolio = { sites: {}, districts: {}, seconds: 0, earned: 0 };
  constructor(private wallet: Wallet, readonly district: (site: Property) => string | null) {}

  restore(data?: Portfolio) {
    this.data = data ? structuredClone(data) : { sites: {}, districts: {}, seconds: 0, earned: 0 };
  }

  control(name: string): Territory {
    const home = FACTIONS.find(f => f.home.includes(name));
    return this.data.districts[name] ?? { owner: (home?.id as Owner) ?? 'patra', strength: home ? 65 : 45 };
  }

  // First wear down the incumbent. A takeover starts vulnerable to a counterattack.
  private pushed(name: string, side: Owner, points: number): Territory {
    const old = this.control(name);
    const strength = old.strength + (old.owner === side ? points : -points);
    return strength > 0 ? { owner: old.owner, strength: Math.min(100, strength) }
      : { owner: side, strength: Math.min(100, 30 - strength) };
  }

  push(name: string, side: Owner, points: number) {
    this.data.districts[name] = this.pushed(name, side, points);
  }

  get count() { return Object.keys(this.data.sites).length; }
  level(site: Property) { return this.data.sites[site.id] ?? 0; }
  price(site: Property) { return Math.round(site.cost * [1, .6, .9, 0][this.level(site)]); }
  invest(site: Property) {
    const name = this.district(site), price = this.price(site);
    if (!name || this.count < site.needs || !price || !this.wallet.has(price)) return false;
    this.wallet.take(price, 'property');
    this.data.sites[site.id] = this.level(site) + 1;
    this.push(name, 'player', 25);
    return true;
  }

  // Mission decisions outweigh regular local jobs. A failed criminal job
  // lets a rival reclaim ground. Civil-service jobs leave the map alone.
  result(name: string | null, id: string, faction: string | undefined, choice: string | undefined, won: boolean, story: boolean) {
    if (!name || (!story && !faction)) return;
    if (won && id === 'luxury-living') {
      const side = choice === 'cash' ? 'patra' : choice === 'friends' ? 'pubs' : 'player';
      for (const d of new Set([name, 'Žižkov', ...Object.keys(this.data.districts)])) this.push(d, side, 110);
      return;
    }
    const buyer = choice === 'taxis' || choice === 'couriers' || choice === 'pubs' ? choice : null;
    const rival = faction === 'taxis' ? 'couriers' : faction === 'couriers' ? 'taxis' : 'patra';
    if (!won) this.push(name, rival, 15);
    else if (id === 'last-delivery' && buyer) this.push(name, buyer, 100);
    else this.push(name, 'player', id === 'business-defence' ? 65 : story ? 45 : 20);
  }

  revenue(site: Property, level = this.level(site), preview = false) {
    const name = this.district(site);
    if (!name) return 0;
    const control = preview ? this.pushed(name, 'player', 25) : this.control(name);
    const multiplier = control.owner === 'player' ? 1.5 : control.owner === 'patra' && control.strength >= 75 ? .5 : 1;
    return Math.round(site.rent * level * multiplier);
  }
  get income() { return properties.reduce((n, site) => n + (this.level(site) ? this.revenue(site) : 0), 0); }

  tick(dt: number) {
    if (!this.data.seconds && !this.count) return;
    this.data.seconds += dt;
    if (this.data.seconds < 300) return;
    const rounds = Math.floor(this.data.seconds / 300);
    this.data.seconds %= 300;
    const payment = this.income * rounds;
    this.data.earned += this.wallet.give(payment, 'business');
  }
}
