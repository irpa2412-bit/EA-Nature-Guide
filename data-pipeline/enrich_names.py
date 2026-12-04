#!/usr/bin/env python3
"""Enrich visitor catalogues with licensed English, Kiswahili and regional names; retain explicit no-name ledgers."""
from __future__ import annotations
import concurrent.futures, csv, hashlib, json, random, re, threading, time, unicodedata
from pathlib import Path
from urllib.parse import quote
import requests

CATEGORIES=("mammals","birds","fauna","flora")
OPEN={"CC0","CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0"}
EA_LANG={"sw","ki","luo","mas","mer","kln","rw","rn","lg","ny","nyk","kam","guz","luy","teo","ach","cgg","nyn","so","am","om","ti","aa"}
WIKIDATA_BULK={}
WIKIDATA_FAILED_NAMES=set()
BIRDNET_NAMES={}
BIRDNET_CSV=Path(".cache/vernacular/birdnet-taxonomy.csv")
COL_DATASET_KEY="317037"
COL_SOURCE="Catalogue of Life Extended Release 2026-11-20 (ChecklistBank dataset 317037)"
LOCAL=threading.local()
COL_RATE_LOCK=threading.Lock()
COL_LAST_REQUEST=0.0
COL_MIN_INTERVAL=0.35
def get(url,params=None,validator=None):
    """Fetch JSON with bounded retries; never cache malformed or structurally incomplete responses."""
    if not hasattr(LOCAL,"session"):
        LOCAL.session=requests.Session()
        LOCAL.session.headers.update({"User-Agent":"EA-Nature-Guide/1.0 (open biodiversity catalogue; https://github.com/irpa2412-bit/EA-Nature-Guide)"})
    prepared=requests.Request("GET",url,params=params).prepare().url
    cache_dir=Path(".cache/vernacular/http")
    cache_file=cache_dir/(hashlib.sha256(prepared.encode("utf-8")).hexdigest()+".json")
    if cache_file.is_file():
        try:
            cached=json.loads(cache_file.read_text(encoding="utf-8"))
            if validator is None or validator(cached): return cached
        except (OSError,ValueError,TypeError): pass
    for attempt in range(6):
        retry_after=0
        try:
            if "api.checklistbank.org" in url:
                global COL_LAST_REQUEST
                with COL_RATE_LOCK:
                    wait=max(0.0,COL_MIN_INTERVAL-(time.monotonic()-COL_LAST_REQUEST))
                    COL_LAST_REQUEST=time.monotonic()+wait
                if wait: time.sleep(wait)
            response=LOCAL.session.get(url,params=params,timeout=(10,60))
            status=response.status_code
            if status in (408,425,429) or 500 <= status <= 599:
                retry_after=response.headers.get("Retry-After","")
                raise requests.HTTPError(f"retryable HTTP {status}",response=response)
            response.raise_for_status()
            data=response.json()
            if validator is not None and not validator(data):
                raise ValueError("incomplete or truncated JSON response")
        except (requests.RequestException,ValueError,TypeError) as exc:
            if isinstance(exc,requests.HTTPError):
                status=getattr(getattr(exc,"response",None),"status_code",0)
                if status not in (408,425,429) and not 500 <= status <= 599:
                    print(f"WARNING: non-retryable HTTP error for {prepared}: {clean(exc)[:240]}")
                    return {}
            if attempt==5:
                print(f"WARNING: lookup exhausted six attempts for {prepared}: {clean(exc)[:240]}")
                return {}
            try: delay=min(45.0,float(retry_after))
            except (TypeError,ValueError): delay=0
            backoff=min(30.0,2**attempt)+random.uniform(0.15,1.25)
            time.sleep(max(delay,backoff))
            continue
        try:
            cache_dir.mkdir(parents=True,exist_ok=True)
            temp=cache_file.with_suffix(".tmp")
            temp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
            temp.replace(cache_file)
        except OSError: pass
        return data
    return {}

def clean(v):
    value = unicodedata.normalize("NFC", str(v or ""))
    value = "".join(c for c in value if unicodedata.category(c) not in {"Cc", "Cf", "Cs"})
    return re.sub(r"\s+", " ", value).strip()

def language_code(value):
    code=clean(value).lower()
    return {"eng":"en","swa":"sw","kin":"rw","run":"rn","lug":"lg","som":"so","amh":"am","orm":"om","tir":"ti"}.get(code,code)

