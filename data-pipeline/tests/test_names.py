import importlib.util, unittest, tempfile
from pathlib import Path
ROOT=Path(__file__).parents[1]
spec=importlib.util.spec_from_file_location("enrich_names",ROOT/"enrich_names.py")
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class CommonNameTests(unittest.TestCase):
 def test_language_aliases(self):
  self.assertEqual(module.lang("eng"),"en");self.assertEqual(module.lang("swa"),"sw")
 def test_duplicate_names_are_not_added(self):
  rows=[];module.add(rows,"Lion","en","GBIF","https://www.gbif.org/species/1");module.add(rows,"lion","en","iNat","https://www.inaturalist.org/taxa/1")
  self.assertEqual(len(rows),1)
 def test_descriptive_flag_is_stored(self):
  rows=[];module.add(rows,"Acacia (Acacia tortilis)","en","GBIF genus","https://www.gbif.org/species/1",True)
  self.assertTrue(rows[0]["descriptive"])
 def test_ioc_precedes_gbif_for_birds(self):
  names=[];module.add(names,"Indian Peafowl","en","IOC World Bird List","https://www.worldbirdnames.org/new/")
  module.apply_gbif(names,[{"vernacularName":"Peacock","language":"eng"}],1)
  self.assertEqual(names[0]["name"],"Indian Peafowl")
 def test_missing_source_name_uses_plain_descriptive_group_fallback(self):
  old_genus,old_group=module.genus_label,module.group_label
  try:
   module.genus_label=lambda r,c:("Acacia",(None,None,None,None))
   module.group_label=lambda r,c:"Tree"
   record={"scientific_name":"Acacia_tortilis","genus":"Acacia","names":[]}
   module.add_fallback(record,"flora",{})
   self.assertTrue(record["names"][0]["descriptive"])
   self.assertEqual("Tree",record["names"][0]["name"])
  finally:module.genus_label,module.group_label=old_genus,old_group
 def test_genus_fallback_keeps_species_name_and_language(self):
  old_genus=module.genus_label
  try:
   module.genus_label=lambda r,c:("Acacia",("Whistling thorn","en","GBIF genus vernacular names API","https://www.gbif.org/species/123"))
   record={"scientific_name":"Acacia_tortilis","genus":"Acacia","names":[]}
   module.add_fallback(record,"flora",{})
   self.assertEqual(record["names"][0]["name"],"Whistling thorn (Acacia tortilis)")
   self.assertTrue(record["names"][0]["descriptive"])
  finally:module.genus_label=old_genus

 def test_mdd_main_common_name_is_loaded(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/"MDD_v2.5_6904species.csv"
   path.write_text("binomial,mainCommonName\nPanthera leo,Lion\n",encoding="utf-8")
   original=module.Path
   module.Path=lambda value: path if str(value)==".cache/mdd/MDD_v2.5_6904species.csv" else original(value)
   try:self.assertEqual(module.mdd_index()["panthera leo"],"Lion")
   finally:module.Path=original

if __name__=="__main__":unittest.main()
