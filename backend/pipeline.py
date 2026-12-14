"""Load the CSV files into SQLite using several worker processes.

Run:  python backend/pipeline.py --workers 4
The CSV files are only read, never changed.
"""
import argparse
import csv
import multiprocessing as mp
import queue
import tempfile
import time
import zlib
from datetime import datetime, timedelta
from pathlib import Path

import database

BATCH_SIZE = 1000   # rows sent to a worker at a time
QUEUE_LIMIT = 20    # batches waiting per worker, so memory stays small

COLUMNS = ["cell_id", "ts", "ingest_seq", "dl_bytes_total", "prb_util",
           "rrc_conn", "drop_calls", "call_attempts", "avail_sec"]

# Insert a reading. If (cell_id, ts) already exists, replace it only when
# the new row has a higher ingest_seq.
UPSERT = f"""
INSERT INTO kpi ({", ".join(COLUMNS)})
VALUES ({", ".join("?" * len(COLUMNS))})
ON CONFLICT (cell_id, ts) DO UPDATE SET
    {", ".join(f"{c} = excluded.{c}" for c in COLUMNS[2:])}
WHERE excluded.ingest_seq > kpi.ingest_seq
"""


def read_rows(path):
    """Yield one CSV row at a time, so the file is never fully in memory."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def to_record(row):
    """Order the values like COLUMNS. An empty PRB becomes NULL."""
    return tuple(row[c] if row[c] != "" else None for c in COLUMNS)


def worker(inbox, part_path):
    """Save batches into this worker's own database until told to stop."""
    db = database.connect(part_path)
    db.execute(database.KPI_TABLE)
    while (batch := inbox.get()) is not None:
        db.executemany(UPSERT, batch)
        db.commit()
    db.close()


def send(inbox, item, process):
    """Put an item on a queue, but fail instead of hanging if a worker died."""
    while True:
        try:
            inbox.put(item, timeout=1)
            return
        except queue.Full:
            if not process.is_alive():
                raise RuntimeError("A worker process stopped unexpectedly")


def feed_workers(kpi_path, part_paths):
    """Stream the KPI file and share rows between workers by cell_id.

    One cell always goes to the same worker, so all copies of a reading are
    compared in one place. Returns the number of rows read.
    """
    count = len(part_paths)
    inboxes = [mp.Queue(maxsize=QUEUE_LIMIT) for _ in range(count)]
    processes = [mp.Process(target=worker, args=(q, p), daemon=True)
                 for q, p in zip(inboxes, part_paths)]
    for process in processes:
        process.start()

    batches = [[] for _ in range(count)]
    total = 0
    for row in read_rows(kpi_path):
        total += 1
        n = zlib.crc32(row["cell_id"].encode()) % count
        batches[n].append(to_record(row))
        if len(batches[n]) == BATCH_SIZE:
            send(inboxes[n], batches[n], processes[n])
            batches[n] = []

    for inbox, batch, process in zip(inboxes, batches, processes):
        if batch:
            send(inbox, batch, process)
        send(inbox, None, process)  # None means "no more rows"
    for process in processes:
        process.join()
        if process.exitcode != 0:
            raise RuntimeError("A worker process failed")
    return total


def ist_to_utc(text):
    """IST is UTC+05:30, so subtract that to get UTC."""
    ist = datetime.strptime(text, "%Y-%m-%d %H:%M")
    return (ist - timedelta(hours=5, minutes=30)).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_reference_files(db, data_dir):
    """Load the two small files: cells and maintenance."""
    db.executescript(database.OTHER_TABLES)
    db.executemany(
        "INSERT INTO cells VALUES (:cell_id, :site_id, :cluster, :vendor, "
        ":band_mhz, :status, :decommissioned_at)",
        read_rows(data_dir / "cells.csv"))
    db.executemany(
        "INSERT INTO maintenance VALUES (?, ?, ?, ?, ?)",
        ((r["ticket"], r["site_id"], r["activity"],
          ist_to_utc(r["start_ist"]), ist_to_utc(r["end_ist"]))
         for r in read_rows(data_dir / "maintenance.csv")))
    db.commit()


def run(data_dir, db_path, workers):
    """Build a fresh database. Returns (rows read, rows kept, seconds)."""
    data_dir, db_path = Path(data_dir), Path(db_path)
    start = time.perf_counter()
    with tempfile.TemporaryDirectory() as temp:
        parts = [str(Path(temp) / f"part{i}.db") for i in range(workers)]
        total = feed_workers(data_dir / "kpi_5min.csv", parts)

        db_path.unlink(missing_ok=True)
        db = database.connect(db_path)
        db.execute(database.KPI_TABLE)
        load_reference_files(db, data_dir)
        for part in parts:
            db.execute("ATTACH DATABASE ? AS part", (part,))
            db.execute("INSERT INTO kpi SELECT * FROM part.kpi")
            db.commit()
            db.execute("DETACH DATABASE part")
        kept = db.execute("SELECT COUNT(*) FROM kpi").fetchone()[0]
        db.close()
    return total, kept, time.perf_counter() - start


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--data", default="data")
    parser.add_argument("--db", default="night_shift.db")
    args = parser.parse_args()

    total, kept, seconds = run(args.data, args.db, args.workers)
    print(f"Workers: {args.workers}")
    print(f"Rows read: {total}")
    print(f"Rows kept: {kept}")
    print(f"Duplicates removed: {total - kept}")
    print(f"Time: {seconds:.2f} s ({total / seconds:,.0f} rows/s)")