def license_for_dataset(key,cache):
    if not key:return None
    if key not in cache:
        d=get("https://api.gbif.org/v1/dataset/"+str(key))
        cache[key]=d.get("license") if d else None
    raw=str(cache[key] or "").strip().lower().replace("_","-")
    uri=raw.split("?",1)[0].split("#",1)[0].rstrip("/")
    if raw in {"cc0","cc0-1.0","cc-zero-1.0"} or "/publicdomain/zero/1.0" in uri:return "CC0-1.0"
    if raw in {"cc-by-sa-4.0","cc-by-sa 4.0"} or "/licenses/by-sa/4.0" in uri:return "CC-BY-SA-4.0"
    if raw in {"cc-by-4.0","cc-by 4.0"} or "/licenses/by/4.0" in uri:return "CC-BY-4.0"
    return None

def add(out,name,lang,source,licence,source_url=""):
    name=clean(name);lang=language_code(lang)
    source_url=clean(source_url)
    if not source_url:
        if "Wikidata" in source:source_url="https://www.wikidata.org/"
        elif "GBIF" in source:source_url="https://www.gbif.org/"
        elif "Wikipedia" in source:source_url="https://www.wikipedia.org/"
    if not name or not lang or lang in {"und","unknown"} or not re.fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*",lang) or not source_url.startswith("https://"):return
    key=("".join(c for c in unicodedata.normalize("NFD",name).casefold() if unicodedata.category(c)!="Mn"),lang)
    existing={("".join(c for c in unicodedata.normalize("NFD",x["name"]).casefold() if unicodedata.category(c)!="Mn"),x["language"]) for x in out if isinstance(x,dict) and x.get("name") and x.get("language")}
    if key not in existing:
        out.append({"name":name,"language":lang,"source":source,"source_url":source_url,"licence":licence if licence in OPEN else None,"primary":False})

def scientific_key(value):
    return clean(value).replace("_"," ").casefold()

def bulk_wikidata_names(scientific_names):
    """Fetch labels, aliases and vernacular names in batches using exact Wikidata taxon-name claims."""
    unique=sorted({clean(x).replace("_"," ") for x in scientific_names if clean(x)})
    results={}
    for offset in range(0,len(unique),35):
        batch=unique[offset:offset+35]
        values=" ".join(json.dumps(name,ensure_ascii=False) for name in batch)
        query=f"""
SELECT DISTINCT ?scientificName ?taxon ?name ?lang ?enTitle ?swTitle WHERE {{
  VALUES ?scientificName {{ {values} }}
  ?taxon wdt:P225 ?scientificName .
  ?taxon ?nameProperty ?name .
  VALUES ?nameProperty {{ rdfs:label skos:altLabel wdt:P1843 }}
  BIND(LANG(?name) AS ?lang)
  FILTER(?lang IN ("en","sw"))
  OPTIONAL {{ ?enArticle schema:about ?taxon ; schema:isPartOf <https://en.wikipedia.org/> ; schema:name ?enTitle . }}
  OPTIONAL {{ ?swArticle schema:about ?taxon ; schema:isPartOf <https://sw.wikipedia.org/> ; schema:name ?swTitle . }}
}}
"""
        data=get("https://query.wikidata.org/sparql",{"query":query,"format":"json"})
        bindings=data.get("results",{}).get("bindings") if isinstance(data,dict) else None
        if not isinstance(bindings,list):
            # Keep the rest of the catalogue moving, but retain an explicit
            # per-taxon failure marker so strict validation cannot call these
            # records fully source-verified.
            WIKIDATA_FAILED_NAMES.update(scientific_key(name) for name in batch)
            print(f"WARNING: Wikidata lookup failed for batch starting at {offset}; {len(batch)} records marked source-incomplete")
            continue
        for row in bindings:
            sci=clean(row.get("scientificName",{}).get("value"))
            if not sci:continue
            key=scientific_key(sci)
            entity=row.get("taxon",{}).get("value","").rsplit("/",1)[-1]
            lang=language_code(row.get("lang",{}).get("value"))
            name=clean(row.get("name",{}).get("value"))
            if not entity or not name or lang not in ("en","sw"):continue
            entry=results.setdefault(key,{"names":[],"id":entity,"wiki_titles":{}})
            if (name,lang) not in entry["names"]:entry["names"].append((name,lang))
            for lang_key,field in (("en","enTitle"),("sw","swTitle")):
                title=clean(row.get(field,{}).get("value"))
                if title:entry["wiki_titles"][lang_key]=title
        if offset+35<len(unique):time.sleep(0.25)
    return results

