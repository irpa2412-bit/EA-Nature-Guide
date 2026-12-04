#!/usr/bin/env python3
"""Only malformed or duplicate common-name entries block a release."""
import json,re,unicodedata
from pathlib import Path
CATEGORIES=("mammals","birds","fauna","flora")
def norm(v):
    return "".join(c for c in unicodedata.normalize("NFD",str(v or "")).casefold() if unicodedata.category(c)!="Mn")
def main():
    errors=[]
    for category in CATEGORIES:
        src=Path("data/categories")/(category+".json")
        try: obj=json.loads(src.read_text(encoding="utf-8"))
        except Exception as exc: errors.append(f"{category}: invalid JSON: {exc}");continue
        records=obj.get("records")
        if not isinstance(records,list): errors.append(f"{category}: records must be a list");continue
        for i,record in enumerate(records):
            if not isinstance(record,dict): errors.append(f"{category}[{i}]: record must be an object");continue
            names=record.get("names",[])
            if not isinstance(names,list): errors.append(f"{category}[{i}]: names must be a list");continue
            seen=set()
            for n in names:
                if not isinstance(n,dict): errors.append(f"{category}[{i}]: name entry must be an object");continue
                value=str(n.get("name") or "").strip();language=str(n.get("language") or "").strip().lower()
                if not value or not re.fullmatch(r"[a-z]{2,3}",language) or not str(n.get("source") or "").strip() or not str(n.get("source_url") or "").startswith("https://") or not isinstance(n.get("descriptive",False),bool):
                    errors.append(f"{category}[{i}]: malformed name entry")
                k=(norm(value),language)
                if k in seen: errors.append(f"{category}[{i}]: duplicate name {value!r} ({language})")
                seen.add(k)
        public=Path("app/public/data/categories")/(category+".json")
        try:
            p=json.loads(public.read_text(encoding="utf-8"))
            if len(p.get("records",[]))!=len(records): errors.append(f"{category}: public pack record count differs")
            if [x.get("names",[]) for x in p.get("records",[])] != [x.get("names",[]) for x in records]: errors.append(f"{category}: public names differ")
        except Exception as exc: errors.append(f"{category}: public pack invalid: {exc}")
    if errors:
        print("\\n".join(errors));raise SystemExit(1)
    print("Name integrity passed: no malformed or duplicate names.")
if __name__=="__main__":main()
