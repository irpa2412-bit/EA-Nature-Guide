import fs from 'node:fs';
import path from 'node:path';

export function createCheckpoint(file) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  let data = {};
  if (fs.existsSync(file)) {
    try { data = JSON.parse(fs.readFileSync(file, 'utf8')); } catch { data = {}; }
  }
  let dirty = 0;
  function flush() {
    fs.writeFileSync(file + '.tmp', JSON.stringify(data));
    fs.renameSync(file + '.tmp', file);
    dirty = 0;
  }
  return {
    has: (k) => Object.hasOwn(data, k),
    get: (k) => data[k],
    set(k, v) { data[k] = v; if (++dirty >= 25) flush(); },
    flush,
    size: () => Object.keys(data).length,
    all: () => data,
  };
}

export function createBudget(minutes = Number(process.env.DATA_BUDGET_MINUTES || 150)) {
  const end = Date.now() + minutes * 60000;
  return { expired: () => Date.now() >= end, remainingMs: () => end - Date.now() };
}