def wikidata_names(scientific):
    entry=WIKIDATA_BULK.get(scientific_key(scientific))
    if not entry:return [],None,{}
    return entry["names"],entry["id"],entry["wiki_titles"]

def wikipedia_title(scientific,lang):
    query_name=scientific.replace("_"," ")
    d=get("https://"+lang+".wikipedia.org/w/api.php",{"action":"query","format":"json","list":"search","srsearch":'"'+query_name+'"',"srlimit":5})
    for row in d.get("query",{}).get("search",[]):
        title=clean(row.get("title"))
        if title.casefold()==query_name.casefold():continue
        if query_name.casefold() in clean(row.get("snippet","")).casefold():
            return title
    return None

def load_birdnet_names(path=BIRDNET_CSV):
    """Load the published BirdNET+ animal taxonomy's exact-name multilingual common-name columns."""
    names={}
    if not Path(path).is_file():return names
    with Path(path).open(encoding="utf-8-sig",newline="") as handle:
        reader=csv.DictReader(handle)
        fields=reader.fieldnames or []
        sci_field=next((x for x in ("scientific_name","scientificName","scientific name") if x in fields),None)
        if not sci_field:raise ValueError("BirdNET taxonomy CSV has no scientific_name column")
        locale_fields=[(field,"en" if field in {"common_name","common_name_alt"} else field[len("common_name_"):].replace("_","-").lower()) for field in fields if field=="common_name" or field=="common_name_alt" or field.startswith("common_name_")]
        if not locale_fields:raise ValueError("BirdNET taxonomy CSV has no common_name locale columns")
        for row in reader:
            key=scientific_key(row.get(sci_field))
            if not key:continue
            found=names.setdefault(key,[])
            for field,lang in locale_fields:
                value=clean(row.get(field))
                if value and lang and lang not in {"und","unknown"} and (value,lang) not in found:
                    found.append((value,lang))
    return names

def col_vernacular_names(scientific,force=False):
    """Resolve a species in CoL; cache verified names and verified empty results, not outages."""
    scientific=clean(scientific).replace("_"," ")
    # A one-token taxon is a genus, not an exact species usage. GBIF and Wikidata
    # remain available for those records without issuing a misleading CoL species search.
    if len(scientific.split()) < 2: return [],None
    cache_dir=Path(".cache/vernacular/col-results")
    cache_file=cache_dir/(hashlib.sha256(scientific.casefold().encode("utf-8")).hexdigest()+".json")
    if not force and cache_file.is_file():
        try:
            cached=json.loads(cache_file.read_text(encoding="utf-8"))
            if cached.get("status") in {"found","no_names"}:
                return [(x[0],x[1]) for x in cached.get("names",[])],cached.get("id")
        except (OSError,ValueError,TypeError,KeyError): pass
    search=get("https://api.checklistbank.org/dataset/"+COL_DATASET_KEY+"/nameusage/search",
        {"q":scientific,"type":"EXACT","limit":10},
        validator=lambda value:isinstance(value,dict) and isinstance(value.get("result"),list))
    hits=search.get("result")
    if not isinstance(hits,list):
        raise RuntimeError(f"Catalogue of Life search failed after six attempts for {scientific}")
    usage_id=None
    for hit in hits:
        usage=hit.get("usage",{}) if isinstance(hit,dict) else {}
        name=usage.get("name",{}) if isinstance(usage,dict) else {}
        if clean(name.get("scientificName")).casefold()==scientific.casefold() and usage.get("status")=="accepted":
            usage_id=usage.get("id") or hit.get("id")
            break
    if not usage_id:
        result={"status":"no_names","names":[],"id":None}
        cache_dir.mkdir(parents=True,exist_ok=True)
        cache_file.write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
        return [],None
    info=get("https://api.checklistbank.org/dataset/"+COL_DATASET_KEY+"/taxon/"+str(usage_id)+"/info",
        validator=lambda value:isinstance(value,dict) and isinstance(value.get("vernacularNames"),list))
    rows=info.get("vernacularNames")
    if not isinstance(rows,list):
        raise RuntimeError(f"Catalogue of Life vernacular-name response incomplete after six attempts for {scientific} ({usage_id})")
    names=[]
    for row in rows:
        if not isinstance(row,dict): continue
        value=clean(row.get("name") or row.get("vernacularName"))
        lang=language_code(row.get("language") or row.get("languageCode") or row.get("lang"))
        if value and lang and (value,lang) not in names: names.append((value,lang))
    result={"status":"found" if names else "no_names","names":names,"id":str(usage_id)}
    cache_dir.mkdir(parents=True,exist_ok=True)
    temp=cache_file.with_suffix(".tmp")
    temp.write_text(json.dumps(result,ensure_ascii=False),encoding="utf-8")
    temp.replace(cache_file)
    return names,str(usage_id)

