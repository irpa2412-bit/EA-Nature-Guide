#!/usr/bin/env python3
"""Bulk common-name enrichment. Source order is deterministic; lookup failures never block releases."""
from __future__ import annotations
import concurrent.futures, csv, hashlib, io, json, random, re, threading, time, unicodedata, zipfile
from pathlib import Path
import requests

CATEGORIES=("mammals","birds","fauna","flora")
OPEN={"CC0","CC0-1.0","CC-BY","CC-BY-4.0","CC-BY-SA","CC-BY-SA-4.0"}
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
    for attempt in range(4):
        try:
            r=LOCAL.session.get(url,params=params,timeout=(8,30))
            if r.status_code in (408,425,429) or r.status_code>=500: raise requests.HTTPError(response=r)
            r.raise_for_status(); data=r.json()
            path.parent.mkdir(parents=True,exist_ok=True)
            tmp=path.with_suffix(".tmp");tmp.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8");tmp.replace(path)
            return data
        except (requests.RequestException,ValueError) as exc:
            if attempt==3:
                print("WARNING lookup failed:",full,clean(exc)[:180]);return {}
            retry=getattr(getattr(exc,"response",None),"headers",{}).get("Retry-After","")
            try: wait=float(retry)
            except (TypeError,ValueError): wait=min(12,2**attempt)+random.random()
            time.sleep(wait)
    return {}

def add(out,name,language,source,url,descriptive=False,licence=None):
    name=clean(name);language=lang(language)
    if not name or not re.fullmatch(r"[a-z]{2,3}",language or "") or licence not in OPEN or not str(url or "").startswith("https://"):return
    normalized="".join(c for c in unicodedata.normalize("NFD",name).casefold() if unicodedata.category(c)!="Mn")
    if any(x.get("language")==language for x in out):return
    out.append({"name":name,"language":language,"source":source,"source_url":url,"licence":licence,"primary":False,"descriptive":bool(descriptive)})

def mdd_index():
    """Read MDD v2.5's curated English common name."""
    path=Path(".cache/mdd/MDD_v2.5_6904species.csv")
    result={}
    if path.exists():
        with path.open(encoding="utf-8-sig",newline="") as handle:
            for row in csv.DictReader(handle):
                sci=next((row.get(k) for k in ("binomial","sciName","scientificName","scientific_name") if row.get(k)),None)
                name=next((row.get(k) for k in ("mainCommonName","main_common_name","MDD_mainCommonName") if clean(row.get(k))),None)
                if sci and clean(name):result[key(sci)]=clean(name)
    return result

def ioc_index():
    """Read IOC World Bird List v15.2 from its GBIF-hosted Darwin Core archive."""
    result={}
    url="https://hosted-datasets.gbif.org/datasets/ioc.zip"
    path=CACHE/"ioc-world-bird-list.zip"
    if not path.exists():
        if not hasattr(LOCAL,"session"):LOCAL.session=requests.Session()
        for attempt in range(4):
            try:
                response=LOCAL.session.get(url,timeout=(8,30))
                if response.status_code in (408,425,429) or response.status_code>=500:raise requests.HTTPError(response=response)
                response.raise_for_status()
                temp=path.with_suffix(".part");temp.write_bytes(response.content);temp.replace(path)
                break
            except requests.RequestException as exc:
                if attempt==3:print("WARNING IOC archive unavailable:",clean(exc));return result
                time.sleep(min(12,2**attempt)+random.random())
    try:
        with zipfile.ZipFile(path) as archive:
            members={}
            for member in archive.namelist():
                if not member.lower().endswith((".txt",".csv")):continue
                try:
                    raw=archive.read(member).decode("utf-8-sig")
                    delimiter="\t" if member.lower().endswith(".txt") else ","
                    members[member]=list(csv.DictReader(io.StringIO(raw),delimiter=delimiter))
                except Exception:continue
            taxon_names={}
            for rows in members.values():
                for row in rows:
                    taxon_id=clean(row.get("taxonID") or row.get("taxonId"))
                    scientific=clean(row.get("scientificName") or row.get("scientific_name"))
                    if taxon_id and scientific:taxon_names[taxon_id]=scientific
            for rows in members.values():
                for row in rows:
                    name=clean(row.get("vernacularName") or row.get("englishName") or row.get("English name"))
                    if not name:continue
                    scientific=clean(row.get("scientificName") or row.get("scientific_name"))
                    if not scientific:scientific=taxon_names.get(clean(row.get("taxonID") or row.get("taxonId")),"")
                    language=lang(row.get("language") or row.get("languageCode") or "en")
                    if scientific and language=="en":result.setdefault(key(scientific),name)
    except (OSError,zipfile.BadZipFile) as exc:
        print("WARNING IOC archive unreadable:",clean(exc))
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

