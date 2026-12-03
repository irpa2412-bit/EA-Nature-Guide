# Identification model licences and provenance

- BioCLIP ViT-B/16: MIT. Model card: https://huggingface.co/imageomics/bioclip
- Upstream model repository: https://github.com/Imageomics/bioclip
- The upstream model card identifies BioCLIP as a ViT-B/16 model and provides the MIT licence. The browser pack is generated from the upstream checkpoint; the image encoder is exported to ONNX and dynamically quantised to INT8 weights.
- The MIT licence permits use, modification and redistribution subject to retaining its copyright and licence notice. The model authors request open-source derivatives.
- BioCLIP is an assistive similarity model, not a definitive field identification system. Similarity values are not calibrated probabilities. Always require user confirmation and show uncertainty.
- The model download size is measured by the Actions build and recorded in app/public/identification-pack/manifest.json; do not assume the quantised file size before that workflow completes.
