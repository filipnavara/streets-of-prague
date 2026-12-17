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
    t0: 0, marks: [{ name: 'run', t: 115 }], meta: {}, loaf: [],
    tiles: { test: { drawn: [{ wanted: 115, e: 148, ms: { assembly: 4, turnWait: 27, meshes: 2 } }] } },
    // A long interval ends before running starts, but its callback ends after
    // the marker. It must not be counted as a pause during the run.
    frames: [{ t: 0, end: 3 }, { t: 114, end: 116 }, { t: 131, end: 132 }, { t: 148, end: 149 }],
  }));
  const script = fileURLToPath(new URL('./hitch-report.mjs', import.meta.url));
  const table = execFileSync(process.execPath, [script, path, '--from', 'run', '--table'], { encoding: 'utf8' });
  assert(table.includes('17/17/17/17'), table);
  const report = execFileSync(process.execPath, [script, path, '--from', 'run'], { encoding: 'utf8' });
  assert.match(report, /max 17 ms; hitches >50 ms: 0/);
  assert.match(report, /mesh assembly: median 4, max 4 ms/);
  assert.match(report, /waiting for insertion: median 27, max 27 ms/);
  assert.match(report, /tile insertion: median 2, max 2 ms/);
  // A 120 ms task between callbacks delays entry on the 17 ms frame.
  // The next RAF timestamp catches up after only 5 ms outside the callback.
  writeFileSync(path, JSON.stringify({
    t0: 0, marks: [], meta: {}, tiles: {},
    frames: [{ t: 0, start: 0, end: 4 }, { t: 17, start: 124, end: 130 }, { t: 134, start: 135, end: 140 }],
    loaf: [{ s: 4, d: 126, scripts: [{ s: 4, d: 120, fn: 'prepare', url: 'terrain.ts' }] }],
  }));
  const gaps = execFileSync(process.execPath, [script, path], { encoding: 'utf8' });
  assert.match(gaps, /callback gaps: max 120 ms, >100 ms: 1/);
  assert.match(gaps, /120 ms, prepare@terrain.ts 120 ms/);
  assert.match(gaps, /unaccounted-gap hitches 0/);
  console.log('Hitch report: measurement markers use frame timestamps, excluding completed pre-run gaps.');
} finally { rmSync(directory, { recursive: true }); }
