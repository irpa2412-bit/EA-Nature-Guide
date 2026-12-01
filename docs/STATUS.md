# Project status

**Snapshot:** 2026-12-01. Repository was initially a public, empty project apart from README. Implementation branch: `feat/phase-0-1-mammal-pipeline`.

## Implemented in this change
- Phase 0: Vite + TypeScript app shell, responsive UI, PWA manifest, Workbox precache, offline navigation fallback, GBIF/data-pack runtime caches, CI and Pages workflows.
- Phase 1: SQLite tables for taxa, common names, distribution, traits, conservation, facts, relationships, media and sources; source integrity and media licence validator.
- Mammals: GBIF backbone taxonomy and occurrence/media metadata for KE/TZ/UG/RW/BI; optional local MDD CSV import; Wikidata SPARQL conservation fallback.

## Data quality
No real species dataset is committed by this scaffold. Counts and percentages are **0 / not measured**, not estimates. Run the pipeline and validator against live sources to generate the actual report. GBIF occurrence sampling is not a complete checklist; absence of records is not evidence of absence.

## Release evidence
PR checks, merge SHA, Pages workflow run and deployment URL must be recorded after GitHub Actions completes. This status file intentionally makes no claim of a completed deployment.
