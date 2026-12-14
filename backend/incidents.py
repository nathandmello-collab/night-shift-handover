"""Find down periods and merge them into site incidents."""
from collections import defaultdict

import maintenance
import timeutil

MIN_INTERVALS = 3  # at least 3 down readings in a row


def merge_overlapping(periods):
    """Merge (start, end, cell) periods that overlap in time.

    Periods that only touch (one ends when the next starts) stay separate.
    """
    merged = []
    for start, end, cell in sorted(periods):
        if merged and start < merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
            merged[-1][2].add(cell)
        else:
            merged.append([start, end, {cell}])
    return merged


def build(db):
    """Fill the incidents table. Returns the number planned and unplanned."""
    down = defaultdict(list)  # cell_id -> times where avail_sec == 0
    for cell, ts in db.execute(
            "SELECT cell_id, ts FROM kpi WHERE avail_sec = 0 "
            "ORDER BY cell_id, ts"):
        down[cell].append(timeutil.parse(ts))

    site_of = dict(db.execute("SELECT cell_id, site_id FROM cells"))
    by_site = defaultdict(list)
    for cell, times in down.items():
        for start, end, count in timeutil.runs(times):
            if count >= MIN_INTERVALS:
                by_site[site_of[cell]].append((start, end, cell))

    windows = defaultdict(list)
    for site, start, end in db.execute(
            "SELECT site_id, start_utc, end_utc FROM maintenance"):
        windows[site].append((start, end))

    db.execute("DROP TABLE IF EXISTS incidents")
    db.execute("CREATE TABLE incidents (id INTEGER PRIMARY KEY, site_id TEXT,"
               " start_utc TEXT, end_utc TEXT, cells TEXT, kind TEXT)")
    totals = {"planned": 0, "unplanned": 0}
    for site in sorted(by_site):
        for start, end, cells in merge_overlapping(by_site[site]):
            start, end = timeutil.show(start), timeutil.show(end)
            kind = maintenance.classify(start, end, windows[site])
            totals[kind] += 1
            db.execute("INSERT INTO incidents (site_id, start_utc, end_utc,"
                       " cells, kind) VALUES (?, ?, ?, ?, ?)",
                       (site, start, end, ",".join(sorted(cells)), kind))
    db.commit()
    return totals
