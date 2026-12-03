#!/usr/bin/env python3
"""Validate BioCLIP pack row integrity, species coverage and held-out metrics."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'app/public/identification-pack'
errors=[]
manifest_path=OUT/'manifest.json'; evaluation_path=OUT/'evaluation.json'
if not manifest_path.exists(): errors.append('identification pack manifest is missing')
if not evaluation_path.exists(): errors.append('held-out evaluation report is missing')
if errors:
 print('\n'.join('ERROR: '+x for x in errors)); raise SystemExit(1)
manifest=json.loads(manifest_path.read_text()); evaluation=json.loads(evaluation_path.read_text())
if manifest.get('model_license')!='MIT': errors.append('BioCLIP licence is not recorded as MIT')
encoder=OUT/manifest.get('encoder','')
if not encoder.exists(): errors.append('quantised ONNX image encoder is missing')
elif encoder.stat().st_size!=manifest.get('model_bytes'): errors.append('recorded model size does not match ONNX file size')
dim=int(manifest.get('embedding_dimension',0))
for category in ('mammals','birds','fauna','flora'):
 cfg=manifest.get('files',{}).get(category)
 if not cfg: errors.append(f'{category}: embedding pack metadata missing'); continue
 index_path=OUT/cfg['index']; vectors_path=OUT/cfg['vectors']
 if not index_path.exists() or not vectors_path.exists(): errors.append(f'{category}: index or vectors missing'); continue
 rows=json.loads(index_path.read_text()).get('rows',[])
 if vectors_path.stat().st_size!=len(rows)*dim*4: errors.append(f'{category}: vector bytes do not match {len(rows)} x {dim} float32 rows')
 records=json.loads((ROOT/'app/public/data/categories'/f'{category}.json').read_text()).get('records',[])
 text_ids={r['species_index'] for r in rows if r.get('kind')=='text'}
 expected={i for i,s in enumerate(records) if s.get('scientific_name') or s.get('scientificName')}
 if text_ids!=expected: errors.append(f'{category}: text embeddings cover {len(text_ids)} of {len(expected)} species')
 for row in rows:
  if row.get('species_index',-1)<0 or row['species_index']>=len(records): errors.append(f'{category}: out-of-range species index')
 metric=evaluation.get(category,{})
 if int(metric.get('sample_photo_top5_count',0)) != 5: errors.append(f'{category}: sample photo returned {metric.get(\"sample_photo_top5_count\", 0)} matches; expected exactly five')
 samples=int(metric.get('held_out_photo_count',0))
 if samples and (metric.get('top1_accuracy') is None or metric.get('top5_accuracy') is None): errors.append(f'{category}: held-out accuracy missing despite {samples} samples')
 print(f"{category}: {len(text_ids)}/{len(expected)} species; embeddings={len(rows)}; held-out={samples}; top1={metric.get('top1_accuracy')}; top5={metric.get('top5_accuracy')}")
print(f"Model size: {manifest.get('model_bytes')} bytes ({manifest.get('model_bytes',0)/1024/1024:.1f} MiB); licence={manifest.get('model_license')}")
if errors: print('\n'.join('ERROR: '+x for x in errors)); raise SystemExit(1)
print('BioCLIP pack integrity checks passed.')
