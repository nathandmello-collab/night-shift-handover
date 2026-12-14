"""Decide whether an incident was planned."""


def classify(start, end, windows):
    """planned only if the WHOLE incident fits inside one window.

    All values are UTC strings in the same format, so they compare correctly.
    """
    for window_start, window_end in windows:
        if window_start <= start and end <= window_end:
            return "planned"
    return "unplanned"
