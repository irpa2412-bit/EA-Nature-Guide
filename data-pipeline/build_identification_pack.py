#!/usr/bin/env python3
"""Build BioCLIP text/photo embeddings and a quantised ONNX image encoder."""
import json, urllib.request
from pathlib import Path
from datetime import datetime, timezone
import numpy as np, torch, open_clip
from PIL import Image
from onnxruntime.quantization import quantize_dynamic, QuantType
from io import BytesIO
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'app/public/identification-pack'; OUT.mkdir(parents=True,exist_ok=True)
model,_,preprocess=open_clip.create_model_and_transforms('hf-hub:imageomics/bioclip',device='cpu')
tokenizer=open_clip.get_tokenizer('hf-hub:imageomics/bioclip'); model.eval()
class ImageEncoder(torch.nn.Module):
 def __init__(self,m): super().__init__(); self.m=m
 def forward(self,x): return torch.nn.functional.normalize(self.m.encode_image(x),dim=-1)
fp=OUT/'vision-fp32.onnx'
torch.onnx.export(ImageEncoder(model).eval(),torch.zeros(1,3,224,224),str(fp),input_names=['pixel_values'],output_names=['image_embedding'],opset_version=17,dynamic_axes={'pixel_values':{0:'batch'},'image_embedding':{0:'batch'}})
quant=OUT/'bioclip-vision-int8.onnx'
quantize_dynamic(str(fp),str(quant),weight_type=QuantType.QInt8,op_types_to_quantize=['MatMul','Gemm']); fp.unlink(missing_ok=True)
manifest={'model':'BioCLIP ViT-B/16','model_license':'MIT','model_source':'https://huggingface.co/imageomics/bioclip','encoder':'bioclip-vision-int8.onnx','embedding_dimension':512,'quantisation':'ONNX dynamic INT8 weights','created_at':datetime.now(timezone.utc).isoformat(),'files':{}}
for category in ('mammals','birds','fauna','flora'):
 pack=json.loads((ROOT/'app/public/data/categories'/f'{category}.json').read_text()); records=pack.get('records',[]); vectors=[]; index=[]
 for i,s in enumerate(records):
  sci=s.get('scientific_name') or s.get('scientificName')
  if not sci: continue
  common='; '.join(x for x in [s.get('primary_english_name'),s.get('primary_swahili_name')] if x)
  tokens=tokenizer([f'a field photograph of {sci} ({common})' if common else f'a field photograph of {sci}'])
  with torch.no_grad(): emb=torch.nn.functional.normalize(model.encode_text(tokens),dim=-1)[0].cpu().numpy().astype('<f4')
  vectors.append(emb); index.append({'species_index':i,'kind':'text','scientific_name':sci})
  photos=s.get('photos') or []
  if photos:
   try:
    req=urllib.request.Request(photos[0]['url'],headers={'User-Agent':'EA-Nature-Guide/1.0'})
    with urllib.request.urlopen(req,timeout=10) as response: raw=response.read(5*1024*1024)
    image=Image.open(BytesIO(raw)).convert('RGB')
    with torch.no_grad(): v=torch.nn.functional.normalize(model.encode_image(preprocess(image).unsqueeze(0)),dim=-1)[0].cpu().numpy().astype('<f4')
    vectors.append(v); index.append({'species_index':i,'kind':'catalogue_photo','scientific_name':sci})
   except Exception as exc: print(f'photo embedding skipped {category}/{i}: {exc}')
 (OUT/f'{category}.index.json').write_text(json.dumps({'category':category,'rows':index},separators=(',',':')))
 np.asarray(vectors,dtype='<f4').tofile(OUT/f'{category}.vectors.bin')
 manifest['files'][category]={'index':f'{category}.index.json','vectors':f'{category}.vectors.bin','species':len(records),'embedding_rows':len(index)}
manifest['model_bytes']=quant.stat().st_size
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
print(json.dumps(manifest,indent=2))
