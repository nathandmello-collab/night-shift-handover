"""Find cells that are up on day 2 but carry (almost) no traffic.

These limits are our own assumptions, not rules from the assignment.
"""
from datetime import timedelta

import timeutil

MIN_NORMAL_BYTES = 1_000_000  # day 1 must have had at least 1 MB
QUIET_SHARE = 0.01            # day 2 is under 1% of day 1
MIN_INTERVALS = 6             # for at least 30 minutes in a row


def build(db):
    """Fill sleeping_suspects. Returns the number of suspect periods."""
    first = timeutil.parse(db.execute("SELECT MIN(ts) FROM kpi").fetchone()[0])
    day2 = first + timedelta(days=1)

    db.execute("DROP TABLE IF EXISTS sleeping_suspects")
    db.execute("CREATE TABLE sleeping_suspects (cell_id TEXT, start_utc TEXT,"
               " end_utc TEXT, intervals INTEGER, day1_bytes INTEGER,"
               " day2_bytes INTEGER, PRIMARY KEY (cell_id, start_utc))")

    cells = [r[0] for r in db.execute(
        "SELECT cell_id FROM cells WHERE status != 'decommissioned' "
        "ORDER BY cell_id")]
    found = 0
    for cell in cells:
        data = {timeutil.parse(ts): (used, avail) for ts, used, avail in
                db.execute("SELECT t.ts, t.bytes, k.avail_sec FROM traffic t "
                           "JOIN kpi k USING (cell_id, ts) "
                           "WHERE t.cell_id = ? ORDER BY t.ts", (cell,))}
        quiet = {}  # time -> (day 1 bytes, day 2 bytes)
        for t, (used, avail) in data.items():
            before = data.get(t - timedelta(days=1))
            if (t >= day2 and avail > 0 and before
                    and before[0] >= MIN_NORMAL_BYTES
                    and used < before[0] * QUIET_SHARE):
                quiet[t] = (before[0], used)

        for start, end, count in timeutil.runs(sorted(quiet)):
            if count < MIN_INTERVALS:
                continue
            values = [v for t, v in quiet.items() if start <= t < end]
            db.execute("INSERT INTO sleeping_suspects VALUES (?,?,?,?,?,?)",
                       (cell, timeutil.show(start), timeutil.show(end), count,
                        sum(v[0] for v in values), sum(v[1] for v in values)))
            found += 1
    db.commit()
    return found
