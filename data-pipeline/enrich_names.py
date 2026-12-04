#!/usr/bin/env python3
"""Bulk common-name enrichment. Source order is deterministic; lookup failures never block releases."""
from __future__ import annotations
import concurrent.futures, csv, hashlib, io, json, random, re, threading, time, unicodedata, zipfile
from pathlib import Path
import requests

CATEGORIES=("mammals","birds","fauna","flora")
OPEN={"CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0"}
CACHE=Path(".cache/vernacular")
LOCAL=threading.local()
WIKIDATA={}
IOC={}
DATASET_LICENSES={}
CACHE.mkdir(parents=True,exist_ok=True)

def clean(v):
    s=unicodedata.normalize("NFC",str(v or ""))
    s="".join(c for c in s if unicodedata.category(c) not in {"Cc","Cf","Cs"})
    return re.sub(r"\\s+"," ",s).strip()

def key(v): return clean(v).replace("_"," ").casefold()
def lang(v):
    v=clean(v).lower().replace("_","-").split("-")[0]
    return {"eng":"en","swa":"sw"}.get(v,v)

def cached_json(url,params=None):
    full=requests.Request("GET",url,params=params).prepare().url
    path=CACHE/"http"/(hashlib.sha256(full.encode()).hexdigest()+".json")
    if path.exists():
        try:return json.loads(path.read_text(encoding="utf-8"))
        except Exception:pass
    if not hasattr(LOCAL,"session"):
        LOCAL.session=requests.Session()
        LOCAL.session.headers.update({"User-Agent":"EA-Nature-Guide/1.0 (https://github.com/irpa2412-bit/EA-Nature-Guide)"})
    for attempt in range(6):
        try:
            r=LOCAL.session.get(url,params=params,timeout=(10,60))
            if r.status_code in (408,425,429) or r.status_code>=500: raise requests.HTTPError(response=r)
            r.raise_for_status(); data=r.json()
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8");tmp.replace(path)
            return data
        except (requests.RequestException,ValueError) as exc:
            if attempt==5:
                print("WARNING lookup failed:",full,clean(exc)[:180]);return {}
            retry=getattr(getattr(exc,"response",None),"headers",{}).get("Retry-After","")
            try: wait=float(retry)
            except (TypeError,ValueError): wait=min(30,2**attempt)+random.random()
            time.sleep(wait)
    return {}

def add(out,name,language,source,url,descriptive=False):
    name=clean(name);language=lang(language)
    if not name or not re.fullmatch(r"[a-z]{2,3}",language or ""):return
    normalized="".join(c for c in unicodedata.normalize("NFD",name).casefold() if unicodedata.category(c)!="Mn")
    if any(x.get("language")==language and "".join(c for c in unicodedata.normalize("NFD",clean(x.get("name"))).casefold() if unicodedata.category(c)!="Mn")==normalized for x in out):return
    out.append({"name":name,"language":language,"source":source,"source_url":url,"licence":None,"primary":False,"descriptive":bool(descriptive)})

