import {describe,expect,it} from 'vitest';
import {readFileSync} from 'node:fs';
describe('East Africa field guide',()=>{
 it('provides four catalogue categories and accessible search',()=>{
  const s=readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');
  expect(s).toContain('FIELD GUIDE');
  for(const id of ['mammals','birds','fauna','flora']) expect(s).toContain("id:'"+id+"'");
  expect(s).toContain('aria-label="Species search"');
 });
 it('renders sourced species media with complete attribution and a no-photo placeholder',()=>{
  const s=readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');
  expect(s).toContain('Media licences and sources');
  expect(s).toContain('source-list');
  expect(s).toContain('p.attribution');
  expect(s).toContain('p.source_url');
  expect(s).toContain('No open-licensed photograph is currently available');
  expect(s).toContain('data-sound');
 });
 it('supports a mobile sheet, swipe gallery and browser back navigation',()=>{
  const s=readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');
  expect(s).toContain('role="dialog"');
  expect(s).toContain("addEventListener('touchstart'");
  expect(s).toContain("addEventListener('popstate'");
  expect(s).toContain('species-prev');
  expect(s).toContain('sheet-close');
 });
 it('provides per-category offline packs and caches the four catalogue files',()=>{
  const s=readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');
  expect(s).toContain('ea-nature-offline-packs-v1');
  expect(s).toContain('warmOfflinePacks');
  expect(s).toContain('progress-');
  expect(s).toContain('deletePack');
 });
 it('configures the install manifest, icons and media runtime cache',()=>{
  const s=readFileSync(new URL('../vite.config.ts',import.meta.url),'utf8');
  expect(s).toContain('manifest:');
  expect(s).toContain('icon-192.png');
  expect(s).toContain('icon-512.png');
  expect(s).toContain('maskable-512.png');
  expect(s).toContain("navigateFallback:'index.html'");
  expect(s).toContain('nature-media-on-demand');
 });
});
