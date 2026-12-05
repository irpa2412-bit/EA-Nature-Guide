const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function fetchWithRetry(url, opts = {}) {
  const { timeoutMs = 30000, retries = 4, baseDelayMs = 1000, headers = {}, parse = 'json' } = opts;
  let lastErr;
  for (let attempt = 0; attempt <= retries; attempt++) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, {
        headers: { 'User-Agent': 'EA-Nature-Guide/1.0 (https://github.com/irpa2412-bit/EA-Nature-Guide)', ...headers },
        signal: ctrl.signal,
      });
      if (res.status === 429 || res.status >= 500) {
        const ra = Number(res.headers.get('retry-after'));
        const wait = Number.isFinite(ra) && ra > 0 ? Math.min(ra * 1000, 60000) : baseDelayMs * 2 ** attempt;
        lastErr = new Error(`HTTP ${res.status} ${url}`);
        if (attempt < retries) { clearTimeout(timer); await sleep(wait + Math.random() * 250); continue; }
        throw lastErr;
      }
      if (!res.ok) throw Object.assign(new Error(`HTTP ${res.status} ${url}`), { fatal: true });
      const out = parse === 'text' ? await res.text() : await res.json();
      clearTimeout(timer);
      return out;
    } catch (e) {
      clearTimeout(timer);
      lastErr = e;
      if (e.fatal || attempt === retries) throw e;
      await sleep(baseDelayMs * 2 ** attempt + Math.random() * 250);
    }
  }
  throw lastErr;
}

export async function pool(items, worker, concurrency = 4) {
  const results = new Array(items.length);
  let next = 0;
  async function run() {
    while (true) {
      const idx = next++;
      if (idx >= items.length) return;
      results[idx] = await worker(items[idx], idx);
    }
  }
  await Promise.all(Array.from({ length: Math.min(concurrency, items.length) }, run));
  return results;
}
