#!/usr/bin/env python3
"""Enrich category packs with links to openly licensed media; never downloads media files."""
from __future__ import annotations
import argparse, concurrent.futures, json, os, re, time
from pathlib import Path
from urllib.parse import quote
import requests

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ("mammals", "birds", "fauna", "flora")
ALLOWED = {"CC0", "CC-BY", "CC-BY-SA"}
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "EA-Nature-Guide/1.0 (open biodiversity education; contact: irpa.or.tz)"})
CACHE = Path(".cache/media")
def get_json(url, params=None):
    key = re.sub(r"[^a-zA-Z0-9]+", "_", url + json.dumps(params or {}, sort_keys=True))[:180] + ".json"
    path = CACHE / key
    if path.exists():
        try: return json.loads(path.read_text())
        except Exception: path.unlink(missing_ok=True)
    for attempt in range(4):
        try:
            r = SESSION.get(url, params=params, timeout=(8,30))
            if r.status_code in (429, 500, 502, 503, 504): raise requests.HTTPError(str(r.status_code))
            r.raise_for_status()
            data = r.json()
            CACHE.mkdir(parents=True, exist_ok=True); path.write_text(json.dumps(data))
            return data
        except Exception:
            if attempt == 3: return {}
            time.sleep(2 ** attempt)
    return {}
def norm_license(value):
    # GBIF and Commons expose both short labels and canonical deed/legalcode URLs.
    s = re.sub(r"/+", "/", str(value or "").strip().lower().replace("_", "-"))
    s = s.split("?", 1)[0].split("#", 1)[0].rstrip("/")
    if "creativecommons.org/publicdomain/zero" in s or s in ("cc0", "cc-zero", "public domain", "cc0-1.0"): return "CC0"
    if "creativecommons.org/licenses/by-sa/" in s or re.fullmatch(r"cc[- ]by[- ]sa(?:[- ]?[0-9.]+)?", s) or s.startswith("cc by-sa"): return "CC-BY-SA"
    if "creativecommons.org/licenses/by/" in s or re.fullmatch(r"cc[- ]by(?:[- ]?[0-9.]+)?", s) or s in ("cc-by", "cc by", "by"): return "CC-BY"
    return ""
def commons_media(name, limit=5, audio=False):
    data = get_json("https://commons.wikimedia.org/w/api.php", {"action":"query","format":"json","generator":"search","gsrsearch":('filetype:audio "' if audio else 'filetype:bitmap "')+name+'"',"gsrnamespace":6,"gsrlimit":12,"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":1000})
    out=[]
    for page in (data.get("query",{}).get("pages",{}) or {}).values():
        info=(page.get("imageinfo") or [{}])[0]; meta=info.get("extmetadata",{})
        lic=norm_license((meta.get("LicenseShortName") or {}).get("value")) or norm_license((meta.get("LicenseUrl") or {}).get("value"))
        author=re.sub("<[^>]+>","", (meta.get("Artist") or {}).get("value","")).strip()
        url=info.get("thumburl") or info.get("url"); source=info.get("descriptionurl") or info.get("url")
        if lic and author and url and source:
            out.append({"url":url,"licence":lic,"creator":author,"attribution":f"{author} · {lic} · Wikimedia Commons","source_url":source,"taxon_match_status":"candidate_only","taxon_match_value":name})
        if len(out)>=limit: break
    return out
