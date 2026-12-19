import threading
import time


class LoginRateLimiter:
    def __init__(self, window_seconds=300, max_failures=5, clock=None):
        self.window_seconds = window_seconds
        self.max_failures = max_failures
        self.clock = clock or time.monotonic
        self.failures = {}
        self.locked_until = {}
        self.lock = threading.Lock()

    def is_locked(self, email):
        key = email.lower()
        now = self.clock()
        with self.lock:
            until = self.locked_until.get(key)
            if until is not None and now >= until:
                self.locked_until.pop(key, None)
                self.failures.pop(key, None)
                return False
            return until is not None and now < until

    def record_failure(self, email):
        key = email.lower()
        now = self.clock()
        with self.lock:
            count = self.failures.get(key, 0) + 1
            self.failures[key] = count
            if count >= self.max_failures:
                self.locked_until[key] = now + self.window_seconds

    def record_success(self, email):
        key = email.lower()
        with self.lock:
            self.failures.pop(key, None)
            self.locked_until.pop(key, None)
