#!/usr/bin/env python3
"""Validate sourced common names, duplicate-free names, coverage and missing-name ledgers."""
import json
import sys
import unicodedata
from pathlib import Path

CATEGORIES = ("mammals", "birds", "fauna", "flora")
ALLOWED = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0"}


def norm(value):
    return "".join(
        char for char in unicodedata.normalize("NFD", str(value or "")).casefold()
        if unicodedata.category(char) != "Mn"
    )


def main():
    require_source_evidence = "--require-source-evidence" in sys.argv
    errors = []
    summary = {}
    for category in CATEGORIES:
        path = Path("data/categories") / (category + ".json")
        try:
            obj = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{category}: cannot read category pack: {exc}")
            continue
        records = obj.get("records")
        if not isinstance(records, list):
            errors.append(f"{category}: records must be a list")
            continue
        any_names = english = swahili = 0
        missing = []
        for index, record in enumerate(records):
            if not isinstance(record, dict):
                errors.append(f"{category}[{index}]: record must be an object")
                continue
            names = record.get("names")
            if not isinstance(names, list):
                errors.append(f"{category}[{index}] {record.get('scientific_name')}: names must be a list")
                continue
            seen = set()
            for name in names:
                if not isinstance(name, dict):
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: name entry must be an object")
                    continue
                value = str(name.get("name") or "").strip()
                language = str(name.get("language") or "").strip().lower()
                source_url = str(name.get("source_url") or "").strip()
                licence = name.get("licence")
                if not value or not language or not name.get("source") or not source_url.startswith("https://") or not __import__("re").fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*", language):
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: name requires name, language, source label and HTTPS source_url")
                # Common names are factual labels, not licensed media assets. Keep
                # attribution and source URLs, but do not suppress names because a
                # contributing checklist has no declared CC licence.
                if licence is not None and licence not in ALLOWED:
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: unsupported name licence {licence!r}")
                key = (norm(value), language)
                if key in seen:
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: duplicate name {value!r} ({language})")
                seen.add(key)
            if names:
                any_names += 1
            for language, field in (("en", "primary_english_name"), ("sw", "primary_swahili_name")):
                language_names = [name for name in names if isinstance(name, dict) and name.get("language") == language]
                selected = [name for name in language_names if name.get("primary") is True]
                if language_names and len(selected) != 1:
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: exactly one primary {language} name is required")
                expected = record.get(field)
                if bool(expected) != bool(selected):
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: {field} does not match primary marker")
                elif expected and selected and expected != selected[0].get("name"):
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: {field} value mismatch")
            if record.get("primary_english_name"):
                english += 1
            if record.get("primary_swahili_name"):
                swahili += 1
            if require_source_evidence:
                checked = record.get("name_sources_checked")
                required_sources = {"Wikidata exact scientific-name match (P225)"}
                if len(str(record.get("scientific_name") or "").replace("_", " ").split()) >= 2:
                    required_sources.add("Catalogue of Life Extended Release 2026-11-20 (ChecklistBank dataset 317037)")
                if category in {"mammals", "birds", "fauna"} and len(str(record.get("scientific_name") or "").replace("_", " ").split()) >= 2:
                    required_sources.add("BirdNET+ Taxonomy v0.6-Dec2026")
                if category == "mammals" and len(str(record.get("scientific_name") or "").replace("_", " ").split()) >= 2:
                    required_sources.add("Mammal Diversity Database v2.5")
                if record.get("gbif_key"):
                    required_sources.add("GBIF vernacular-name records")
                checked_set=set(checked) if isinstance(checked,list) else set()
                skipped=record.get("name_sources_skipped") or []
                # CoL may be deliberately skipped only when another exact-taxon
                # source already supplied both visitor languages.
                col_source="Catalogue of Life Extended Release 2026-11-20 (ChecklistBank dataset 317037)"
                if col_source in required_sources and col_source in skipped and record.get("primary_english_name") and record.get("primary_swahili_name"):
                    required_sources.remove(col_source)
                if not isinstance(checked,list) or not required_sources.issubset(checked_set):
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: source-search evidence incomplete; expected {sorted(required_sources)}, got {checked!r}")
                # Source outages are quality-report entries, not catalogue-integrity
                # failures. Names from successful sources remain valid and visible.
                # Every retained name is checked for source, HTTPS URL, uniqueness
                # and primary-name consistency; name facts do not require a media licence.
                if record.get("name_source_errors") and record.get("name_verification_status") != "lookup_unverified":
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: lookup errors are not marked lookup_unverified")
                if record.get("name_verification_status") == "lookup_unverified" and not record.get("name_source_errors"):
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: lookup_unverified has no recorded source error")
                if not names and record.get("name_status") not in {"searched_no_common_name", "source_lookup_incomplete", "lookup_unverified"}:
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: no-name record must show completed or unverified source searches")
            elif not names and record.get("name_status") not in {"not verified", "no common name found", "searched_no_common_name", "source_lookup_incomplete", "lookup_unverified"}:
                errors.append(f"{category}[{index}] {record.get('scientific_name')}: missing-name status is not explicit")
            if names and record.get("name_status") != "found":
                errors.append(f"{category}[{index}] {record.get('scientific_name')}: named species status is not found")
            if not names:
                missing.append({
                    "scientific_name": record.get("scientific_name"),
                    "gbif_key": record.get("gbif_key"),
                    "category": category,
                    "status": record.get("name_status"),
                    "source_errors": record.get("name_source_errors", []),
                })
            indexed = norm(" ".join(
                [record.get("scientific_name", "")]
                + [name.get("name", "") for name in names if isinstance(name, dict)]
            ))
            for name in names:
                if isinstance(name, dict) and name.get("name") and norm(name["name"]) not in indexed:
                    errors.append(f"{category}[{index}] {record.get('scientific_name')}: search misses common name {name['name']!r}")
            if record.get("scientific_name") and norm(record["scientific_name"]) not in indexed:
                errors.append(f"{category}[{index}] {record.get('scientific_name')}: scientific-name search index missing")
        source_incomplete = sum(bool(record.get("name_source_errors")) for record in records)
        lookup_unverified = sum(record.get("name_verification_status") == "lookup_unverified" or record.get("name_status") == "lookup_unverified" for record in records)
        coverage = {
            "species": len(records), "any": any_names, "english": english,
            "swahili": swahili, "missing": len(missing),
            "source_incomplete": source_incomplete,
            "lookup_unverified": lookup_unverified,
        }
        summary[category] = coverage
        if obj.get("name_coverage") != coverage:
            errors.append(f"{category}: embedded name coverage mismatch; expected {coverage}, got {obj.get('name_coverage')}")
        ledger_path = Path("data/quality-reports") / (category + "-species-without-common-names.json")
        if not ledger_path.is_file():
            errors.append(f"{category}: missing-name ledger absent")
        else:
            try:
                ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
                if ledger != missing:
                    errors.append(f"{category}: missing-name ledger content mismatch; expected {len(missing)} records, got {len(ledger) if isinstance(ledger, list) else 'non-list'}")
            except Exception as exc:
                errors.append(f"{category}: invalid missing-name ledger: {exc}")
        public_path = Path("app/public/data/categories") / (category + ".json")
        try:
            public = json.loads(public_path.read_text(encoding="utf-8"))
            if public.get("name_coverage") != coverage:
                errors.append(f"{category}: public name coverage mismatch")
            if [row.get("names") for row in public.get("records", [])] != [row.get("names") for row in records]:
                errors.append(f"{category}: public names differ from source pack")
            if len(public.get("records", [])) != len(records):
                errors.append(f"{category}: public record count differs from source pack")
        except Exception as exc:
            errors.append(f"{category}: public pack invalid: {exc}")
    report_path = Path("data/quality-reports/common-name-coverage.json")
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
        if report.get("categories") != summary:
            errors.append("common-name coverage report differs from per-category source coverage")
        if report.get("source_incomplete", 0) != sum(item["source_incomplete"] for item in summary.values()):
            errors.append("common-name coverage report has an incorrect source-incomplete total")
        if report.get("lookup_unverified", 0) != sum(item["lookup_unverified"] for item in summary.values()):
            errors.append("common-name coverage report has an incorrect lookup_unverified total")
    except Exception as exc:
        errors.append(f"common-name coverage report missing or invalid: {exc}")
    print(json.dumps({"coverage": summary, "failures": errors}, ensure_ascii=False, indent=2))
    if errors:
        sys.exit(1)


if __name__ == "__main__":
    main()
