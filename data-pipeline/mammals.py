# Priority-1 common-name refresh trigger: ensure the default-branch ingestion workflow runs on this feature branch.
#!/usr/bin/env python3
"""MDD v2.5 taxonomy plus East African GBIF occurrence and licensed media evidence."""
import argparse,csv,hashlib,json,re,sqlite3,time
from datetime import datetime,timezone
from pathlib import Path
import requests, requests_cache
COUNTRIES={"KE":"Kenya","TZ":"Tanzania","UG":"Uganda","RW":"Rwanda","BI":"Burundi"}
GBIF="https://api.gbif.org/v1"
ZENODO="https://zenodo.org/records/21654811"
MDD_URL="https://zenodo.org/records/21654811/files/MDD_v2.5_6904species.csv?download=1"
MDD_FILE="MDD_v2.5_6904species.csv"
MDD_MD5="533e662fd5b8f66a5f56c191e7efac44"
LICENCES={"http://creativecommons.org/publicdomain/zero/1.0/":"CC0","https://creativecommons.org/publicdomain/zero/1.0/":"CC0","http://creativecommons.org/licenses/by/4.0/":"CC-BY","https://creativecommons.org/licenses/by/4.0/":"CC-BY","http://creativecommons.org/licenses/by-sa/4.0/":"CC-BY-SA","https://creativecommons.org/licenses/by-sa/4.0/":"CC-BY-SA"}
HEAD={"User-Agent":"EA-Nature-Guide/0.2"}
GBIF_SESSION=requests_cache.CachedSession(".cache/gbif/mammals",backend="sqlite",expire_after=None,allowable_methods=("GET",))
_LAST_GBIF_REQUEST=0.0
def now(): return datetime.now(timezone.utc).isoformat()
def get(url,params=None):
 global _LAST_GBIF_REQUEST
 last=None
 for attempt in range(4):
  wait=0.3-(time.monotonic()-_LAST_GBIF_REQUEST)
  if wait>0:time.sleep(wait)
  try:
   r=GBIF_SESSION.get(url,params=params,timeout=(8,30),headers=HEAD)
   _LAST_GBIF_REQUEST=time.monotonic()
   if r.status_code==429 or 500<=r.status_code<=599:
    retry=r.headers.get("Retry-After")
    delay=min(90,float(retry)) if retry and retry.isdigit() else min(12,3*(2**attempt))
    if attempt==3:r.raise_for_status()
    time.sleep(delay);continue
   r.raise_for_status()
   return r.json()
  except requests.RequestException as exc:
   last=exc
   if attempt==3:break
   time.sleep(min(12,3*(2**attempt)))
 raise last
def source(db,title,url,licence):
 db.execute("INSERT OR IGNORE INTO sources(title,url,licence,retrieved_at) VALUES(?,?,?,?)",(title,url,licence,now()))
 return db.execute("SELECT id FROM sources WHERE url=?",(url,)).fetchone()[0]
def truth(v): return str(v or "").strip().lower() in {"1","true","yes","y","flagged"}
def norm(v): return re.sub(r"[^a-z0-9]+"," ",str(v or "").lower()).strip()
def country_codes(value):
 text=str(value or "");out=set()
 for code,name in COUNTRIES.items():
  if re.search(r"(?<![A-Za-z])"+re.escape(name)+r"(?![A-Za-z])",text,re.I):out.add(code)
 if "United Republic of Tanzania".lower() in text.lower():out.add("TZ")
 return out
def download_mdd(cache):
 cache=Path(cache);cache.mkdir(parents=True,exist_ok=True);dest=cache/MDD_FILE
 if dest.exists() and hashlib.md5(dest.read_bytes(),usedforsecurity=False).hexdigest()==MDD_MD5:return dest
 dest.unlink(missing_ok=True);tmp=dest.with_suffix(".part");h=hashlib.md5(usedforsecurity=False)
 with requests.get(MDD_URL,stream=True,timeout=(8,30),headers=HEAD) as r:
  r.raise_for_status()
  with tmp.open("wb") as f:
   for chunk in r.iter_content(1024*1024):
    if chunk:h.update(chunk);f.write(chunk)
 if h.hexdigest()!=MDD_MD5:
  tmp.unlink(missing_ok=True);raise ValueError("MDD MD5 mismatch: expected "+MDD_MD5+", got "+h.hexdigest())
 tmp.replace(dest);return dest
def read_mdd(path):
 with Path(path).open(encoding="utf-8-sig",newline="") as f:
  rd=csv.DictReader(f);fields=set(rd.fieldnames or [])
  nf=next((x for x in ("binomial","sciName","scientificName","scientific_name") if x in fields),None)
  df=next((x for x in ("countryDistribution","country_distribution") if x in fields),None)
  if not nf or not df:raise ValueError("Unexpected MDD CSV columns: "+", ".join(sorted(fields)))
  for r in rd:
   name=(r.get(nf) or "").strip()
   if name:yield {"name":name,"order":r.get("order") or r.get("ordo"),"family":r.get("family"),"genus":r.get("genus"),"countries":country_codes(r.get(df)),"flagged":truth(r.get("flagged") or r.get("needsReview")),"extinct":truth(r.get("extinct")),"domestic":truth(r.get("domestic"))}
