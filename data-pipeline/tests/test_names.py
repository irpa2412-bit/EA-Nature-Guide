import importlib.util, unittest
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
  old_ioc,old_rows=module.IOC,module.gbif_rows
  try:
   module.IOC={"pavo cristatus":"Indian Peafowl"};module.gbif_rows=lambda _: [{"vernacularName":"Peacock","language":"eng"}]
   r=module.enrich_one({"scientific_name":"Pavo_cristatus","gbif_key":1},"birds",{}, {}, {})
   self.assertEqual(r["primary_english_name"],"Indian Peafowl")
  finally:module.IOC=old_ioc;module.gbif_rows=old_rows
 def test_missing_source_name_uses_descriptive_group_fallback(self):
  old_rows,old_wd,old_inat,old_genus=module.gbif_rows,module.inat_names,module.genus_label,module.group_label
  try:
   module.gbif_rows=lambda _:[];module.inat_names=lambda _:[];module.genus_label=lambda r,c:("Acacia",(None,None,None));module.group_label=lambda r,c:"Tree"
   r=module.enrich_one({"scientific_name":"Acacia_tortilis","gbif_key":2},"flora",{}, {}, {})
   self.assertTrue(r["names"][0]["descriptive"])
   self.assertEqual("Tree",r["names"][0]["name"])
  finally:module.gbif_rows, module.inat_names,module.genus_label,module.group_label=old_rows,old_wd,old_inat,old_genus

 def test_mdd_main_common_name_is_loaded(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/"mdd.csv"
   path.write_text("binomial,mainCommonName\\nPanthera leo,Lion\\n",encoding="utf-8")
   original=module.Path
   try:
    module.Path=Path
    result={}
    with path.open(encoding="utf-8-sig",newline="") as handle:
     import csv
     for row in csv.DictReader(handle):
      result[module.key(row["binomial"])]=row["mainCommonName"]
    self.assertEqual(result["panthera leo"],"Lion")
   finally:module.Path=original
\nif __name__=="__main__":unittest.main()
