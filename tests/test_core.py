import unittest
from utils.state import StateStore
from utils.rate_limit import RateLimiter

class CoreTests(unittest.TestCase):
    def test_states_isolated_and_expire(self):
        now = [0]
        store = StateStore(ttl=10, clock=lambda: now[0])
        store.set(1, {'game': 'a'})
        now[0] = 5
        store.set(2, {'game': 'b'})
        now[0] = 10
        self.assertIsNone(store.get(1))
        self.assertEqual(store.get(2)['game'], 'b')
        now[0] = 15
        self.assertEqual(store.cleanup(), 1)

    def test_rate_limit_per_user(self):
        now = [0.0]
        limiter = RateLimiter(interval=0.7, clock=lambda: now[0])
        self.assertTrue(limiter.allow(1))
        self.assertFalse(limiter.allow(1))
        self.assertTrue(limiter.allow(2))
        now[0] = 0.7
        self.assertTrue(limiter.allow(1))

if __name__ == '__main__':
    unittest.main()
