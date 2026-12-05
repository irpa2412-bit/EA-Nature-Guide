#!/usr/bin/env python3
"""Build four provenance-complete East African category packs from MDD and GBIF."""
import json, sqlite3, sys, time
from datetime import datetime, timezone
from pathlib import Path
import requests, requests_cache

BASE="https://api.gbif.org/v1"
COUNTRIES={"KE":"Kenya","TZ":"Tanzania","UG":"Uganda","RW":"Rwanda","BI":"Burundi"}
OPEN={"CC0_1_0":"CC0","CC_BY_4_0":"CC-BY-4.0","http://creativecommons.org/publicdomain/zero/1.0/":"CC0","https://creativecommons.org/publicdomain/zero/1.0/":"CC0","http://creativecommons.org/licenses/by/4.0/":"CC-BY-4.0","https://creativecommons.org/licenses/by/4.0/":"CC-BY-4.0","http://creativecommons.org/licenses/by/4.0/legalcode":"CC-BY-4.0","https://creativecommons.org/licenses/by/4.0/legalcode":"CC-BY-4.0","http://creativecommons.org/publicdomain/zero/1.0/legalcode":"CC0","https://creativecommons.org/publicdomain/zero/1.0/legalcode":"CC0"}
CONFIG={
 "birds":{"taxon_key":212,"label":"Birds","exclude_classes":set()},
 "fauna":{"taxon_key":1,"label":"Fauna (non-bird, non-mammal animals)","exclude_classes":{"Mammalia","Aves"},"exclude_class_keys":{359,212}},
 "flora":{"taxon_key":6,"label":"Flora","exclude_classes":set()},
}
S=requests_cache.CachedSession(".cache/gbif/categories",backend="sqlite",expire_after=None,allowable_methods=("GET",))
S.headers.update({"User-Agent":"EA-Nature-Guide/0.3 (https://github.com/irpa2412-bit/EA-Nature-Guide)"})
_LAST_REQUEST=0.0
def get(path,params=None):
 global _LAST_REQUEST
 for attempt in range(4):
  wait=0.3-(time.monotonic()-_LAST_REQUEST)
  if wait>0:time.sleep(wait)
  try:
   r=S.get(BASE+path,params=params,timeout=(8,30));_LAST_REQUEST=time.monotonic()
   if r.status_code==429 or 500<=r.status_code<=599:
    retry=r.headers.get("Retry-After")
    delay=min(90,float(retry)) if retry and retry.isdigit() else min(12,3*(2**attempt))
    if attempt==3:r.raise_for_status()
    time.sleep(delay);continue
   r.raise_for_status();return r.json()
  except requests.RequestException:
   if attempt==3:raise
   time.sleep(min(12,3*(2**attempt)))
def license_name(v):
 raw=str(v or "").strip()
 if not raw:return None
 token=raw.upper().replace("-","_").replace(" ","_")
 if token in {"CC0","CC0_1_0","CC_ZERO_1_0"}:return "CC0"
 if token in {"CC_BY_4_0","CCBY4.0"}:return "CC-BY-4.0"
 uri=raw.lower().split("?",1)[0].split("#",1)[0].rstrip("/")
 if "/licenses/by/4.0" in uri:return "CC-BY-4.0"
 if "/publicdomain/zero/1.0" in uri:return "CC0"
 return None
def checklist_sources():
 out={}
 for code in COUNTRIES:
  try:
   p=get("/dataset/search",{"type":"CHECKLIST","country":code,"limit":100,"offset":0})
   for ds in p.get("results",[]):
    lic=license_name(ds.get("license"))
    if not lic: continue
    key=ds.get("key")
    if not key: continue
    out[key]={"title":ds.get("title") or "Untitled GBIF checklist","url":"https://www.gbif.org/dataset/"+key,"licence":lic,"attribution":ds.get("publishingOrganizationTitle") or ds.get("title") or "GBIF checklist publisher","country":COUNTRIES[code]}
  except requests.RequestException as e:
   print("Checklist metadata unavailable for "+code+": "+str(e),file=sys.stderr)
 return list(out.values())
