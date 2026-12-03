#!/usr/bin/env python3
"""Consolidated media, data, PWA and service-worker integrity checks."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
allowed={"CC0","CC-BY","CC-BY-SA","CC-BY-4.0","CC-BY-SA-4.0","CC-BY-3.0","CC-BY-SA-3.0","CC-BY-2.0","CC-BY-SA-2.0"}
errors=[]; totals={}
for category in ("mammals","birds","fauna","flora"):
    path=ROOT/"app/public/data/categories"/f"{category}.json"
    if not path.exists(): errors.append(f"missing category data: {path}"); continue
    pack=json.loads(path.read_text()); records=pack.get("records",[])
    photos=sounds=0
    for i,sp in enumerate(records):
        for kind in ("photos","sounds"):
            for j,item in enumerate(sp.get(kind,[]) or []):
                missing=[k for k in ("licence","creator","source_url") if not item.get(k)]
                if missing: errors.append(f"{category}[{i}].{kind}[{j}] missing {','.join(missing)}")
                if item.get("licence") not in allowed: errors.append(f"{category}[{i}].{kind}[{j}] disallowed licence {item.get('licence')!r}")
                if not str(item.get("source_url","")).startswith(("http://","https://")): errors.append(f"{category}[{i}].{kind}[{j}] invalid source URL")
            if kind=="photos": photos+=len(sp.get(kind,[]) or [])
            else: sounds+=len(sp.get(kind,[]) or [])
    totals[category]={"species":len(records),"species_with_photos":sum(bool(x.get("photos")) for x in records),"photo_items":photos,"species_with_sounds":sum(bool(x.get("sounds")) for x in records),"sound_items":sounds}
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
if errors:
    print("\n".join("ERROR: "+e for e in errors)); raise SystemExit(1)
print("Data/media and available PWA build integrity checks passed.")
