import importlib.util
import unittest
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
 def test_non_language_names_are_not_admitted(self):
  names=[]
  module.add(names,"unknown","und","GBIF","CC0-1.0")
  self.assertEqual(names,[])
if __name__=="__main__":unittest.main()
