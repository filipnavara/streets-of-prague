// Serializes map uploads/deploys on R2, then retains two distinct maps per site.
// Usage and recovery: docs/versioning.md, "Keeping old maps".
import { execFileSync, spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir, hostname } from 'node:os';
import { join } from 'node:path';
import { randomUUID } from 'node:crypto';
import { fileURLToPath } from 'node:url';
import { advance, deletionKeys, lockRules, mapName, plan, retained, validateState } from './lib/map-retention.mjs';

const root = fileURLToPath(new URL('..', import.meta.url));
const bucket = 'streets-of-prague-data';
const remote = `streets:${bucket}`;
const account = '7756b12931ecfb3900a31049e157d706';
const stateKey = '_retention/state.json', lockKey = '_retention/deploy.lock';
const sites = { prod: 'https://play.streetsofprague.com', beta: 'https://beta.streetsofprague.com' };
const env = { ...process.env, CLOUDFLARE_ACCOUNT_ID: account, AWS_PAGER: '', AWS_DEFAULT_REGION: 'auto', AWS_EC2_METADATA_DISABLED: 'true' };
const work = mkdtempSync(join(tmpdir(), 'streets-retention-'));
let sequence = 0;
let credentialsLoaded = false;
function file(value) {
  const p = join(work, `${sequence++}.json`);
  writeFileSync(p, JSON.stringify(value, null, 2) + '\n');
  return p;
}
function run(command, args, options = {}) {
  return execFileSync(command, args, { cwd: root, env, encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'], ...options });
}
const json = (command, args) => JSON.parse(run(command, args));
function aws(args) {
  if (!credentialsLoaded) {
    // Credentials stay in process memory and the child environment, never arguments/logs.
    const c = json('rclone', ['config', 'dump']).streets;
    if (c?.type !== 's3' || c.endpoint !== `https://${account}.r2.cloudflarestorage.com` || !c.access_key_id || !c.secret_access_key) {
      throw new Error('The streets rclone remote must provide S3 credentials for the game account.');
    }
    env.AWS_ACCESS_KEY_ID = c.access_key_id;
    env.AWS_SECRET_ACCESS_KEY = c.secret_access_key;
    delete env.AWS_SESSION_TOKEN;
    credentialsLoaded = true;
  }
  return run('aws', ['s3api', ...args, '--endpoint-url', `https://${account}.r2.cloudflarestorage.com`, '--bucket', bucket]);
}
function cfRun(args) {
  // cf occasionally fails to fetch before receiving an API response. Lock-rule
  // reads and full replacements are idempotent, so retry the same request.
  for (let attempt = 0; ; attempt++) {
    try { return run('cf', args); } catch (error) { if (attempt >= 2) throw error; }
  }
}
const cf = (args) => JSON.parse(cfRun(args));
const folders = () => run('rclone', ['lsf', remote, '--dirs-only', '--max-depth', '1']).trim().split('\n').filter(Boolean).map((s) => s.replace(/\/$/, ''));
const load = () => validateState(JSON.parse(run('rclone', ['cat', `${remote}/${stateKey}`])));
const save = (state) => aws(['put-object', '--key', stateKey, '--body', file(validateState(state)), '--content-type', 'application/json']);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
async function live(channel) {
  const v = json('curl', ['-fsS', '--retry', '2', '--retry-all-errors', '--retry-delay', '1', '--max-time', '25', '-H', 'Cache-Control: no-cache', `${sites[channel]}/version.json`]);
  if (!mapName.test(v.map) || !v.game) throw new Error(`Invalid ${channel} version.json.`);
  return v;
}
async function checkLive(state) {
  for (const channel of ['prod', 'beta']) {
    if ((await live(channel)).map !== state[channel].current) throw new Error(`${channel} live map differs from retention state; reconcile it before cleanup.`);
  }
}
async function verifyMaps(state) {
  // S3 reads bypass CDN caches: a cached index must not hide a missing map.
  for (const map of retained(state)) {
    const target = join(work, `${sequence++}.json`);
    aws(['get-object', '--key', `${map}/praha_now/index.json`, target]);
    const index = JSON.parse(readFileSync(target, 'utf8'));
    if (!index.format || !index.tiles) throw new Error(`Unreadable retained map: ${map}`);
  }
}
function setRules(state, migrate = false) {
  const current = cf(['r2', 'buckets', 'locks', 'get', bucket]).rules;
  for (const rule of current) {
    if (!rule.id.startsWith('retain-') && !(migrate && rule.id === 'keep-every-map-version')) {
      throw new Error(`Unexpected bucket lock rule ${rule.id}; refusing to replace it.`);
    }
  }
  const rules = lockRules(state), path = file(rules);
  cfRun(['r2', 'buckets', 'locks', 'update', bucket, '--rules', `@${path}`, '--dry-run', '--force']);
  cfRun(['r2', 'buckets', 'locks', 'update', bucket, '--rules', `@${path}`, '--force']);
  const actual = cf(['r2', 'buckets', 'locks', 'get', bucket]).rules;
  const normalize = (rs) => rs.map(({ id, enabled, prefix, condition }) => ({ id, enabled, prefix, condition })).sort((a, b) => a.id.localeCompare(b.id));
  if (JSON.stringify(normalize(actual)) !== JSON.stringify(normalize(rules))) throw new Error('R2 lock-rule verification failed; no maps deleted.');
}
function acquire() {
  const owner = { token: randomUUID(), host: hostname(), pid: process.pid, started: new Date().toISOString() };
  try {
    aws(['put-object', '--key', lockKey, '--body', file(owner), '--if-none-match', '*', '--content-type', 'application/json']);
  } catch {
    throw new Error(`Could not acquire ${lockKey}. Another upload/deploy/cleanup may be running. See docs/versioning.md for recovery.`);
  }
  return owner;
}
function release(owner) {
  const p = join(work, 'owner.json');
  aws(['get-object', '--key', lockKey, p]);
  if (JSON.parse(readFileSync(p, 'utf8')).token !== owner.token) throw new Error('R2 deployment lock changed ownership; leaving it intact.');
  aws(['delete-object', '--key', lockKey]);
}
async function cleanup(state) {
  await checkLive(state);
  await verifyMaps(state);
  const selection = plan(state, folders());
  console.log(JSON.stringify(selection, null, 2));
  // Protect all kept maps before unlocking any obsolete ones.
  setRules(state);
  for (const map of selection.remove) {
    await checkLive(state);
    console.log(`Deleting obsolete map ${map}`);
    let count = 0, previousFirst;
    for (;;) {
      // Re-list the first page after each deletion: no continuation token can
      // become stale while its preceding page is being removed.
      const page = JSON.parse(aws(['list-objects-v2', '--prefix', `${map}/`, '--max-keys', '1000', '--no-paginate']));
      const objects = page.Contents ?? [];
      if (!objects.length) break;
      const keys = deletionKeys(map, objects, selection.keep);
      if (keys[0].Key === previousFirst) throw new Error(`No deletion progress for ${map}; refusing to loop.`);
      previousFirst = keys[0].Key;
      const result = JSON.parse(aws(['delete-objects', '--delete', `file://${file({ Objects: keys, Quiet: true })}`]) || '{}');
      if (result.Errors?.length) throw new Error(`R2 batch deletion failed: ${JSON.stringify(result.Errors)}`);
      count += keys.length;
      console.log(`${map}: deleted ${count} objects`);
    }
  }
  const remaining = plan(state, folders());
  if (remaining.remove.length) throw new Error('Obsolete map folders remain; rerun cleanup.');
  await checkLive(state);
  await verifyMaps(state);
  console.log(`Retained maps: ${remaining.keep.join(', ')}`);
}
async function main() {
  if (process.env.R2_REMOTE && process.env.R2_REMOTE !== remote) throw new Error('Retention only manages the game R2 bucket; R2_REMOTE must be streets:streets-of-prague-data.');
  const [mode, ...args] = process.argv.slice(2);
  if (mode === 'init') {
    const [prodPrevious, betaPrevious, flag] = args;
    if (!mapName.test(prodPrevious) || !mapName.test(betaPrevious) || (flag && flag !== '--apply')) throw new Error('Usage: node scripts/map-retention.mjs init <previous-prod-map> <previous-beta-map> [--apply]');
    const state = validateState({ schema: 1, prod: { current: (await live('prod')).map, previous: prodPrevious }, beta: { current: (await live('beta')).map, previous: betaPrevious } });
    const existing = folders();
    if (existing.includes('_retention')) throw new Error('Retention metadata already exists; use plan or cleanup instead of init.');
    console.log(JSON.stringify(plan(state, existing), null, 2));
    await verifyMaps(state);
    if (flag !== '--apply') return;
    // The old blanket rule would also lock our mutex/state. Replace it first.
    await checkLive(state);
    setRules(state, true);
    const owner = acquire();
    try { await checkLive(state); save(state); await cleanup(state); } finally { release(owner); }
    return;
  }
  if (mode === 'plan') {
    const state = load();
    await checkLive(state);
    console.log(JSON.stringify(plan(state, folders()), null, 2));
    return;
  }
  if (!['cleanup', 'deploy', 'upload', 'preview'].includes(mode)) throw new Error('Usage: node scripts/map-retention.mjs <plan | cleanup | init ... | deploy prod|beta <script> | upload <script> <version> [--resume]>');
  const owner = acquire();
  try {
    let state = load();
    await checkLive(state);
    if (mode === 'cleanup') return await cleanup(state);
    const channel = mode === 'deploy' ? args.shift() : null;
    if (channel && !sites[channel]) throw new Error('Expected prod or beta.');
    const [script, ...scriptArgs] = args;
    const expectedScript = mode === 'preview' ? 'scripts/deploy-cloudflare-beta.sh' : channel ? `scripts/deploy-cloudflare${channel === 'beta' ? '-beta' : ''}.sh` : 'scripts/upload-data.sh';
    if (script !== expectedScript || (mode === 'preview' ? scriptArgs.join(' ') !== '--dry-run' : scriptArgs.includes('--dry-run'))) throw new Error(`Unexpected deployment command for ${mode}.`);
    if (mode === 'upload') {
      if (!mapName.test(scriptArgs[0])) throw new Error('Invalid production map version name.');
      // Preserve staged/partial uploads until deployment or a newer explicit upload.
      state.pending = scriptArgs[0];
      save(state);
    }
    const result = spawnSync('bash', [script, ...scriptArgs], { cwd: root, env: { ...env, MAP_RETENTION_LOCKED: owner.token }, stdio: 'inherit' });
    if (result.error || result.status !== 0) throw new Error(`${script} failed; retained map history was not advanced and no cleanup ran.`);
    if (mode === 'preview') return;
    if (mode === 'upload') return;
    const expected = JSON.parse(readFileSync(join(root, channel === 'prod' ? 'dist-cf/version.json' : 'dist-cf-beta/version.json'), 'utf8'));
    let verified = false;
    for (let attempt = 0; attempt < 12; attempt++) {
      const actual = await live(channel);
      if (actual.map === expected.map && actual.game === expected.game) { verified = true; break; }
      await sleep(5000);
    }
    if (!verified) throw new Error('Live deployment did not match the build; no maps deleted.');
    state = advance(state, channel, expected.map);
    await checkLive(state);
    save(state);
    await cleanup(state);
  } finally { release(owner); }
}
main().catch((error) => { console.error(error.message); process.exitCode = 1; });
