#!/usr/bin/env python3
"""Validate provenance and report catalogue coverage."""
import json,sqlite3,sys
TABLES=("common_names","distribution","traits","conservation","facts","relationships","media")
def validate(path):
 db=sqlite3.connect(path);db.row_factory=sqlite3.Row;db.execute("PRAGMA foreign_keys=ON");fail=[]
 for table in TABLES:
  n=db.execute(f"SELECT COUNT(*) FROM {table} x LEFT JOIN sources s ON x.source_id=s.id WHERE s.id IS NULL").fetchone()[0]
  if n:fail.append(f"{table}: {n} rows lack a valid source")
 bad=db.execute("SELECT COUNT(*) FROM media WHERE licence NOT IN('CC0','CC-BY','CC-BY-SA')").fetchone()[0]
 if bad:fail.append(f"media: {bad} rows have a disallowed licence")
 total=db.execute("SELECT COUNT(*) FROM taxa").fetchone()[0]
 photos=db.execute("SELECT COUNT(DISTINCT taxon_id) FROM media").fetchone()[0]
 facts=db.execute("SELECT COUNT(*) FROM(SELECT taxon_id FROM facts GROUP BY taxon_id HAVING COUNT(*)>=3)").fetchone()[0]
 report={"taxa_count":total,"taxa_with_photos":photos,"photo_coverage_percent":round(100*photos/total,2) if total else 0.0,"taxa_with_3plus_sourced_facts":facts,"three_plus_fact_coverage_percent":round(100*facts/total,2) if total else 0.0,"source_gaps":fail,"valid":not fail}
 db.close();return report
if __name__=="__main__":
 result=validate(sys.argv[1] if len(sys.argv)>1 else "data/nature.sqlite");print(json.dumps(result,indent=2));raise SystemExit(0 if result["valid"] else 1)