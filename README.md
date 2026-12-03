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

GitHub Actions runs the open-data ingestion workflow on relevant pushes and commits generated datasets and quality reports back to the triggering branch. The Pages workflow configures, uploads and deploys the static app. Camera capture, private on-device sightings and optional BioCLIP image identification are included. The BioCLIP MIT model is built by GitHub Actions, quantised to ONNX INT8, and published as a separate release asset pack rather than bundled with the app. The optional Cloudflare Worker provides consent-gated Pl@ntNet and iNaturalist photo identification; provider credentials are read only from repository secrets.


## Camera capture and identification
- Use the always-visible Capture action to take several photos or choose them from the gallery. Originals and observation metadata are stored in browser IndexedDB on the device; photos are not uploaded unless the user explicitly approves an online identification request.
- Each sighting requires user confirmation of a species before it is added to My sightings and the matching category. Exports include JSON, CSV and original photos in a ZIP archive.
- Download the optional BioCLIP Identification pack from Offline packs for local inference. The model and category embeddings are separate GitHub Release assets; the model card lists an MIT licence. The Actions build publishes model size, sample-photo top-five checks and held-out top-1/top-5 accuracy where at least two catalogue photos exist for a species.
- Online photo identification requires the Cloudflare Worker credentials and either PLANTNET_API_KEY or INAT_TOKEN. Online name search remains available independently through GBIF, Wikidata and English/Kiswahili Wikipedia.
