"""Small thread-safe in-memory cache that never silently expires entries.

Callers decide how stale is too stale (see ``status.classify``), which lets the
service serve the last verified data with an honest CACHED/DELAYED label when a
provider is down instead of returning nothing or inventing values.
"""
from __future__ import annotations

import threading
import time


class SnapshotCache:
    def __init__(self, clock=time.time, max_entries=512):
        self._clock = clock
        self._max = max_entries
        self._data = {}
        self._lock = threading.Lock()

    def set(self, key, value):
        with self._lock:
            self._data[key] = (value, self._clock())
            if len(self._data) > self._max:
                oldest = min(self._data, key=lambda k: self._data[k][1])
                self._data.pop(oldest, None)

    def get(self, key):
        """Return (value, fetched_at_epoch_seconds) or None."""
        with self._lock:
            return self._data.get(key)

    def age(self, key):
        entry = self.get(key)
        return None if entry is None else max(0.0, self._clock() - entry[1])
