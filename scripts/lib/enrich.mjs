import fs from 'node:fs';
import path from 'node:path';
import { createCheckpoint, createBudget } from './checkpoint.mjs';
import { pool } from './http.mjs';

const STATUS_FILE = process.env.BUILD_STATUS_FILE || 'data/.checkpoint/build-status.json';
let runBudget = null;
const getRunBudget = () => (runBudget ||= createBudget());

function writeStatus(label, entry) {
  fs.mkdirSync(path.dirname(STATUS_FILE), { recursive: true });
  let s = { sections: {} };
  try { s = JSON.parse(fs.readFileSync(STATUS_FILE, 'utf8')); s.sections ||= {}; } catch {}
  s.sections[label] = entry;
  s.complete = Object.values(s.sections).every((x) => x.complete);
  s.updated = new Date().toISOString();
  fs.writeFileSync(STATUS_FILE, JSON.stringify(s, null, 2));
}

export async function enrichAll(items, keyFn, fetchFn, opts = {}) {
  const { checkpointFile, concurrency = 4, label = 'items', budgetMinutes = null } = opts;
  const cp = createCheckpoint(checkpointFile);
  const budget = budgetMinutes != null ? createBudget(budgetMinutes) : getRunBudget();
  const todo = items.filter((it) => !cp.has(keyFn(it)));
  console.log(`[${label}] ${items.length} total, ${items.length - todo.length} cached, ${todo.length} to fetch, ${Math.max(0, Math.round(budget.remainingMs() / 60000))} min budget left`);
  let done = 0;
  let failed = 0;
  await pool(todo, async (it) => {
    if (budget.expired()) return;
    const key = keyFn(it);
    try {
      cp.set(key, await fetchFn(it));
    } catch (e) {
      if (e.fatal) cp.set(key, { __error: e.message });
      else { failed++; console.warn(`[${label}] ${key}: ${e.message}`); }
    }
    if (++done % 100 === 0) { cp.flush(); console.log(`[${label}] ${done}/${todo.length}`); }
  }, concurrency);
  cp.flush();
  const remaining = items.filter((it) => !cp.has(keyFn(it))).length;
  writeStatus(label, { complete: remaining === 0, remaining, failed, total: items.length });
  return { cp, complete: remaining === 0, remaining, failed };
}
