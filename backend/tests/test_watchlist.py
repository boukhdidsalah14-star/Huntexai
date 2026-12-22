"""Regression tests for persistent, account-scoped watchlists."""
import unittest

from fastapi.routing import iter_route_contexts
from app.main import app, require_standard_access


class WatchlistRouteTests(unittest.TestCase):
    def test_watchlist_routes_require_signed_in_standard_account(self):
        expected = {
            ("GET", "/me/watchlist"),
            ("POST", "/me/watchlist"),
            ("DELETE", "/me/watchlist/{item_id}"),
        }
        found = set()
        for route in iter_route_contexts(app.routes):
            path = getattr(route, "path", None)
            methods = getattr(route, "methods", set()) or set()
            if path in {p for _, p in expected}:
                dependencies = getattr(getattr(route, "dependant", None), "dependencies", [])
                self.assertTrue(
                    any(dependency.call is require_standard_access for dependency in dependencies),
                    path + " must require the authenticated standard entitlement",
                )
                found.update((method, path) for method in methods)
        self.assertTrue(expected.issubset(found), "One or more watchlist API routes are missing.")

    def test_watchlist_model_is_account_scoped_and_unique(self):
        from app.main import WatchlistItem
        constraints = list(WatchlistItem.__table__.constraints)
        unique = [c for c in constraints if getattr(c, "name", None) == "uq_watchlist_user_chain_token"]
        self.assertEqual(len(unique), 1)
        self.assertEqual(
            {column.name for column in unique[0].columns},
            {"user_id", "chain_id", "token_address"},
        )


if __name__ == "__main__":
    unittest.main()
