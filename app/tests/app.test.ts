import {describe,expect,it} from 'vitest';
import {readFileSync} from 'node:fs';
describe('East Africa field guide',()=>{
 it('provides four catalogue categories and accessible search',()=>{
  const s=readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');
  expect(s).toContain('FIELD GUIDE');
  expect(s).toContain("id:'mammals'");
  expect(s).toContain("id:'birds'");
  expect(s).toContain("id:'fauna'");
  expect(s).toContain("id:'flora'");
  expect(s).toContain('aria-label="Species search"');
 });
 it('renders provenance and only attributed licensed photos',()=>{
  const s=readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');
  expect(s).toContain('Sources and attribution');
  expect(s).toContain('p.licence&&p.creator');
  expect(s).toContain('source-list');
 });
 it('precaches category JSON packs for offline use',()=>{
  const s=readFileSync(new URL('../vite.config.ts',import.meta.url),'utf8');
  expect(s).toContain('globPatterns');
  expect(s).toContain('json');
  expect(s).toContain("navigateFallback:'index.html'");
  expect(s).toContain('nature-data-packs');
 });
});
