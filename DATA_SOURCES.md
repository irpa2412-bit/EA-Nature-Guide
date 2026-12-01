# Data sources

| Source | URL | Use | Terms / safeguards |
|---|---|---|---|
| GBIF | https://www.gbif.org/developer/summary | Mammalia backbone, country-filtered occurrence species facets and occurrence media metadata | Follow GBIF API terms and each record's licence; admit only CC0, CC-BY, CC-BY-SA media with creator attribution. Occurrences prove recorded presence, not absence. |
| Mammal Diversity Database v2.5 | https://zenodo.org/records/21654811 | Version-pinned global mammal taxonomy and countryDistribution; CSV MDD_v2.5_6904species.csv | CC BY 4.0; attribution required. Zenodo-published file MD5: 533e662fd5b8f66a5f56c191e7efac44. Download: https://zenodo.org/records/21654811/files/MDD_v2.5_6904species.csv?download=1. Pipeline verifies this checksum, caches under .cache/mdd/, and does not commit the raw CSV. Citation: Mammal Diversity Database. (2026). Mammal Diversity Database (Version v2.5) [Dataset]. Zenodo. https://doi.org/10.5281/zenodo.21654811 |
| IUCN Red List API | https://www.iucnredlist.org/resources/api | Preferred conservation source when access is authorised | No token configured; no restricted scraping. |
| Wikidata | https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service | Not currently used for East African distribution or ecological facts | CC0; any future use must retain item/source URI and retrieval time. |

Unknown/non-commercial media licences and media without creator metadata are excluded. MDD taxonomy is not a source of ecological traits or stories. GBIF country occurrence evidence cannot establish absence.
