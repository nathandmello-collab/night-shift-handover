"""Run all calculations on night_shift.db.  python backend/calculate.py"""
import sys
from pathlib import Path

import database
import incidents
import performance
import sleeping_cells
import traffic


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "night_shift.db"
    if not Path(path).exists():
        sys.exit("Database not found. Run backend/pipeline.py first.")
    db = database.connect(path)
    print(f"Total traffic: {traffic.build(db):,.3f} GB")
    totals = incidents.build(db)
    print(f"Incidents: {sum(totals.values())} {totals}")
    print(f"Average PRB: {performance.average_prb(db):.2f} %")
    print(f"Sleeping-cell suspect periods: {sleeping_cells.build(db)}")
    print("\ncell_id, start, end, intervals, day1_bytes, day2_bytes")
    for row in db.execute("SELECT * FROM sleeping_suspects ORDER BY "
                          "intervals DESC, cell_id LIMIT 20"):
        print(*row, sep=", ")
    db.close()


if __name__ == "__main__":
    main()
