// Mount a sparse Terrain V2 build over the existing Prague map on a separate local port.
import { createReadStream, existsSync, readdirSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { createServer } from 'vite';

const [overlay, port = '5219'] = process.argv.slice(2);
if (!overlay) throw Error('Usage: node scripts/terrain-preview.mjs <overlay> [port]');
const map = resolve(overlay, 'praha_now');
const tiles = join(map, 'tiles');
const files = new Set(readdirSync(tiles).filter(name => /^-?\d+_-?\d+\.(json|[\w.]+\.bin(?:\.gz)?)$/.test(name)).map(name => 'tiles/' + name));
if (!files.size) throw Error('No overlay tiles found');
for (const name of ['index.json', 'names.json', 'leaving.json', 'road-fit.json', 'trains.json']) {
  if (existsSync(join(map, name))) files.add(name);
}
const server = await createServer({
  server: {
    host: '127.0.0.1', port: Number(port), strictPort: true, hmr: false,
    // The full-city tests can write tens of thousands of files while
    // the preview is running. Only source changes need invalidation.
    watch: { ignored: ['**/screenshots/**', '**/public/data/**', '**/pipeline/.cache/**'] },
  },
  plugins: [{
    name: 'terrain-preview',
    enforce: 'pre',
    configResolved(config) {
      // Vite merges a null watch option with the checkout's existing
      // watcher. Disable it after merging for long, fixed-build captures.
      if (process.env.SOP_STILL) config.server.watch = null;
    },
    configureServer(vite) {
      vite.middlewares.use('/data/praha_now/', (req, res, next) => {
        const name = req.url?.split('?')[0].slice(1);
        if (!files.has(name) || !['HEAD', 'GET'].includes(req.method)) return next();
        res.setHeader('content-type', name.endsWith('.json') ? 'application/json' : 'application/octet-stream');
        res.setHeader('cache-control', 'no-store');
        res.setHeader('X-Terrain-Preview', 'V2');
        if (req.method === 'HEAD') return res.end();
        createReadStream(join(map, name)).on('error', () => res.destroy()).pipe(res);
      });
    },
  }],
});
await server.listen();
console.log(`Terrain V2 · ${files.size} files · http://127.0.0.1:${port}/?place=staromak&go`);
