from time import monotonic

class RateLimiter:
    def __init__(self, interval=0.7, clock=monotonic):
        self.interval, self.clock, self._last = interval, clock, {}

    def allow(self, user_id):
        now = self.clock()
        previous = self._last.get(user_id)
        if previous is not None and now - previous < self.interval:
            return False
        self._last[user_id] = now
        return True

    def cleanup(self, max_age=7200):
        now = self.clock()
        for key in [k for k, v in self._last.items() if now - v >= max_age]:
            del self._last[key]