def wikidata_commons(name):
    # Search labels are discovery only: accept an image only when the entity's
    # taxon-name claim (P225) exactly matches this catalogue's scientific name.
    scientific=name.replace("_"," ").strip().casefold()
    data=get_json("https://www.wikidata.org/w/api.php",{"action":"wbsearchentities","search":name.replace("_"," "),"language":"en","format":"json","limit":10})
    hits=data.get("search",[])
    for hit in hits:
        entity_id=hit.get("id")
        if not entity_id: continue
        ent=get_json("https://www.wikidata.org/w/api.php",{"action":"wbgetentities","ids":entity_id,"props":"claims|labels","languages":"en","format":"json"}).get("entities",{}).get(entity_id,{})
        claims=ent.get("claims",{})
        accepted=[]
        for claim in claims.get("P225",[]):
            value=claim.get("mainsnak",{}).get("datavalue",{}).get("value")
            if isinstance(value,str): accepted.append(value.strip().casefold())
        if scientific not in accepted: continue
        break
    else:
        return []
    for prop in ("P18",):
        vals=claims.get(prop,[])
        for v in vals[:5]:
            filename=v.get("mainsnak",{}).get("datavalue",{}).get("value")
            if not filename:continue
            title="File:"+filename
            meta=get_json("https://commons.wikimedia.org/w/api.php",{"action":"query","format":"json","titles":title,"prop":"imageinfo","iiprop":"url|extmetadata","iiurlwidth":1000})
            for p in (meta.get("query",{}).get("pages",{}) or {}).values():
                ii=(p.get("imageinfo") or [{}])[0]; m=ii.get("extmetadata",{}); lic=norm_license((m.get("LicenseShortName") or {}).get("value")) or norm_license((m.get("LicenseUrl") or {}).get("value")); author=re.sub("<[^>]+>","",(m.get("Artist") or {}).get("value","")).strip()
                if lic and author and ii.get("url"):
                    return [{"url":ii["url"],"licence":lic,"creator":author,"attribution":f"{author} · {lic} · Wikimedia Commons","source_url":ii.get("descriptionurl",ii["url"]),"taxon_match_status":"exact_wikidata_P225","taxon_match_value":name.replace("_"," ")}]
    return []
def inat_media(name):
    data=get_json("https://api.inaturalist.org/v1/taxa",{"q":name.replace("_"," "),"per_page":10})
    for taxon in data.get("results",[]):
        if taxon.get("name","").strip().casefold()!=name.replace("_"," ").strip().casefold(): continue
        photos=[]
        # Prefer a photo attached to an exact-taxon Research Grade observation:
        # the observation has community identification consensus, not just a
        # taxon-page image selected without an observation context.
        observations=get_json("https://api.inaturalist.org/v1/observations",{
            "taxon_id":taxon["id"],"quality_grade":"research","photos":"true",
            "per_page":5,"order_by":"votes","order":"desc"
        }).get("results",[])
        for observation in observations:
            observed_taxon=observation.get("taxon") or {}
            if str(observed_taxon.get("id") or "")!=str(taxon["id"]): continue
            observation_url=f"https://www.inaturalist.org/observations/{observation.get('id')}"
            for photo in observation.get("photos",[]):
                lic=norm_license(photo.get("license_code") or observation.get("license_code"))
                author=photo.get("attribution") or observation.get("user",{}).get("login")
                url=photo.get("url") or photo.get("original_url")
                if lic and author and url:
                    photos.append({"url":url.replace("square.","medium."),"licence":lic,"creator":author,
                        "attribution":f"{author} · {lic} · iNaturalist Research Grade observation",
                        "source_url":observation_url,"taxon_match_status":"exact_inaturalist_research_grade_observation",
                        "taxon_match_value":name.replace("_"," "),"inaturalist_taxon_id":taxon["id"]})
                if len(photos)>=5: return photos
        if photos: return photos
        # Fallback: taxon-page representative image, explicitly distinguished
        # from an image linked to a Research Grade observation.
        photo=taxon.get("default_photo") or {}
        lic=norm_license(photo.get("license_code"))
        author=photo.get("attribution") or photo.get("attribution_name")
        if lic and author and photo.get("medium_url"):
            photos.append({"url":photo["medium_url"],"licence":lic,"creator":author,
                "attribution":f"{author} · {lic} · iNaturalist taxon page",
                "source_url":photo.get("original_url") or f"https://www.inaturalist.org/taxa/{taxon['id']}",
                "taxon_match_status":"exact_inaturalist_taxon_page","taxon_match_value":name.replace("_"," "),
                "inaturalist_taxon_id":taxon["id"]})
        return photos
    return []