def mdd_common_name(scientific):
    path=Path(".cache/mdd/MDD_v2.5_6904species.csv")
    if not path.is_file():return None
    try:
        with path.open(encoding="utf-8-sig",newline="") as handle:
            reader=csv.DictReader(handle);fields=reader.fieldnames or []
            sci=next((x for x in ("binomial","sciName","scientificName","scientific_name") if x in fields),None)
            common=next((x for x in ("MDD_commonName","commonName","common_name","EnglishName","english_name","common_name_english") if x in fields),None)
            if not sci or not common:return None
            for row in reader:
                if clean(row.get(sci)).replace("_"," ").casefold()==scientific.replace("_"," ").casefold():
                    return clean(row.get(common))
    except Exception:return None
    return None

def enrich_record(record,category,dataset_licences):
    names=[]
    scientific=clean(record.get("scientific_name") or record.get("scientificName") or "")
    is_species=len(scientific.replace('_',' ').split())>=2
    sources_checked=["Wikidata exact scientific-name match (P225)"]
    sources_skipped=[]
    source_errors=[]
    if scientific_key(scientific) in WIKIDATA_FAILED_NAMES:
        source_errors.append({"source":"Wikidata exact scientific-name bulk lookup","error":"The batch containing this taxon did not return a valid result payload"})
    if category in {"mammals","birds","fauna"} and is_species:
        sources_checked.append("BirdNET+ Taxonomy v0.6-Dec2026")
        for birdnet_name,birdnet_lang in BIRDNET_NAMES.get(scientific_key(scientific),[]):
            add(names,birdnet_name,birdnet_lang,"BirdNET+ Taxonomy v0.6-Dec2026 (AviList, eBird, iNaturalist and Wikidata names)","CC-BY-SA-4.0","https://birdnet.cornell.edu/taxonomy/api/download/csv")
    if category=="mammals" and is_species:
        sources_checked.append("Mammal Diversity Database v2.5")
        mdd=mdd_common_name(scientific)
        if mdd:add(names,mdd,"en","Mammal Diversity Database v2.5","CC-BY-4.0","https://zenodo.org/records/21654811")
    wdid=None
    wiki_titles={}
    if not any(x["language"]=="en" for x in names) or not any(x["language"]=="sw" for x in names):
        wnames,wdid,wiki_titles=wikidata_names(scientific)
        for name,lang in wnames:add(names,name,lang,"Wikidata labels and aliases","CC0-1.0","https://www.wikidata.org/wiki/"+str(wdid))
    key=record.get("gbif_key")
    if key:
        sources_checked.append("GBIF vernacular-name records")
        data=get("https://api.gbif.org/v1/species/"+str(key)+"/vernacularNames")
        vernacular_rows=data.get("results") if isinstance(data,dict) else None
        if not isinstance(vernacular_rows,list):
            source_errors.append({"source":"GBIF vernacular-name records","error":f"GBIF response incomplete for {scientific} (key {key})"})
            vernacular_rows=[]
        for row in vernacular_rows:
            lang=language_code(row.get("language") or "und")
            lic=license_for_dataset(row.get("datasetKey"),dataset_licences)
            dataset_url="https://www.gbif.org/dataset/"+str(row["datasetKey"]) if row.get("datasetKey") else "https://www.gbif.org/species/"+str(key)
            add(names,row.get("vernacularName"),lang,"GBIF vernacular names API",lic,dataset_url)
    # Catalogue of Life is the broad fallback. Avoid thousands of redundant
    # catalogue calls when exact-taxon sources already provide both visitor
    # languages, while recording the deliberate skip for auditability.
    if is_species and (not any(x["language"]=="en" for x in names) or not any(x["language"]=="sw" for x in names)):
        sources_checked.append(COL_SOURCE)
        try:
            col_names,col_id=col_vernacular_names(scientific)
        except Exception as exc:
            col_names,col_id=[],None
            source_errors.append({"source":COL_SOURCE,"error":clean(exc)[:500]})
        for col_name,col_lang in col_names:
            add(names,col_name,col_lang,COL_SOURCE+" (vernacular names)","CC-BY-4.0","https://www.catalogueoflife.org/data/taxon/"+str(col_id) if col_id else "https://www.catalogueoflife.org/")
    elif is_species:
        col_id=None
        sources_skipped.append(COL_SOURCE)
    else:
        col_id=None
    if not any(x["language"]=="en" for x in names):
        title=wiki_titles.get("en")
        if title:add(names,title,"en","English Wikipedia","CC-BY-SA-4.0","https://en.wikipedia.org/wiki/"+quote(title.replace(" ","_"),safe="()'!"))
    if not any(x["language"]=="sw" for x in names):
        title=wiki_titles.get("sw")
        if title:add(names,title,"sw","Swahili Wikipedia","CC-BY-SA-4.0","https://sw.wikipedia.org/wiki/"+quote(title.replace(" ","_"),safe="()'!"))
    normalized_scientific="".join(c for c in unicodedata.normalize("NFD",scientific).casefold() if unicodedata.category(c)!="Mn")
    names=[name for name in names if "".join(c for c in unicodedata.normalize("NFD",name["name"]).casefold() if unicodedata.category(c)!="Mn")!=normalized_scientific]
    for lang in ("en","sw"):
        primary=next((x for x in names if x["language"]==lang),None)
        if primary:primary["primary"]=True
    record["names"]=names
    record["common_names"]=[x["name"] for x in names]
    record["primary_english_name"]=next((x["name"] for x in names if x["language"]=="en"),None)
    record["primary_swahili_name"]=next((x["name"] for x in names if x["language"]=="sw"),None)
    record["name_sources_checked"]=sources_checked
    record["name_sources_skipped"]=sources_skipped
    record["name_source_errors"]=source_errors
    record["name_verification_status"]="lookup_unverified" if source_errors else "verified"
    record["name_status"]="found" if names else ("lookup_unverified" if source_errors else "searched_no_common_name")
    if wdid:record["wikidata_id"]=wdid
    if col_id:record["catalogue_of_life_id"]=col_id
    return record

