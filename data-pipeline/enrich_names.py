#!/usr/bin/env python3
"""Enrich species with sourced, openly licensed common names and publish coverage gaps."""
from __future__ import annotations
import concurrent.futures, csv, json, re, time, unicodedata
from pathlib import Path
import requests

ROOT=Path(__file__).resolve().parents[1]
CATEGORIES=("mammals","birds","fauna","flora")
OPEN={"CC0","CC0-1.0","CC-BY-4.0","CC-BY-SA-4.0"}
EA_LANG={"sw","ki","luo","mas","mer","kln","rw","rn","lg","ny","nyk","kam","guz","luy","teo","ach","cgg","nyn","so","am","om","ti","aa"}
S=requests.Session()
S.headers.update({"User-Agent":"EA-Nature-Guide/1.0 (open biodiversity catalogue; https://github.com/irpa2412-bit/EA-Nature-Guide)"})
def get(url,params=None):
    for attempt in range(5):
        try:
            r=S.get(url,params=params,timeout=30)
            if r.status_code in (429,500,502,503,504):
                time.sleep(min(20,2**attempt)); continue
            r.raise_for_status(); return r.json()
        except Exception:
            if attempt==4:return {}
            time.sleep(min(20,2**attempt))
    return {}
def clean(v):
    return re.sub(r"\s+"," ",str(v or "")).strip()
def license_for_dataset(key,cache):
    if not key:return None
    if key not in cache:
        d=get("https://api.gbif.org/v1/dataset/"+str(key))
        cache[key]=d.get("license") if d else None
    raw=str(cache[key] or "").upper().replace("_","-")
    if "CC0" in raw or "PUBLICDOMAIN/ZERO" in raw:return "CC0-1.0"
    if "CC-BY-SA-4.0" in raw or "LICENSES/BY-SA/4.0" in raw:return "CC-BY-SA-4.0"
    if "CC-BY-4.0" in raw or "LICENSES/BY/4.0" in raw:return "CC-BY-4.0"
    return None
def language_code(value):
    code=clean(value).lower()
    return {"eng":"en","swa":"sw","kin":"rw","run":"rn","lug":"lg","som":"so","amh":"am","orm":"om","tir":"ti"}.get(code,code)
def add(out,name,lang,source,licence):
    name=clean(name);lang=language_code(lang)
    if not name or not lang or lang in {"und","unknown"} or lang not in ({"en","sw"}|EA_LANG) or licence not in OPEN:return
    key=(name.casefold(),lang)
    if key not in {(x["name"].casefold(),x["language"]) for x in out}:
        out.append({"name":name,"language":lang,"source":source,"licence":licence,"primary":False})
def wikidata_names(scientific):
    # Search result is only a candidate; the exact scientific-name label must match.
    d=get("https://www.wikidata.org/w/api.php",{"action":"wbsearchentities","search":scientific,"language":"en","format":"json","limit":5})
    for hit in d.get("search",[]):
        if clean(hit.get("label")).casefold()!=scientific.casefold():continue
        entity=get("https://www.wikidata.org/w/api.php",{"action":"wbgetentities","ids":hit["id"],"props":"labels|aliases","languages":"en|sw","format":"json"}).get("entities",{}).get(hit["id"],{})
        names=[]
        for lang in ("en","sw"):
            label=entity.get("labels",{}).get(lang,{}).get("value")
            if label:names.append((label,lang))
            for alias in entity.get("aliases",{}).get(lang,[]):
                names.append((alias.get("value"),lang))
        return names,hit["id"]
    return [],None
