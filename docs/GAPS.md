# Known gaps

- No IUCN API token: Wikidata is used as a clearly labelled fallback and may be incomplete or stale.
- MDD v2.5 (2026-07-28; Zenodo DOI 10.5281/zenodo.21654811) is licensed CC BY 4.0, so its licence does not block use under this project's attribution-compatible policy. The release CSV has not yet been supplied/imported; configure `MDD_CSV` with the v2.5 species CSV and retain attribution/version metadata before relying on it.
- GBIF occurrence samples do not establish country-level absence.
- Missing media licence or creator metadata causes media exclusion.
- No production species dataset, photos or model weights are bundled.
- Birds, invertebrates, flora, other vertebrates and photo-identification are future phases.
