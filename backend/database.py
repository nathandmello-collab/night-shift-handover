"""SQLite tables for the project."""
import sqlite3

KPI_TABLE = """
CREATE TABLE IF NOT EXISTS kpi (
    cell_id TEXT, ts TEXT, ingest_seq INTEGER, dl_bytes_total INTEGER,
    prb_util REAL, rrc_conn INTEGER, drop_calls INTEGER,
    call_attempts INTEGER, avail_sec INTEGER,
    PRIMARY KEY (cell_id, ts)
)"""

OTHER_TABLES = """
CREATE TABLE cells (
    cell_id TEXT PRIMARY KEY, site_id TEXT, cluster TEXT, vendor TEXT,
    band_mhz INTEGER, status TEXT, decommissioned_at TEXT
);
CREATE TABLE maintenance (
    ticket TEXT PRIMARY KEY, site_id TEXT, activity TEXT,
    start_utc TEXT, end_utc TEXT
);
"""


def connect(path):
    """Open (or create) a database file."""
    return sqlite3.connect(path)