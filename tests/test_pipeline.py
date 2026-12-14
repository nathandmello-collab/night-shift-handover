"""Tests for loading, duplicates, late rows and IST conversion."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import database  # noqa: E402
import pipeline  # noqa: E402

KPI = """ingest_seq,ts,cell_id,dl_bytes_total,prb_util,rrc_conn,drop_calls,call_attempts,avail_sec
5,2026-12-07T00:05:00Z,A-1,200,10,1,0,1,300
9,2026-12-07T00:05:00Z,A-1,250,11,1,0,1,300
7,2026-12-07T00:05:00Z,A-1,220,12,1,0,1,300
10,2026-12-07T00:00:00Z,A-1,100,,1,0,1,300
11,2026-12-07T00:00:00Z,B-1,100,0.5,1,0,1,0
"""
CELLS = """cell_id,site_id,cluster,vendor,band_mhz,status,decommissioned_at
A-1,A,CL-01,ALPHA,700,active,
B-1,B,CL-01,CHARLIE,700,active,
"""
MAINTENANCE = """ticket,site_id,activity,start_ist,end_ist
T1,A,Test,2026-12-08 03:00,2026-12-08 06:00
"""


class PipelineTest(unittest.TestCase):
    def load(self, workers):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / "kpi_5min.csv").write_text(KPI)
            (folder / "cells.csv").write_text(CELLS)
            (folder / "maintenance.csv").write_text(MAINTENANCE)
            total, kept, _ = pipeline.run(folder, folder / "t.db", workers)
            db = database.connect(folder / "t.db")
            kpi = db.execute("SELECT * FROM kpi ORDER BY cell_id, ts").fetchall()
            window = db.execute(
                "SELECT start_utc, end_utc FROM maintenance").fetchone()
            db.close()
        return total, kept, kpi, window

    def test_highest_ingest_seq_wins(self):
        total, kept, kpi, _ = self.load(1)
        self.assertEqual((total, kept), (5, 3))
        self.assertEqual(kpi[1][2:4], (9, 250))

    def test_late_row_is_kept_and_empty_prb_is_null(self):
        kpi = self.load(1)[2]
        self.assertEqual(kpi[0][1], "2026-12-07T00:00:00Z")
        self.assertIsNone(kpi[0][4])

    def test_one_and_four_workers_give_same_rows(self):
        self.assertEqual(self.load(1)[2], self.load(4)[2])

    def test_ist_becomes_utc(self):
        self.assertEqual(self.load(1)[3],
                         ("2026-12-07T21:30:00Z", "2026-12-08T00:30:00Z"))


if __name__ == "__main__":
    unittest.main()