"""Small helpers for the UTC timestamps."""
from datetime import datetime, timedelta

FORMAT = "%Y-%m-%dT%H:%M:%SZ"
INTERVAL = timedelta(minutes=5)


def parse(text):
    return datetime.strptime(text, FORMAT)


def show(moment):
    return moment.strftime(FORMAT)


def runs(times):
    """Group sorted times into (start, end, count) of back-to-back intervals.

    A gap (for example a missing record) ends the run. end is 5 minutes
    after the last reading in the run.
    """
    result = []
    for t in times:
        if result and result[-1][1] == t:
            start, _, count = result[-1]
            result[-1] = (start, t + INTERVAL, count + 1)
        else:
            result.append((t, t + INTERVAL, 1))
    return result
