// A missing game file's 404 must not be kept by browsers: the _headers rule for
// /assets/* gives every answer there a year, 404s included, and a page that asks for a
// file in the seconds after a deploy would then stay broken. Both Workers mark it no-store
// (worker/assets.js).
//
//   node scripts/check-worker-404.mjs
import assert from 'node:assert/strict';
import production from '../worker/index.js';
import beta from '../worker/beta.js';

const YEAR = 'public, max-age=31536000, immutable';
const env = {
  ASSETS: {
    fetch: async (request) => {
      const there = new URL(request.url).pathname === '/assets/index-abc.js';
      return new Response(there ? 'code' : 'Not found', { status: there ? 200 : 404, headers: { 'Cache-Control': YEAR } });
    },
  },
};
for (const [name, worker] of [['production', production], ['beta', beta]]) {
  const found = await worker.fetch(new Request('https://play.streetsofprague.com/assets/index-abc.js'), env, {});
  assert.equal(found.status, 200);
  assert.equal(found.headers.get('Cache-Control'), YEAR, `${name}: a file that is there keeps its year`);
  const missing = await worker.fetch(new Request('https://play.streetsofprague.com/assets/network-gone.js'), env, {});
  assert.equal(missing.status, 404);
  assert.equal(missing.headers.get('Cache-Control'), 'no-store', `${name}: a missing file's 404 isn't kept`);
  assert.equal(await missing.text(), 'Not found');
}
console.log('Missing game files answer 404 with no-store on production and the beta.');
