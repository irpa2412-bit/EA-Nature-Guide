import importlib.util
import unittest
from pathlib import Path

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location("enrich_media", ROOT / "enrich_media.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class PhotoTaxonEvidenceTests(unittest.TestCase):
    def test_inaturalist_prefers_exact_taxon_research_grade_observation(self):
        original = module.get_json
        try:
            def fake_get(url, params=None):
                if url.endswith("/taxa"):
                    return {"results": [{"id": 123, "name": "Panthera leo"}]}
                return {"results": [{
                    "id": 900, "quality_grade": "research",
                    "taxon": {"id": 123},
                    "user": {"login": "observer"},
                    "photos": [{"license_code": "cc-by", "attribution": "Photographer",
                                "url": "https://example.org/square.jpg",
                                "original_url": "https://example.org/original.jpg"}]
                }]}
            module.get_json = fake_get
            photos = module.inat_media("Panthera_leo")
            self.assertEqual(len(photos), 1)
            self.assertEqual(photos[0]["taxon_match_status"], "exact_inaturalist_research_grade_observation")
            self.assertEqual(photos[0]["inaturalist_taxon_id"], 123)
            self.assertIn("/observations/900", photos[0]["source_url"])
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

    def test_gbif_occurrence_photos_require_exact_species_key(self):
        original = module.get_json
        try:
            module.get_json = lambda url, params=None: {"results": [
                {"key": 1, "taxonKey": 100, "acceptedTaxonKey": 100, "speciesKey": 100,
                 "media": [{"license": "CC-BY-4.0", "creator": "A", "identifier": "https://example.org/a.jpg"}]},
                {"key": 2, "taxonKey": 101, "acceptedTaxonKey": 101, "speciesKey": 101,
                 "media": [{"license": "CC-BY-4.0", "creator": "B", "identifier": "https://example.org/b.jpg"}]},
            ]}
            photos = module.gbif_media(100, "photo")
            self.assertEqual(len(photos), 1)
            self.assertEqual(photos[0]["taxon_match_status"], "exact_gbif_species_key")
        finally:
            module.get_json = original

    def test_wikidata_image_requires_exact_p225(self):
        original = module.get_json
        try:
            def fake_get(url, params=None):
                if params and params.get("action") == "wbsearchentities":
                    return {"search": [{"id": "Q1"}, {"id": "Q2"}]}
                if params and params.get("action") == "wbgetentities":
                    entity_id = params["ids"]
                    scientific = "Panthera pardus" if entity_id == "Q1" else "Panthera leo"
                    return {"entities": {entity_id: {"claims": {
                        "P225": [{"mainsnak": {"datavalue": {"value": scientific}}}],
                        "P18": [{"mainsnak": {"datavalue": {"value": "Lion.jpg"}}}] if entity_id == "Q2" else []
                    }}}}
                return {"query": {"pages": {"1": {"imageinfo": [{
                    "url": "https://example.org/lion.jpg",
                    "descriptionurl": "https://commons.wikimedia.org/wiki/File:Lion.jpg",
                    "extmetadata": {"LicenseShortName": {"value": "CC BY 4.0"},
                                    "Artist": {"value": "Creator"}}
                }]}}}}
            module.get_json = fake_get
            photos = module.wikidata_commons("Panthera_leo")
            self.assertEqual(len(photos), 1)
            self.assertEqual(photos[0]["taxon_match_status"], "exact_wikidata_P225")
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