def wikipedia_title(scientific,lang):
    d=get("https://"+lang+".wikipedia.org/w/api.php",{"action":"query","format":"json","list":"search","srsearch":'"'+scientific+'"',"srlimit":5})
    for row in d.get("query",{}).get("search",[]):
        title=clean(row.get("title"))
        if title.casefold()==scientific.casefold():continue
        # Exact scientific name must occur in the result's page title/redirect evidence.
        if scientific.casefold().replace("_"," ") in clean(row.get("snippet","")).casefold():
            return title
    return None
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
    scientific=clean(record.get("scientific_name",""))
    if category=="mammals":
        mdd=mdd_common_name(scientific)
        if mdd:add(names,mdd,"en","Mammal Diversity Database v2.5 (CC-BY-4.0)","CC-BY-4.0")
    # MDD is the authoritative mammal taxonomy source. It does not provide a
    # common-name field in the currently ingested v2.5 table, so no name is inferred.
    key=record.get("gbif_key")
    if key:
        data=get("https://api.gbif.org/v1/species/"+str(key)+"/vernacularNames")
        for row in data.get("results",[]):
            lang=language_code(row.get("language") or "und")
            dataset=row.get("sourceTaxonKey") or row.get("datasetKey") or row.get("source")
            lic=license_for_dataset(row.get("datasetKey") or row.get("sourceTaxonKey"),dataset_licences)
            if not lic and row.get("source") and "gbif.org" in str(row.get("source")):lic=None
            if lic:add(names,row.get("vernacularName"),lang,"GBIF vernacular names API",lic)
    wdid=None
    if not any(x["language"]=="en" for x in names) or not any(x["language"]=="sw" for x in names):
        wnames,wdid=wikidata_names(scientific)
        for name,lang in wnames:add(names,name,lang,"Wikidata labels/aliases (CC0-1.0)","CC0-1.0")
    if not any(x["language"]=="en" for x in names):
        title=wikipedia_title(scientific,"en")
        if title:add(names,title,"en","English Wikipedia page title (CC-BY-SA-4.0)","CC-BY-SA-4.0")
    if not any(x["language"]=="sw" for x in names):
        title=wikipedia_title(scientific,"sw")
        if title:add(names,title,"sw","Swahili Wikipedia page title (CC-BY-SA-4.0)","CC-BY-SA-4.0")
    # Stable primary selection: first sourced name per language; no generated translations.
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
        records=obj["records"]
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda r:enrich_record(r,category,dataset_licences),records))
        any_names=sum(bool(r["names"]) for r in records)
        english=sum(bool(r["primary_english_name"]) for r in records)
        swahili=sum(bool(r["primary_swahili_name"]) for r in records)
        missing=[{"scientific_name":r["scientific_name"],"gbif_key":r.get("gbif_key"),"category":category,"status":"no common name found"} for r in records if not r["names"]]
        coverage[category]={"species":len(records),"any":any_names,"english":english,"swahili":swahili,"missing":len(missing)}
        obj["name_coverage"]=coverage[category]
        text=json.dumps(obj,ensure_ascii=False,indent=2)+"
"
        path.write_text(text,encoding="utf-8")
        public=Path("app/public/data/categories")/(category+".json")
        public.parent.mkdir(parents=True,exist_ok=True)
        public.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"
",encoding="utf-8")
        miss=Path("data/quality-reports")/(category+"-species-without-common-names.json")
        miss.parent.mkdir(parents=True,exist_ok=True)
        miss.write_text(json.dumps(missing,ensure_ascii=False,indent=2)+"
",encoding="utf-8")
    report={"categories":coverage,"total_species":sum(x["species"] for x in coverage.values()),"total_with_any":sum(x["any"] for x in coverage.values()),"total_english":sum(x["english"] for x in coverage.values()),"total_swahili":sum(x["swahili"] for x in coverage.values()),"allowed_name_licences":sorted(OPEN)}
    Path("data/quality-reports/common-name-coverage.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"
",encoding="utf-8")
    lines=["# Common-name coverage","", "| Category | Species | Any name | English | Swahili | Missing |","|---|---:|---:|---:|---:|---:|"]
    for cat,v in coverage.items():lines.append(f"| {cat.title()} | {v['species']} | {v['any']} | {v['english']} | {v['swahili']} | {v['missing']} |")
    lines += ["","Only names with an explicitly open licence are retained. GBIF vernacular-name records are admitted only when the contributing dataset exposes CC0, CC-BY-4.0 or CC-BY-SA-4.0. Wikidata is CC0; Wikipedia page titles are CC-BY-SA-4.0. No translation or guessed local name is created.","","Per-category files under data/quality-reports/*-species-without-common-names.json enumerate records with no licensed common name."]
    Path("docs/COMMON_NAME_COVERAGE.md").write_text("
".join(lines)+"
",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
