import unittest

from app.ratelimit import RateLimiter, RouteLimits, client_ip


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class RateLimiterTests(unittest.TestCase):
    def test_blocks_after_limit_and_recovers(self):
        clock = Clock()
        limiter = RateLimiter(3, 60, clock)
        self.assertTrue(all(limiter.check("ip")[0] for _ in range(3)))
        allowed, retry = limiter.check("ip")
        self.assertFalse(allowed)
        self.assertGreaterEqual(retry, 1)
        clock.now += 61
        self.assertTrue(limiter.check("ip")[0])

    def test_keys_are_independent(self):
        limiter = RateLimiter(1, 60, Clock())
        self.assertTrue(limiter.check("a")[0])
        self.assertTrue(limiter.check("b")[0])
        self.assertFalse(limiter.check("a")[0])

    def test_sliding_window_releases_oldest_first(self):
        clock = Clock()
        limiter = RateLimiter(2, 10, clock)
        limiter.check("k")
        clock.now += 6
        limiter.check("k")
        self.assertFalse(limiter.check("k")[0])
        clock.now += 5  # first hit (t=0) is now 11s old, second is 5s old
        self.assertTrue(limiter.check("k")[0])

    def test_memory_is_bounded(self):
        clock = Clock()
        limiter = RateLimiter(1, 1, clock, max_keys=10)
        for i in range(50):
            limiter.check("ip%d" % i)
            clock.now += 2
        self.assertLessEqual(len(limiter._hits), 12)


class RouteLimitsTests(unittest.TestCase):
    def test_prefix_budgets_are_separate(self):
        limits = RouteLimits([("/market", 1, 60)], (5, 60), Clock())
        self.assertTrue(limits.check("/market/search", "1.1.1.1")[0])
        self.assertFalse(limits.check("/market/sections/new", "1.1.1.1")[0])
        self.assertTrue(limits.check("/other", "1.1.1.1")[0])

    def test_client_ip_prefers_first_forwarded_hop(self):
        self.assertEqual(client_ip({"x-forwarded-for": "9.9.9.9, 10.0.0.1"}), "9.9.9.9")
        self.assertEqual(client_ip({}, "5.5.5.5"), "5.5.5.5")


if __name__ == "__main__":
    unittest.main()