def mdd_index():
    path=Path(".cache/mdd/MDD_v2.5_6904species.csv")
    result={}
    if path.exists():
        with path.open(encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(f):
                sci=next((row.get(k) for k in ("binomial","sciName","scientificName","scientific_name") if row.get(k)),None)
                nm=next((row.get(k) for k in ("MDD_commonName","commonName","common_name","EnglishName","english_name") if row.get(k)),None)
                if sci and clean(nm):result[key(sci)]=clean(nm)
    return result

def ioc_index():
    """Read IOC World Bird List Darwin Core archive; the official GBIF-hosted IOC package."""
    result={}
    url="https://hosted-datasets.gbif.org/datasets/ioc.zip"
    path=CACHE/"ioc-world-bird-list.zip"
    if not path.exists():
        if not hasattr(LOCAL,"session"): LOCAL.session=requests.Session()
        for attempt in range(6):
            try:
                r=LOCAL.session.get(url,timeout=90)
                if r.status_code in (408,425,429) or r.status_code>=500: raise requests.HTTPError(response=r)
                r.raise_for_status();tmp=path.with_suffix(".part");tmp.write_bytes(r.content);tmp.replace(path);break
            except requests.RequestException as exc:
                if attempt==5: print("WARNING IOC archive unavailable:",clean(exc));return result
                time.sleep(min(30,2**attempt))
    try:
        with zipfile.ZipFile(path) as z:
            for member in z.namelist():
                if not member.lower().endswith((".txt",".csv")):continue
                try:
                    raw=z.read(member).decode("utf-8-sig")
                    rows=csv.DictReader(io.StringIO(raw),delimiter="\\t" if member.endswith(".txt") else ",")
                    for row in rows:
                        sci=next((row.get(k) for k in ("scientificName","scientific_name","scientific name") if row.get(k)),None)
                        nm=next((row.get(k) for k in ("vernacularName","englishName","English name","english_name","name") if row.get(k)),None)
                        if sci and nm and clean(nm):result[key(sci)]=clean(nm)
                except Exception:continue
    except (OSError,zipfile.BadZipFile) as exc: print("WARNING IOC archive unreadable:",clean(exc))
    return result

def gbif_rows(gbif_key):
    if not gbif_key:return []
    d=cached_json("https://api.gbif.org/v1/species/"+str(gbif_key)+"/vernacularNames")
    rows=d.get("results") if isinstance(d,dict) else None
    return rows if isinstance(rows,list) else []

def wikidata_bulk(records):
    # One bounded bulk SPARQL request per 100-record chunk; exact GBIF taxon ID OR exact scientific name.
    unique={}
    for r in records:
        sci=clean(r.get("scientific_name"));gid=clean(r.get("gbif_key"))
        if sci:unique[key(sci)]=(sci,gid)
    found={}
    items=list(unique.values())
    for offset in range(0,len(items),100):
        batch=items[offset:offset+100]
        names=" ".join(json.dumps(x[0],ensure_ascii=False) for x in batch)
        ids=" ".join(json.dumps(x[1]) for x in batch if x[1])
        query=f"""
SELECT DISTINCT ?taxon ?scientificName ?gbifId ?label ?lang WHERE {{
  {{ VALUES ?scientificName {{ {names} }} ?taxon wdt:P225 ?scientificName . }}
  UNION
  {{ VALUES ?gbifId {{ {ids} }} ?taxon wdt:P846 ?gbifId . }}
  ?taxon (rdfs:label|skos:altLabel|wdt:P1843) ?label .
  BIND(LANG(?label) AS ?lang)
  FILTER(?lang IN ("en","sw"))
}}
"""
        data=cached_json("https://query.wikidata.org/sparql",{"query":query,"format":"json"})
        for row in data.get("results",{}).get("bindings",[]) if isinstance(data,dict) else []:
            sci=clean(row.get("scientificName",{}).get("value"))
            if not sci:
                gid=clean(row.get("gbifId",{}).get("value"))
                sci=next((s for s,g in batch if g==gid),"")
            nm=clean(row.get("label",{}).get("value"));lc=lang(row.get("lang",{}).get("value"))
            qid=row.get("taxon",{}).get("value","").rsplit("/",1)[-1]
            if sci and nm and lc in ("en","sw"):
                found.setdefault(key(sci),[]).append((nm,lc,"https://www.wikidata.org/wiki/"+qid))
    return found

def inat_names(scientific):
    d=cached_json("https://api.inaturalist.org/v1/taxa/autocomplete",{"q":scientific,"locale":"en","per_page":10})
    taxa=d.get("results",[]) if isinstance(d,dict) else []
    taxon=next((x for x in taxa if key(x.get("name"))==key(scientific)),None)
    if not taxon:return []
    result=[]
    for locale,lc in (("en","en"),("sw","sw")):
        detail=cached_json("https://api.inaturalist.org/v1/taxa/"+str(taxon["id"]),{"locale":locale})
        row=detail.get("results",[{}])[0] if isinstance(detail,dict) and detail.get("results") else detail
        nm=clean(row.get("preferred_common_name")) if isinstance(row,dict) else ""
        if nm:result.append((nm,lc,"https://www.inaturalist.org/taxa/"+str(taxon["id"])))
    return result

def genus_label(record,genus_cache):
    genus=clean(record.get("genus")) or clean(record.get("scientific_name","").replace("_"," ").split(" ")[0])
    if not genus:return None
    if genus not in genus_cache:
        d=cached_json("https://api.gbif.org/v1/species/match",{"name":genus,"rank":"GENUS","strict":True})
        gkey=d.get("usageKey") or d.get("acceptedUsageKey")
        names=gbif_rows(gkey) if gkey else []
        en=next((clean(x.get("vernacularName")) for x in names if lang(x.get("language"))=="en" and clean(x.get("vernacularName"))),None)
        sw=next((clean(x.get("vernacularName")) for x in names if lang(x.get("language"))=="sw" and clean(x.get("vernacularName"))),None)
        genus_cache[genus]=(en or sw, "GBIF genus vernacular names API", "https://www.gbif.org/species/"+str(gkey)) if (en or sw) else (None,None,None)
    return genus,genus_cache[genus]

def group_label(record,category):
    text=" ".join(clean(record.get(x)) for x in ("family","order","class","phylum")).lower()
    if category=="birds":return "Bird"
    if category=="mammals":return "Mammal"
    if category=="flora":
        if "fern" in text or "pterid" in text:return "Fern"
        if "moss" in text or "bryophyt" in text:return "Moss"
        return "Grass" if any(x in text for x in ("poaceae","gramineae","grass")) else "Plant"
    if any(x in text for x in ("lepidoptera","butterfl","moth")):return "Butterfly"
    if any(x in text for x in ("formicidae","ant")):return "Ant"
    if any(x in text for x in ("coleoptera","beetle")):return "Beetle"
    if any(x in text for x in ("diptera","fly")):return "Fly"
    if any(x in text for x in ("arachnid","spider")):return "Spider"
    return "Invertebrate" if any(x in text for x in ("arthropod","insect","crustace")) else "Animal"

def enrich_one(record,category,mdd,wikidata,genus_cache):
    sci=clean(record.get("scientific_name"))
    names=[]
    # First source hit per language, in the exact requested order.
    if category=="mammals" and mdd.get(key(sci)):
        add(names,mdd[key(sci)],"en","Mammal Diversity Database v2.5","https://zenodo.org/records/21654811")
    if category=="birds" and IOC.get(key(sci)):
        add(names,IOC[key(sci)],"en","IOC World Bird List v15.2 (CC BY 4.0)","https://www.worldbirdnames.org/new/")
    gbif=gbif_rows(record.get("gbif_key"))
    for row in gbif:
        lc=lang(row.get("language"))
        if lc in ("en","sw"):
            add(names,row.get("vernacularName"),lc,"GBIF vernacular names API","https://www.gbif.org/species/"+str(record.get("gbif_key")))
    for nm,lc,url in wikidata.get(key(sci),[]):
        if lc in ("en","sw"):add(names,nm,lc,"Wikidata labels and aliases",url)
    for nm,lc,url in inat_names(sci):
        if lc in ("en","sw"):add(names,nm,lc,"iNaturalist taxa API",url)
    # A genus-level descriptive label is used only when the species has no sourced common name.
    if not names and len(sci.replace("_"," ").split())>=2:
        genus,(gname,gsource,gurl)=genus_label(record,genus_cache)
        if gname:
            add(names,f"{gname} ({sci.replace('_',' ')})","en",gsource,gurl,True)
        else:
            label=group_label(record,category)
            add(names,f"{label} ({sci.replace('_',' ')})","en","Descriptive group label from taxonomic family/order","https://www.gbif.org/species/"+str(record.get("gbif_key") or ""),True)
    for lc in ("en","sw"):
        row=next((x for x in names if x["language"]==lc),None)
        if row:row["primary"]=True
    record["names"]=names
    record["common_names"]=[x["name"] for x in names]
    record["primary_english_name"]=next((x["name"] for x in names if x["language"]=="en"),None)
    record["primary_swahili_name"]=next((x["name"] for x in names if x["language"]=="sw"),None)
    record["name_status"]="found" if names else "no_name"
    record["name_verification_status"]="not_applicable"
    record["name_sources_checked"]=["MDD" if category=="mammals" else "IOC" if category=="birds" else "GBIF","Wikidata","iNaturalist"]
    record.pop("name_source_errors",None)
    return record

def write(path,obj,compact=False):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":") if compact else None,indent=None if compact else 2)+"\\n",encoding="utf-8")
    tmp.replace(path)