def inat_names(scientific,languages=("en","sw")):
    requested=[language for language in ("en","sw") if language in languages]
    if not requested:return []
    locale=requested[0]
    data=cached_json("https://api.inaturalist.org/v1/taxa/autocomplete",{"q":scientific,"locale":locale,"per_page":10})
    taxa=data.get("results",[]) if isinstance(data,dict) else []
    taxon=next((row for row in taxa if key(row.get("name"))==key(scientific)),None)
    if not taxon:return []
    result=[]
    english=clean(taxon.get("preferred_common_name"))
    if "en" in requested and english:result.append((english,"en","https://www.inaturalist.org/taxa/"+str(taxon["id"])))
    if "sw" in requested:
        detail=cached_json("https://api.inaturalist.org/v1/taxa/"+str(taxon["id"]),{"locale":"sw"})
        row=detail.get("results",[{}])[0] if isinstance(detail,dict) and detail.get("results") else detail
        name=clean(row.get("preferred_common_name")) if isinstance(row,dict) else ""
        if name:result.append((name,"sw","https://www.inaturalist.org/taxa/"+str(taxon["id"])))
    return result


def genus_label(record,genus_cache):
    """Find a genus common name and retain its actual language and source."""
    genus=clean(record.get("genus")) or clean(record.get("scientific_name","").replace("_"," ").split(" ")[0])
    if not genus:return None
    if genus not in genus_cache:
        result=(None,None,None,None)
        match=cached_json("https://api.gbif.org/v1/species/match",{"name":genus,"rank":"GENUS","strict":True})
        genus_key=match.get("usageKey") or match.get("acceptedUsageKey")
        if genus_key:
            rows=gbif_rows(genus_key)
            for language in ("en","sw"):
                row=next((x for x in rows if lang(x.get("language"))==language and clean(x.get("vernacularName"))),None)
                if row:
                    result=(clean(row.get("vernacularName")),language,"GBIF genus vernacular names API","https://www.gbif.org/species/"+str(genus_key))
                    break
        if not result[0]:
            query=f'SELECT ?label ?lang ?taxon WHERE {{ ?taxon wdt:P225 {json.dumps(genus)} . ?taxon (rdfs:label|skos:altLabel|wdt:P1843) ?label . BIND(LANG(?label) AS ?lang) FILTER(?lang IN ("en","sw")) }} LIMIT 20'
            wd=cached_json("https://query.wikidata.org/sparql",{"query":query,"format":"json"})
            rows=wd.get("results",{}).get("bindings",[]) if isinstance(wd,dict) else []
            for language in ("en","sw"):
                row=next((x for x in rows if lang(x.get("lang",{}).get("value"))==language and clean(x.get("label",{}).get("value"))),None)
                if row:
                    qid=row.get("taxon",{}).get("value","").rsplit("/",1)[-1]
                    result=(clean(row["label"]["value"]),language,"Wikidata genus label or alias","https://www.wikidata.org/wiki/"+qid)
                    break
        if not result[0]:
            for name,language,url in inat_names(genus):
                result=(name,language,"iNaturalist genus taxa API",url)
                break
        genus_cache[genus]=result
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

