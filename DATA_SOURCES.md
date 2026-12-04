# Data sources

| Source | URL | Use | Licence and safeguards |
|---|---|---|---|
| Mammal Diversity Database v2.5 | https://doi.org/10.5281/zenodo.21654811 | Mammal taxonomy and country distribution | CC-BY-4.0; cite Mammal Diversity Database (2026), version 2.5, Zenodo. File MD5 is verified before use. |
| GBIF occurrence API | https://api.gbif.org/v1/occurrence/search | Country-filtered bird, fauna and flora species presence; mammal presence cross-checks | Only occurrence records explicitly marked CC0 or CC-BY-4.0 enter the three non-mammal category packs. Each species retains individual occurrence URL, licence and publisher attribution. |
| GBIF ChecklistBank / registry | https://api.gbif.org/v1/dataset/search and https://api.gbif.org/v1/species | Discover and cite checklist datasets | Checklist dataset metadata is included only when it reports CC0 or CC-BY-4.0. Checklist metadata is provenance context; the current species lists for birds, fauna and flora are built from licensed occurrence records, not checklist taxon rows. |
| IUCN Red List API | https://www.iucnredlist.org/resources/api | Preferred conservation status source | No token configured; no status is inferred. |
| BirdNET+ Taxonomy v0.6-Dec2026 | https://birdnet.cornell.edu/taxonomy/api/download/csv | Multilingual common names for birds, mammals, insects, amphibians, reptiles, fish, spiders and crustaceans; joined only by exact scientific names | CC-BY-SA-4.0; cite BirdNET+ Taxonomy v0.6-Dec2026 and retain the source dataset URL. |
| Catalogue of Life Extended Release 3LXR | https://api.checklistbank.org/dataset/3LXR | Exact scientific-name matching and taxon-level published vernacular names; extended release includes additional regional, checklist and literature-derived taxonomic sources | CC-BY-4.0; retain each taxon page URL and cite Catalogue of Life / ChecklistBank. |
| Wikidata | https://query.wikidata.org/sparql | Batch-matched English, Kiswahili and other-language labels, aliases and vernacular-name statements, joined only by exact scientific-name (P225) claims | CC0; each accepted name retains its taxon item URL. |
| GBIF vernacular names | https://api.gbif.org/v1/species/{key}/vernacularNames | All available language vernacular names for catalogue taxa | Each name is retained only when its contributing dataset explicitly declares CC0, CC-BY-4.0 or CC-BY-SA-4.0; source dataset URL retained. |

## Geographic and licence rules

The target countries are Kenya, Tanzania, Uganda, Rwanda and Burundi. Occurrence records are evidence of recorded presence only; lack of records does not prove absence. Birds, fauna and flora accept only CC0 and CC-BY occurrence records. MDD taxonomy is used under CC-BY-4.0. Photos are shown only when a media record has an accepted licence and creator attribution; the licence and attribution are displayed with the image. No species records are authored by hand.

The current ingestion samples up to 1,500 occurrence rows per country, category and licence for reproducibility and rate-limit safety. It is not a complete checklist or exhaustive national inventory. Checklist dataset discovery is limited to the first 100 matching checklist metadata records per country.