def main():
    global IOC
    mdd=mdd_index();IOC=ioc_index()
    all_records={}
    for category in CATEGORIES:
        p=Path("data/categories")/(category+".json")
        obj=json.loads(p.read_text(encoding="utf-8"))
        all_records[category]=obj
    records=[r for o in all_records.values() for r in o.get("records",[]) if isinstance(r,dict)]
    wd=wikidata_bulk(records)
    genus_cache={}
    coverage={}
    for category in CATEGORIES:
        obj=all_records[category];path=Path("data/categories")/(category+".json")
        records=obj.get("records",[])
        # Four workers; each completed record is checkpointed to both source and public pack.
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures={pool.submit(enrich_one,r,category,mdd,wd,genus_cache):r for r in records}
            for future in concurrent.futures.as_completed(futures):
                future.result()
                write(path,obj);write(Path("app/public/data/categories")/(category+".json"),obj,True)
        real=sum(any(not n.get("descriptive") for n in r.get("names",[])) for r in records)
        descriptive=sum(any(n.get("descriptive") for n in r.get("names",[])) for r in records)
        missing=sum(not r.get("names") for r in records)
        english=sum(bool(r.get("primary_english_name")) for r in records)
        swahili=sum(bool(r.get("primary_swahili_name")) for r in records)
        coverage[category]={"species":len(records),"real_common_name":real,"descriptive":descriptive,"no_name":missing,"english":english,"swahili":swahili}
        obj["name_coverage"]=coverage[category]
        write(path,obj);write(Path("app/public/data/categories")/(category+".json"),obj,True)
        ledger=[{"scientific_name":r.get("scientific_name"),"gbif_key":r.get("gbif_key"),"category":category} for r in records if not r.get("names")]
        write(Path("data/quality-reports")/(category+"-species-without-common-names.json"),ledger)
    report={"categories":coverage,"total_species":sum(x["species"] for x in coverage.values()),"total_real_common_names":sum(x["real_common_name"] for x in coverage.values()),"total_descriptive":sum(x["descriptive"] for x in coverage.values()),"total_no_name":sum(x["no_name"] for x in coverage.values())}
    write(Path("data/quality-reports/common-name-coverage.json"),report)
    lines=["# Common-name coverage","","| Category | Species | Real common name | Descriptive | No name |","|---|---:|---:|---:|---:|"]
    for cat,row in coverage.items():lines.append(f"| {cat.title()} | {row['species']} | {row['real_common_name']} | {row['descriptive']} | {row['no_name']} |")
    Path("docs/COMMON_NAME_COVERAGE.md").write_text("\\n".join(lines)+"\\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
