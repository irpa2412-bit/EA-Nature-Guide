# EA Nature Guide

Offline-first East African nature identification and field guide for Kenya, Tanzania, Uganda, Rwanda and Burundi. This change adds the Phase 0 app/PWA scaffold, Phase 1 SQLite schema and source validator, and an initial reproducible mammal pipeline.

## Development
- App: `cd app && npm ci && npm run dev`
- App checks: `cd app && npm test && npm run build`
- Pipeline: `pip install -r data-pipeline/requirements.txt && python data-pipeline/mammals.py --out data/nature.sqlite`
- Validate: `python data-pipeline/validate.py data/nature.sqlite`

GBIF supplies taxonomy/occurrences; MDD import is opt-in via a terms-compliant local CSV at `MDD_CSV`; Wikidata is an explicitly labelled IUCN-status fallback. Only CC0, CC-BY and CC-BY-SA media is admitted. See DATA_SOURCES.md and docs/GAPS.md. No production dataset or photo pack is fabricated or bundled.
