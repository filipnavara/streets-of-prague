import { execSync } from 'node:child_process';
import { createReadStream, existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { extname, join, normalize, sep } from 'node:path';
import { defineConfig } from 'vite';
import { runningBench } from './scripts/game-lock.mjs';
import { betaNotes } from './scripts/beta-notes.mjs';
import { checkoutOf, devPort } from './scripts/checkout.mjs';

// The dev server listens on every interface (package.json); these are the names it
// may be reached by besides localhost and IP addresses: the machine's .local name on
// the LAN and its Tailscale name.
const allowedHosts = ['.local', '.ts.net'];
// The main checkout, or a git worktree of it (scripts/checkout.mjs).
const here = checkoutOf(import.meta.dirname);
const port = devPort(here);
if (!port) console.warn('This worktree has no dev server port of its own yet: run node scripts/worktree-setup.mjs (docs/handbook.md, "Scenes in a busy checkout").');
// These folders are not browser source. Map builds and trailer exports can contain
// hundreds of thousands of files; watching them also hits locked files on Windows.
const unwatched = ['pipeline', 'trailer', 'public/data', '.claude/worktrees']
  .map((path) => join(import.meta.dirname, path).replaceAll('\\', '/'));

// The libraries in the build (three.js, proj4, Leaflet…) want their licence text kept
// with every copy, and minifying strips it. This writes licenses.txt into dist with
// the full licence of every package the bundles use, found from the modules' paths.
// The tile worker is bundled separately, before the main bundle is written, so both
// builds add to the same set and the main one writes the file.
// Each package's folder comes from its module path, not from ./node_modules, so the build
// also works in a git worktree, where the packages are the main checkout's.
const bundled = new Map();
function licences(emit) {
  return {
    name: 'licences',
    apply: 'build',
    generateBundle(_, bundle) {
      for (const chunk of Object.values(bundle)) {
        if (chunk.type !== 'chunk') continue;
        for (const id of chunk.moduleIds ?? Object.keys(chunk.modules)) {
          const m = id.replace(/\\/g, '/').match(/^(.*\/node_modules\/((?:@[^/]+\/)?[^/]+))\//);
          if (m) bundled.set(m[2], m[1]);
        }
      }
      if (!emit) return;
      const parts = [...bundled].sort(([a], [b]) => (a < b ? -1 : 1)).map(([name, dir]) => {
        const pkg = JSON.parse(readFileSync(join(dir, 'package.json'), 'utf8'));
        // A package that ships no licence file (pmtiles) has its text in licences/<name>.txt.
        const own = readdirSync(dir).find((f) => /^(licen[cs]e|copying)(\.|$)/i.test(f));
        const kept = join('licences', `${name.replace('/', '__')}.txt`);
        const path = own ? join(dir, own) : existsSync(kept) ? kept : null;
        if (!path) this.error(`No licence file found for ${name}: add its text as ${kept}`);
        const home = (pkg.homepage ?? pkg.repository?.url ?? pkg.repository ?? '')
          .replace(/^(git\+)?(git|https?):\/\//, 'https://').replace(/\.git$/, '');
        return `${name} ${pkg.version} (${pkg.license})${home ? `\n${home}` : ''}\n\n${readFileSync(path, 'utf8').trim()}`;
      });
      const rule = `\n\n${'-'.repeat(72)}\n\n`;
      this.emitFile({
        type: 'asset',
        fileName: 'licenses.txt',
        source: `Streets of Prague uses these open-source libraries. Their licences follow.${rule}${parts.join(rule)}\n`,
      });
    },
  };
}

// The map's files straight from public/data. The folder isn't watched (above), and Vite
// only serves the public files it saw at start or heard of from its watcher: a file a map
// rebuild adds later (a tile's first levels file, say) came back as the game's page, and
// the tile failed to load until the dev server was restarted. (Range requests, for the
// countryside's PMTiles, still go to Vite.)
const DATA_ROOT = join(import.meta.dirname, 'public', 'data');
const DATA_TYPES = { '.json': 'application/json', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.ktx2': 'image/ktx2', '.glb': 'model/gltf-binary', '.txt': 'text/plain' };
function mapData() {
  return {
    name: 'map-data',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/data/', (req, res, next) => {
        if ((req.method !== 'GET' && req.method !== 'HEAD') || req.headers.range) return next();
        let rel;
        try { rel = decodeURIComponent((req.url ?? '').split('?')[0]); } catch { return next(); }
        const file = normalize(join(DATA_ROOT, rel));
        if (!file.startsWith(DATA_ROOT + sep)) return next();
        let stat;
        try { stat = statSync(file); } catch { return next(); }
        if (!stat.isFile()) return next();
        res.setHeader('content-type', DATA_TYPES[extname(file).toLowerCase()] ?? 'application/octet-stream');
        res.setHeader('content-length', stat.size);
        res.setHeader('cache-control', 'no-cache');
        if (req.method === 'HEAD') return res.end();
        createReadStream(file).on('error', () => res.destroy()).pipe(res);
      });
    },
  };
}

// The dev server tells its pages when a benchmark is running anywhere on this machine,
// and the game stands still meanwhile (src/benchpause.ts, scripts/game-lock.mjs).
function benchWatch() {
  let answer = '{"bench":null}', asked = 0;
  return {
    name: 'bench-watch',
    apply: 'serve',
    configureServer(server) {
      // A world centred far from Prague (?at=, src/countrysideTiles.ts) has no data
      // files of its own: say so, rather than answer with the game's page.
      server.middlewares.use('/data/anywhere_now/', (_req, res) => { res.statusCode = 404; res.end(); });
      server.middlewares.use('/__bench', (_req, res) => {
        if (Date.now() - asked > 1000) {
          asked = Date.now();
          const bench = runningBench();
          answer = JSON.stringify({ bench: bench ? bench.where : null });
        }
        res.setHeader('content-type', 'application/json');
        res.setHeader('cache-control', 'no-store');
        res.end(answer);
      });
    },
  };
}

// What the settings panel shows as the build: the release tag (v1.2.0, or v1.2.0-5-gabc1234
// when commits came after it) and the date. Outside a git checkout it falls back to "dev".
const git = (args) => { try { return execSync(`git ${args}`, { stdio: ['ignore', 'pipe', 'ignore'] }).toString().trim(); } catch { return ''; } };
const version = git('describe --tags --always --dirty') || 'dev';
// The Cloudflare build reads its map from a versioned R2 prefix, and its deploy script
// passes that version's name. Elsewhere the panel shows the day the map was built.
const data = process.env.VITE_DATA_VERSION ?? '';
const built = new Date().toISOString().slice(0, 10);
// The beta's deploy scripts build with VITE_CHANNEL=beta, and the beta carries its notes on
// what differs from the regular game (scripts/beta-notes.mjs, src/testversion.ts).
const notes = process.env.VITE_CHANNEL === 'beta' ? betaNotes().notes : null;

export default defineConfig({
  optimizeDeps: { entries: ['index.html'] },
  define: { __APP_VERSION__: JSON.stringify(version), __APP_BUILT__: JSON.stringify(built), __DATA_VERSION__: JSON.stringify(data), __BETA_NOTES__: JSON.stringify(notes) },
  server: {
    allowedHosts,
    // 5191, or in a git worktree the port scripts/worktree-setup.mjs gave it (in its
    // .claude/launch.json), and only that one: on another, scripts/scene.mjs would drive
    // some other checkout's game ($PORT or --port overrides both).
    port: port ?? 5191,
    strictPort: !!here?.linked,
    // SOP_STILL=1: no live reloading. A game open from this server stays as it loaded
    // while files change (it gets them as they are on its next load). For scene runs in
    // a checkout other sessions are editing: every edit reloads a watched page, and the
    // run starts over with a 30–70 s load (docs/handbook.md, "Scenes in a busy checkout").
    hmr: process.env.SOP_STILL ? false : undefined,
    // Match each folder itself as well as its contents, with either path separator.
    watch: { ignored: (file) => {
      const path = file.replaceAll('\\', '/');
      return unwatched.some((root) => path === root || path.startsWith(`${root}/`));
    } },
    // Protomaps' daily planet build for ?countryside=live (src/data.ts): their server
    // lets only a few origins read it, so the dev server fetches it for the game.
    proxy: {
      '/protomaps-build': { target: 'https://build.protomaps.com', changeOrigin: true, rewrite: (p) => p.replace(/^\/protomaps-build/, '') },
      '/protomaps-meta': { target: 'https://build-metadata.protomaps.dev', changeOrigin: true, rewrite: (p) => p.replace(/^\/protomaps-meta/, '') },
    },
  },
  preview: { allowedHosts },
  plugins: [licences(true), mapData(), benchWatch()],
  worker: { plugins: () => [licences(false)] },
});
