#!/usr/bin/env python3
"""Normalize existing name metadata without creating names or blocking on missing names."""
import json
from pathlib import Path

CATEGORIES=("mammals","birds","fauna","flora")

def main():
    summary={}
    for category in CATEGORIES:
        source=Path("data/categories")/(category+".json")
        obj=json.loads(source.read_text(encoding="utf-8"))
        records=obj.get("records")
        if not isinstance(records,list):raise ValueError(f"{category}: records must be a list")
        missing=[]
        real=descriptive=english=swahili=0
        for record in records:
            if not isinstance(record,dict):raise ValueError(f"{category}: record must be an object")
            names=record.get("names")
            if not isinstance(names,list):names=[]
            for row in names:
                if isinstance(row,dict):row.setdefault("descriptive",False)
            record["names"]=names
            record["common_names"]=[row.get("name") for row in names if isinstance(row,dict) and row.get("name")]
            english_row=next((row for row in names if isinstance(row,dict) and row.get("language")=="en" and row.get("primary") is True),None)
            swahili_row=next((row for row in names if isinstance(row,dict) and row.get("language")=="sw" and row.get("primary") is True),None)
            record["primary_english_name"]=english_row.get("name") if english_row else None
            record["primary_swahili_name"]=swahili_row.get("name") if swahili_row else None
            record["name_status"]="found" if names else "no_name"
            record["name_verification_status"]="not_applicable"
            record.pop("name_source_errors",None)
            real+=any(not row.get("descriptive",False) for row in names if isinstance(row,dict))
            descriptive+=any(row.get("descriptive",False) for row in names if isinstance(row,dict))
            english+=bool(record["primary_english_name"])
            swahili+=bool(record["primary_swahili_name"])
            if not names:
                missing.append({"scientific_name":record.get("scientific_name"),"gbif_key":record.get("gbif_key"),"category":category})
        coverage={"species":len(records),"real_common_name":real,"descriptive":descriptive,"no_name":len(missing),"english":english,"swahili":swahili}
        obj["name_coverage"]=coverage
        source.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        public=Path("app/public/data/categories")/(category+".json")
        public.parent.mkdir(parents=True,exist_ok=True)
        public.write_text(json.dumps(obj,ensure_ascii=False,separators=(",",":"))+"\n",encoding="utf-8")
        ledger=Path("data/quality-reports")/(category+"-species-without-common-names.json")
        ledger.parent.mkdir(parents=True,exist_ok=True)
        ledger.write_text(json.dumps(missing,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        summary[category]=coverage
    report={"categories":summary,"total_species":sum(x["species"] for x in summary.values()),"total_real_common_names":sum(x["real_common_name"] for x in summary.values()),"total_descriptive":sum(x["descriptive"] for x in summary.values()),"total_no_name":sum(x["no_name"] for x in summary.values())}
    Path("data/quality-reports/common-name-coverage.json").write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,ensure_ascii=False,indent=2))

if __name__=="__main__":main()
