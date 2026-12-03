#!/usr/bin/env python3
"""Enrich visitor catalogues with licensed English, Kiswahili and regional names; retain explicit no-name ledgers."""
from __future__ import annotations
import concurrent.futures, csv, json, re, threading, time, unicodedata
from pathlib import Path
from urllib.parse import quote
import requests

CATEGORIES=("mammals","birds","fauna","flora")
OPEN={"CC0","CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0"}
EA_LANG={"sw","ki","luo","mas","mer","kln","rw","rn","lg","ny","nyk","kam","guz","luy","teo","ach","cgg","nyn","so","am","om","ti","aa"}
LOCAL=threading.local()
def get(url,params=None):
    if not hasattr(LOCAL,"session"):
        LOCAL.session=requests.Session()
        LOCAL.session.headers.update({"User-Agent":"EA-Nature-Guide/1.0 (open biodiversity catalogue; https://github.com/irpa2412-bit/EA-Nature-Guide)"})
    for attempt in range(5):
        try:
            r=LOCAL.session.get(url,params=params,timeout=(10,30))
        except requests.RequestException:
            if attempt==4:return {}
            time.sleep(min(20,2**attempt));continue
        if r.status_code in (429,500,502,503,504):
            if attempt==4:return {}
            time.sleep(min(20,2**attempt));continue
        if r.status_code>=400:return {}
        try:return r.json()
        except ValueError:return {}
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
    if not name or not lang or lang in {"und","unknown"} or lang not in ({"en","sw"}|EA_LANG) or licence not in OPEN or not source_url.startswith("https://"):return
    key=("".join(c for c in unicodedata.normalize("NFD",name).casefold() if unicodedata.category(c)!="Mn"),lang)
    existing={("".join(c for c in unicodedata.normalize("NFD",x["name"]).casefold() if unicodedata.category(c)!="Mn"),x["language"]) for x in out if isinstance(x,dict) and x.get("name") and x.get("language")}
    if key not in existing:
        out.append({"name":name,"language":lang,"source":source,"source_url":source_url,"licence":licence,"primary":False})

def wikidata_names(scientific):
    query_name=scientific.replace("_"," ")
    d=get("https://www.wikidata.org/w/api.php",{"action":"wbsearchentities","search":query_name,"language":"en","format":"json","limit":5})
    for hit in d.get("search",[]):
        if clean(hit.get("label")).casefold()!=query_name.casefold():continue
        entity=get("https://www.wikidata.org/w/api.php",{"action":"wbgetentities","ids":hit["id"],"props":"labels|aliases|sitelinks","languages":"en|sw","format":"json"}).get("entities",{}).get(hit["id"],{})
        names=[]
        for lang in ("en","sw"):
            label=entity.get("labels",{}).get(lang,{}).get("value")
            if label:names.append((label,lang))
            for alias in entity.get("aliases",{}).get(lang,[]):
                names.append((alias.get("value"),lang))
        wiki_titles={lang:entity.get("sitelinks",{}).get(key,{}).get("title") for lang,key in (("en","enwiki"),("sw","swwiki"))}
        return names,hit["id"],wiki_titles
    return [],None,{}

def wikipedia_title(scientific,lang):
    query_name=scientific.replace("_"," ")
    d=get("https://"+lang+".wikipedia.org/w/api.php",{"action":"query","format":"json","list":"search","srsearch":'"'+query_name+'"',"srlimit":5})
    for row in d.get("query",{}).get("search",[]):
        title=clean(row.get("title"))
        if title.casefold()==query_name.casefold():continue
        if query_name.casefold() in clean(row.get("snippet","")).casefold():
            return title
    return None

def mdd_common_name(scientific, csv_path=None):
    # MDD v2.5 uses the exact camelCase field "mainCommonName".
    # This is the curated primary vernacular name, documented by MDD as
    # following the Handbook of the Mammals of the World conventions.
    path=Path(csv_path) if csv_path else Path(".cache/mdd/MDD_v2.5_6904species.csv")
    if not path.is_file():return None
    try:
        with path.open(encoding="utf-8-sig",newline="") as handle:
            reader=csv.DictReader(handle);fields=reader.fieldnames or []
            sci=next((x for x in ("sciName","sci_name","binomial","scientificName","scientific_name") if x in fields),None)
            common=next((x for x in ("mainCommonName","main_common_name","MDD_commonName","commonName","common_name","EnglishName","english_name","common_name_english") if x in fields),None)
            if not sci or not common:return None
            for row in reader:
                if clean(row.get(sci)).replace("_"," ").casefold()==scientific.replace("_"," ").casefold():
                    value=clean(row.get(common))
                    return value or None
    except Exception:return None
    return None