def gbif_media(key, kind):
    if not key:return []
    data=get_json("https://api.gbif.org/v1/occurrence/search",{"taxonKey":key,"mediaType":"StillImage" if kind=="photo" else "Sound","limit":300})
    out=[]
    for row in data.get("results",[]):
        # GBIF taxonKey searches may include related/descendant records. Only
        # retain occurrence media whose accepted taxon key is this exact taxon.
        accepted_key=row.get("acceptedTaxonKey")
        if str(row.get("speciesKey") or "") != str(key):
            continue
        for m in row.get("media",[]):
            lic=norm_license(m.get("license")); author=m.get("creator") or m.get("publisher"); url=m.get("identifier")
            if lic and author and url:
                out.append({"url":url,"licence":lic,"creator":author,"attribution":f"{author} · {lic} · GBIF","source_url":m.get("references") or f"https://www.gbif.org/occurrence/{row.get('key')}","taxon_match_status":"exact_gbif_species_key","taxon_match_value":str(key),"gbif_species_key":row.get("speciesKey"),"gbif_occurrence_key":row.get("key")})
            if len(out)>=5:return out
    return out
def enrich(species, category):
    name=species.get("scientific_name","")
    photos=[]; seen=set()
    for existing in species.get("photos",[]) or []:
        lic=norm_license(existing.get("licence"))
        if existing.get("url") and lic in ALLOWED and existing.get("creator") and existing.get("source_url") and (str(existing.get("taxon_match_status","")).startswith("exact_") or (existing.get("visual_match") or {}).get("status")=="top1") and (existing.get("visual_match") or {}).get("status")!="outside_top5":
            existing["licence"]=lic; photos.append(dict(existing,taxon_match_status=existing.get("taxon_match_status","legacy_unverified"))); seen.add(existing["url"])
            if len(photos)>=5: break
    sources=() if len(photos)>=5 else (gbif_media(species.get("gbif_key"),"photo"), commons_media(name), wikidata_commons(name), inat_media(name))
    for group in sources:
        for item in group:
            if item["url"] not in seen: seen.add(item["url"]); photos.append(item)
            if len(photos)>=5: break
        if len(photos)>=5: break
    species["photos"]=photos[:5]
    sounds=[]
    if category in ("birds","mammals"):
        sounds=gbif_media(species.get("gbif_key"),"sound")
        sounds += [x for x in commons_media(name,5,audio=True) if re.search(r"\.(ogg|oga|wav|mp3|flac)(?:$|\?)",x["url"],re.I)]
        # Xeno-canto is intentionally gated on a configured API secret.
        token=os.getenv("XENO_CANTO_API_KEY")
        if token and not sounds:
            d=get_json("https://xeno-canto.org/api/3/recordings",{"query":"sp:"+name,"key":token})
            for rec in d.get("recordings",[]):
                lic=norm_license(rec.get("lic")); author=rec.get("rec") or rec.get("aut")
                if lic and author:sounds.append({"url":rec.get("file"),"licence":lic,"creator":author,"attribution":f"{author} · {lic} · Xeno-canto","source_url":rec.get("sono") or "https://xeno-canto.org"})
    species["sounds"]=[dict(x,recording_type="field recording") for x in sounds if x.get("url") and x.get("licence") in ALLOWED and x.get("creator") and x.get("source_url")][:5]
    return species
