"""A small per-process cache for calculations over a whole ledger.

Callers pass ``fingerprint`` (a hash of the ledger's contents); the same fingerprint means the same
data, so the last result is reused. Without a fingerprint nothing is cached.
"""

from __future__ import annotations

from collections import OrderedDict
from functools import wraps
from threading import Lock

import pandas as pd

MAX_ENTRIES = 32


def cache_data(function):
    results: OrderedDict = OrderedDict()
    lock = Lock()

    @wraps(function)
    def wrapper(frame, *args, fingerprint=None, **kwargs):
        if fingerprint is None:
            return function(frame, *args, **kwargs)
        key = (fingerprint, args, tuple(sorted(kwargs.items())))
        with lock:
            found = results.get(key)
        if found is None:
            found = function(frame, *args, fingerprint=fingerprint, **kwargs)
            with lock:
                results[key] = found
                while len(results) > MAX_ENTRIES:
                    results.popitem(last=False)
        # Tables are copied so one caller's edits can't leak into the next.
        return found.copy() if isinstance(found, pd.DataFrame) else found

    return wrapper
