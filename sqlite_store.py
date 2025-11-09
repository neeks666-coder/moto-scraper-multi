import sqlite3, json
from pathlib import Path

DDL = '''
CREATE TABLE IF NOT EXISTS quickref (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  make TEXT NOT NULL,
  model TEXT NOT NULL,
  year INTEGER NOT NULL,
  variant TEXT NOT NULL,
  payload JSON NOT NULL,
  fingerprint TEXT NOT NULL,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_quickref ON quickref(make, model, year, variant, fingerprint);
'''

def connect(db_path: str):
  p = Path(db_path); p.parent.mkdir(parents=True, exist_ok=True)
  con = sqlite3.connect(str(p))
  con.executescript(DDL)
  return con

def insert_records(conn, records):
  cur = conn.cursor()
  for r in records:
    cur.execute(
      "INSERT OR IGNORE INTO quickref(make,model,year,variant,payload,fingerprint) VALUES(?,?,?,?,?,?)",
      (r["make"], r["model"], r["year"], r["variant"], json.dumps(r, separators=(',',':')), r["_fingerprint"])
    )
  conn.commit()
