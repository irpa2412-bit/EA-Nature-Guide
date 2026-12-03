# Known gaps

- The four catalogue categories are populated only from source-derived records; zero results remain zero and are not replaced with invented taxa.
- GBIF ChecklistBank metadata is discovered and cited where an open licence is reported, but birds, fauna and flora species rows currently derive from open-licensed occurrence records rather than complete checklist taxon exports.
- Occurrence queries are capped at 1,500 rows per country, category and licence; results are a reproducible sample, not an exhaustive national inventory.
- GBIF occurrence presence is not proof of absence. Distribution is sampling-biased and requires expert review.
- MDD v2.5 provides mammal taxonomy and country distribution, not ecological traits or stories. Mammal country inclusion is based on MDD distribution and GBIF recorded presence.
- No IUCN API token is configured; conservation status is not inferred.
- Photos are included only when GBIF occurrence media includes an accepted CC0/CC-BY licence, creator and identifier. Unlicensed or unattributed photos are excluded.
- Fauna is currently defined as Animalia occurrences excluding Aves and Mammalia; this includes invertebrates, reptiles, amphibians and other animal groups when represented in the GBIF results.
- Camera identification is intentionally deferred.
