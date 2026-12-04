import importlib.util
import unittest
import tempfile
from pathlib import Path
ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location("enrich_names",ROOT/"enrich_names.py")
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class CommonNameTests(unittest.TestCase):
 def test_only_explicit_open_licences_are_retained(self):
  names=[]
  module.add(names,"Simba","sw","Wikidata labels/aliases (CC0-1.0)","CC0-1.0")
  module.add(names,"Lion","en","Wikidata labels/aliases (CC0-1.0)","CC0-1.0")
  module.add(names,"Lion","en","Unlicensed source","")
  self.assertEqual(len(names),2)
  self.assertTrue(all(x["language"] and x["source"] and x["licence"] for x in names))
 def test_duplicate_name_and_language_is_not_repeated(self):
  names=[]
  module.add(names,"Lion","en","Wikidata","CC0-1.0")
  module.add(names,"lion","en","Wikipedia","CC-BY-SA-4.0")
  self.assertEqual(len(names),1)
 def test_gbif_language_codes_are_normalized(self):
  self.assertEqual(module.language_code("eng"),"en")
  self.assertEqual(module.language_code("swa"),"sw")
 def test_other_published_language_names_are_retained(self):
  names=[]
  module.add(names,"Lion","fr","GBIF vernacular names API","CC0-1.0","https://www.gbif.org/dataset/example")
  self.assertEqual([(x["name"],x["language"]) for x in names],[("Lion","fr")])
 def test_catalogue_of_life_exact_match_returns_vernacular_names(self):
  original=module.get
  try:
   requested=[]
   def fake_get(url,params=None,validator=None):
    if url.endswith("/nameusage/search"):
     requested.append((url,params))
     data={"result":[{"id":"Q123","usage":{"id":"Q123","status":"accepted","name":{"scientificName":"Acacia tortilis"}}}]}
     self.assertTrue(validator(data))
     return data
    data={"vernacularNames":[{"name":"Umbrella thorn","language":"en"},{"name":"Mgunga","language":"sw"}]}
    self.assertTrue(validator(data))
    return data
   module.get=fake_get
   names,taxon_id=module.col_vernacular_names("Acacia_tortilis",force=True)
   self.assertEqual(taxon_id,"Q123")
   self.assertEqual(requested[0][1]["q"],"Acacia tortilis")
   self.assertNotIn("rank",requested[0][1])
   self.assertIn("/dataset/317037/nameusage/search",requested[0][0])
   self.assertIn(("Umbrella thorn","en"),names)
   self.assertIn(("Mgunga","sw"),names)
  finally:module.get=original
 def test_incomplete_responses_are_retried_six_times(self):
  original_session=module.requests.Session
  original_sleep=module.time.sleep
  had_session=hasattr(module.LOCAL,"session")
  saved_session=getattr(module.LOCAL,"session",None)
  calls={"count":0}
  class Response:
   status_code=200
   headers={}
   def __init__(self,data):self.data=data
   def raise_for_status(self):pass
   def json(self):return self.data
  class Session:
   headers={}
   def get(self,url,params=None,timeout=None):
    calls["count"]+=1
    return Response({"result":[]} if calls["count"]==6 else {})
  try:
   module.LOCAL.__dict__.pop("session",None)
   module.requests.Session=Session
   module.time.sleep=lambda delay:None
   data=module.get("https://example.test/ea-nature-retry-unit-test",validator=lambda value:isinstance(value,dict) and isinstance(value.get("result"),list))
   self.assertEqual(calls["count"],6)
   self.assertEqual(data,{"result":[]})
  finally:
   module.requests.Session=original_session
   module.time.sleep=original_sleep
   if had_session:module.LOCAL.session=saved_session
   else:module.LOCAL.__dict__.pop("session",None)
 def test_genus_name_skips_species_only_catalogue_of_life_search(self):
  original=module.get
  try:
   calls=[]
   module.get=lambda url,params=None,validator=None: calls.append((url,params)) or {}
   names,taxon_id=module.col_vernacular_names("Ficus")
   self.assertEqual(names,[])
   self.assertIsNone(taxon_id)
   self.assertEqual(calls,[])
  finally:module.get=original
 def test_genus_records_use_only_gbif_and_wikidata_sources(self):
  original_birdnet=module.BIRDNET_NAMES
  original_mdd=module.mdd_common_name
  original_wikidata=module.wikidata_names
  original_failed=module.WIKIDATA_FAILED_NAMES
  try:
   module.BIRDNET_NAMES={"ficus":[("Fig","en")]}
   module.mdd_common_name=lambda scientific:"Fig"
   module.wikidata_names=lambda scientific:([],None,{})
   module.WIKIDATA_FAILED_NAMES=set()
   enriched=module.enrich_record({"scientific_name":"Ficus"},"mammals",{})
   self.assertEqual(enriched["names"],[])
   self.assertEqual(enriched["name_sources_checked"],["Wikidata exact scientific-name match (P225)"])
  finally:
   module.BIRDNET_NAMES=original_birdnet
   module.mdd_common_name=original_mdd
   module.wikidata_names=original_wikidata
   module.WIKIDATA_FAILED_NAMES=original_failed
 def test_skips_catalogue_of_life_when_both_visitor_languages_are_sourced(self):
  original_birdnet=module.BIRDNET_NAMES
  original_col=module.col_vernacular_names
  original_wikidata=module.wikidata_names
  original_failed=module.WIKIDATA_FAILED_NAMES
  try:
   module.BIRDNET_NAMES={"panthera leo":[("Lion","en"),("Simba","sw")]}
   module.col_vernacular_names=lambda scientific: (_ for _ in ()).throw(AssertionError("CoL should be skipped"))
   module.wikidata_names=lambda scientific:([],None,{})
   module.WIKIDATA_FAILED_NAMES=set()
   enriched=module.enrich_record({"scientific_name":"Panthera_leo"},"birds",{})
   self.assertEqual(enriched["primary_english_name"],"Lion")
   self.assertEqual(enriched["primary_swahili_name"],"Simba")
   self.assertNotIn(module.COL_SOURCE,enriched["name_sources_checked"])
   self.assertIn(module.COL_SOURCE,enriched["name_sources_skipped"])
  finally:
   module.BIRDNET_NAMES=original_birdnet
   module.col_vernacular_names=original_col
   module.wikidata_names=original_wikidata
   module.WIKIDATA_FAILED_NAMES=original_failed
 def test_birdnet_csv_loads_all_localized_common_name_columns(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/"birdnet.csv"
   path.write_text("scientific_name,common_name,common_name_alt,common_name_sw,common_name_fr" + chr(10) + "Panthera leo,Lion,King of Beasts,Simba,Lion" + chr(10),encoding="utf-8")
   found=module.load_birdnet_names(path)
   self.assertEqual(found["panthera leo"],[("Lion","en"),("King of Beasts","en"),("Simba","sw"),("Lion","fr")])
 def test_bulk_wikidata_matches_exact_taxon_name(self):
  original=module.get
  try:
   module.get=lambda url,params=None: {"results":{"bindings":[{"scientificName":{"value":"Panthera leo"},"taxon":{"value":"http://www.wikidata.org/entity/Q140"},"name":{"value":"Lion"},"lang":{"value":"en"},"enTitle":{"value":"Lion"}},{"scientificName":{"value":"Panthera leo"},"taxon":{"value":"http://www.wikidata.org/entity/Q140"},"name":{"value":"Simba"},"lang":{"value":"sw"}}]}}
   found=module.bulk_wikidata_names(["Panthera leo"])
   self.assertEqual(found["panthera leo"]["id"],"Q140")
   self.assertIn(("Lion","en"),found["panthera leo"]["names"])
   self.assertIn(("Simba","sw"),found["panthera leo"]["names"])
  finally:module.get=original
 def test_wikidata_batch_failure_is_recorded_without_aborting_catalogue(self):
  original=module.get
  try:
   module.WIKIDATA_FAILED_NAMES=set()
   module.get=lambda url,params=None: {}
   found=module.bulk_wikidata_names(["Acacia tortilis"])
   self.assertEqual(found,{})
   self.assertIn("acacia tortilis",module.WIKIDATA_FAILED_NAMES)
  finally:module.get=original
 def test_enrich_record_uses_scientific_key_helper_without_shadowing(self):
  original_col=module.col_vernacular_names
  original_wikidata=module.wikidata_names
  try:
   module.WIKIDATA_FAILED_NAMES=set()
   module.col_vernacular_names=lambda scientific:([],None)
   module.wikidata_names=lambda scientific:([],None,{})
   record={"scientific_name":"Acacia_tortilis"}
   enriched=module.enrich_record(record,"flora",{})
   self.assertEqual(enriched["name_status"],"searched_no_common_name")
   self.assertEqual(enriched["names"],[])
  finally:
   module.col_vernacular_names=original_col
   module.wikidata_names=original_wikidata
 def test_non_language_names_are_not_admitted(self):
  names=[]
  module.add(names,"unknown","und","GBIF","CC0-1.0")
  self.assertEqual(names,[])
if __name__=="__main__":unittest.main()