def missing_languages(names):
    return [language for language in ("en","sw") if not any(row.get("language")==language for row in names)]

def finalize_record(record,category):
    names=record.setdefault("names",[])
    names[:]=[row for row in names if isinstance(row,dict) and clean(row.get("name")) and lang(row.get("language")) in ("en","sw") and clean(row.get("source")) and str(row.get("source_url") or "").startswith("https://") and row.get("licence") in OPEN and row.get("manual") is not True]
    for row in names:row["primary"]=False
    for language in ("en","sw"):
        row=next((x for x in names if x.get("language")==language),None)
        if row:row["primary"]=True
    record["common_names"]=[row["name"] for row in names]
    record["primary_english_name"]=next((row["name"] for row in names if row["language"]=="en"),None)
    record["primary_swahili_name"]=next((row["name"] for row in names if row["language"]=="sw"),None)
    record["name_status"]="found" if names else "no_name"
    record["name_verification_status"]="not_applicable"
    record["name_sources_checked"]=list(dict.fromkeys(row.get("source") for row in names if row.get("source")))
    record.pop("name_source_errors",None)
    return record

def gbif_vernacular_provenance(row,gbif_key):
    source_key=row.get("sourceTaxonKey") or gbif_key
    usage=cached_json("https://api.gbif.org/v1/species/"+str(source_key)) if source_key else {}
    dataset_key=usage.get("datasetKey")
    dataset=cached_json("https://api.gbif.org/v1/dataset/"+str(dataset_key)) if dataset_key else {}
    raw=clean(dataset.get("license"))
    licence="CC0" if raw in ("CC0_1_0","CC0") or "publicdomain/zero/1.0" in raw.lower() else ("CC-BY-4.0" if raw in ("CC_BY_4_0","CC-BY-4.0") or "/licenses/by/4.0" in raw.lower() else None)
    if not licence:return None
    source=clean(row.get("source")) or "GBIF Backbone Taxonomy vernacular name"
    url="https://www.gbif.org/dataset/"+str(dataset_key) if dataset_key else "https://www.gbif.org/dataset/d7dddbf4-2cf0-4f39-9b2a-bb099caae36c"
    return source+" (via GBIF vernacular names API)",url,licence

def apply_gbif(names,rows,gbif_key):
    for language in ("en","sw"):
        if any(row.get("language")==language for row in names):continue
        found=next((row for row in rows if lang(row.get("language"))==language and clean(row.get("vernacularName"))),None)
        if found:
            provenance=gbif_vernacular_provenance(found,gbif_key)
            if provenance:add(names,found.get("vernacularName"),language,provenance[0],provenance[1],licence=provenance[2])

CHECKPOINT_COUNT={}
def checkpoint(category,obj,force=False):
    CHECKPOINT_COUNT[category]=CHECKPOINT_COUNT.get(category,0)+1
    if force or CHECKPOINT_COUNT[category]%25==0:
        write(Path(".cache/vernacular/progress")/(category+".json"),obj,True)
        write(Path("data/categories")/(category+".json"),obj)
        write(Path("app/public/data/categories")/(category+".json"),obj,True)

def add_fallback(record,category,genus_cache):
    names=record.setdefault("names",[])
    if names:return
    scientific=clean(record.get("scientific_name")).replace("_"," ")
    if len(scientific.split())>=2:
        genus,result=genus_label(record,genus_cache)
        genus_name,language,source,url=result
        if genus_name:add(names,f"{genus_name} ({scientific})",language,source,url,True)
    if not names:
        add(names,group_label(record,category),"en","Descriptive group label from taxonomic family/order","https://www.gbif.org/",True)
    finalize_record(record,category)

def write(path,obj,compact=False):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":") if compact else None,indent=None if compact else 2)+"\n",encoding="utf-8")
    tmp.replace(path)