def occurrence_records(config):
 by_key={}
 counts={"queried":0,"accepted":0,"rejected_licence":0,"rejected_taxon":0,"rejected_attribution":0}
 for code,country in COUNTRIES.items():
  for lic_code in ("CC0_1_0","CC_BY_4_0"):
   for offset in (0,300,600,900,1200):
    p=get("/occurrence/search",{"taxonKey":config["taxon_key"],"checklistKey":"d7dddbf4-2cf0-4f39-9b2a-bb099caae36c","country":code,"license":lic_code,"limit":300,"offset":offset})
    rows=p.get("results",[]);counts["queried"]+=len(rows)
    for o in rows:
     name=(o.get("species") or "").strip()
     key=o.get("speciesKey") or o.get("taxonKey")
     lic=license_name(o.get("license"))
     cls=o.get("class") or ""
     if not name or not key:
      counts["rejected_taxon"]+=1;continue
     if cls in config["exclude_classes"] or o.get("classKey") in config.get("exclude_class_keys",set()):
      counts["rejected_taxon"]+=1;continue
     if not lic:
      counts["rejected_licence"]+=1;continue
     occ_key=o.get("key")
     holder=(o.get("rightsHolder") or o.get("recordedBy") or "").strip()
     if not holder:
      counts["rejected_attribution"]+=1;continue
     if not occ_key:continue
     source={"title":"GBIF occurrence "+str(occ_key),"url":"https://www.gbif.org/occurrence/"+str(occ_key),"licence":lic,"attribution":holder,"dataset_key":o.get("datasetKey"),"country":country}
     item=by_key.setdefault(str(key),{"gbif_key":int(key),"scientific_name":name,"occurrence_count":0,"common_names":[],"kingdom":o.get("kingdom"),"phylum":o.get("phylum"),"class":cls,"order":o.get("order"),"family":o.get("family"),"genus":o.get("genus"),"countries":set(),"sources":{},"photos":{}})
     item["countries"].add(country)
     item["occurrence_count"]+=1
     item["sources"].setdefault(country,source)
     for v in (o.get("vernacularName",[]) if isinstance(o.get("vernacularName"),list) else []):
      if v and v not in item["common_names"]:item["common_names"].append(v)
     for media in o.get("media",[]):
      mlic=license_name(media.get("license"))
      creator=(media.get("creator") or "").strip()
      url=(media.get("identifier") or "").strip()
      if mlic and creator and url and len(item["photos"])<3:
       item["photos"][url]={"url":url,"licence":mlic,"creator":creator,"attribution":creator+" — "+mlic+" — GBIF occurrence "+str(occ_key),"source_url":"https://www.gbif.org/occurrence/"+str(occ_key)}
     counts["accepted"]+=1
    if len(rows)<300:break
    time.sleep(.15)
  time.sleep(.2)
 records=[]
 for x in by_key.values():
  x["countries"]=sorted(x["countries"])
  x["sources"]=list(x["sources"].values())
  x["photos"]=list(x["photos"].values())
  x["licences"]=sorted({s["licence"] for s in x["sources"]})
  x["attribution"]="; ".join(sorted({s["attribution"] for s in x["sources"]}))
  records.append(x)
 records.sort(key=lambda x:x["scientific_name"].casefold())
 return records,counts
def mammals(dbpath):
 db=sqlite3.connect(dbpath);db.row_factory=sqlite3.Row
 rows=db.execute("""SELECT t.*, GROUP_CONCAT(DISTINCT d.country) countries
 FROM taxa t LEFT JOIN distribution d ON d.taxon_id=t.id
 WHERE t.class='Mammalia' GROUP BY t.id ORDER BY t.scientific_name""").fetchall()
 records=[]
 for r in rows:
  countries=sorted(set((r["countries"] or "").split(",")) & set(COUNTRIES.values()))
  if not countries: continue
  media=db.execute("""SELECT m.url_or_path,m.licence,m.author,m.attribution,s.url source_url
    FROM media m JOIN sources s ON s.id=m.source_id
    WHERE m.taxon_id=? ORDER BY m.id""",(r["id"],)).fetchall()
  photos=[]
  for m in media:
   occurrence=m["attribution"].split("GBIF occurrence ",1)[1] if "GBIF occurrence " in m["attribution"] else ""
   photos.append({"url":m["url_or_path"],"licence":m["licence"],"creator":m["author"],"attribution":m["attribution"],"source_url":("https://www.gbif.org/occurrence/"+occurrence) if occurrence else m["source_url"]})
  records.append({"gbif_key":r["gbif_key"],"scientific_name":r["scientific_name"],"common_names":[],"kingdom":r["kingdom"],"class":"Mammalia","order":r["order"],"family":r["family"],"genus":r["genus"],"countries":countries,"sources":[{"title":"Mammal Diversity Database v2.5","url":"https://doi.org/10.5281/zenodo.21654811","licence":"CC-BY-4.0","attribution":"Mammal Diversity Database. (2026). Mammal Diversity Database (Version v2.5) [Dataset]. Zenodo. https://doi.org/10.5281/zenodo.21654811"}],"licences":["CC-BY-4.0"],"attribution":"Mammal Diversity Database (2026), version 2.5, CC-BY-4.0","photos":photos})
 db.close();return records
