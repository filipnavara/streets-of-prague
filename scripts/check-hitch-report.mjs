import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const directory = mkdtempSync(join(tmpdir(), 'sop-hitch-report-'));
try {
  const path = join(directory, 'frames.json');
  writeFileSync(path, JSON.stringify({
    t0: 0, marks: [{ name: 'run', t: 115 }], meta: {}, tiles: {}, loaf: [],
    // A long interval ends before running starts, but its callback ends after
    // the marker. It must not be counted as a pause during the run.
    frames: [{ t: 0, end: 3 }, { t: 114, end: 116 }, { t: 131, end: 132 }, { t: 148, end: 149 }],
  }));
  const script = fileURLToPath(new URL('./hitch-report.mjs', import.meta.url));
  const table = execFileSync(process.execPath, [script, path, '--from', 'run', '--table'], { encoding: 'utf8' });
  assert(table.includes('17/17/17/17'), table);
  const report = execFileSync(process.execPath, [script, path, '--from', 'run'], { encoding: 'utf8' });
  assert.match(report, /max 17 ms; hitches >50 ms: 0/);
  console.log('Hitch report: measurement markers use frame timestamps, excluding completed pre-run gaps.');
} finally { rmSync(directory, { recursive: true }); }
