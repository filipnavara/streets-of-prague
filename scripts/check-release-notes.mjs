// Release CLI checks in an isolated fake repository; no tags, network or deployments.
import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, readFileSync, writeFileSync, copyFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { spawnSync } from 'node:child_process';

const root = mkdtempSync(join(tmpdir(), 'sop-release-check-'));
for (const name of ['scripts', 'deploy', 'bin']) mkdirSync(join(root, name));
copyFileSync(new URL('./release.sh', import.meta.url), join(root, 'scripts/release.sh'));
writeFileSync(join(root, 'deploy/data-version'), '2026-12-02\n');
writeFileSync(join(root, 'deploy/data-oldest'), '2026-10-02\n');
const calls = join(root, 'calls'), body = join(root, 'published-body');
const stub = (name, source) => writeFileSync(join(root, name), '#!/usr/bin/env bash\nset -eu\n' + source, { mode: 0o755 });
stub('bin/git', `
printf 'git %s\\n' "$*" >> "$SOP_RELEASE_CALLS"
case "$*" in
  'branch --show-current') echo main ;;
  'diff --quiet HEAD'|'fetch --tags origin'|'tag -l v0.14.0'|'tag -l v[0-9]* --points-at HEAD') ;;
  'tag -l v[0-9]*.[0-9]*.[0-9]* --sort=-v:refname') echo v0.13.0 ;;
  'rev-parse HEAD'|'rev-parse origin/main') echo same-commit ;;
  'show v0.13.0:deploy/data-oldest') echo 2026-10-02 ;;
  'tag -a v0.14.0 -m v0.14.0'|'push origin v0.14.0') ;;
  *) echo "Unexpected git call: $*" >&2; exit 97 ;;
esac
`);
stub('bin/npm', 'printf "npm %s\\n" "$*" >> "$SOP_RELEASE_CALLS"\n');
stub('bin/node', 'printf "node %s\\n" "$*" >> "$SOP_RELEASE_CALLS"\n');
stub('bin/gh', `
printf 'gh %s\\n' "$*" >> "$SOP_RELEASE_CALLS"
while [[ $# -gt 0 ]]; do
  if [[ $1 == --notes-file ]]; then cp "$2" "$SOP_RELEASE_BODY"; shift 2; else shift; fi
done
`);
stub('scripts/deploy-cloudflare.sh', 'echo deploy >> "$SOP_RELEASE_CALLS"\n');
writeFileSync(join(root, 'notes with spaces.md'), 'Compared with v0.13.0: new gameplay and fixes.\nFull comparison: v0.13.0...v0.14.0\n');
writeFileSync(join(root, 'blank.md'), ' \n\t\n');
writeFileSync(join(root, 'uncompared.md'), 'Some changes.\n');
writeFileSync(join(root, 'stale.md'), 'Old notes: v0.12.1...v0.13.0\n');
const run = args => {
  writeFileSync(calls, ''); writeFileSync(body, '');
  const result = spawnSync('bash', ['scripts/release.sh', 'v0.14.0', ...args], {
    cwd: root, encoding: 'utf8', env: { ...process.env, PATH: join(root, 'bin') + ':' + process.env.PATH,
      SOP_RELEASE_CALLS: calls, SOP_RELEASE_BODY: body },
  });
  return { ...result, calls: readFileSync(calls, 'utf8'), body: readFileSync(body, 'utf8') };
};
for (const args of [[], ['--notes-file', 'missing.md'], ['--notes-file', 'blank.md'], ['--notes-file']]) {
  const result = run(args);
  assert.notEqual(result.status, 0, 'missing or blank notes must stop the release');
  assert.equal(result.calls, '', 'notes are checked before Git or any external action');
}
for (const name of ['uncompared.md', 'stale.md']) {
  const result = run(['--notes-file', name]);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /comparison v0\.13\.0\.\.\.v0\.14\.0/);
  assert.doesNotMatch(result.calls, /git tag -a|git push|gh release|npm|deploy/);
}
for (const noDeploy of [true, false]) {
  const result = run([...(noDeploy ? ['--no-deploy'] : []), '--notes-file', 'notes with spaces.md']);
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.calls, /git tag -a v0\.14\.0/);
  assert.match(result.calls, /gh release create v0\.14\.0 .*--notes-file/);
  assert.doesNotMatch(result.calls, /--generate-notes/);
  assert.match(result.body, /^Compared with v0\.13\.0: new gameplay and fixes\./);
  assert.match(result.body, /Map data: 2026-12-02\. Works with maps from 2026-10-02\./);
  assert.equal(result.calls.includes('\ndeploy\n'), !noDeploy);
}
console.log('Release notes: missing/blank/uncompared notes blocked; written body, paths with spaces and deployment choice preserved.');
