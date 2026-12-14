import type { Look } from './figures.ts';

const wardrobe = {
  publican: ['#357767','#343042','#d59575','#942f23'],
  driver: ['#38779c','#293844','#cb8355','#30201d'],
  mechanic: ['#28517e','#223659','#e7af86','#754022'],
  regular: ['#8c3331','#34465b','#d6986d','#542c22'],
  courier: ['#eb741d','#293942','#b47754','#211c22'],
  tycoon: ['#303449','#272634','#d3976f','#b4a9a0'],
  conductor: ['#304869','#212632','#e6ac7d','#6d4a39'],
  director: ['#27232d','#34304a','#d79665','#161626'],
  bride: ['#ffefe5','#fff9ec','#c18562','#653419'],
  tourist: ['#bd4750','#d3ac74','#a86d52','#31201a'],
  witness: ['#6b4d7b','#302b3a','#d9a377','#9e8160'],
  inspector: ['#c5de47','#345270','#b7795e','#312535'],
};
export type Role = keyof typeof wardrobe;
export function costume(role: Role): Look {
  const [shirt,trousers,skin,hair] = wardrobe[role];
  return { shirt, trousers, skin, hair, sleeves: role !== 'mechanic' && role !== 'tourist' };
}

const passengers: Record<string, Role> = {
  'runaway-bride':'bride', billionaire:'tycoon', 'just-one-beer':'regular', 'pub-robbery':'publican',
  'welcome-to-prague':'tourist', 'the-passenger':'witness', 'keep-the-change':'publican',
  'affordable-housing':'tycoon', 'public-consultation':'witness', 'business-defence':'publican',
  'last-tram':'conductor', 'lost-tourist':'tourist', shortcuts:'tourist',
};
export function passengerLook(id: string, step: number) {
  const role = id === 'five-stars' ? (['tourist','mechanic','witness','inspector','tycoon'] as const)[Math.floor((step - 1) / 2)] : passengers[id];
  return role ? costume(role) : undefined;
}
