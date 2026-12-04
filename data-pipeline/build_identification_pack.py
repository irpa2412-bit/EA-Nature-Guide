#!/usr/bin/env python3
"""Build BioCLIP text/photo embeddings, held-out evaluation and a quantised ONNX image encoder."""
import json, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from io import BytesIO
from concurrent.futures import ThreadPoolExecutor
import numpy as np, torch, open_clip
from PIL import Image
from onnxruntime.quantization import quantize_dynamic, QuantType
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'app/public/identification-pack'; OUT.mkdir(parents=True,exist_ok=True)
model,_,preprocess=open_clip.create_model_and_transforms('hf-hub:imageomics/bioclip',device='cpu')
tokenizer=open_clip.get_tokenizer('hf-hub:imageomics/bioclip'); model.eval()
class ImageEncoder(torch.nn.Module):
 def __init__(self,m): super().__init__(); self.m=m
 def forward(self,x): return torch.nn.functional.normalize(self.m.encode_image(x),dim=-1)
fp=OUT/'vision-fp32.onnx'
torch.onnx.export(ImageEncoder(model).eval(),torch.zeros(1,3,224,224),str(fp),input_names=['pixel_values'],output_names=['image_embedding'],opset_version=17,dynamic_axes={'pixel_values':{0:'batch'},'image_embedding':{0:'batch'}},dynamo=False)
quant=OUT/'bioclip-vision-int8.onnx'
quantize_dynamic(str(fp),str(quant),weight_type=QuantType.QInt8,op_types_to_quantize=['MatMul','Gemm']); fp.unlink(missing_ok=True)
def load_photo(job):
 idx,photo_index,kind,url,source_url=job
 try:
  req=urllib.request.Request(url,headers={'User-Agent':'EA-Nature-Guide/1.0'})
  with urllib.request.urlopen(req,timeout=15) as response: raw=response.read(5*1024*1024)
  return idx,photo_index,kind,source_url,preprocess(Image.open(BytesIO(raw)).convert('RGB'))
 except Exception as exc:
  print(f'photo embedding skipped {kind} species {idx} photo {photo_index}: {exc}')
  return idx,photo_index,kind,source_url,None
