import json
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

import app.main as m
from fastapi.routing import iter_route_contexts
from app.ratelimit import RateLimiter


class EmergencyStopTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        m.Base.metadata.create_all(self.engine)

    def tearDown(self):
        self.engine.dispose()

    def test_emergency_stop_blocks_buys_even_within_user_limits(self):
        with Session(self.engine) as db:
            db.add(m.RiskPolicy(user_configured=True, user_id="u1", max_trade_usd=50, max_open_positions=5, daily_loss_limit_usd=100, daily_profit_target_usd=500))
            db.commit()
            _, ok = m._risk_guard(db, "u1", 10)
            self.assertTrue(ok["allowed"])
            db.add(m.EmergencyStop(user_id="u1", active=True, reason="test"))
            db.commit()
            _, blocked = m._risk_guard(db, "u1", 10)
            self.assertFalse(blocked["allowed"])
            self.assertIn("EMERGENCY_STOP_ACTIVE", blocked["reasons"])

    def test_emergency_stop_is_per_account(self):
        with Session(self.engine) as db:
            db.add(m.EmergencyStop(user_id="a", active=True))
            db.commit()
            self.assertTrue(m._emergency_stop_active(db, "a"))
            self.assertFalse(m._emergency_stop_active(db, "b"))

    def test_set_endpoint_validates_flag_type(self):
        with self.assertRaises(HTTPException) as ctx:
            m.set_emergency_stop({"active": "yes"}, {"id": "u1"})
        self.assertEqual(ctx.exception.status_code, 400)


class AuditLogTests(unittest.TestCase):
    def test_audit_redacts_secret_like_keys_but_keeps_token_mint(self):
        original = m.engine
        m.engine = create_engine("sqlite://")
        try:
            m.Base.metadata.create_all(m.engine)
            m._audit("u1", "TEST", {"token_mint": "Mint111", "private_key": "SHOULD_NOT_APPEAR", "signed_transaction": "AAAA", "otp": "123456"})
            with Session(m.engine) as db:
                row = db.query(m.AuditLog).one()
                detail = json.loads(row.detail)
                self.assertEqual(detail["token_mint"], "Mint111")
                self.assertEqual(detail["private_key"], "[redacted]")
                self.assertEqual(detail["signed_transaction"], "[redacted]")
                self.assertEqual(detail["otp"], "[redacted]")
                self.assertNotIn("SHOULD_NOT_APPEAR", row.detail)
        finally:
            m.engine.dispose()
            m.engine = original


class RateLimiterTests(unittest.TestCase):
    def test_blocks_after_limit_and_recovers_after_window(self):
        rl = RateLimiter()
        for i in range(3):
            self.assertTrue(rl.allow("k", 3, now=100.0 + i))
        self.assertFalse(rl.allow("k", 3, now=103.0))
        self.assertTrue(rl.allow("k", 3, now=170.0))

    def test_keys_are_independent(self):
        rl = RateLimiter()
        self.assertTrue(rl.allow("a", 1, now=1.0))
        self.assertFalse(rl.allow("a", 1, now=2.0))
        self.assertTrue(rl.allow("b", 1, now=2.0))

    def test_new_routes_are_registered(self):
        routes = {(meth, r.path) for r in iter_route_contexts(m.app.routes) for meth in (getattr(r, "methods", None) or set())}
        for expected in [("GET", "/me/trading/emergency-stop"), ("POST", "/me/trading/emergency-stop"), ("GET", "/me/audit-log")]:
            self.assertIn(expected, routes)


if __name__ == "__main__":
    unittest.main()
