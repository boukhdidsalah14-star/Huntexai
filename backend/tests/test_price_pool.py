import unittest
from unittest import mock

import app.main as m


class PricePoolTests(unittest.TestCase):
    def test_the_deepest_pool_that_prices_the_token_itself_wins(self):
        pairs = [{"baseToken": {"address": "other"}, "priceUsd": "9999", "liquidity": {"usd": 10 ** 9}},
                 {"baseToken": {"address": "me"}, "priceUsd": "2", "liquidity": {"usd": 500}}]
        with mock.patch.object(m, "_json_request", lambda *a, **k: pairs):
            self.assertEqual(m._dex_pair("me")["priceUsd"], "2")
            self.assertIsNone(m._dex_pair("absent"))


if __name__ == "__main__":
    unittest.main()
