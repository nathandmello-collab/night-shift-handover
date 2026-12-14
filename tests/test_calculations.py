"""Tests for traffic, incidents, maintenance, PRB and sleeping cells."""
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import database  # noqa: E402
import incidents  # noqa: E402
import maintenance  # noqa: E402
import performance  # noqa: E402
import sleeping_cells  # noqa: E402
import timeutil  # noqa: E402
import traffic  # noqa: E402

BASE = datetime(2026, 12, 7)


def make_db(readings):
    """readings: list of (cell, minutes after BASE, counter, avail_sec)."""
    db = database.connect(":memory:")
    db.execute(database.KPI_TABLE)
    db.executescript(database.OTHER_TABLES)
    for cell in {r[0] for r in readings}:
        db.execute("INSERT INTO cells VALUES (?, 'S', 'CL', 'ALPHA', 700,"
                   " 'active', '')", (cell,))
    for cell, minute, counter, avail in readings:
        ts = timeutil.show(BASE + timedelta(minutes=minute))
        db.execute("INSERT INTO kpi VALUES (?,?,1,?,50,1,0,1,?)",
                   (cell, ts, counter, avail))
    return db


class CalculationTest(unittest.TestCase):
    def test_counter_rules(self):
        self.assertEqual(traffic.traffic_delta(None, 500), 0)
        self.assertEqual(traffic.traffic_delta(500, 800), 300)
        self.assertEqual(traffic.traffic_delta(800, 100), 100)

    def test_single_down_reading_or_gap_is_not_an_incident(self):
        db = make_db([("A", 0, 1, 0), ("A", 10, 1, 0)])
        self.assertEqual(sum(incidents.build(db).values()), 0)

    def test_overlapping_cells_make_one_site_incident(self):
        db = make_db([("A", 0, 1, 0), ("A", 5, 1, 0), ("A", 10, 1, 0),
                      ("B", 5, 1, 0), ("B", 10, 1, 0), ("B", 15, 1, 0)])
        self.assertEqual(sum(incidents.build(db).values()), 1)

    def test_planned_needs_whole_incident_inside_window(self):
        windows = [("10", "20")]
        self.assertEqual(maintenance.classify("10", "20", windows), "planned")
        self.assertEqual(maintenance.classify("15", "21", windows), "unplanned")

    def test_charlie_prb_is_scaled(self):
        self.assertEqual(performance.to_percent(0.5, "CHARLIE"), 50)
        self.assertEqual(performance.to_percent(0.5, "ALPHA"), 0.5)

    def test_sleeping_cell(self):
        readings, counter = [], 0
        for i in range(8):               # day 1: busy
            counter += 5_000_000
            readings.append(("A", i * 5, counter, 300))
        for i in range(8):               # day 2: up, but counter is frozen
            readings.append(("A", 1440 + i * 5, counter, 300))
        db = make_db(readings)
        traffic.build(db)
        self.assertEqual(sleeping_cells.build(db), 1)


if __name__ == "__main__":
    unittest.main()