def write(category,records,checks,counts,out):
 obj={"category":category,"generated_at":datetime.now(timezone.utc).isoformat(),"countries":list(COUNTRIES.values()),"record_count":len(records),"record_method":"MDD v2.5 country distribution" if category=="mammals" else "GBIF occurrence records with explicit CC0 or CC-BY licence; unique species aggregated from occurrences","occurrence_query_counts":counts,"checklist_sources":checks,"records":records}
 path=out/(category+".json");path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
 public=Path("app/public/data/categories")/(category+".json");public.parent.mkdir(parents=True,exist_ok=True)
 public.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
 return obj
def main():
 out=Path("data/categories");out.mkdir(parents=True,exist_ok=True)
 checks=checklist_sources()
 packs={}
 packs["mammals"]=write("mammals",mammals("data/nature.sqlite"),checks,{"source":"MDD v2.5"},out)
 for cat,cfg in CONFIG.items():
  records,counts=occurrence_records(cfg);packs[cat]=write(cat,records,checks,counts,out)
 report={"generated_at":datetime.now(timezone.utc).isoformat(),"countries":list(COUNTRIES.values()),"licences_allowed":["CC0","CC-BY-4.0"],"counts":{k:v["record_count"] for k,v in packs.items()},"checklist_sources":len(checks),"categories":{}}
 for k,v in packs.items():
  report["categories"][k]={"records":v["record_count"],"records_without_source_or_licence":sum(1 for x in v["records"] if not x.get("sources") or not x.get("licences")),"records_without_attribution":sum(1 for x in v["records"] if not x.get("attribution")),"photos":sum(len(x.get("photos",[])) for x in v["records"]),"records_with_photos":sum(bool(x.get("photos")) for x in v["records"]),"query_counts":v.get("occurrence_query_counts",{})}
 Path("data/quality-reports").mkdir(parents=True,exist_ok=True)
 Path("data/quality-reports/four-category-quality.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
 lines=["# Four-category data quality report","", "Generated: "+report["generated_at"],"","| Category | Records | Missing source/licence | Missing attribution | Records with licensed photos |","|---|---:|---:|---:|---:|"]
 for k,v in report["categories"].items():lines.append(f'| {k.title()} | {v["records"]} | {v["records_without_source_or_licence"]} | {v["records_without_attribution"]} | {v["records_with_photos"]} |')
 lines += ["","Only GBIF occurrences explicitly licensed CC0 or CC-BY are admitted for birds, fauna and flora. Mammal taxonomy uses MDD v2.5 under CC-BY-4.0. Mammal photos may use CC0, CC-BY or CC-BY-SA; GBIF occurrence-category photos use CC0 or CC-BY. Every photo requires a creator.","","GBIF checklist metadata is retained as source context where the checklist dataset exposes an accepted open licence; occurrence-derived records retain their own individual source, licence and attribution. Occurrence presence does not prove absence. The current occurrence search is capped at 1,500 returned records per country/category/licence query; this is a reproducible catalogue sample, not an exhaustive inventory."]
 Path("docs/FOUR_CATEGORY_DATA_QUALITY.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
 print(json.dumps(report,indent=2))
 if any(v["records_without_source_or_licence"] or v["records_without_attribution"] for v in report["categories"].values()):raise SystemExit("Provenance integrity failure")
if __name__=="__main__":main()