def backbone():
 ix={};offset=0;limit=1000
 while True:
  p=get(GBIF+"/species/search",{"rank":"SPECIES","higherTaxonKey":359,"limit":limit,"offset":offset});rows=p.get("results",[])
  for x in rows:
   key=x.get("key");name=x.get("canonicalName") or x.get("scientificName")
   if key and name:ix[norm(name)]=(int(key),x)
  offset+=len(rows)
  if not rows or offset>=int(p.get("count",0)):break
  time.sleep(.12)
 return ix
def country_facets():
 result={}
 for code in COUNTRIES:
  p=get(GBIF+"/occurrence/search",{"taxonKey":359,"country":code,"facet":"speciesKey","facetLimit":10000,"limit":0})
  keys=set()
  for facet in p.get("facets",[]):
   for item in facet.get("counts",[]):
    try:keys.add(int(item["name"]))
    except (ValueError,KeyError,TypeError):pass
  result[code]=keys;time.sleep(.15)
 return result
def insert_taxon(db,row,entry):
 key=entry[0] if entry else None
 db.execute("""INSERT INTO taxa(scientific_name,rank,kingdom,class,"order",family,genus,gbif_key) VALUES(?,?,?,?,?,?,?,?)
 ON CONFLICT(scientific_name) DO UPDATE SET gbif_key=COALESCE(excluded.gbif_key,taxa.gbif_key),"order"=COALESCE(excluded."order",taxa."order"),family=COALESCE(excluded.family,taxa.family),genus=COALESCE(excluded.genus,taxa.genus)""",
 (row["name"],"SPECIES","Animalia","Mammalia",row["order"],row["family"],row["genus"],key))
 return db.execute("SELECT id FROM taxa WHERE scientific_name=?",(row["name"],)).fetchone()[0]
def ingest(db,path,max_species):
 mddsrc=source(db,"Mammal Diversity Database v2.5",ZENODO,"CC-BY-4.0")
 rows=list(read_mdd(path))
 if max_species>0:rows=rows[:max_species]
 ix=backbone();facets=country_facets()
 occsrc=source(db,"GBIF country occurrence species facets",GBIF+"/occurrence/search","GBIF API; recorded presence only")
 mediasrc=source(db,"GBIF occurrence media sample",GBIF+"/occurrence/search?mediaType=StillImage","GBIF; per-media licence retained")
 imported=review=mdd_range=0
 for row in rows:
  if row["extinct"] or row["domestic"]:continue
  entry=ix.get(norm(row["name"]));key=entry[0] if entry else None
  if key and db.execute("SELECT scientific_name FROM taxa WHERE gbif_key=? AND scientific_name<>?",(key,row["name"])).fetchone():
   entry=None;key=None
  gbif_c={c for c in COUNTRIES if key and key in facets[c]}
  mdd_c=row["countries"];present=mdd_c|gbif_c
  if not present:continue
  tid=insert_taxon(db,row,entry);imported+=1
  if mdd_c:mdd_range+=1
  reasons=[]
  if row["flagged"]:reasons.append("MDD taxonomic review flag")
  if not entry:reasons.append("No exact GBIF backbone name match")
  if mdd_c and not gbif_c:reasons.append("MDD lists East African range but GBIF has no occurrence facet; not evidence of absence")
  if gbif_c-mdd_c:reasons.append("GBIF occurrence country extends beyond MDD countryDistribution")
  if not mdd_c:reasons.append("Included only by GBIF recorded presence; MDD countryDistribution lacks target country")
  for c in present:
   db.execute("INSERT OR IGNORE INTO distribution(taxon_id,country,source_id) VALUES(?,?,?)",(tid,COUNTRIES[c],mddsrc if c in mdd_c else occsrc))
  for reason in reasons:
   db.execute("INSERT OR IGNORE INTO manual_review(taxon_id,reason,source_id) VALUES(?,?,?)",(tid,reason,mddsrc if reason.startswith("MDD") else occsrc))
  if reasons:review+=1
 db.commit()
 scanned=0
 for code in COUNTRIES:
  for offset in (0,300,600):
   p=get(GBIF+"/occurrence/search",{"taxonKey":359,"country":code,"mediaType":"StillImage","limit":300,"offset":offset})
   occs=p.get("results",[]);scanned+=len(occs)
   for occ in occs:
    key=occ.get("speciesKey")
    tax=db.execute("SELECT id FROM taxa WHERE gbif_key=?",(key,)).fetchone() if key else None
    if not tax:continue
    for media in occ.get("media",[]):
     lic=LICENCES.get((media.get("license") or "").lower());author=(media.get("creator") or "").strip();url=(media.get("identifier") or "").strip()
     if lic and author and url:
      attr=f'{author}; {lic}; GBIF occurrence {occ.get("key")}'
      db.execute("INSERT OR IGNORE INTO media(taxon_id,url_or_path,licence,author,attribution,source_id) VALUES(?,?,?,?,?,?)",(tax[0],url,lic,author,attr,mediasrc))
   db.commit()
   if len(occs)<300:break
   time.sleep(.12)
 return {"mdd_rows_read":len(rows),"east_africa_taxa_imported":imported,"mdd_country_distribution_taxa":mdd_range,"gbif_backbone_species":len(ix),"gbif_species_presence_by_country":{COUNTRIES[c]:len(facets[c]) for c in COUNTRIES},"gbif_media_occurrences_scanned_sample":scanned,"manual_review_taxa":review,"mdd_version":"2.5","mdd_record":ZENODO,"mdd_file":MDD_FILE,"mdd_md5_verified":MDD_MD5}
