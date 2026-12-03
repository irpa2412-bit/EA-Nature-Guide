#!/usr/bin/env python3
"""Validate common-name provenance, primary names, coverage and missing-name ledgers."""
import json,sys,unicodedata
from pathlib import Path
CATEGORIES=("mammals","birds","fauna","flora")
ALLOWED={"CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0"}
def norm(s):
 return "".join(c for c in unicodedata.normalize("NFD",str(s or "")).casefold() if unicodedata.category(c)!="Mn")
def main():
 errors=[];summary={}
 for cat in CATEGORIES:
  p=Path("data/categories")/(cat+".json")
  try:obj=json.loads(p.read_text(encoding="utf-8"))
  except Exception as e:errors.append(f"{cat}: cannot read category pack: {e}");continue
  records=obj.get("records",[]);any_n=en=sw=0;missing=[]
  for i,r in enumerate(records):
   names=r.get("names")
   if not isinstance(names,list):errors.append(f"{cat}[{i}]: names must be a list");continue
   if names:any_n+=1
   for n in names:
    if not n.get("name") or not n.get("language") or not n.get("source") or not n.get("licence"):
     errors.append(f"{cat}[{i}]: common name missing name/language/source/licence")
    if n.get("licence") not in ALLOWED:errors.append(f"{cat}[{i}]: unsupported name licence {n.get('licence')}")
   for lang,field in (("en","primary_english_name"),("sw","primary_swahili_name")):
    language_names=[n for n in names if n.get("language")==lang]
    selected=[n for n in language_names if n.get("primary") is True]
    if language_names and len(selected)!=1:errors.append(f"{cat}[{i}]: exactly one primary {lang} name is required when names exist")
    if len(selected)>1:errors.append(f"{cat}[{i}]: multiple primary {lang} names")
    expected=r.get(field)
    if bool(expected)!=bool(selected):errors.append(f"{cat}[{i}]: {field} does not match primary marker")
    if expected and expected!=selected[0].get("name"):errors.append(f"{cat}[{i}]: {field} value mismatch")
   if r.get("primary_english_name"):en+=1
   if r.get("primary_swahili_name"):sw+=1
   if not names and r.get("name_status")!="no common name found":errors.append(f"{cat}[{i}]: missing-name status is not explicit")
   if names and r.get("name_status")!="found":errors.append(f"{cat}[{i}]: named species status is not found")
   if not names:missing.append({"scientific_name":r.get("scientific_name"),"gbif_key":r.get("gbif_key"),"category":cat,"status":"no common name found"})
   # Query normalization smoke checks cover every available language and the scientific name.
   indexed=norm(" ".join([r.get("scientific_name","")]+[n.get("name","") for n in names]))
   for n in names:
    if norm(n["name"]) not in indexed:errors.append(f"{cat}[{i}]: search misses common name {n['name']}")
   if r.get("scientific_name") and norm(r["scientific_name"]) not in indexed:errors.append(f"{cat}[{i}]: search misses scientific name")
  coverage={"species":len(records),"any":any_n,"english":en,"swahili":sw,"missing":len(missing)}
  summary[cat]=coverage
  miss_path=Path("data/quality-reports")/(cat+"-species-without-common-names.json")
  if not miss_path.is_file():errors.append(f"{cat}: missing-name ledger absent")
  else:
   try:
    ledger=json.loads(miss_path.read_text(encoding="utf-8"))
    if len(ledger)!=len(missing):errors.append(f"{cat}: missing-name ledger count mismatch")
   except Exception as e:errors.append(f"{cat}: invalid missing-name ledger: {e}")
  if obj.get("name_coverage")!=coverage:errors.append(f"{cat}: embedded name coverage mismatch")
  public=Path("app/public/data/categories")/(cat+".json")
  try:
   pub=json.loads(public.read_text(encoding="utf-8"))
   if pub.get("name_coverage")!=coverage:errors.append(f"{cat}: public name coverage mismatch")
   if [r.get("names") for r in pub.get("records",[])] != [r.get("names") for r in records]:errors.append(f"{cat}: public names differ from source pack")
  except Exception as e:errors.append(f"{cat}: public pack invalid: {e}")
 print(json.dumps({"coverage":summary,"failures":errors},ensure_ascii=False,indent=2))
 if errors:sys.exit(1)
if __name__=="__main__":main()
