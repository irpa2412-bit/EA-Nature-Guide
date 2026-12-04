#!/usr/bin/env python3
"""Initialize explicit, non-assertive common-name metadata for not-yet-enriched packs.

This never creates a common name. Records without sourced name rows are marked
"not verified" until enrich_names.py completes its source/licence checks.
"""
import json
from pathlib import Path

CATEGORIES = ("mammals", "birds", "fauna", "flora")


def main():
    summary = {}
    for category in CATEGORIES:
        source = Path("data/categories") / f"{category}.json"
        obj = json.loads(source.read_text(encoding="utf-8"))
        records = obj.get("records")
        if not isinstance(records, list):
            raise ValueError(f"{category}: records must be a list")
        missing = []
        any_names = english = swahili = 0
        for record in records:
            if not isinstance(record, dict):
                raise ValueError(f"{category}: record must be an object")
            names = record.get("names")
            if not isinstance(names, list):
                names = []
            for name_row in names:
                if isinstance(name_row, dict):
                    name_row.setdefault("descriptive", False)
            record["names"] = names
            record["common_names"] = [row.get("name") for row in names if isinstance(row, dict) and row.get("name")]
            english_row = next((row for row in names if isinstance(row, dict) and row.get("language") == "en" and row.get("primary") is True), None)
            swahili_row = next((row for row in names if isinstance(row, dict) and row.get("language") == "sw" and row.get("primary") is True), None)
            record["primary_english_name"] = english_row.get("name") if english_row else None
            record["primary_swahili_name"] = swahili_row.get("name") if swahili_row else None
            if record.get("name_source_errors"):
                record["name_verification_status"] = "lookup_unverified"
            if names:
                record["name_status"] = "found"
            else:
                if record.get("name_source_errors"):
                    record["name_status"] = "lookup_unverified"
                record.setdefault("name_status", "not verified")
                if record["name_status"] not in ("not verified", "no common name found"):
                    record["name_status"] = "not verified"
                missing.append({
                    "scientific_name": record.get("scientific_name"),
                    "gbif_key": record.get("gbif_key"),
                    "category": category,
                    "status": record["name_status"],
                    "source_errors": record.get("name_source_errors", []),
                })
            any_names += bool(names)
            english += bool(record["primary_english_name"])
            swahili += bool(record["primary_swahili_name"])
        coverage = {
            "species": len(records), "any": any_names, "english": english,
            "swahili": swahili, "missing": len(missing), "source_incomplete": sum(bool(record.get("name_source_errors")) for record in records), "lookup_unverified": sum(record.get("name_verification_status") == "lookup_unverified" or record.get("name_status") == "lookup_unverified" for record in records),
        }
        obj["name_coverage"] = coverage
        source.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        public = Path("app/public/data/categories") / f"{category}.json"
        public.parent.mkdir(parents=True, exist_ok=True)
        public.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        ledger = Path("data/quality-reports") / f"{category}-species-without-common-names.json"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text(json.dumps(missing, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        summary[category] = coverage
    report = {
        "categories": summary,
        "total_species": sum(row["species"] for row in summary.values()),
        "total_with_any": sum(row["any"] for row in summary.values()),
        "total_english": sum(row["english"] for row in summary.values()),
        "total_swahili": sum(row["swahili"] for row in summary.values()),
        "source_incomplete": sum(row["source_incomplete"] for row in summary.values()),
        "lookup_unverified": sum(row["lookup_unverified"] for row in summary.values()),
        "allowed_name_licences": ["CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"],
    }
    Path("data/quality-reports/common-name-coverage.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
