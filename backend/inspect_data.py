"""Phase 1: inspect the CSV files. Reads only, never changes them.

Run from the project root:  python backend/inspect_data.py
(or pass another data folder: python backend/inspect_data.py path/to/data)
"""
import csv
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

DATA_DIR = Path(sys.argv[1] if len(sys.argv) > 1 else "data")
FILES = ["kpi_5min.csv", "cells.csv", "maintenance.csv"]


def read_rows(path):
    """Yield one row at a time (streaming). utf-8-sig removes Excel's BOM."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        yield from csv.DictReader(f)


def guess_type(value):
    """Name the simplest type that can hold this text value."""
    for name, convert in (("int", int), ("float", float)):
        try:
            convert(value)
            return name
        except ValueError:
            pass
    return "text"


def to_seconds(text):
    """Turn a timestamp into seconds. Handles epoch numbers and ISO text."""
    try:
        number = float(text)
        return number / 1000 if number > 1e11 else number  # milliseconds
    except ValueError:
        pass
    try:
        return datetime.fromisoformat(text.strip().replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def profile(path):
    """Print columns, types, samples and missing values for one file."""
    total = 0
    missing, types, samples = Counter(), defaultdict(Counter), defaultdict(list)
    columns = []
    for row in read_rows(path):
        total += 1
        columns = list(row.keys())
        for col, value in row.items():
            if value is None or not value.strip():
                missing[col] += 1
                continue
            types[col][guess_type(value)] += 1
            if len(samples[col]) < 3 and value not in samples[col]:
                samples[col].append(value)
    print(f"\n=== {path.name}: {total} data rows ===")
    for col in columns:
        print(f"  {col}: types={dict(types[col])} missing={missing[col]} "
              f"samples={samples[col]}")


def check_duplicates_and_lateness(path):
    """Find repeated (cell_id, ts) keys and rows that arrive out of order.

    Lateness = newest timestamp seen so far in the file minus this row's
    timestamp. This assumes file order is arrival order.
    """
    first_seen = {}  # (cell_id, ts) -> the row's values without ingest_seq
    exact = conflicting = late = over_2h = bad_ts = 0
    newest, max_delay = None, 0
    for row in read_rows(path):
        key = (row["cell_id"], row["ts"])
        values = hash(tuple(v for k, v in row.items() if k != "ingest_seq"))
        if key not in first_seen:
            first_seen[key] = values
        elif first_seen[key] == values:
            exact += 1
        else:
            conflicting += 1

        seconds = to_seconds(row["ts"])
        if seconds is None:
            bad_ts += 1
            continue
        if newest is None or seconds > newest:
            newest = seconds
        else:
            delay = newest - seconds
            if delay > 0:
                late += 1
                max_delay = max(max_delay, delay)
                if delay > 7200:
                    over_2h += 1

    print("\n=== Duplicates and late arrivals ===")
    print(f"  unique (cell_id, ts) keys: {len(first_seen)}")
    print(f"  extra rows, same values as first copy: {exact}")
    print(f"  extra rows, different values from first copy: {conflicting}")
    print(f"  out-of-order rows: {late}")
    print(f"  largest delay (minutes): {max_delay / 60:.1f}")
    print(f"  rows more than 2 hours late: {over_2h}")
    print(f"  unreadable timestamps: {bad_ts}")


def percentile(ordered, fraction):
    """Value found at the given fraction of a sorted list."""
    return ordered[int(fraction * (len(ordered) - 1))]


def check_prb_by_vendor(kpi_path, cells_path):
    """Show how PRB values are distributed for each vendor (raw rows)."""
    first_kpi = next(read_rows(kpi_path))
    first_cell = next(read_rows(cells_path))
    prb_columns = [c for c in first_kpi if "prb" in c.lower()]
    vendor_columns = [c for c in first_cell if "vendor" in c.lower()]
    kpi_vendor = [c for c in first_kpi if "vendor" in c.lower()]
    print("\n=== PRB by vendor ===")
    if not prb_columns or not (vendor_columns or kpi_vendor):
        print("  Could not find a PRB or vendor column. Check the headers above.")
        return

    vendor_of = {}
    if vendor_columns:
        vendor_of = {r["cell_id"]: r[vendor_columns[0]]
                     for r in read_rows(cells_path)}

    for column in prb_columns:
        values, empty, bad = defaultdict(list), Counter(), Counter()
        for row in read_rows(kpi_path):
            vendor = (row[kpi_vendor[0]] if kpi_vendor
                      else vendor_of.get(row["cell_id"], "UNKNOWN"))
            text = (row[column] or "").strip()
            if not text:
                empty[vendor] += 1
                continue
            try:
                values[vendor].append(float(text))
            except ValueError:
                bad[vendor] += 1

        print(f"  column: {column}")
        for vendor in sorted(set(values) | set(empty) | set(bad)):
            data = sorted(values[vendor])
            print(f"    {vendor}: count={len(data)} empty={empty[vendor]} "
                  f"non_numeric={bad[vendor]}")
            if data:
                print(f"      min={data[0]} p25={percentile(data, .25)} "
                      f"median={percentile(data, .5)} "
                      f"p75={percentile(data, .75)} "
                      f"p99={percentile(data, .99)} max={data[-1]}")
                print(f"      share <=1: {sum(v <= 1 for v in data) / len(data):.1%}"
                      f"  below 0: {sum(v < 0 for v in data)}"
                      f"  above 100: {sum(v > 100 for v in data)}")


def main():
    missing_files = [n for n in FILES if not (DATA_DIR / n).exists()]
    if missing_files:
        sys.exit(f"Missing in '{DATA_DIR}': {', '.join(missing_files)}")
    for name in FILES:
        profile(DATA_DIR / name)
    kpi = DATA_DIR / "kpi_5min.csv"
    check_duplicates_and_lateness(kpi)
    check_prb_by_vendor(kpi, DATA_DIR / "cells.csv")


if __name__ == "__main__":
    main()