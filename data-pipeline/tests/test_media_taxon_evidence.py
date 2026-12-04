import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("enrich_media", ROOT / "enrich_media.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PhotoTaxonEvidenceTests(unittest.TestCase):
    def test_inaturalist_matches_scientific_name_with_underscores(self):
        original = module.get_json
        try:
            module.get_json = lambda url, params=None: {"results": [{
                "id": 123, "name": "Panthera leo",
                "default_photo": {"license_code": "cc-by", "attribution": "Photographer",
                                  "medium_url": "https://example.org/lion.jpg",
                                  "original_url": "https://example.org/source"}
            }]}
            photos = module.inat_media("Panthera_leo")
            self.assertEqual(len(photos), 1)
            self.assertEqual(photos[0]["taxon_match_status"], "exact_inaturalist_scientific_name")
            self.assertEqual(photos[0]["inaturalist_taxon_id"], 123)
        finally:
            module.get_json = original

    def test_inaturalist_does_not_accept_similar_taxon(self):
        original = module.get_json
        try:
            module.get_json = lambda url, params=None: {"results": [{
                "id": 124, "name": "Panthera pardus",
                "default_photo": {"license_code": "cc-by", "attribution": "Photographer",
                                  "medium_url": "https://example.org/leopard.jpg"}
            }]}
            self.assertEqual(module.inat_media("Panthera_leo"), [])
        finally:
            module.get_json = original

    def test_gbif_occurrence_photos_require_exact_accepted_taxon_key(self):
        original = module.get_json
        try:
            module.get_json = lambda url, params=None: {"results": [
                {"key": 1, "taxonKey": 100, "acceptedTaxonKey": 100,
                 "media": [{"license": "CC-BY-4.0", "creator": "A", "identifier": "https://example.org/a.jpg"}]},
                {"key": 2, "taxonKey": 101, "acceptedTaxonKey": 101,
                 "media": [{"license": "CC-BY-4.0", "creator": "B", "identifier": "https://example.org/b.jpg"}]},
            ]}
            photos = module.gbif_media(100, "photo")
            self.assertEqual(len(photos), 1)
            self.assertEqual(photos[0]["taxon_match_status"], "exact_gbif_accepted_taxon_key")
        finally:
            module.get_json = original

    def test_wikidata_image_requires_exact_p225(self):
        original = module.get_json
        try:
            def fake_get(url, params=None):
                if params and params.get("action") == "wbsearchentities":
                    return {"search": [{"id": "Q1"}, {"id": "Q2"}]}
                entity_id = params["ids"]
                if entity_id == "Q1":
                    return {"entities": {"Q1": {"claims": {"P225": [
                        {"mainsnak": {"datavalue": {"value": "Panthera pardus"}}}
                    ], "P18": []}}}}
                return {"entities": {"Q2": {"claims": {"P225": [
                    {"mainsnak": {"datavalue": {"value": "Panthera leo"}}}
                ], "P18": []}}}}
            module.get_json = fake_get
            self.assertEqual(module.wikidata_commons("Panthera_leo"), [])
        finally:
            module.get_json = original

    def test_commons_search_photos_are_candidate_only(self):
        original = module.get_json
        try:
            module.get_json = lambda url, params=None: {"query": {"pages": {
                "1": {"imageinfo": [{"url": "https://example.org/image.jpg",
                                     "descriptionurl": "https://commons.wikimedia.org/wiki/File:X.jpg",
                                     "extmetadata": {"LicenseShortName": {"value": "CC BY 4.0"},
                                                     "Artist": {"value": "Creator"}}}]}
            }}}
            photos = module.commons_media("Panthera leo")
            self.assertEqual(len(photos), 1)
            self.assertEqual(photos[0]["taxon_match_status"], "candidate_only")
        finally:
            module.get_json = original


if __name__ == "__main__":
    unittest.main()
