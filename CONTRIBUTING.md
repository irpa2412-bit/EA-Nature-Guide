# Contributing

- Use focused branches and small commits; open a PR for review.
- Run `cd app && npm ci && npm run lint && npm test && npm run build`.
- Run `python -m unittest discover -s data-pipeline/tests -v` and validate generated SQLite databases.
- Every factual field must retain a source row. Never infer absence from lack of observations.
- Only CC0, CC-BY and CC-BY-SA media may enter the catalogue; preserve creator, licence and attribution.
- Do not commit credentials or files above 50 MB. Keep model packs in GitHub Releases.
