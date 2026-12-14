import shutil, sys
from pathlib import Path
sys.path.insert(0, "backend")
import database, pipeline

late = Path("data/kpi_late.csv")
if not late.exists() or not Path("night_shift.db").exists():
    sys.exit("Need data/kpi_late.csv and night_shift.db")
header = late.open(encoding="utf-8-sig").readline().strip().split(",")
if set(pipeline.COLUMNS) - set(header):
    sys.exit(f"Unexpected columns: {header}")

# Change 2: an incident now needs 3 down readings in a row
def edit(name, old, new):
    path = Path(name)
    path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")

edit("backend/incidents.py", "MIN_INTERVALS = 2", "MIN_INTERVALS = 3")
edit("backend/incidents.py", "at least 2 down", "at least 3 down")
edit("tests/test_calculations.py", '[("A", 0, 1, 0), ("A", 5, 1, 0),\n',
     '[("A", 0, 1, 0), ("A", 5, 1, 0), ("A", 10, 1, 0),\n')
edit("tests/test_calculations.py", '("B", 5, 1, 0), ("B", 10, 1, 0)])',
     '("B", 5, 1, 0), ("B", 10, 1, 0), ("B", 15, 1, 0)])')
edit("README.md", "- A missing record", "- An incident needs 3 down readings in a row.\n- A missing record")

# Change 1: merge only the late rows (highest ingest_seq still wins)
if not Path("before_change.db").exists():
    shutil.copy("night_shift.db", "before_change.db")
db = database.connect("night_shift.db")
count = lambda: db.execute("SELECT COUNT(*) FROM kpi").fetchone()[0]
before, start_changes = count(), db.total_changes
rows = [pipeline.to_record(r) for r in pipeline.read_rows(late)]
db.executemany(pipeline.UPSERT, rows)
db.commit()
added = count() - before
replaced = db.total_changes - start_changes - added
print(f"Late rows: {len(rows)}, gaps filled: {added}, replaced: {replaced}, "
      f"ignored: {len(rows) - added - replaced}")
print(f"Clean readings now: {count()}")
db.close()