"""Canonical USD unit tests.

HUNTX stores and returns every monetary value as USD in dollars (never cents).
A stored/configured 200 dollars must display as "$200.00", not "$2.00".
"""
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.main import Base, RiskPolicy, _risk_guard, _risk_payload
from app.money import cents_to_usd, format_usd, parse_usd, usd_to_cents


class MoneyUnitTests(unittest.TestCase):
    def test_format_200_dollars_is_200_point_00(self):
        self.assertEqual(format_usd(200), "$200.00")
        self.assertEqual(format_usd("200"), "$200.00")
        self.assertEqual(format_usd(200.0), "$200.00")
        self.assertNotEqual(format_usd(200), "$2.00")

    def test_parse_usd_keeps_dollar_value(self):
        self.assertEqual(parse_usd("200"), 200.0)
        self.assertEqual(parse_usd(200), 200.0)
        self.assertEqual(parse_usd("2.50"), 2.5)
        for bad in (None, True, 0, -5, "abc", float("nan"), float("inf"), "1.234"):
            with self.assertRaises(ValueError):
                parse_usd(bad)

    def test_cents_conversion_happens_once(self):
        self.assertEqual(cents_to_usd(20000), 200.0)
        self.assertEqual(usd_to_cents(200.0), 20000)
        for dollars in (200, 2, 75.25, 0.01):
            self.assertAlmostEqual(cents_to_usd(usd_to_cents(dollars)), dollars, places=6)

    def test_risk_setting_round_trip_through_database_keeps_meaning(self):
        test_engine = create_engine("sqlite://")
        Base.metadata.create_all(test_engine)
        with Session(test_engine) as db:
            db.add(RiskPolicy(
                user_id="money-round-trip",
                max_trade_usd=parse_usd("200"),
                max_open_positions=3,
                daily_loss_limit_usd=parse_usd("25"),
                daily_profit_target_usd=parse_usd("50"),
            ))
            db.commit()
            row = db.get(RiskPolicy, "money-round-trip")
            self.assertEqual(row.max_trade_usd, 200.0)
            payload = _risk_payload(row)
            self.assertEqual(payload["unit"], "USD")
            self.assertEqual(payload["max_trade_usd"], 200.0)
            self.assertEqual(payload["display"]["max_trade"], "$200.00")
            self.assertEqual(payload["display"]["daily_loss_limit"], "$25.00")
            self.assertEqual(payload["display"]["daily_profit_target"], "$50.00")
            _, allowed = _risk_guard(db, "money-round-trip", 199.99)
            _, blocked = _risk_guard(db, "money-round-trip", 200.01)
            self.assertTrue(allowed["allowed"])
            self.assertEqual(allowed["max_trade_usd"], 200.0)
            self.assertFalse(blocked["allowed"])
            self.assertIn("TRADE_AMOUNT_EXCEEDS_USER_LIMIT", blocked["reasons"])
        test_engine.dispose()


if __name__ == "__main__":
    unittest.main()