def summary(q,path):
 i=q.get("ingest",{});gaps=q.get("source_gaps",[])+q.get("pipeline_gaps",[])
 lines=["# East African mammal data quality","",f'Generated: {q.get("generated_at","unknown")}',"","## Measured coverage","","| Metric | Result |","|---|---:|",f'| Imported East African mammal taxa | {q.get("taxa_count",0)} |',f'| Taxa with qualifying licensed photos | {q.get("taxa_with_photos",0)} ({q.get("photo_coverage_percent",0)}%) |',f'| Taxa with 3+ sourced facts | {q.get("taxa_with_3plus_sourced_facts",0)} ({q.get("three_plus_fact_coverage_percent",0)}%) |',f'| Taxa requiring manual review | {q.get("manual_review_count",0)} |',"","## Provenance","",f'- MDD release: v{i.get("mdd_version","not measured")} ({i.get("mdd_record","")})',f'- Verified file MD5: {i.get("mdd_md5_verified","not measured")}',f'- GBIF backbone species: {i.get("gbif_backbone_species",0)}',f'- GBIF image occurrences sampled: {i.get("gbif_media_occurrences_scanned_sample",0)}',"","## Gaps and limitations","","- GBIF occurrences prove recorded presence only; no occurrence is not proof of absence.","- Photo coverage uses up to 900 image-bearing occurrence records per country, not an exhaustive image census.","- Only CC0, CC-BY and CC-BY-SA media with creator metadata are admitted.","- No ecological facts are inferred; a taxon counts only with at least three sourced facts rows.","- MDD/GBIF disagreements, unmatched names and MDD review flags require manual review.","","### Pipeline gaps",""]
 lines += [f"- {x}" for x in gaps] if gaps else ["- None reported."]
 lines += ["","### Manual-review flags",""]
 flags=q.get("manual_review_flags",[])
 lines += [f'- **{x["scientific_name"]}:** {x["reasons"]}' for x in flags[:250]] if flags else ["- None."]
 if len(flags)>250:lines.append(f"- {len(flags)-250} additional flags are in the workflow JSON artifact.")
 path.parent.mkdir(parents=True,exist_ok=True);path.write_text("\n".join(lines)+"\n",encoding="utf-8")
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",default="data/nature.sqlite");p.add_argument("--max-species",type=int,default=6904);p.add_argument("--mdd-cache",default=".cache/mdd");a=p.parse_args()
 out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);db=sqlite3.connect(out);db.execute("PRAGMA foreign_keys=ON");db.executescript(Path(__file__).with_name("schema.sql").read_text())
 ing=ingest(db,download_mdd(a.mdd_cache),a.max_species)
 from validate import validate
 q=validate(str(out));q["ingest"]=ing;q["pipeline_gaps"]=[]
 if not q["taxa_count"]:q["pipeline_gaps"].append("No East African mammals imported; inspect GBIF API and MDD columns.")
 if not q["taxa_with_3plus_sourced_facts"]:q["pipeline_gaps"].append("No taxa have three or more sourced ecological facts; taxonomy and occurrence records are not ecological facts.")
 if not q["taxa_with_photos"]:q["pipeline_gaps"].append("No qualifying licensed photos found in sampled GBIF image pages.")
 if q["manual_review_count"]:q["pipeline_gaps"].append(f'{q["manual_review_count"]} taxa require manual review; see flags in JSON.')
 q["generated_at"]=now();Path(str(out)+".quality.json").write_text(json.dumps(q,indent=2),encoding="utf-8")
 summary(q,Path("docs/MAMMAL_DATA_QUALITY.md"));print(json.dumps(q,indent=2));db.close()
 if not q["valid"]:raise SystemExit("Provenance validation failed")
if __name__=="__main__":main()