manifest={'model':'BioCLIP ViT-B/16','model_license':'MIT','model_source':'https://huggingface.co/imageomics/bioclip','encoder':'bioclip-vision-int8.onnx','embedding_dimension':512,'quantisation':'ONNX dynamic INT8 weights','created_at':datetime.now(timezone.utc).isoformat(),'files':{}}
evaluation={}; visual_report={}
for category in ('mammals','birds','fauna','flora'):
 pack=json.loads((ROOT/'app/public/data/categories'/f'{category}.json').read_text()); records=pack.get('records',[])
 species=[(i,s) for i,s in enumerate(records) if s.get('scientific_name') or s.get('scientificName')]
 prompts=[]
 for i,s in species:
  sci=s.get('scientific_name') or s.get('scientificName')
  common='; '.join(x for x in [s.get('primary_english_name'),s.get('primary_swahili_name')] if x)
  prompts.append(f'a field photograph of {sci} ({common})' if common else f'a field photograph of {sci}')
 vectors=[]; index=[]; text_vectors=[]
 tokens=tokenizer(prompts)
 for start in range(0,len(species),128):
  with torch.no_grad(): batch=torch.nn.functional.normalize(model.encode_text(tokens[start:start+128]),dim=-1).cpu().numpy().astype('<f4')
  for j,(i,s) in enumerate(species[start:start+128]):
   text_vectors.append(batch[j]); vectors.append(batch[j]); index.append({'species_index':i,'kind':'text','scientific_name':s.get('scientific_name') or s.get('scientificName')})
 text_matrix=np.asarray(text_vectors,dtype='<f4')
 jobs=[]
 for i,s in species:
  for photo_index,photo in enumerate((s.get('photos') or [])[:5]):
   if photo.get('url'): jobs.append((i,photo_index,'catalogue_photo' if photo_index==0 else 'heldout_photo',photo['url'],photo.get('source_url','')))
 with ThreadPoolExecutor(max_workers=12) as pool: loaded=list(pool.map(load_photo,jobs))
 photo_rows=[x for x in loaded if x[4] is not None]
 heldout=[]; visual_rows=[]
 for i,photo_index,kind,source_url,embedding in loaded:
  if embedding is None:
   visual_rows.append({'species_index':i,'photo_index':photo_index,'status':'not_evaluated','reason':'image_fetch_or_decode_failed','source_url':source_url})

 sample_query=None
 for start in range(0,len(photo_rows),16):
  chunk=photo_rows[start:start+16]; batch=torch.stack([x[4] for x in chunk])
  with torch.no_grad(): encoded=torch.nn.functional.normalize(model.encode_image(batch),dim=-1).cpu().numpy().astype('<f4')
  for (species_idx,photo_index,kind,source_url,_),emb in zip(chunk,encoded):
   scores=text_matrix@emb
   ranking=np.argsort(scores)[::-1]
   positions=np.where(ranking==species_idx)[0]
   rank=int(positions[0])+1 if len(positions) else len(ranking)+1
   top=[{'scientific_name':records[int(j)].get('scientific_name') or records[int(j)].get('scientificName'),'score':round(float(scores[int(j)]),6)} for j in ranking[:5]]
   visual_rows.append({'species_index':species_idx,'photo_index':photo_index,'source_url':source_url,'status':'top1' if rank==1 else ('top5' if rank<=5 else 'outside_top5'),'match_rank':rank,'match_score':round(float(scores[species_idx]),6),'top5_candidates':top})
   if kind=='catalogue_photo':
    vectors.append(emb); index.append({'species_index':species_idx,'kind':'catalogue_photo','scientific_name':records[species_idx].get('scientific_name') or records[species_idx].get('scientificName')})
    if sample_query is None: sample_query=emb
   else: heldout.append((species_idx,emb))
 matrix=np.asarray(vectors,dtype='<f4'); matrix.tofile(OUT/f'{category}.vectors.bin')
 (OUT/f'{category}.index.json').write_text(json.dumps({'category':category,'rows':index},separators=(',',':')))
 top1=top5=0
 for target,query in heldout:
  scores=matrix@query; per_species={}
  for row,entry in enumerate(index): per_species[entry['species_index']]=max(per_species.get(entry['species_index'],-2),float(scores[row]))
  ranking=[key for key,_ in sorted(per_species.items(),key=lambda item:item[1],reverse=True)]
  top1+=bool(ranking and ranking[0]==target); top5+=target in ranking[:5]
 sample_top5=0
 if sample_query is not None:
  sample_scores=matrix@sample_query; sample_rank={}
  for row,entry in enumerate(index): sample_rank[entry['species_index']]=max(sample_rank.get(entry['species_index'],-2),float(sample_scores[row]))
  sample_top5=min(5,len(sample_rank))
 evaluation[category]={'sample_photo_top5_count':sample_top5,'held_out_photo_count':len(heldout),'top1_accuracy':round(top1/len(heldout),4) if heldout else None,'top5_accuracy':round(top5/len(heldout),4) if heldout else None,'accuracy_note':'Each catalogue photograph is independently ranked against all species text embeddings. Held-out accuracy uses non-lead photographs; null means no eligible held-out photos. Similarity scores are not calibrated probabilities.','confidence_label':('Low confidence' if not heldout or top5/len(heldout)<0.6 else 'Evaluated')}
 visual_report[category]={'species_count':len(records),'photos_evaluated':sum(1 for x in visual_rows if x.get('status')!='not_evaluated'),'photos_not_evaluated':sum(1 for x in visual_rows if x.get('status')=='not_evaluated'),'top1':sum(1 for x in visual_rows if x.get('status')=='top1'),'top5':sum(1 for x in visual_rows if x.get('status')=='top5'),'outside_top5':sum(1 for x in visual_rows if x.get('status')=='outside_top5'),'photos':visual_rows}
 manifest['files'][category]={'index':f'{category}.index.json','vectors':f'{category}.vectors.bin','species':len(records),'embedding_rows':len(index)}
manifest['model_bytes']=quant.stat().st_size
manifest['embedding_bytes']=sum((OUT/f).stat().st_size for c in manifest['files'].values() for f in (c['index'],c['vectors']))
manifest['pack_bytes']=manifest['model_bytes']+manifest['embedding_bytes']
(OUT/'manifest.json').write_text(json.dumps(manifest,indent=2))
(OUT/'evaluation.json').write_text(json.dumps(evaluation,indent=2))
verification={'model':'BioCLIP ViT-B/16','model_source':'https://huggingface.co/imageomics/bioclip','method':'Zero-shot image-to-text similarity against every species scientific-name and available English/Kiswahili prompt. Rank is a model result, not a human determination or calibrated probability.','created_at':datetime.now(timezone.utc).isoformat(),'categories':visual_report}
(ROOT/'app/public/data').mkdir(parents=True,exist_ok=True)
(ROOT/'app/public/data/photo-verification.json').write_text(json.dumps(verification,ensure_ascii=False,separators=(',',':'))+'\\n')
print(json.dumps({'manifest':manifest,'evaluation':evaluation,'photo_verification':{k:{x:v for x,v in val.items() if x!='photos'} for k,val in visual_report.items()}},indent=2))
