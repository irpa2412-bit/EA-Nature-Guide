#!/usr/bin/env python3
"""GBIF mammals + optional MDD CSV + Wikidata conservation fallback."""
import argparse,csv,json,os,sqlite3,time
from datetime import datetime,timezone
from pathlib import Path
import requests
COUNTRIES={"KE":"Kenya","TZ":"Tanzania","UG":"Uganda","RW":"Rwanda","BI":"Burundi"}
GBIF="https://api.gbif.org/v1";WIKIDATA="https://query.wikidata.org/sparql"
LICENCES={"http://creativecommons.org/publicdomain/zero/1.0/":"CC0","https://creativecommons.org/publicdomain/zero/1.0/":"CC0","http://creativecommons.org/licenses/by/4.0/":"CC-BY","https://creativecommons.org/licenses/by/4.0/":"CC-BY","http://creativecommons.org/licenses/by-sa/4.0/":"CC-BY-SA","https://creativecommons.org/licenses/by-sa/4.0/":"CC-BY-SA"}
def get(url,params=None):
 r=requests.get(url,params=params,timeout=45,headers={"User-Agent":"EA-Nature-Guide/0.1"});r.raise_for_status();return r.json()
def source(db,title,url,licence):
 db.execute("INSERT OR IGNORE INTO sources(title,url,licence,retrieved_at) VALUES(?,?,?,?)",(title,url,licence,datetime.now(timezone.utc).isoformat()))
 return db.execute("SELECT id FROM sources WHERE url=?",(url,)).fetchone()[0]
def upsert(db,item):
 key=item.get("key");name=item.get("scientificName") or item.get("canonicalName")
 if not key or not name:return None
 db.execute("INSERT INTO taxa(scientific_name,rank,kingdom,class,gbif_key) VALUES(?,?,?,?,?) ON CONFLICT(scientific_name) DO UPDATE SET gbif_key=excluded.gbif_key",(name,item.get("rank") or "SPECIES",item.get("kingdom"),item.get("class") or "Mammalia",key))
 return db.execute("SELECT id FROM taxa WHERE scientific_name=?",(name,)).fetchone()[0]
def gbif(db,limit):
 taxsrc=source(db,"GBIF Backbone Taxonomy",GBIF+"/species","GBIF API; individual media licences retained")
 offset=done=0
 while done<limit:
  page=get(GBIF+"/species/search",{"rank":"SPECIES","higherTaxonKey":359,"limit":300,"offset":offset});rows=page.get("results",[])
  if not rows:break
  for item in rows:
   if upsert(db,item):done+=1
  offset+=len(rows)
  if offset>=page.get("count",0):break
  time.sleep(.12)
 db.commit();occsrc=source(db,"GBIF Occurrence API",GBIF+"/occurrence/search","GBIF; occurrence and media metadata")
 for code,country in COUNTRIES.items():
  page=get(GBIF+"/occurrence/search",{"taxonKey":359,"country":code,"mediaType":"StillImage","limit":300,"offset":0})
  for occ in page.get("results",[]):
   key=occ.get("speciesKey")
   if not key:continue
   row=db.execute("SELECT id FROM taxa WHERE gbif_key=?",(key,)).fetchone()
   if row:tid=row[0]
   else:
    item=get(GBIF+f"/species/{key}");tid=upsert(db,item)
    if not tid:continue
   db.execute("INSERT OR IGNORE INTO distribution(taxon_id,country,source_id) VALUES(?,?,?)",(tid,country,occsrc))
   for media in occ.get("media",[]):
    licence=LICENCES.get((media.get("license") or "").lower());author=(media.get("creator") or "").strip();url=media.get("identifier")
    if licence and author and url:
     attribution=f'{author}; {licence}; GBIF occurrence {occ.get("key")}'
     db.execute("INSERT OR IGNORE INTO media(taxon_id,url_or_path,licence,author,attribution,source_id) VALUES(?,?,?,?,?,?)",(tid,url,licence,author,attribution,occsrc))
  db.commit();time.sleep(.15)
 return done
def mdd(db,path):
 if not path:return "MDD CSV not supplied; optional import skipped"
 p=Path(path)
 if not p.is_file():return f"MDD CSV not found: {path}"
 src=source(db,"Mammal Diversity Database","https://www.mammaldiversity.org/","Local CSV; verify release terms")
 n=0
 with p.open(encoding="utf-8-sig",newline="") as f:
  for row in csv.DictReader(f):
   name=row.get("sciName") or row.get("scientificName") or row.get("scientific_name")
   if name:
    db.execute('INSERT OR IGNORE INTO taxa(scientific_name,rank,class,"order",family,genus) VALUES(?,?,?,?,?,?)',(name,"SPECIES","Mammalia",row.get("order"),row.get("family"),row.get("genus")));n+=1
 db.commit();return f"MDD rows processed: {n}; source_id={src}"
def wikidata(db):
 query='SELECT ?taxon ?taxonLabel ?statusLabel WHERE {?taxon wdt:P225 ?scientificName; wdt:P141 ?status. ?taxon wdt:P105 wd:Q7432. SERVICE wikibase:label { bd:serviceParam wikibase:language "en". } ?status rdfs:label ?statusLabel FILTER(LANG(?statusLabel)="en")} LIMIT 500'
 data=get(WIKIDATA,{"query":query,"format":"json"});src=source(db,"Wikidata taxon conservation status",WIKIDATA+"?query=taxon-conservation-status","CC0; fallback, not IUCN API");n=0
 for b in data.get("results",{}).get("bindings",[]):
  name=b.get("taxonLabel",{}).get("value");status=b.get("statusLabel",{}).get("value")
  row=db.execute("SELECT id FROM taxa WHERE scientific_name=?",(name,)).fetchone() if name else None
  if row and status:
   db.execute("INSERT OR REPLACE INTO conservation(taxon_id,iucn_status,source_id,retrieved_at) VALUES(?,?,?,?)",(row[0],status,src,datetime.now(timezone.utc).isoformat()));n+=1
 db.commit();return n
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",default="data/nature.sqlite");p.add_argument("--max-species",type=int,default=2000);a=p.parse_args()
 out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True);db=sqlite3.connect(out);db.execute("PRAGMA foreign_keys=ON");db.executescript(Path(__file__).with_name("schema.sql").read_text());gaps=[]
 try:print("GBIF taxa processed:",gbif(db,a.max_species))
 except Exception as e:gaps.append(f"GBIF ingestion failed: {type(e).__name__}: {e}")
 result=mdd(db,os.getenv("MDD_CSV"))
 if "skipped" in result or "not found" in result:gaps.append(result)
 else:print(result)
 try:print("Wikidata conservation rows:",wikidata(db))
 except Exception as e:gaps.append(f"Wikidata fallback unavailable: {type(e).__name__}: {e}")
 db.close()
 from validate import validate
 quality=validate(str(out));quality["pipeline_gaps"]=gaps;quality["generated_at"]=datetime.now(timezone.utc).isoformat()
 Path(str(out)+".quality.json").write_text(json.dumps(quality,indent=2));print(json.dumps(quality,indent=2))
if __name__=="__main__":main()