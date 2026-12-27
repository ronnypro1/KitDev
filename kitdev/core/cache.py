"""Small bounded TTL cache for transient runtime bookkeeping."""
from collections import OrderedDict
import time


class TTLCache:
    def __init__(self, limit, ttl):
        self.limit = limit
        self.ttl = ttl
        self._entries = OrderedDict()

    def _prune(self):
        now = time.monotonic()
        while self._entries and next(iter(self._entries.values())) <= now:
            self._entries.popitem(last=False)

    def __len__(self):
        self._prune()
        return len(self._entries)

    def __contains__(self, key):
        self._prune()
        return key in self._entries

    def add(self, key):
        self._prune()
        self._entries.pop(key, None)
        self._entries[key] = time.monotonic() + self.ttl
        while len(self._entries) > self.limit:
            self._entries.popitem(last=False)

    def discard(self, key):
        self._entries.pop(key, None)