def load_manual_overrides():
    """Load stable, human-authored English names after catalogue regeneration."""
    path=Path("data/common-name-overrides.json")
    if not path.is_file():
        return {}
    try:
        payload=json.loads(path.read_text(encoding="utf-8"))
        names=payload.get("names",{})
        return names if isinstance(names,dict) else {}
    except (OSError,ValueError,TypeError):
        return {}

def _main():
    global IOC
    mdd=mdd_index()
    IOC=ioc_index()
    all_data={}
    records_by_category={}
    manual_overrides=load_manual_overrides()
    for category in CATEGORIES:
        path=Path("data/categories")/(category+".json")
        obj=json.loads(path.read_text(encoding="utf-8"))
        progress_path=Path(".cache/vernacular/progress")/(category+".json")
        restored=False
        if progress_path.is_file():
            try:
                progress=json.loads(progress_path.read_text(encoding="utf-8"))
                old={(key(row.get("scientific_name")),str(row.get("gbif_key") or "")):row for row in progress.get("records",[]) if isinstance(row,dict)}
                current={(key(row.get("scientific_name")),str(row.get("gbif_key") or "")) for row in obj.get("records",[]) if isinstance(row,dict)}
                if current and current==set(old):
                    restored=True
                    for row in obj.get("records",[]):
                        saved=old.get((key(row.get("scientific_name")),str(row.get("gbif_key") or "")))
                        if saved is not None and isinstance(saved.get("names"),list):row["names"]=saved["names"]
            except (OSError,ValueError,TypeError):
                pass
        all_data[category]=obj
        records_by_category[category]=[row for row in obj.get("records",[]) if isinstance(row,dict)]
        for record in records_by_category[category]:
            if not restored:record["names"]=[]
            if not isinstance(record.get("names"),list):record["names"]=[]
            if category=="mammals" and mdd.get(key(record.get("scientific_name"))):
                add(record["names"],mdd[key(record.get("scientific_name"))],"en","Mammal Diversity Database v2.5","https://zenodo.org/records/21654811",licence="CC-BY-4.0")
            if category=="birds" and IOC.get(key(record.get("scientific_name"))):
                add(record["names"],IOC[key(record.get("scientific_name"))],"en","IOC World Bird List v15.2","https://www.worldbirdnames.org/new/",licence="CC-BY-4.0")
            finalize_record(record,category)
        checkpoint(category,obj)

    total=sum(len(rows) for rows in records_by_category.values())
    cached=sum(1 for rows in records_by_category.values() for row in rows if not missing_languages(row.get('names',[])))
    print(f'[common-name] {total} total, {cached} cached, {total-cached} to fetch',flush=True)

    # 1. GBIF: retrieve names only for languages not already filled by MDD or IOC.
    for category in CATEGORIES:
        obj=all_data[category]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures={pool.submit(gbif_rows,record.get("gbif_key")):record for record in records_by_category[category] if record.get("gbif_key") and missing_languages(record.get("names",[]))}
            for future in concurrent.futures.as_completed(futures):
                record=futures[future]
                try:rows=future.result()
                except Exception:rows=[]
                apply_gbif(record["names"],rows,record.get("gbif_key"))
                finalize_record(record,category)
                checkpoint(category,obj)
        checkpoint(category,obj,True)

    # 2. Wikidata: bulk SPARQL only for species still missing English or Swahili.
    unresolved=[record for category in CATEGORIES for record in records_by_category[category] if missing_languages(record.get("names",[]))]
    wikidata=wikidata_bulk(unresolved)
    for category in CATEGORIES:
        obj=all_data[category]
        for record in records_by_category[category]:
            for name,language,url in wikidata.get(key(record.get("scientific_name")),[]):
                if language in missing_languages(record["names"]):
                    add(record["names"],name,language,"Wikidata labels and aliases",url,licence="CC0")
            finalize_record(record,category)
            checkpoint(category,obj)
        checkpoint(category,obj,True)

    # 3. iNaturalist: call only when GBIF and Wikidata have no name for a language.
    for category in CATEGORIES:
        obj=all_data[category]
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            futures={pool.submit(inat_names,clean(record.get("scientific_name")),tuple(missing_languages(record.get("names",[])))):record for record in records_by_category[category] if missing_languages(record.get("names",[])) and clean(record.get("scientific_name"))}
            for future in concurrent.futures.as_completed(futures):
                record=futures[future]
                try:rows=future.result()
                except Exception:rows=[]
                for name,language,url in rows:
                    if language in missing_languages(record["names"]):
                        add(record["names"],name,language,"iNaturalist taxa API",url)
                finalize_record(record,category)
                checkpoint(category,obj)
        checkpoint(category,obj,True)

    coverage={}
    for category in CATEGORIES:
        obj=all_data[category];records=records_by_category[category]
        for record in records:finalize_record(record,category)
        real=sum(any(not name.get("descriptive") for name in record.get("names",[])) for record in records)
        descriptive=sum(any(name.get("descriptive") for name in record.get("names",[])) for record in records)
        missing=sum(not record.get("names") for record in records)
        english=sum(bool(record.get("primary_english_name")) for record in records)
        swahili=sum(bool(record.get("primary_swahili_name")) for record in records)
        coverage[category]={"species":len(records),"real_common_name":real,"descriptive":descriptive,"no_name":missing,"english":english,"swahili":swahili}
        obj["name_coverage"]=coverage[category]
        checkpoint(category,obj)
        ledger=[{"scientific_name":record.get("scientific_name"),"gbif_key":record.get("gbif_key"),"category":category} for record in records if not record.get("names")]
        write(Path("data/quality-reports")/(category+"-species-without-common-names.json"),ledger)
    report={"categories":coverage,"total_species":sum(x["species"] for x in coverage.values()),"total_real_common_names":sum(x["real_common_name"] for x in coverage.values()),"total_descriptive":sum(x["descriptive"] for x in coverage.values()),"total_no_name":sum(x["no_name"] for x in coverage.values())}
    write(Path("data/quality-reports/common-name-coverage.json"),report)
    lines=["STATUS: COMPLETE","","# Common-name coverage","","| Category | Species | Real common name | Descriptive | No name |","|---|---:|---:|---:|---:|"]
    for cat,row in coverage.items():lines.append(f"| {cat.title()} | {row['species']} | {row['real_common_name']} | {row['descriptive']} | {row['no_name']} |")
    Path("docs/COMMON_NAME_COVERAGE.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

def _write_coverage(partial=False):
    total=processed=0
    rows_by_category={}
    for category in CATEGORIES:
        path=Path("data/categories")/(category+".json")
        try: rows=json.loads(path.read_text(encoding="utf-8")).get("records",[]) if path.exists() else []
        except (OSError,ValueError): rows=[]
        rows_by_category[category]=rows
        total += len(rows)
        processed += sum(1 for row in rows if isinstance(row,dict) and row.get("names"))
    first=(f"STATUS: PARTIAL (budget reached), {processed} of {total} species processed" if partial else "STATUS: COMPLETE")
    lines=[first,"","# Common-name coverage","","| Category | Species | With names |","|---|---:|---:|"]
    for category,rows in rows_by_category.items():
        lines.append(f"| {category.title()} | {len(rows)} | {sum(1 for row in rows if isinstance(row,dict) and row.get('names'))} |")
    path=Path("docs/COMMON_NAME_COVERAGE.md");path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("\n".join(lines)+"\n",encoding="utf-8")

def main():
    try:
        _main()
    except KeyboardInterrupt:
        _write_coverage(True)
        print("Common-name enrichment interrupted; partial coverage document written.",flush=True)
        raise SystemExit(130)
    _write_coverage(False)

if __name__=="__main__":main()
