import city from '../assets/city-landmarks/placement.json' with { type: 'json' };

// For these buildings the geographic origin is the clear pavement outside
// the door. Rebuilding the entrance also moves its release point.
function exit(id: string, name: string) {
  const site = city.find(s => s.name === id);
  if (!site || site.exitHeading === undefined) throw new Error(`Missing exit for ${id}`);
  const [lon, lat] = site.origin;
  return { id, name, lon, lat, heading: site.exitHeading };
}

export const STATION = exit('bartolomejska', 'Bartolomějská');
export const PRISON = exit('pankrac', 'Pankrác');
export const HOSPITALS = [
  exit('vfn', 'Všeobecná fakultní nemocnice'),
  exit('na-frantisku', 'Nemocnice Na Františku'),
  exit('motol', 'Nemocnice Motol'),
  exit('vinohrady-hospital', 'Nemocnice Vinohrady'),
  exit('bulovka', 'Nemocnice Bulovka'),
  exit('thomayerova', 'Thomayerova nemocnice'),
  exit('na-homolce', 'Nemocnice Na Homolce'),
  exit('uvn', 'Ústřední vojenská nemocnice'),
];
