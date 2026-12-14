"""Average PRB utilisation."""

# Vendors that report PRB as a 0-1 fraction (seen in the data inspection).
FRACTION_VENDORS = ("CHARLIE",)


def to_percent(value, vendor):
    """Put every vendor on the 0-100 scale."""
    return value * 100 if vendor in FRACTION_VENDORS else value


def average_prb(db):
    """Average of all non-empty readings, on the 0-100 scale."""
    total, count = 0.0, 0
    for vendor, value in db.execute(
            "SELECT c.vendor, k.prb_util FROM kpi k "
            "JOIN cells c USING (cell_id) WHERE k.prb_util IS NOT NULL"):
        percent = to_percent(value, vendor)
        if 0 <= percent <= 100:
            total += percent
            count += 1
    return total / count if count else None
