import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { pool } from '../scripts/lib/http.mjs';
import { enrichAll } from '../scripts/lib/enrich.mjs';

process.env.BUILD_STATUS_FILE = path.join(os.tmpdir(), `bs-${Date.now()}.json`);

test('pool keeps order and limits concurrency', async () => {
  let active = 0;
  let max = 0;
  const out = await pool([1, 2, 3, 4, 5, 6], async (n) => {
    active++; max = Math.max(max, active);
    await new Promise((r) => setTimeout(r, 10));
    active--;
    return n * 2;
  }, 2);
  assert.deepEqual(out, [2, 4, 6, 8, 10, 12]);
  assert.ok(max <= 2);
});

test('enrichAll resumes from checkpoint', async () => {
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'cp-')), 'cp.json');
  let calls = 0;
  const f = async (k) => { calls++; return k.toUpperCase(); };
  const a = await enrichAll(['a', 'b', 'c'], (k) => k, f, { checkpointFile: file, label: 't1', budgetMinutes: 5 });
  assert.equal(a.complete, true);
  assert.equal(calls, 3);
  const b = await enrichAll(['a', 'b', 'c'], (k) => k, f, { checkpointFile: file, label: 't1', budgetMinutes: 5 });
  assert.equal(calls, 3);
  assert.equal(b.complete, true);
});

test('enrichAll stops at the time budget and reports remaining', async () => {
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'cp-')), 'cp.json');
  let calls = 0;
  const r = await enrichAll(['a', 'b'], (k) => k, async () => { calls++; return 1; }, { checkpointFile: file, label: 't2', budgetMinutes: 0 });
  assert.equal(calls, 0);
  assert.equal(r.complete, false);
  assert.equal(r.remaining, 2);
});

test('fatal errors are stored and not retried forever', async () => {
  const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'cp-')), 'cp.json');
  const f = async () => { throw Object.assign(new Error('HTTP 404'), { fatal: true }); };
  const r = await enrichAll(['x'], (k) => k, f, { checkpointFile: file, label: 't3', budgetMinutes: 5 });
  assert.equal(r.complete, true);
  assert.equal(r.cp.get('x').__error, 'HTTP 404');
});
