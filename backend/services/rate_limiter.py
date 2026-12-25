# This file limits how often one source can do something.

import time

from backend.database import rate_repository
from backend.structures.simple_queue import Queue


class RateLimiter:
    def __init__(self, kind, limit, window_seconds, store=None, clock=time.time):
        self.kind = kind
        self.limit = limit
        self.window_seconds = window_seconds
        self.store = store or rate_repository
        self.clock = clock

    # Sliding window: old attempts leave from the front of the queue.
    # time: O(n), where n is the attempts stored for this source
    def is_blocked(self, source):
        attempts = Queue()
        for event_time in self.store.load_event_times(self.kind, source):
            attempts.enqueue(event_time)
        oldest_allowed = self.clock() - self.window_seconds
        while not attempts.is_empty() and attempts.peek() < oldest_allowed:
            attempts.dequeue()
        return attempts.size() >= self.limit

    def record(self, source):
        now = int(self.clock())
        self.store.add_event(
            self.kind,
            source,
            now,
            now - self.window_seconds,
        )