def enrich_record(record,category,dataset_licences):
    names=[]
    scientific=clean(record.get("scientific_name") or record.get("scientificName") or "")
    if category=="mammals":
        mdd=mdd_common_name(scientific)
        if mdd:add(names,mdd,"en","Mammal Diversity Database v2.5","CC-BY-4.0","https://zenodo.org/records/21654811")
    key=record.get("gbif_key")
    if key:
        data=get("https://api.gbif.org/v1/species/"+str(key)+"/vernacularNames")
        for row in data.get("results",[]):
            lang=language_code(row.get("language") or "und")
            lic=license_for_dataset(row.get("datasetKey"),dataset_licences)
            if lic and row.get("datasetKey"):add(names,row.get("vernacularName"),lang,"GBIF vernacular names API",lic,"https://www.gbif.org/dataset/"+str(row["datasetKey"]))
    wdid=None
    wiki_titles={}
    if not any(x["language"]=="en" for x in names) or not any(x["language"]=="sw" for x in names):
        wnames,wdid,wiki_titles=wikidata_names(scientific)
        for name,lang in wnames:add(names,name,lang,"Wikidata labels and aliases","CC0-1.0","https://www.wikidata.org/wiki/"+str(wdid))
    if not any(x["language"]=="en" for x in names):
        title=wiki_titles.get("en") or wikipedia_title(scientific,"en")
        if title:add(names,title,"en","English Wikipedia","CC-BY-SA-4.0","https://en.wikipedia.org/wiki/"+quote(title.replace(" ","_"),safe="()'!"))
    if not any(x["language"]=="sw" for x in names):
        title=wiki_titles.get("sw") or wikipedia_title(scientific,"sw")
        if title:add(names,title,"sw","Swahili Wikipedia","CC-BY-SA-4.0","https://sw.wikipedia.org/wiki/"+quote(title.replace(" ","_"),safe="()'!"))
    scientific_key="".join(c for c in unicodedata.normalize("NFD",scientific).casefold() if unicodedata.category(c)!="Mn")
    names=[name for name in names if "".join(c for c in unicodedata.normalize("NFD",name["name"]).casefold() if unicodedata.category(c)!="Mn")!=scientific_key]
    for lang in ("en","sw"):
        primary=next((x for x in names if x["language"]==lang),None)
        if primary:primary["primary"]=True
    record["names"]=names
    record["common_names"]=[x["name"] for x in names]
    record["primary_english_name"]=next((x["name"] for x in names if x["language"]=="en"),None)
    record["primary_swahili_name"]=next((x["name"] for x in names if x["language"]=="sw"),None)
    record["name_status"]="found" if names else "no common name found"
    if wdid:record["wikidata_id"]=wdid
    return record

def main():
    dataset_licences={}
    coverage={}
    for category in CATEGORIES:
        path=Path("data/categories")/(category+".json")
        obj=json.loads(path.read_text(encoding="utf-8"))
        records=obj.get("records")
        if not isinstance(records,list):
            raise ValueError(f"{category}: records must be a list")
        for record in records:
            if not isinstance(record,dict) or not clean(record.get("scientific_name")):
                raise ValueError(f"{category}: every record must be an object with a scientific_name")
            record["names"]=[]
            record["common_names"]=[]
            record["primary_english_name"]=None
            record["primary_swahili_name"]=None
            record["name_status"]="no common name found"
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(lambda r:enrich_record(r,category,dataset_licences),records))
        any_names=sum(bool(r["names"]) for r in records)
        english=sum(bool(r["primary_english_name"]) for r in records)
        swahili=sum(bool(r["primary_swahili_name"]) for r in records)
        missing=[{"scientific_name":r["scientific_name"],"gbif_key":r.get("gbif_key"),"category":category,"status":"no common name found"} for r in records if not r.get("names")]
        coverage[category]={"species":len(records),"any":any_names,"english":english,"swahili":swahili,"missing":len(missing)}
        obj["name_coverage"]=coverage[category]
        path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        public=Path("app/public/data/categories")/(category+".json")
        public.parent.mkdir(parents=True,exist_ok=True)
        public.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
        miss=Path("data/quality-reports")/(category+"-species-without-common-names.json")
        miss.parent.mkdir(parents=True,exist_ok=True)
        miss.write_text(json.dumps(missing,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    report={"categories":coverage,"total_species":sum(x["species"] for x in coverage.values()),"total_with_any":sum(x["any"] for x in coverage.values()),"total_english":sum(x["english"] for x in coverage.values()),"total_swahili":sum(x["swahili"] for x in coverage.values()),"allowed_name_licences":sorted(OPEN)}
    Path("data/quality-reports/common-name-coverage.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines=["# Common-name coverage","", "| Category | Species | Any name | English | Swahili | Missing |","|---|---:|---:|---:|---:|---:|"]
    for cat,v in coverage.items():lines.append(f"| {cat.title()} | {v['species']} | {v['any']} | {v['english']} | {v['swahili']} | {v['missing']} |")
    lines += ["","Only names with an explicitly open licence are retained. GBIF vernacular-name records are admitted only when the contributing dataset exposes CC0, CC-BY-4.0 or CC-BY-SA-4.0. Wikidata is CC0; Wikipedia page titles are CC-BY-SA-4.0. No translation or guessed local name is created.","","Per-category files under data/quality-reports/*-species-without-common-names.json enumerate records with no licensed common name."]
    Path("docs/COMMON_NAME_COVERAGE.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
