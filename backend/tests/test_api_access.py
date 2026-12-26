"""Regression tests for account gating on public-source intelligence APIs."""
import unittest

from fastapi.routing import iter_route_contexts
from app.main import app, require_standard_access


class IntelligenceApiAccessTests(unittest.TestCase):
    def test_crawler_routes_require_standard_entitlement(self):
        self.assert_route_is_gated("/crawler/scan")
        self.assert_route_is_gated("/crawler/search")
        self.assert_route_is_gated("/crawler/new-launches")
        self.assert_route_is_gated("/crawler/x-search")
        self.assert_route_is_gated("/crawler/chart/{chain_id}/{pool_address}")

    def test_wallet_routes_require_standard_entitlement(self):
        self.assert_route_is_gated("/wallet/solana/{address}")
        self.assert_route_is_gated("/wallet/token/solana/{mint}")
        self.assert_route_is_gated("/me/portfolio")

    def assert_route_is_gated(self, path):
        route = next((r for r in iter_route_contexts(app.routes) if getattr(r, "path", None) == path), None)
        self.assertIsNotNone(route, "Expected route missing: " + path)
        dependencies = getattr(getattr(route, "dependant", None), "dependencies", [])
        self.assertTrue(
            any(dependency.call is require_standard_access for dependency in dependencies),
            path + " must enforce authenticated standard entitlement",
        )


if __name__ == "__main__":
    unittest.main()
