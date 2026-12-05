import fs from 'node:fs';
import path from 'node:path';

function bytes(p) {
  if (!fs.existsSync(p)) return 0;
  const st = fs.statSync(p);
  if (st.isFile()) return st.size;
  return fs.readdirSync(p).reduce((n, f) => n + bytes(path.join(p, f)), 0);
}
const targets = process.argv.slice(2);
if (!targets.length) { console.error('No artifact paths given'); process.exit(1); }
let bad = 0;
for (const t of targets) {
  const n = bytes(t);
  console.log(`${t}: ${n} bytes`);
  if (n === 0) { console.error(`EMPTY OR MISSING: ${t}`); bad++; }
}
process.exit(bad ? 1 : 0);
