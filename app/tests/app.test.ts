import {describe,expect,it} from 'vitest';
import {readFileSync} from 'node:fs';
describe('PWA scaffold',()=>{
 it('has a field guide and labelled search area',()=>{const s=readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');expect(s).toContain('FIELD GUIDE');expect(s).toContain('aria-label="Species search"');});
 it('configures Workbox precache and offline fallback',()=>{const s=readFileSync(new URL('../vite.config.ts',import.meta.url),'utf8');expect(s).toContain('globPatterns');expect(s).toContain("navigateFallback:'index.html'");expect(s).toContain('nature-data-packs');});
});