// Run on sparse Terrain V2 overlays. Isolate the kerb raster from the
// underlying terrain, bridge/tunnel fade and vehicle suspension.
import { readFileSync, readdirSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { join } from 'node:path';
import { chromium } from 'playwright';

const overlays = process.argv.slice(2);
if (!overlays.length) throw Error('Usage: node scripts/check-kerb-seams.mjs <overlay> ...');
const source = readFileSync(new URL('../src/kerbDrop.ts', import.meta.url), 'utf8');
const moduleURL = 'data:text/javascript;charset=utf-8,' + encodeURIComponent(stripTypeScriptTypes(source));
const browser = await chromium.launch({ channel: 'chrome' });
try {
  const page = await browser.newPage();
  for (const overlay of overlays) {
    const dir = join(overlay, 'praha_now', 'tiles');
    const tiles = readdirSync(dir).filter(name => name.endsWith('.json')).map(name => {
      const { i, j, box, roads, areas, kerbHalo } = JSON.parse(readFileSync(join(dir, name)));
      if (!kerbHalo) throw Error('Missing kerbHalo in ' + name);
      return { i, j, box, halo: kerbHalo, low: [roads.road, roads.sett, areas.parking, roads.trambed].filter(Boolean).flat() };
    });
    const results = await page.evaluate(async ({ tiles, moduleURL }) => {
      const { kerbDrop, dropAt } = await import(moduleURL);
      return [false, true].map(padded => {
        const fields = new Map();
        for (const { i, j, box, low, halo } of tiles) {
          fields.set(i+','+j, kerbDrop(box, low, [], true, padded ? halo : undefined));
        }
        let edges = 0, samples = 0, over = 0, peak = 0, at = null;
        for (const { i, j, box } of tiles) {
          const a = fields.get(i+','+j);
          for (const [di, dj] of [[1,0], [0,1]]) {
            const b = fields.get((i+di)+','+(j+dj));
            if (b === undefined) continue;
            edges++;
            const length = di ? box[3]-box[1] : box[2]-box[0];
            for (let k = 0; k <= Math.round(length*10); k++) {
              const x = di ? box[2] : box[0]+k/10, y = dj ? box[3] : box[1]+k/10;
              const delta = Math.abs((a ? dropAt(a,x,y) : 0) - (b ? dropAt(b,x,y) : 0));
              samples++;
              if (delta > .025) over++;
              if (delta > peak) { peak = delta; at = { i, j, x, y }; }
            }
          }
        }
        return { padded, edges, samples, over, peak, at };
      });
    }, { tiles, moduleURL });
    console.log(JSON.stringify({ overlay, results }));
    if (!results[1].edges || results[1].over) process.exitCode = 1;
  }
} finally {
  await browser.close();
}