def _main():
    ap=argparse.ArgumentParser();ap.add_argument("--root",default=str(ROOT));ap.add_argument("--limit",type=int,default=0);args=ap.parse_args()
    root=Path(args.root);coverage={}
    total=cached=0
    for category in CATEGORIES:
        source=root/'data/categories'/f'{category}.json'
        if source.exists():
            try:
                rows=json.loads(source.read_text()).get('records',[]); total+=len(rows)
                cached+=sum(1 for row in rows if row.get('photos') or row.get('sounds'))
            except (OSError,ValueError): pass
    print(f'[media] {total} total, {cached} cached, {total-cached} to fetch',flush=True)
    for category in CATEGORIES:
        path=root/"data/categories"/f"{category}.json"
        if not path.exists():continue
        pack=json.loads(path.read_text()); records=pack.get("records",[])
        selected=records[:args.limit] if args.limit else records
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(lambda item:enrich(item,category),selected))
        pack["records"]=records
        text=json.dumps(pack,ensure_ascii=False,separators=(",",":"))+"\n"
        path.parent.mkdir(parents=True,exist_ok=True);path.write_text(text)
        public=root/"app/public/data/categories"/f"{category}.json"
        public.parent.mkdir(parents=True,exist_ok=True);public.write_text(text)
        coverage[category]={
            "species":len(records),
            "species_with_taxon_linked_photos":sum(any(p.get("taxon_match_status","legacy_unverified").startswith("exact_") for p in (x.get("photos",[]) or [])) for x in records),
            "species_with_candidate_only_photos":sum(any(p.get("taxon_match_status")=="candidate_only" for p in (x.get("photos",[]) or [])) for x in records),
            "species_with_legacy_unverified_photos":sum(any(p.get("taxon_match_status","legacy_unverified")=="legacy_unverified" for p in (x.get("photos",[]) or [])) for x in records),
            "species_with_photos":sum(bool(x.get("photos")) for x in records),
            "photo_items":sum(len(x.get("photos",[]) or []) for x in records),
            "species_without_photos":sum(not bool(x.get("photos")) for x in records),
            "species_with_sounds":sum(bool(x.get("sounds")) for x in records),
            "sound_items":sum(len(x.get("sounds",[]) or []) for x in records),
            "species_without_sounds":sum(not bool(x.get("sounds")) for x in records)
        }
        print(f"{category}: {coverage[category]}")
    report={"categories":coverage,"total_species":sum(x["species"] for x in coverage.values()),"total_species_with_photos":sum(x["species_with_photos"] for x in coverage.values()),"total_photo_items":sum(x["photo_items"] for x in coverage.values()),"total_species_with_sounds":sum(x["species_with_sounds"] for x in coverage.values()),"total_sound_items":sum(x["sound_items"] for x in coverage.values()),"allowed_licences":sorted(ALLOWED)}
    quality=root/"data/quality-reports";quality.mkdir(parents=True,exist_ok=True)
    (quality/"media-coverage.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n")
    lines=["STATUS: COMPLETE","","# Open-licensed media coverage","", "| Category | Species | With photos | Photo items | With sounds | Sound items | No photo |","|---|---:|---:|---:|---:|---:|---:|"]
    for cat,v in coverage.items():lines.append(f"| {cat.title()} | {v['species']} | {v['species_with_photos']} | {v['photo_items']} | {v['species_with_sounds']} | {v['sound_items']} | {v['species_without_photos']} |")
    lines += ["","Allowed media licences: CC0, CC-BY and CC-BY-SA only. Each item retains its creator, licence and source URL. Media files are not downloaded into the repository."]
    docs=root/"docs";docs.mkdir(parents=True,exist_ok=True);(docs/"MEDIA_COVERAGE.md").write_text("\n".join(lines)+"\n")
def _write_coverage(partial=False, root=ROOT):
    total=processed=0
    by_category={}
    for category in CATEGORIES:
        path=root/"data/categories"/f"{category}.json"
        try: rows=json.loads(path.read_text()).get("records",[]) if path.exists() else []
        except (OSError,ValueError): rows=[]
        by_category[category]=rows
        total += len(rows)
        processed += sum(1 for row in rows if isinstance(row,dict) and (row.get("photos") or row.get("sounds")))
    first=(f"STATUS: PARTIAL (budget reached), {processed} of {total} species processed" if partial else "STATUS: COMPLETE")
    lines=[first,"","# Open-licensed media coverage","","| Category | Species | With media |","|---|---:|---:|"]
    for category,rows in by_category.items():
        lines.append(f"| {category.title()} | {len(rows)} | {sum(1 for row in rows if isinstance(row,dict) and (row.get('photos') or row.get('sounds')))} |")
    lines += ["","Allowed media licences: CC0, CC-BY and CC-BY-SA only."]
    docs=root/"docs";docs.mkdir(parents=True,exist_ok=True)
    (docs/"MEDIA_COVERAGE.md").write_text("\n".join(lines)+"\n",encoding="utf-8")

def main():
    try:
        _main()
    except KeyboardInterrupt:
        _write_coverage(True)
        print("Media enrichment interrupted; partial coverage document written.",flush=True)
        raise SystemExit(130)
    _write_coverage(False)

if __name__=="__main__":main()
