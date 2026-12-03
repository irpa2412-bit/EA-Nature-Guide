import importlib.util
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("build_categories",Path(__file__).parents[1]/"build_categories.py")
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

VALIDATOR_SPEC=importlib.util.spec_from_file_location("validate_categories",Path(__file__).parents[1]/"validate_categories.py")
validator=importlib.util.module_from_spec(VALIDATOR_SPEC);VALIDATOR_SPEC.loader.exec_module(validator)
class CategoryBuilderTests(unittest.TestCase):
 def test_accepts_only_explicit_cc0_and_cc_by(self):
  self.assertEqual(module.license_name("CC0_1_0"),"CC0")
  self.assertEqual(module.license_name("CC_BY_4_0"),"CC-BY-4.0")
  self.assertEqual(module.license_name("http://creativecommons.org/licenses/by/4.0/legalcode"),"CC-BY-4.0")
  self.assertEqual(module.license_name("http://creativecommons.org/licenses/by/4.0"),"CC-BY-4.0")
  self.assertEqual(module.license_name("https://creativecommons.org/licenses/by/4.0/"),"CC-BY-4.0")
  self.assertEqual(module.license_name("https://creativecommons.org/publicdomain/zero/1.0"),"CC0")
  self.assertEqual(module.license_name("http://creativecommons.org/publicdomain/zero/1.0/legalcode"),"CC0")
  self.assertIsNone(module.license_name("CC_BY_NC_4_0"))
  self.assertIsNone(module.license_name(None))
 def test_cc_by_sa_is_allowed_for_mammal_photos(self):
  self.assertIn("CC-BY-SA",validator.PHOTO_ALLOWED)
 def test_category_configuration_is_scoped(self):
  self.assertEqual(module.CONFIG["birds"]["taxon_key"],212)
  self.assertEqual(module.CONFIG["flora"]["taxon_key"],6)
  self.assertEqual(module.CONFIG["fauna"]["exclude_classes"],{"Mammalia","Aves"})
if __name__=="__main__":unittest.main()
