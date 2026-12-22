"""Per-chain limits, trial repeat prevention and the optional assistant language model."""
import json
import os
import unittest
from datetime import datetime, timezone
from unittest import mock

from fastapi import HTTPException
from sqlalchemy.orm import Session

import app.main as m
from app import assistant as ai
from app import assistant_llm as llm
from tests.test_billing_push_prefs import DbCase

LIMITS = {"max_trade_usd": 100, "max_open_positions": 5, "daily_loss_limit_usd": 50, "daily_profit_target_usd": 50}
ENV = {"ASSISTANT_LLM_BASE_URL": "https://llm.example/v1", "ASSISTANT_LLM_API_KEY": "k", "ASSISTANT_LLM_MODEL": "x"}


def signal(token):
    return {"chainId": "solana", "tokenAddress": token, "setup": "LONG_SETUP", "priceUsd": 1,
            "liquidityUsd": 90000, "volume24h": 90000, "riskFlags": []}


class ChainSettingsTests(DbCase):
    def setUp(self):
        super().setUp()
        self.make_user(paid_days=30)
        m.update_my_risk_settings(dict(LIMITS), self.uid)

    def reasons(self, amount, chain):
        with Session(self.engine) as db:
            return m._risk_guard(db, "u1", amount, chain=chain)[1]["reasons"]

    def test_unset_chain_uses_global_limits_and_default_slippage(self):
        self.assertEqual(self.reasons(90, "solana"), [])
        with Session(self.engine) as db:
            self.assertEqual(m._chain_slippage_bps(db, "u1", "solana"), 100)

    def test_chain_switch_and_limit_only_affect_that_chain(self):
        m.update_chain_settings("bsc", {"enabled": False, "max_trade_usd": 10, "max_slippage_bps": 250}, self.uid)
        self.assertEqual(self.reasons(20, "bsc"), ["CHAIN_TRADING_DISABLED", "TRADE_AMOUNT_EXCEEDS_CHAIN_LIMIT"])
        self.assertEqual(self.reasons(20, "solana"), [])
        with Session(self.engine) as db:
            self.assertEqual(m._chain_slippage_bps(db, "u1", "bsc"), 250)

    def test_invalid_values_are_rejected(self):
        for body in ({"max_slippage_bps": 0}, {"max_slippage_bps": 1.5}, {"max_slippage_bps": 9999},
                     {"max_trade_usd": -1}, {"max_trade_usd": "nan"}, {"enabled": "yes"}):
            with self.assertRaises(HTTPException):
                m.update_chain_settings("solana", body, self.uid)
        with self.assertRaises(HTTPException):
            m.update_chain_settings("base", {}, self.uid)


class TrialRepeatTests(DbCase):
    def test_evening_slot_does_not_repeat_the_morning_token(self):
        self.make_user()
        rows = {"signals": [signal("A"), signal("B")]}
        day = datetime.now(timezone.utc).date().isoformat()
        with Session(self.engine) as db:
            db.add(m.TrialSignalDelivery(user_id="u1", local_date=day, slot="10:00", timezone_name="UTC",
                                         signal_json=json.dumps(signal("A"))))
            db.commit()
        with mock.patch.object(m, "_trial_due_slots", lambda now: ["10:00", "19:00"]), \
                mock.patch("app.crawler.live_technical_signals", lambda **kw: rows):
            out = m.my_trial_recommendations("UTC", self.uid)
        self.assertEqual([r["signal"]["tokenAddress"] for r in out["recommendations"]], ["A", "B"])

    def test_slot_stays_empty_when_only_a_repeat_qualifies(self):
        self.make_user()
        with Session(self.engine) as db:
            db.add(m.TrialSignalDelivery(user_id="u1", local_date=datetime.now(timezone.utc).date().isoformat(),
                                         slot="10:00", timezone_name="UTC", signal_json=json.dumps(signal("A"))))
            db.commit()
        with mock.patch.object(m, "_trial_due_slots", lambda now: ["10:00", "19:00"]), \
                mock.patch("app.crawler.live_technical_signals", lambda **kw: {"signals": [signal("A")]}):
            out = m.my_trial_recommendations("UTC", self.uid)
        self.assertEqual(out["count"], 1)


class AssistantModelTests(unittest.TestCase):
    persona = ai.IDENTITIES["JARVIS"]

    def test_off_without_settings_or_https(self):
        with mock.patch.dict(os.environ, {**ENV, "ASSISTANT_LLM_BASE_URL": "http://llm.example"}):
            self.assertIsNone(llm.answer("hi", self.persona, "en", post=lambda *a: self.fail("called")))

    def test_sends_only_the_question_and_returns_the_reply(self):
        seen = {}

        def post(url, payload, key):
            seen.update(url=url, payload=payload)
            return {"choices": [{"message": {"content": " Hello. "}}]}

        with mock.patch.dict(os.environ, ENV):
            self.assertEqual(llm.answer("what is liquidity", self.persona, "fr", post=post), "Hello.")
        self.assertEqual(seen["url"], "https://llm.example/v1/chat/completions")
        self.assertEqual(seen["payload"]["messages"][1], {"role": "user", "content": "what is liquidity"})
        self.assertNotIn("tools", seen["payload"])

    def test_provider_failure_returns_none(self):
        def post(*a):
            raise OSError("down")

        with mock.patch.dict(os.environ, ENV):
            self.assertIsNone(llm.answer("hi", self.persona, "en", post=post))
