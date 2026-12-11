import {describe,expect,it} from 'vitest';
import {readFileSync} from 'node:fs';
import {matchesSearch} from '../src/search';
const source=()=>readFileSync(new URL('../src/main.ts',import.meta.url),'utf8');
const styles=()=>readFileSync(new URL('../src/style.css',import.meta.url),'utf8');
const searchSource=()=>readFileSync(new URL('../src/search.ts',import.meta.url),'utf8');
const sightingsSource=()=>readFileSync(new URL('../src/sightings.ts',import.meta.url),'utf8');
const identifySource=()=>readFileSync(new URL('../src/identification.ts',import.meta.url),'utf8');
const workerSource=()=>readFileSync(new URL('../src/identification-worker.ts',import.meta.url),'utf8');
describe('East Africa field guide',()=>{
 it('renders camera matches in the same catalogue list as typed search and routes selection to confirmation',()=>{const main=source(),capture=sightingsSource();expect(main).toContain('cameraSearchResults');expect(main).toContain('if(cameraSearchResults)return cameraSearchResults');expect(main).toContain("window.addEventListener('camera-search-results'");expect(main).toContain("new CustomEvent('camera-search-selected'");expect(capture).toContain("new CustomEvent('camera-search-results'");expect(capture).toContain("window.addEventListener('camera-search-selected'");});
 it('puts camera search inside the shared catalogue search bar and renders the live tally on home',()=>{const s=source();expect(s).toContain('id="search-camera-button"');expect(s).toContain('aria-label="Search by camera photo"');expect(s).toContain('id="live-tally"');expect(s).toContain('search-with-camera');});
 it('shows a prominent direct camera-identification action and a separate add-sighting action',()=>{const s=source(),capture=sightingsSource();expect(s).toContain('id="identify-camera-button"');expect(s).toContain('id="camera-access-button"');expect(s).toContain('shell();initSightings();platformHint();');expect(s).toContain('📷 Identify a species');expect(s).toContain("addEventListener('click',openCameraSearch)");expect(capture).toContain('＋ Add sighting');expect(capture).toContain('file-picker-input');expect(capture).toContain('capture="environment"');expect(capture).toContain('accept="image/*" multiple');expect(capture).not.toContain('multiple hidden');expect(capture).toContain('takeNativePhoto');expect(capture).toContain('pickNativePhotos');expect(capture).toContain("const startCamera=async()=>");expect(capture).toContain("host.querySelector('#camera-start')?.addEventListener('click',()=>void startCamera())");expect(capture).not.toContain("if(launchCamera)host.querySelector<HTMLButtonElement>('#camera-start')?.click()");});
 it('serves a plain phone diagnostics page with independent camera, gallery and permission tests',()=>{const page=readFileSync(new URL('../public/phone-test.html',import.meta.url),'utf8');expect(page).toContain('Test camera');expect(page).toContain('capture=\"environment\"');expect(page).toContain('Test gallery');expect(page).toContain('multiple class=\"picker-input\"');expect(page).toContain('getUserMedia');expect(page).not.toContain('serviceWorker.register');expect(page).not.toContain('type=\"module\"');});
 it('keeps installation help user-invoked so it cannot cover first-use camera controls',()=>{const s=source();expect(s).toContain('function showInstallHelp()');expect(s).toContain('Install EA Nature Guide');expect(s).toContain('Add to Home Screen');expect(s).toContain('beforeinstallprompt');expect(s).toContain('install-dialog');expect(s).not.toContain('maybeShowInstallPrompt');expect(s).not.toContain('ea-nature-install-prompt-shown');});
 it('puts camera and installation actions in the hero and keeps installation help visible when already installed',()=>{const s=source();expect(s).toContain('id="hero-camera-button"');expect(s).toContain('id="hero-install-button"');expect(s).toContain("addEventListener('click',openCameraSearch)");expect(s).toContain("addEventListener('click',installApp)");expect(s).toContain("button.hidden=false;button.textContent=standalone?'Installation help'");expect(s).not.toContain('if(isStandalone())return;const host=document.querySelector<HTMLElement>(\'#install-modal-root\')');});
 it('prioritizes photos above the fold and reports real photo/name coverage for the active category',()=>{const s=source();expect(s).toContain("i<8?'eager':'lazy'");expect(s).toContain('species with photos');expect(s).toContain('with common names');expect(s).toContain("referrerpolicy=\"no-referrer\"");});
 it('provides four catalogue categories and accessible search',()=>{
  const s=source();expect(s).toContain('FIELD GUIDE');
  for(const id of ['mammals','birds','fauna','flora'])expect(s).toContain("id:'"+id+"'");
  expect(s).toContain('aria-label="Species search"');
 });
 it('renders English and Kiswahili primary names and indexes all names',()=>{
  const s=source(),names=readFileSync(new URL('../src/common-names.ts',import.meta.url),'utf8');expect(s).toContain('primary_english_name');expect(s).toContain('primary_swahili_name');expect(s).not.toContain('language-select');
  expect(s).toContain("primaryCommonName(x,'en')");expect(names).not.toContain('ALLOWED_NAME_LICENCES');expect(names).toContain("base === 'swa'");expect(names).toContain("base === 'eng'");expect(names).toContain(".split('-')[0]");
  expect(s).toContain('verifiedCommonNameSearchFields(x)');expect(s).toContain('matchesSearch(query');expect(searchSource()).toContain("normalize('NFD')");
  expect(searchSource()).toContain("replace(/[\\u0300-\\u036f]/g,'')");
 });
 it('matches English, Kiswahili, scientific and partial names case- and accent-insensitively',()=>{
  const fields=['Lion','Simba','Panthera leo','Éléphant'];
  expect(matchesSearch('lion',fields)).toBe(true);
  expect(matchesSearch('SIMBA',fields)).toBe(true);
  expect(matchesSearch('panthera leo',fields)).toBe(true);
  expect(matchesSearch('panth',fields)).toBe(true);
  expect(matchesSearch('elephant',fields)).toBe(true);
  expect(matchesSearch('unknown species',fields)).toBe(false);
 });
 it('shows uncropped lead photos on cards with attribution and aligned missing-photo frames',()=>{
  const s=source(),c=styles();expect(s).toContain('species-photo-frame');expect(s).toContain('p.attribution');
  expect(s).toContain('p.licence');expect(s).toContain('m.licence');expect(s).toContain('source_url');expect(s).toContain('No open photo yet');
  expect(c).toContain('object-fit:contain');expect(c).not.toMatch(/species-thumb[^}]*object-fit:\s*cover/);
  expect(s).toContain('loading="lazy"');
 });
 it('shows per-photo BioCLIP visual comparison results when the published report is available',()=>{
  const s=source();expect(s).toContain("data/photo-verification.json");
  expect(s).toContain('BioCLIP top-1 species match');expect(s).toContain('BioCLIP top-5 species match');
  expect(s).toContain('BioCLIP did not rank this species in the top five');
 });
 it('opens species details as a full page, never a name-triggered popup',()=>{
  const s=source(),c=styles();expect(s).toContain('species-detail');expect(s).toContain('data-view-photo');
  expect(s).toContain('function openPhotoViewer');expect(s).toContain('photo-viewer');expect(s).toContain('history.back()');
  expect(s).toContain('aria-label="Species details"');expect(s).not.toContain('role="dialog" aria-modal="true" aria-label="Species detail sheet"');expect(s).toContain('main.hidden=true');expect(s).not.toContain('id="sheet-backdrop"');
  expect(c).toContain('position:fixed');expect(c).toContain('bottom:0');expect(c).toContain('pinch-zoom');
 });
 it('supports up to five swipeable detail photos and Android/browser back dismissal',()=>{
  const s=source();expect(s).toContain('photos.slice(0,5)');expect(s).toContain("addEventListener('touchstart'");
  expect(s).toContain("addEventListener('popstate'");expect(s).toContain('viewer-close');
 });
 it('preserves offline packs, sound playback, and install prompts',()=>{
  const s=source();expect(sightingsSource()).toContain('Unverified identification');expect(sightingsSource()).toContain('window.confirm(\'This will send the selected photo');expect(sightingsSource()).toContain('normalizeSearch(n)');expect(sightingsSource()).toContain('if(saved)await cache.put(url,response.clone())');expect(identifySource()).toContain('identifyOffline');expect(workerSource()).toContain('InferenceSession.create');expect(s).toContain('ea-nature-offline-packs-v1');expect(s).toContain('cache.match(url)');expect(s).toContain('if(saved)await cache.put(url,r.clone())');expect(s).toContain("saved?'Saved':'Save offline'");
  expect(s).toContain('data-sound');expect(s).toContain('beforeinstallprompt');expect(s).toContain("navigator.maxTouchPoints>1");expect(s).toContain('showOffline');
 });
 it('configures PWA manifest, icons and on-demand media caching',()=>{
  const s=readFileSync(new URL('../vite.config.ts',import.meta.url),'utf8');
  expect(s).toContain('manifest:');expect(s).toContain('icon-192.png');expect(s).toContain('icon-512.png');
  expect(s).toContain('maskable-512.png');expect(s).toContain("navigateFallback:'index.html'");expect(s).toContain('EA-Nature-Guide\\/');
  expect(s).toContain('ea-nature-media-v'); expect(s).toContain('cleanupOutdatedCaches:true'); expect(s).toContain('skipWaiting:false'); expect(s).toContain('clientsClaim:true');
 });
 it('shows all species records and uses a plain label instead of a scientific-name fallback',()=>{
  const s=source();expect(s).toContain("label:'Insects and other animals'");expect(s).toContain("label:'Plants'");
  expect(s).toContain('const hasCommonName=');expect(s).toContain('occurrence_count');
  expect(s).toContain("primary(x)||'Species'");
  expect(s).toContain('nameLine(x)');expect(s).not.toContain('scientificSub(x)');
  expect(s).toContain('Scientific name</span>');expect(s).toContain('x.scientific_name');
  expect(s).not.toContain('Classification</dt>');expect(s).not.toContain('family||x.class||x.kingdom');
  expect(s).not.toContain('Common name not verified');expect(s).not.toContain('Common name unavailable');
 });
 it('keeps every catalogue record visible and searches scientific and common names',()=>{
  const s=source();expect(s).toContain('[x.scientific_name,...verifiedCommonNameSearchFields(x)]');
  expect(s).toContain('return matchesSearch(query,[x.scientific_name,...verifiedCommonNameSearchFields(x)])');
  expect(s).toContain('pack.records.filter(searchMatches)');
  expect(s).not.toContain('pack.records.filter(hasCommonName).filter(searchMatches)');
 });

});
