import {describe,expect,it} from 'vitest';
import {commonNamePair,displayCommonName,hasVerifiedCommonName,primaryCommonName,verifiedCommonNameSearchFields} from '../src/common-names';

const base={scientific_name:'Panthera leo',primary_english_name:'Lion',primary_swahili_name:'Simba',names:[
 {name:'Lion',language:'en',source:'Mammal Diversity Database',source_url:'https://example.org/mdd',licence:'CC-BY-4.0',primary:true},
 {name:'Simba',language:'sw',source:'GBIF vernacular names',source_url:'https://www.gbif.org/dataset/example',licence:'CC0-1.0',primary:true},
]};

describe('verified bilingual common-name presentation',()=>{
 it('uses sourced English and Swahili names as display titles and bilingual secondary labels',()=>{
  expect(hasVerifiedCommonName(base)).toBe(true);
  expect(primaryCommonName(base,'en')).toBe('Lion');
  expect(primaryCommonName(base,'sw')).toBe('Simba');
  expect(commonNamePair(base)).toBe('Lion · Simba');
  expect(verifiedCommonNameSearchFields(base)).toEqual(['Lion','Simba']);
 });
 it('does not trust denormalized display fields without a sourced name record',()=>{
  const species={primary_english_name:'Invented name',primary_swahili_name:'Jina la kubuni',names:[]};
  expect(hasVerifiedCommonName(species)).toBe(false);
  expect(primaryCommonName(species)).toBe('');
 });
 it('requires source attribution and a known language, but not a media licence',()=>{
  const species={names:[
   {name:'Unsupported',language:'en',source:'Source',source_url:'',licence:'CC-BY-4.0',primary:true},
   {name:'Unlicensed',language:'sw',source:'Source',source_url:'https://example.org/name',licence:'All rights reserved',primary:true},
   {name:'Unknown language',language:'und',source:'Source',source_url:'https://example.org/name',licence:'CC0-1.0',primary:true},
  ]};
  expect(hasVerifiedCommonName(species)).toBe(true);
  expect(commonNamePair(species)).toBe('Unlicensed');
  expect(hasVerifiedCommonName({names:[species.names[0],species.names[2]]})).toBe(false);
 });
 it('recognizes regional English codes and displays other sourced languages before scientific names',()=>{
  const species={names:[
   {name:'Lion',language:'en-AU',source:'GBIF vernacular names',source_url:'https://www.gbif.org/species/123',licence:'CC-BY-SA-4.0'},
   {name:'Löwe',language:'de',source:'GBIF',source_url:'https://www.gbif.org/species/123',licence:'CC-BY-4.0'},
  ]};
  expect(hasVerifiedCommonName(species)).toBe(true);
  expect(primaryCommonName(species,'en')).toBe('Lion');
  expect(verifiedCommonNameSearchFields(species)).toEqual(['Lion','Löwe']);
 });
 it('uses a sourced non-English/non-Swahili name rather than the scientific binomial when that is all that exists',()=>{
  const species={names:[{name:'Löwe',language:'de',source:'GBIF',source_url:'https://www.gbif.org/species/123',licence:'CC-BY-4.0'}]};
  expect(hasVerifiedCommonName(species)).toBe(true);
  expect(primaryCommonName(species)).toBe('Löwe');
  expect(commonNamePair(species)).toBe('Löwe');
 });
 it('stores the full descriptive fallback but displays only its common-name portion',()=>{
  const species={names:[{name:'Whistling thorn (Acacia tortilis)',language:'en',source:'GBIF genus vernacular names API',source_url:'https://www.gbif.org/species/123',descriptive:true,primary:true}]};
  expect(displayCommonName(species.names[0])).toBe('Whistling thorn');
  expect(primaryCommonName(species)).toBe('Whistling thorn');
  expect(verifiedCommonNameSearchFields(species)).toEqual(['Whistling thorn (Acacia tortilis)','Whistling thorn']);
 });
 it('falls back to the other verified language without inventing a translation',()=>{
  const species={names:[{name:'Tembo',language:'sw',source:'GBIF',source_url:'https://www.gbif.org/dataset/example',licence:'CC-BY-4.0',primary:true}]};
  expect(primaryCommonName(species,'en')).toBe('Tembo');
  expect(commonNamePair(species)).toBe('Tembo');
 });
});
