#!/usr/bin/env python3
"""Integrity checks for every generated offline category pack."""
import json,sys
from pathlib import Path
CATEGORIES=("mammals","birds","fauna","flora")
COUNTRIES={"Kenya","Tanzania","Uganda","Rwanda","Burundi"}
ALLOWED={"CC0","CC-BY-4.0","CC-BY"}
PHOTO_ALLOWED=ALLOWED|{"CC-BY-SA"}
def main():
 errors=[];summary={}
 for cat in CATEGORIES:
  p=Path("data/categories")/(cat+".json")
  if not p.is_file():
   errors.append(cat+": missing category data pack");continue
  try:obj=json.loads(p.read_text(encoding="utf-8"))
  except Exception as e:errors.append(cat+": invalid JSON: "+str(e));continue
  records=obj.get("records")
  if not isinstance(records,list):errors.append(cat+": records is not a list");continue
  seen=set()
  for i,r in enumerate(records):
   label=cat+" record "+str(i)
   name=r.get("scientific_name")
   if not name:errors.append(label+": missing scientific_name")
   key=r.get("gbif_key") or name
   if key in seen:errors.append(label+": duplicate species key "+str(key))
   seen.add(key)
   if not r.get("countries") or not set(r.get("countries",[])).issubset(COUNTRIES):errors.append(label+": missing or out-of-region country")
   sources=r.get("sources")
   if not isinstance(sources,list) or not sources:errors.append(label+": no source citations")
   if not r.get("licences") or not set(r.get("licences",[])).issubset(ALLOWED):errors.append(label+": missing or unsupported record licence")
   if not r.get("attribution"):errors.append(label+": missing attribution")
   for s in sources or []:
    if not s.get("url") or not s.get("title") or s.get("licence") not in ALLOWED or not s.get("attribution"):errors.append(label+": incomplete or non-open source entry")
   for photo in r.get("photos",[]):
    if not photo.get("url") or not photo.get("creator") or not photo.get("attribution") or photo.get("licence") not in PHOTO_ALLOWED:errors.append(label+": photo has unclear licence or missing creator")
  if obj.get("record_count")!=len(records):errors.append(cat+": record_count does not match records length")
  if not records:errors.append(cat+": category pack is empty; refuse to publish an unpopulated category")
  public=Path("app/public/data/categories")/(cat+".json")
  if not public.is_file():errors.append(cat+": missing offline public pack")
  else:
   try:
    p_obj=json.loads(public.read_text(encoding="utf-8"))
    if p_obj.get("record_count")!=len(records):errors.append(cat+": public offline pack count differs")
    if p_obj.get("records")!=records:errors.append(cat+": public offline pack records differ from generated source; stale or incomplete names/media would otherwise ship")
   except Exception as e:errors.append(cat+": invalid public offline JSON: "+str(e))
  summary[cat]={"records":len(records),"photos":sum(len(x.get("photos",[])) for x in records),"source_or_licence_gaps":sum(not x.get("sources") or not x.get("licences") or not x.get("attribution") for x in records)}
 print(json.dumps({"summary":summary,"failures":errors},indent=2))
 if errors:raise SystemExit(1)
if __name__=="__main__":main()
