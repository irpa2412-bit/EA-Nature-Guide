# Known gaps

- No IUCN API token: IUCN status is not inferred from taxonomy or occurrence data.
- MDD v2.5 (2026-07-28; Zenodo DOI 10.5281/zenodo.21654811) is downloaded from its pinned record file. The workflow verifies the Zenodo-published MD5 before parsing and caches the CSV outside the repository; the raw CSV is never committed. Licence: CC BY 4.0; attribution required.
- East African inclusion uses MDD v2.5 countryDistribution and GBIF Mammalia country speciesKey facets for Kenya, Tanzania, Uganda, Rwanda and Burundi. MDD/GBIF disagreements, missing exact GBIF backbone matches and MDD review flags are recorded in manual_review.
- GBIF occurrences demonstrate recorded presence only. Missing occurrence records do not prove absence. Country-level GBIF data are incomplete and sampling-biased.
- GBIF image coverage is based on up to 900 image-bearing occurrence records per country. It is not an exhaustive photo census. Only media with creator metadata and CC0, CC-BY or CC-BY-SA licences are admitted.
- The current pipeline does not ingest independently sourced ecological facts. The 3+ sourced-facts metric remains zero until at least three fact rows with source provenance exist for a taxon.
- The East African catalogue is the subset supported by MDD country distribution or GBIF recorded presence in the five target countries, not a complete authoritative national checklist.
- Birds, flora and invertebrates remain out of scope until the mammal report is reviewed and approved.
