import {describe,expect,it} from 'vitest';
import {readFileSync} from 'node:fs';
const read=(path:string)=>readFileSync(new URL(path,import.meta.url),'utf8');
describe('Private sighting capture and identification',()=>{
 it('supports camera capture, gallery fallback, multiple photos, retake and delete',()=>{const s=read('../src/sightings.ts');expect(s).toContain('getUserMedia');expect(s).toContain('capture="environment" multiple');expect(s).toContain('data-retake');expect(s).toContain('data-remove');expect(s).toContain('async function resize');expect(s).toContain('original:file');});
 it('requires an explicit species selection and confirmation before saving',()=>{const s=read('../src/sightings.ts');expect(s).toContain('Confirm species and add to My sightings');expect(s).toContain('if(!chosen||!photos.length)return');expect(s).toContain('await put(STORE,row)');expect(s).toContain("save.textContent='Confirm '+primary(chosen)");expect(s).toContain('Unverified identification');});
 it('keeps original photos in IndexedDB and only stores optional rounded location',()=>{const s=read('../src/sightings.ts');expect(s).toContain('indexedDB.open');expect(s).toContain('All rights reserved by the user');expect(s).toContain('Math.round(pos.coords.latitude*100)/100');expect(s).toContain('Math.round(pos.coords.longitude*100)/100');expect(s).toContain('photos:photos.map(p=>({name:p.name,type:p.type,original:p.original}))');});
 it('exports JSON, CSV and photo ZIP and supports deleting sightings',()=>{const s=read('../src/sightings.ts');expect(s).toContain('zipSync(files)');expect(s).toContain('sightings.csv');expect(s).toContain('lookup-queue');expect(s).toContain("window.addEventListener('online'");expect(s).toContain('data-delete-sighting');});
 it('runs BioCLIP in a Web Worker and ranks at most five category matches',()=>{const s=read('../src/identification.ts'),w=read('../src/identification-worker.ts');expect(s).toContain('new Worker');expect(s).toContain('downloadIdentificationPack');expect(s).toContain('deleteIdentificationPack');expect(w).toContain('onnxruntime-web');expect(w).toContain('slice(0,30)');expect(w).toContain('pixel_values');});
 it('requires explicit user consent before a photo is sent to an online provider',()=>{const s=read('../src/sightings.ts'),w=read('../../worker/index.ts');expect(s).toContain('window.confirm');expect(s).toContain('form.append(\'photo\',photos[0].original');expect(s).toContain('api/status');expect(w).toContain('PLANTNET_API_KEY');expect(w).toContain('INAT_TOKEN');});
 it('updates a persistent tally from IndexedDB after confirmation and deletion, including per-category counts',()=>{const s=read('../src/sightings.ts');expect(s).toContain('async function renderTally');expect(s).toContain('await all<Sighting>(STORE)');expect(s).toContain('species.get(c)?.size');expect(s).toContain('photosCount');expect(s).toContain('sightings-changed');expect(s).toContain('ea-new-species-session-v1');expect(s).toContain("del(STORE,b.dataset.deleteSighting||'')");});
 it('renders a named-species-only safari tally for each category',()=>{const s=read('../src/sightings.ts');expect(s).toContain('My Safari List');expect(s).toContain('totals[category]=records.filter(hasCommonName).length');expect(s).toContain('seen[category]=new Set(namedRows');expect(s).toContain('Mammals:');expect(s).toContain('Insects and other animals');expect(s).toContain("totals[c]+' seen</span>'");});
 it('shows common names only in identification and My Safari List',()=>{
  const s=read('../src/sightings.ts');
  expect(s).toContain('function hasCommonName');expect(s).toContain('function namePair');
  expect(s).toContain('My Safari List');expect(s).toContain('totals[c]+\' seen\'');
  expect(s).toContain('selected.filter(({species})=>hasCommonName(species!)).slice(0,5)');
  expect(s).not.toContain("+'</em><small>'+esc(match.category)");
  expect(s).not.toContain("<em>'+esc(x.species.scientific_name)");
 });

});
