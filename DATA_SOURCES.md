# Data sources

| Source | URL | Use | Terms / safeguards |
|---|---|---|---|
| GBIF | https://www.gbif.org/developer/summary | Backbone taxonomy, occurrences and media metadata | Follow GBIF API terms and each record's licence; admit only CC0, CC-BY, CC-BY-SA media |
| Mammal Diversity Database (MDD) v2.5, released 2026-07-28; Zenodo DOI: 10.5281/zenodo.21654811 | https://zenodo.org/records/21654811 (release notes: https://www.mammaldiversity.org/releases/) | Mammal taxonomy cross-check; versioned CSV release (MDD_v2.5_6904species.csv) | CC BY 4.0 (Creative Commons Attribution 4.0 International); attribution required. Licence is compatible with this project's CC0/CC-BY/CC-BY-SA media/data policy. Record version, DOI, retrieval date and attribution with imported records. Do not imply that MDD supplies occurrence, trait or ecological-story data. |
| Wikidata | https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service | Conservation category fallback | CC0; retain item/source URI and retrieval time; not a substitute for direct IUCN API data |
| IUCN Red List API | https://www.iucnredlist.org/resources/api | Preferred conservation source when access is authorised | No token configured; no restricted scraping |

Unknown/non-commercial licences are excluded. GBIF occurrence sampling is not a country checklist. Source gaps and failed API calls are reported rather than silently filled.
