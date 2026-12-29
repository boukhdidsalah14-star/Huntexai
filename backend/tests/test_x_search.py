import os
import unittest
from unittest.mock import patch

from app.crawler import _normalise_x_posts, x_social_search


class XSearchTests(unittest.TestCase):
    def test_missing_authorised_token_returns_explicit_unavailable_state(self):
        with patch.dict(os.environ, {"X_BEARER_TOKEN": ""}):
            result = x_social_search("pepe", 20)
        self.assertFalse(result["ok"])
        self.assertEqual(result["dataState"], "UNAVAILABLE")
        self.assertEqual(result["posts"], [])
        self.assertIn("X_BEARER_TOKEN", result["sourceErrors"]["x"])

    def test_normalises_official_x_posts_and_author_metrics(self):
        payload = {
            "data": [{
                "id": "123", "text": "PEPE market discussion", "author_id": "u1",
                "created_at": "2026-12-29T12:00:00Z", "lang": "en",
                "public_metrics": {"like_count": 5, "retweet_count": 2, "reply_count": 1, "quote_count": 0},
            }],
            "includes": {"users": [{"id": "u1", "name": "Trader", "username": "trader", "profile_image_url": "https://img.example/a.png"}]},
        }
        rows = _normalise_x_posts(payload, 10)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["platform"], "x")
        self.assertEqual(rows[0]["author"]["username"], "trader")
        self.assertEqual(rows[0]["metrics"]["likes"], 5)
        self.assertEqual(rows[0]["url"], "https://x.com/trader/status/123")

    def test_ignores_malformed_post_rows(self):
        self.assertEqual(_normalise_x_posts({"data": [None, {}, {"id": "1"}]}), [])


if __name__ == "__main__":
    unittest.main()
