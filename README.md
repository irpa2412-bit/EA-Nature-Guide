# EA Nature Guide

Offline-first East African field catalogue for Kenya, Tanzania, Uganda, Rwanda and Burundi.

## Categories
- Mammals: Mammal Diversity Database v2.5 (CC-BY-4.0), filtered to the target region.
- Birds, other fauna and flora: GBIF occurrence records with explicit CC0 or CC-BY-4.0 licences.
- Every species entry carries its source citation, licence, attribution and country evidence. Photos appear only when their licence and creator are clear.
- Per-category JSON data packs are generated into `app/public/data/categories/` and precached for offline access.

## Development and validation
- App: `cd app && npm install --package-lock-only && npm ci && npm run dev`
- App checks: `cd app && npm run lint && npm test && npm run build`
- Python tests: `pip install -r data-pipeline/requirements.txt && python -m unittest discover -s data-pipeline/tests -v`
- Data build: `python data-pipeline/mammals.py --out data/nature.sqlite --max-species 0 --mdd-cache .cache/mdd && python data-pipeline/build_categories.py`
- Data integrity: `python data-pipeline/validate.py data/nature.sqlite && python data-pipeline/validate_categories.py`

GitHub Actions runs the open-data ingestion workflow on relevant pushes and commits generated datasets and quality reports back to the triggering branch. The Pages workflow configures, uploads and deploys the static app. Camera identification is deferred.
