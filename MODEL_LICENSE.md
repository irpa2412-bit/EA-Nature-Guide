# BioCLIP model licence and pack measurement

- Model: BioCLIP ViT-B/16 (Imageomics Institute).
- Licence: MIT. The current Hugging Face model card identifies the BioCLIP ViT-B/16 model as MIT; the upstream repository also supplies an MIT licence text.
- Upstream licence text: https://github.com/Imageomics/bioclip/blob/main/LICENSE
- Model card: https://huggingface.co/imageomics/bioclip (current main revision states License: MIT in its metadata and model details).
- Upstream model repository: https://github.com/Imageomics/bioclip
- The upstream licence grants use, copying, modification, distribution, sublicensing and sale, subject to retaining the copyright and permission notice.
- The identification pack contains an ONNX INT8 image encoder and catalogue/category embeddings. Its exact compressed model size and total pack size are generated and reported by the `Build offline BioCLIP identification pack` GitHub Actions workflow in `app/public/identification-pack/manifest.json`. No size is claimed here before that workflow runs.
- Similarity scores are not calibrated probabilities. Identification is advisory and the user must confirm a species before it is saved.
