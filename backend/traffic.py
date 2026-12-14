"""Turn the running byte counter into traffic per interval."""


def traffic_delta(previous, current):
    """Bytes used since the previous reading.

    previous is None for a cell's first reading (counts as 0).
    A smaller counter means it restarted, so all of current is new traffic.
    """
    if previous is None:
        return 0
    if current >= previous:
        return current - previous
    return current


def build(db):
    """Fill the traffic table. Returns total decimal GB."""
    db.execute("DROP TABLE IF EXISTS traffic")
    db.execute("CREATE TABLE traffic (cell_id TEXT, ts TEXT, bytes INTEGER,"
               " PRIMARY KEY (cell_id, ts))")
    previous = {}  # cell_id -> last counter value
    rows = []
    # Sorted by time, so late rows are already in their correct place.
    for cell, ts, counter in db.execute(
            "SELECT cell_id, ts, dl_bytes_total FROM kpi ORDER BY cell_id, ts"):
        rows.append((cell, ts, traffic_delta(previous.get(cell), counter)))
        previous[cell] = counter
    db.executemany("INSERT INTO traffic VALUES (?, ?, ?)", rows)
    db.commit()
    return sum(r[2] for r in rows) / 1_000_000_000
