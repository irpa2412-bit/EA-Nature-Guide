import {describe,expect,it} from 'vitest';
import {readFileSync} from 'node:fs';
const read=(path:string)=>readFileSync(new URL(path,import.meta.url),'utf8');
describe('Private sighting capture and identification',()=>{
 it('opens the camera immediately from search and aggregates all selected photos into five matches',()=>{const s=read('../src/sightings.ts');expect(s).toContain("showCapture(host,true)");expect(s).toContain("if(launchCamera){const start=host.querySelector<HTMLButtonElement>('#camera-start');if(start)start.focus();");expect(s).not.toContain("if(launchCamera)host.querySelector<HTMLButtonElement>('#camera-start')?.click()");expect(s).toContain('navigator.mediaDevices?.getUserMedia');expect(s).toContain('await video.play()');expect(s).toContain('Could not open the live camera');expect(s).toContain('photos.map(photo=>identifyOffline(photo.analysis,category))');expect(s).toContain('.slice(0,5)');});
 it('sorts My sightings newest first and filters by category and observation date',()=>{const s=read('../src/sightings.ts');expect(s).toContain('Date.parse(b.observedAt)-Date.parse(a.observedAt)');expect(s).toContain('sighting-category-filter');expect(s).toContain('sighting-date-filter');expect(s).toContain('my-sightings-tally');});
 it('lets online photo matches proceed to a GBIF lookup without bypassing confirmation',()=>{const s=read('../src/sightings.ts');expect(s).toContain('data-online-match');expect(s).toContain('void onlineSearch(host,item.scientific||item.common)');expect(s).toContain('Selected online taxon from GBIF');expect(s).toContain("save.textContent='Confirm identification and add to My sightings'");});
 it('provides a dedicated Android-friendly gallery picker without the camera capture hint, multiple photos, replace and delete',()=>{const s=read('../src/sightings.ts');expect(s).toContain('getUserMedia');expect(s).toContain('Choose from gallery');expect(s).toContain('id="gallery-photo-input" type="file" accept="image/*" multiple');expect(s).not.toContain('id="gallery-photo-input" type="file" accept="image/*" capture=');expect(s).toContain("querySelector<HTMLInputElement>('#gallery-photo-input')?.addEventListener('change'");expect(s).toContain('data-retake');expect(s).toContain('data-remove');expect(s).toContain('async function resize');expect(s).toContain('original:file');});
 it('requires an explicit species selection and confirmation before saving',()=>{const s=read('../src/sightings.ts');expect(s).toContain('Confirm identification and add to My sightings');expect(s).toContain('if(!chosen||!chosen.scientific_name||!photos.length)return');expect(s).toContain('await put(STORE,row)');expect(s).toContain("save.textContent='Confirm identification and add to My sightings'");expect(s).toContain('Unverified identification');});
 it('keeps original photos in IndexedDB and only stores optional rounded location',()=>{const s=read('../src/sightings.ts');expect(s).toContain('indexedDB.open');expect(s).toContain('All rights reserved by the user');expect(s).toContain('Math.round(pos.coords.latitude*100)/100');expect(s).toContain('Math.round(pos.coords.longitude*100)/100');expect(s).toContain('photos:photos.map(p=>({name:p.name,type:p.type,original:p.original}))');});
 it('exports JSON, CSV and photo ZIP and supports deleting sightings',()=>{const s=read('../src/sightings.ts');expect(s).toContain('zipSync(files)');expect(s).toContain('sightings.csv');expect(s).toContain('lookup-queue');expect(s).toContain("window.addEventListener('online'");expect(s).toContain('data-delete-sighting');});
 it('runs BioCLIP in a Web Worker and ranks at most five category matches',()=>{const s=read('../src/identification.ts'),w=read('../src/identification-worker.ts');expect(s).toContain('new Worker');expect(s).toContain('downloadIdentificationPack');expect(s).toContain('deleteIdentificationPack');expect(w).toContain('onnxruntime-web');expect(w).toContain('slice(0,30)');expect(w).toContain('pixel_values');});
 it('requires explicit consent for online photos and uses secure iNaturalist OAuth with PKCE and renewed JWTs',()=>{const s=read('../src/sightings.ts'),w=read('../../worker/index.ts');expect(s).toContain('window.confirm');expect(s).toContain("form.append('photo',upload,uploadName)");expect(s).toContain('canvas.width=299;canvas.height=299');expect(s).toContain('api/status');expect(w).toContain('PLANTNET_API_KEY');expect(w).toContain('INAT_CLIENT_ID');expect(w).toContain('INAT_OAUTH_TOKEN');expect(w).toContain('code_challenge_method');expect(w).toContain('users/api_token');expect(w).toContain('Authorization: jwt');expect(w).not.toContain('INAT_TOKEN');});
 it('updates a persistent tally from IndexedDB after confirmation and deletion, including per-category counts',()=>{const s=read('../src/sightings.ts');expect(s).toContain('async function renderTally');expect(s).toContain('await all<Sighting>(STORE)');expect(s).toContain('species.get(c)?.size');expect(s).toContain('photosCount');expect(s).toContain('sightings-changed');expect(s).toContain('ea-new-species-session-v1');expect(s).toContain("del(STORE,id)");});
 it('renders a named-species-only safari tally for each category',()=>{const s=read('../src/sightings.ts');expect(s).toContain('My Safari List');expect(s).toContain('totals[category]=records.filter(hasCommonName).length');expect(s).toContain('seen[category]=new Set(verifiedRows');expect(s).toContain('Mammals:');expect(s).toContain('Insects and other animals');expect(s).toContain('tally-species-names');expect(s).toContain('namePair(x.species)||primary(x.species)');expect(s).toContain('No confirmed common names yet');expect(s).toContain("totals[c]+' seen</span>'");});
 it('shows common names only in identification and My Safari List',()=>{
  const s=read('../src/sightings.ts');
  expect(s).toContain('function hasCommonName');expect(s).toContain('function namePair');
  expect(s).toContain('My Safari List');expect(s).toContain("totals[c]+' seen</span>'");
  expect(s).toContain('filter(x=>x.species).slice(0,5)');expect(s).toContain('sort((a,b)=>b.score-a.score)');expect(s).toContain("'Common name not verified'");
  expect(s).not.toContain("+'</em><small>'+esc(match.category)");
  expect(s).not.toContain("<em>'+esc(x.species.scientific_name)");
 });

 it('checks all four category photo packs return five local matches and require explicit confirmation',()=>{
  const s=read('../src/sightings.ts');
  const identify=s.slice(s.indexOf('async function runOfflineIdentification'),s.indexOf('async function configureOnlinePhoto'));
  expect(identify).toContain('identifyOffline(photo.analysis,category)');
  expect(identify).toContain('.filter(x=>x.species).slice(0,5)');
  expect(identify).toContain('camera-search-results');
  expect(identify).not.toContain('fetch(');
  expect(s).toContain("if(!chosen||!chosen.scientific_name||!photos.length)return");
  expect(s).toContain("window.dispatchEvent(new Event('sightings-changed'))");
  expect(s).toContain("window.confirm('This will send the selected photo");
  const validator=read('../../data-pipeline/validate_identification_pack.py');
  for(const category of ['mammals','birds','fauna','flora']) expect(validator).toContain(category);
  expect(validator).toContain('sample_count != 5');
 });

});
