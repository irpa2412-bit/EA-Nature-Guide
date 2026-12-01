import sqlite3,tempfile,unittest
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from validate import validate
SCHEMA=Path(__file__).resolve().parents[1]/"schema.sql"
class ValidatorTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.path=Path(self.tmp.name)/"test.sqlite";db=sqlite3.connect(self.path);db.executescript(SCHEMA.read_text());db.close()
 def tearDown(self):self.tmp.cleanup()
 def test_empty_database_is_valid_and_zero(self):
  r=validate(str(self.path));self.assertTrue(r["valid"]);self.assertEqual(r["taxa_count"],0);self.assertEqual(r["photo_coverage_percent"],0.0)
 def test_orphan_fact_source_fails(self):
  db=sqlite3.connect(self.path);db.execute("PRAGMA foreign_keys=OFF");db.execute("INSERT INTO taxa(scientific_name,rank) VALUES('Testus example','SPECIES')");db.execute("INSERT INTO facts(taxon_id,category,text,source_id) VALUES(1,'test','unsourced',999)");db.commit();db.close();self.assertFalse(validate(str(self.path))["valid"])
 def test_nonallowlisted_media_fails(self):
  db=sqlite3.connect(self.path);db.execute("INSERT INTO sources(title,url,retrieved_at) VALUES('source','https://example.org','2026-01-01')");db.execute("INSERT INTO taxa(scientific_name,rank) VALUES('Testus example','SPECIES')");db.execute("INSERT INTO media(taxon_id,url_or_path,licence,author,attribution,source_id) VALUES(1,'https://example.org/a.jpg','ARR','A','A',1)");db.commit();db.close();self.assertFalse(validate(str(self.path))["valid"])
if __name__=="__main__":unittest.main()