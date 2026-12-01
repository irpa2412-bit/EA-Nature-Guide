# Data sources

| Source | URL | Use | Terms / safeguards |
|---|---|---|---|
| GBIF | https://www.gbif.org/developer/summary | Backbone taxonomy, occurrences and media metadata | Follow GBIF API terms and each record's licence; admit only CC0, CC-BY, CC-BY-SA media |
| Mammal Diversity Database | https://www.mammaldiversity.org/ | Mammal taxonomy cross-check | Import only a locally supplied release after checking its current terms |
| Wikidata | https://www.wikidata.org/wiki/Wikidata:SPARQL_query_service | Conservation category fallback | CC0; retain item/source URI and retrieval time; not a substitute for direct IUCN API data |
| IUCN Red List API | https://www.iucnredlist.org/resources/api | Preferred conservation source when access is authorised | No token configured; no restricted scraping |

Unknown/non-commercial licences are excluded. GBIF occurrence sampling is not a country checklist. Source gaps and failed API calls are reported rather than silently filled.
