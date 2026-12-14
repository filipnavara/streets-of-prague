import { Empire, properties, type Owner, type Property } from './empire.ts';
import { getLang } from './i18n.ts';
import { kc, type Wallet } from './money.ts';
import type { Districts } from './districts.ts';
import type { Spot } from './missions.ts';
import './portfolio.css';

const words = (en: string, cs: string) => getLang() === 'cs' ? cs : en;
const names = () => ({
  player: words('Your crew', 'Tvoje parta'), patra: 'Patra', taxis: words('The Rank', 'Taxikáři'),
  couriers: 'Fofr', pubs: words('The Regulars', 'Štamgasti'),
});
const colours: Record<Owner, string> = { player: '#85daca', pubs: '#ff6853', taxis: '#fadb69', couriers: '#f69944', patra: '#978380' };
const types = { flat: 'Úkryt', garage: 'Garáž', pub: 'Hospoda', depot: 'Dispečink', cab: 'Taxislužba', club: 'Hudební klub', studio: 'Filmové studio' };
const escape = (s: string) => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;');

export function portfolio(empire: Empire, wallet: Wallet, districts: Districts, here: () => { x: number; y: number },
  position: (p: Property) => Spot, navigate: (at: Spot) => void, service: (p: Property) => string) {
  const box = document.createElement('dialog');
  box.id = 'portfolio';
  box.setAttribute('aria-labelledby', 'portfolio-title');
  document.body.append(box);
  const local = () => districts.at(here().x, here().y)?.name;
  let selected: string | undefined;
  let confirm = '';
  let message = '';
  function render() {
    const sites = properties.filter(p => empire.district(p));
    const focus = sites.find(p => p.id === selected);
    const me = here();
    const points = sites.map(position);
    const xs = points.map(p => p.x), ys = points.map(p => p.y);
    const cx = xs.length ? (Math.min(...xs) + Math.max(...xs)) / 2 : me.x;
    const cy = ys.length ? (Math.min(...ys) + Math.max(...ys)) / 2 : me.y;
    const scale = 275 / Math.max(2200, Math.max(...xs) - Math.min(...xs), Math.max(...ys) - Math.min(...ys));
    const x = (n: number) => +(170 + (n - cx) * scale).toFixed(1), y = (n: number) => +(165 - (n - cy) * scale).toFixed(1);
    const current = local();
    const regions = districts.regions.filter(d => x(d.box[0]) < 340 && y(d.box[3]) < 330 && x(d.box[2]) > 0 && y(d.box[1]) > 0);
    const territory = (name: string) => {
      const d = empire.control(name);
      return `<span style="color:${colours[d.owner]}">${names()[d.owner]} · ${d.strength}%</span>`;
    };
    const owned = Object.values(empire.data.districts).filter(d => d.owner === 'player').length;
    const button = (action: string, text: string, disabled = false) => `<button data-action="${action}" ${disabled ? 'disabled' : ''}>${text}</button>`;
    const detail = (p: Property) => {
      const price = empire.price(p), tier = empire.level(p), at = position(p);
      const near = Math.hypot(me.x - at.x, me.y - at.y) < 70;
      const perk = p.id === 'flat' ? words('Rest here to recover health.', 'Odpočiň si tu a doplň zdraví.')
        : p.id === 'garage' ? words('Bring your car here for repairs.', 'Přijeď sem s autem na opravu.') : '';
      const action = price === 0 ? words('Fully upgraded', 'Nejvyšší úroveň')
        : empire.count < p.needs ? words(`Own ${p.needs} sites first`, `Nejdřív vlastni ${p.needs} podniků`)
        : !wallet.has(price) ? words('Need ', 'Chybí ') + kc(price - wallet.balance)
        : (confirm === p.id ? words('Confirm ', 'Potvrdit ') : tier ? words('Upgrade ', 'Vylepšit ') : words('Buy ', 'Koupit ')) + kc(price);
      return `<section><b>${p.name}</b> · ${getLang() === 'cs' ? types[p.id] : p.type}
        <p>${escape(empire.district(p)!)} · ${territory(empire.district(p)!)}</p>
        <p>${words('Income per 5 min', 'Výnos za 5 min')} · ${kc(empire.revenue(p))}${price ? ' → ' + kc(empire.revenue(p, tier + 1, true)) : ''}</p>
        ${perk ? `<p>${perk}</p>` : ''}
        <div class="deeds-actions">${button('buy', action, !price || empire.count < p.needs || !wallet.has(price))}
        ${button('go', words('Directions', 'Navigace'))}
        ${perk && tier && near ? button('use', p.id === 'flat' ? words('Rest', 'Odpočinek') : words('Repair', 'Opravit')) : ''}</div>
        <div role="status">${escape(message)}</div></section>`;
    };
    box.innerHTML = `<header><div><small>PRAHA · ${words('PROPERTY REGISTER', 'KATASTR')}</small>
      <h2 id="portfolio-title">${words('Your city', 'Tvoje město')}</h2></div>
      <strong>${kc(wallet.balance)}</strong>${button('close', words('Close', 'Zavřít'))}</header>
      <div class="deeds-stats">${words('Properties', 'Podniky')} ${empire.count} / ${sites.length} ·
      ${words('Districts', 'Čtvrti')} ${owned} · +${kc(empire.income)} / 5 min · ${words('Earned', 'Výdělek')} ${kc(empire.data.earned)}</div>
      <main><div><svg viewBox="0 0 340 330" aria-hidden="true">
      ${regions.map(d => `<path fill="${colours[empire.control(d.name).owner]}" fill-opacity="${current === d.name ? '.65' : '.32'}" stroke="#1b1514" fill-rule="evenodd" d="${d.rings.map(r => {
        let path = '';
        for (let i = 0; i < r.length; i += 2) path += (i ? 'L' : 'M') + x(r[i]) + ' ' + y(r[i+1]);
        return path + 'Z';
      }).join('')}"/>`).join('')}
      ${points.map((p, i) => `<g transform="translate(${x(p.x)} ${y(p.y)})" data-site="${sites[i].id}"><circle r="11" fill="${sites[i] === focus ? '#fff1c8' : '#1a1212'}" stroke="#eee4d6"/><text text-anchor="middle" y="4" fill="${sites[i] === focus ? '#211515' : '#fff1c8'}">${i+1}</text></g>`).join('')}
      <circle cx="${x(me.x)}" cy="${y(me.y)}" r="4" fill="white" stroke="black"/></svg>
      <p>${current ? escape(current) + ' · ' + territory(current) : 'Praha'}</p>
      <p>${words('Finish jobs locally to weaken rivals. Control the district for 50% more income.', 'Plň tu zakázky a oslab soupeře. Ovládni čtvrť a zvyš výnos o 50 %.')}</p></div>
      <div>${sites.map((p, i) => `<button data-site="${p.id}" aria-pressed="${focus === p}"><span>${i+1}　${p.name}</span><span>${empire.level(p) ? '◆'.repeat(empire.level(p)) : kc(p.cost)}</span></button>`).join('')}
      ${focus ? detail(focus) : words('No properties on this map.', 'Na této mapě nejsou žádné podniky.')}</div></main>
      <details><summary>${words('District control', 'Vliv ve čtvrtích')}</summary>${districts.regions.map(d => `<p>${escape(d.name)} · ${territory(d.name)}</p>`).join('')}</details>`;
  }
  box.addEventListener('click', event => {
    const target = (event.target as Element).closest<HTMLElement>('[data-site],[data-action]');
    if (!target) return;
    const { site, action } = target.dataset;
    const p = properties.find(p => p.id === selected);
    message = '';
    if (action === 'close') { box.close(); return; }
    if (site) { selected = site; confirm = ''; }
    else if (p && action === 'go') { box.close(); navigate(position(p)); return; }
    else if (p && action === 'use') { message = service(p); confirm = ''; }
    else if (p && action === 'buy') {
      if (confirm !== p.id) confirm = p.id;
      else {
        confirm = '';
        if (empire.invest(p)) message = words('Deed registered', 'Zapsáno do katastru');
      }
    }
    render();
    box.querySelector<HTMLButtonElement>(site ? 'button[aria-pressed=true]' : '[data-action=buy]')?.focus({ preventScroll: true });
  });
  return { box, show() {
    selected = properties.find(p => empire.district(p) === local() && !!local())?.id ?? properties.find(p => empire.district(p))?.id;
    confirm = message = '';
    render();
    box.showModal();
  } };
}
