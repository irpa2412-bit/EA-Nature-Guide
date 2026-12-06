#!/usr/bin/env python3
"""Consolidated media, data, PWA and service-worker integrity checks."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
allowed={"CC0","CC-BY","CC-BY-SA","CC-BY-4.0","CC-BY-SA-4.0","CC-BY-3.0","CC-BY-SA-3.0","CC-BY-2.0","CC-BY-SA-2.0"}
errors=[]; totals={}
for category in ("mammals","birds","fauna","flora"):
    loaded=[]
    for rel in ("data/categories","app/public/data/categories"):
        path=ROOT/rel/f"{category}.json"
        if not path.exists(): errors.append(f"missing category data: {path}"); continue
        pack=json.loads(path.read_text()); records=pack.get("records",[]); loaded.append((rel,records))
        photos=sounds=0
        for i,sp in enumerate(records):
            for kind in ("photos","sounds"):
                items=sp.get(kind,[]) or []
                for j,item in enumerate(items):
                    missing=[k for k in ("licence","creator","source_url") if not item.get(k)]
                    if missing: errors.append(f"{rel}/{category}[{i}].{kind}[{j}] missing {','.join(missing)}")
                    if item.get("licence") not in allowed: errors.append(f"{rel}/{category}[{i}].{kind}[{j}] disallowed licence {item.get('licence')!r}")
                    if kind=="photos" and (item.get("visual_match") or {}).get("status")=="outside_top5": errors.append(f"{rel}/{category}[{i}].photos[{j}] failed BioCLIP match must be removed")
                    if kind=="photos" and str(item.get("taxon_match_status","")).startswith("failed_"): errors.append(f"{rel}/{category}[{i}].photos[{j}] failed taxon match must be removed")
                    if kind=="photos" and item.get("taxon_match_status")=="exact_gbif_species_key":
                        if str(item.get("gbif_species_key") or "") != str(sp.get("gbif_key") or ""): errors.append(f"{rel}/{category}[{i}].photos[{j}] GBIF speciesKey does not equal species gbif_key")
                    if not str(item.get("source_url","")).startswith(("http://","https://")): errors.append(f"{rel}/{category}[{i}].{kind}[{j}] invalid source URL")
                if kind=="photos": photos+=len(items)
                else: sounds+=len(items)
        if rel=="app/public/data/categories":
            totals[category]={"species":len(records),"species_with_photos":sum(bool(x.get("photos")) for x in records),"photo_items":photos,"species_with_taxon_linked_photos":sum(any(str(p.get("taxon_match_status","")).startswith("exact_") for p in (x.get("photos",[]) or [])) for x in records),"species_with_candidate_only_photos":sum(any(p.get("taxon_match_status")=="candidate_only" for p in (x.get("photos",[]) or [])) for x in records),"species_with_legacy_unverified_photos":sum(any(p.get("taxon_match_status") in (None,"legacy_unverified") for p in (x.get("photos",[]) or [])) for x in records),"species_with_sounds":sum(bool(x.get("sounds")) for x in records),"sound_items":sounds}
    if len(loaded)==2 and loaded[0][1]!=loaded[1][1]:
        errors.append(f"{category}: source and deployed category records differ")
print(json.dumps(totals,indent=2))
if errors:
    print("\n".join("ERROR: "+e for e in errors)); raise SystemExit(1)
dist=ROOT/"app/dist"
if dist.exists():
    manifest=dist/"manifest.webmanifest"
    sw=dist/"sw.js"
    if not manifest.exists(): errors.append("built PWA manifest.webmanifest missing")
    else:
        m=json.loads(manifest.read_text())
        for size in ("192x192","512x512"):
            if not any(size in i.get("sizes","") for i in m.get("icons",[])): errors.append(f"manifest icon size {size} missing")
        if not any(i.get("purpose")=="maskable" for i in m.get("icons",[])): errors.append("manifest maskable icon missing")
    if not sw.exists(): errors.append("generated service worker sw.js missing")
    for p in ("icon-192.png","icon-512.png","maskable-512.png","apple-touch-icon.png","download.html"):
        if not (dist/p).exists(): errors.append(f"built public asset missing: {p}")
main_ts=(ROOT/"app/src/main.ts").read_text(encoding="utf-8")
style=(ROOT/"app/src/style.css").read_text(encoding="utf-8")
if "matchesSearch(query,[x.scientific_name,...verifiedCommonNameSearchFields(x)])" not in main_ts: errors.append("catalogue search does not index scientific and verified English/Swahili common names")
if "hasVerifiedCommonName" not in main_ts or "verifiedCommonNames" not in main_ts or "primaryCommonName" not in main_ts: errors.append("catalogue presentation does not enforce verified common-name provenance")
if "function visibleRecords(){if(cameraSearchResults)return cameraSearchResults.filter(searchMatches)" not in main_ts: errors.append("catalogue must show species records even when common-name enrichment is incomplete")
if "Common name unavailable" in main_ts or "Common name not verified" in main_ts: errors.append("catalogue must not replace a specimen name with a verification-status label")
if "photoEvidence(p)" not in main_ts or "photoEvidence(m)" not in main_ts: errors.append("species photo captions must disclose photo-to-taxon evidence status")
if "esc(p.licence)" not in main_ts or "esc(m.licence)" not in main_ts: errors.append("species photo captions must display licence attribution")
if "showSpecies(row)" not in main_ts: errors.append("species name tap does not navigate to species details")
if "object-fit:contain" not in style: errors.append("species media must use uncropped contain rendering")
if ".species-detail{position:static" not in style: errors.append("species detail page is still styled as a popup overlay")
if errors:
    print("\n".join("ERROR: "+e for e in errors)); raise SystemExit(1)
print("Data/media and available PWA build integrity checks passed.")