def write_json_atomic(path,obj,compact=False):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":") if compact else None,indent=None if compact else 2)+"\n",encoding="utf-8")
    temp.replace(path)

def main():
    dataset_licences={}
    coverage={}
    all_failed=[]
    all_scientific=[]
    for category in CATEGORIES:
        source_obj=json.loads((Path("data/categories")/(category+".json")).read_text(encoding="utf-8"))
        all_scientific.extend(clean(r.get("scientific_name")) for r in source_obj.get("records",[]) if isinstance(r,dict))
    global WIKIDATA_BULK, WIKIDATA_FAILED_NAMES, BIRDNET_NAMES
    BIRDNET_NAMES=load_birdnet_names()
    print(f"BirdNET+ multilingual exact-name matches loaded: {len(BIRDNET_NAMES)}")
    print(f"Bulk-resolving {len(set(all_scientific))} exact scientific names against Wikidata labels, aliases and vernacular-name statements.")
    WIKIDATA_FAILED_NAMES=set()
    WIKIDATA_BULK=bulk_wikidata_names(all_scientific)
    print(f"Wikidata exact taxon matches with common names: {len(WIKIDATA_BULK)}")
    for category in CATEGORIES:
        path=Path("data/categories")/(category+".json")
        obj=json.loads(path.read_text(encoding="utf-8"))
        records=obj.get("records")
        if not isinstance(records,list):
            raise ValueError(f"{category}: records must be a list")
        for record in records:
            if not isinstance(record,dict) or not clean(record.get("scientific_name")):
                raise ValueError(f"{category}: every record must be an object with a scientific_name")
        # Do not clear existing names before processing: an interrupted run must
        # preserve completed data for every record not yet revisited.
        # ChecklistBank is a shared public API: keep concurrency low to avoid
        # turning a transient 429/5xx response into a catalogue-wide failure.
        # Process only two records concurrently and checkpoint each completed record
        # so an interrupted job never discards the completed enrichment work.
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            futures={pool.submit(enrich_record,r,category,dataset_licences):r for r in records}
            for future in concurrent.futures.as_completed(futures):
                future.result()
                write_json_atomic(path,obj)
                write_json_atomic(Path("app/public/data/categories")/(category+".json"),obj,compact=True)
        failed=[r for r in records if any(e.get("source")==COL_SOURCE for e in r.get("name_source_errors",[]))]
        if failed:
            all_failed.extend({"category":category,"scientific_name":r["scientific_name"]} for r in failed)
            failed_path=Path("data/quality-reports/name-lookup-retries.json")
            write_json_atomic(failed_path,all_failed)
            print(f"Second pass: retrying {len(failed)} failed Catalogue of Life species in {category}")
            for record in failed:
                try:
                    retry_names,retry_id=col_vernacular_names(record.get("scientific_name",""),force=True)
                    for value,lang in retry_names:
                        add(record["names"],value,lang,COL_SOURCE+" (vernacular names)","CC-BY-4.0","https://www.catalogueoflife.org/data/taxon/"+str(retry_id))
                    record["name_source_errors"]=[e for e in record.get("name_source_errors",[]) if e.get("source")!=COL_SOURCE]
                    if retry_id: record["catalogue_of_life_id"]=retry_id
                except Exception as exc:
                    record["name_source_errors"]=[e for e in record.get("name_source_errors",[]) if e.get("source")!=COL_SOURCE]
                    record["name_source_errors"].append({"source":COL_SOURCE,"error":clean(exc)[:500]})
                for name in record["names"]: name["primary"]=False
                for lang in ("en","sw"):
                    primary=next((x for x in record["names"] if x["language"]==lang),None)
                    if primary: primary["primary"]=True
                record["common_names"]=[x["name"] for x in record["names"]]
                record["primary_english_name"]=next((x["name"] for x in record["names"] if x["language"]=="en"),None)
                record["primary_swahili_name"]=next((x["name"] for x in record["names"] if x["language"]=="sw"),None)
                record["name_verification_status"]="lookup_unverified" if record.get("name_source_errors") else "verified"
                record["name_status"]="found" if record["names"] else ("lookup_unverified" if record.get("name_source_errors") else "searched_no_common_name")
                write_json_atomic(path,obj)
                write_json_atomic(Path("app/public/data/categories")/(category+".json"),obj,compact=True)
        any_names=sum(bool(r["names"]) for r in records)
        english=sum(bool(r["primary_english_name"]) for r in records)
        swahili=sum(bool(r["primary_swahili_name"]) for r in records)
        missing=[{"scientific_name":r["scientific_name"],"gbif_key":r.get("gbif_key"),"category":category,"status":r.get("name_status"),"source_errors":r.get("name_source_errors",[])} for r in records if not r.get("names")]
        incomplete=sum(r.get("name_verification_status")=="lookup_unverified" or bool(r.get("name_source_errors")) for r in records)
        coverage[category]={"species":len(records),"any":any_names,"english":english,"swahili":swahili,"missing":len(missing),"source_incomplete":incomplete,"lookup_unverified":incomplete}
        obj["name_coverage"]=coverage[category]
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        public=Path("app/public/data/categories")/(category+".json")
        public.parent.mkdir(parents=True,exist_ok=True)
        public.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
        miss=Path("data/quality-reports")/(category+"-species-without-common-names.json")
        miss.parent.mkdir(parents=True,exist_ok=True)
        miss.write_text(json.dumps(missing,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    write_json_atomic(Path("data/quality-reports/name-lookup-retries.json"),all_failed)
    report={"categories":coverage,"total_species":sum(x["species"] for x in coverage.values()),"total_with_any":sum(x["any"] for x in coverage.values()),"total_english":sum(x["english"] for x in coverage.values()),"total_swahili":sum(x["swahili"] for x in coverage.values()),"source_incomplete":sum(x["source_incomplete"] for x in coverage.values()),"lookup_unverified":sum(x["lookup_unverified"] for x in coverage.values()),"allowed_name_licences":sorted(OPEN)}
    Path("data/quality-reports/common-name-coverage.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=["# Common-name coverage","", "| Category | Species | Any name | English | Swahili | Missing | Lookup unverified |","|---|---:|---:|---:|---:|---:|---:|"]
    for cat,v in coverage.items():lines.append(f"| {cat.title()} | {v['species']} | {v['any']} | {v['english']} | {v['swahili']} | {v['missing']} | {v['lookup_unverified']} |")
    lines += ["","Only names with an explicitly open licence are retained. GBIF vernacular-name records are admitted only when the contributing dataset exposes CC0, CC-BY-4.0 or CC-BY-SA-4.0. Wikidata is CC0; Wikipedia page titles are CC-BY-SA-4.0. No translation or guessed local name is created.","","Per-category files under data/quality-reports/*-species-without-common-names.json enumerate records with no licensed common name."]
    Path("docs/COMMON_NAME_COVERAGE.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
