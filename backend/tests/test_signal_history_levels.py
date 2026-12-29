import json
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, text

from app.main import _migrate_signal_history_outcomes, _signal_history_snapshot


class SignalHistorySnapshotTests(unittest.TestCase):
    def test_signal_levels_and_risk_evidence_are_saved_with_entry_as_reference(self):
        snapshot = _signal_history_snapshot({
            "entryPrice": "1.25", "referencePrice": "1.20",
            "stopLossPrice": "1.10", "takeProfitPrice": "1.55",
            "riskRewardRatio": 2, "atr14": "0.04",
            "confidenceScore": 82, "confidenceLabel": "HIGH",
            "invalidation": "Close below stop", "riskFlags": ["thin liquidity", "new pool"],
            "marketRiskLevel": "MEDIUM", "dataState": "LIVE",
            "source": "GeckoTerminal OHLCV", "candleTime": 1767000000,
        })
        self.assertEqual(snapshot["reference_price"], 1.25)
        self.assertEqual(snapshot["entry_price"], 1.25)
        self.assertEqual(snapshot["stop_loss_price"], 1.10)
        self.assertEqual(snapshot["take_profit_price"], 1.55)
        self.assertEqual(snapshot["confidence_score"], 82)
        self.assertEqual(snapshot["confidence_label"], "HIGH")
        self.assertEqual(json.loads(snapshot["risk_flags_json"]), ["thin liquidity", "new pool"])
        self.assertEqual(snapshot["data_state"], "LIVE")

    def test_invalid_numbers_and_untrusted_metadata_are_bounded(self):
        snapshot = _signal_history_snapshot({
            "entryPrice": "NaN", "stopLossPrice": "Infinity",
            "confidenceScore": "Infinity", "confidenceLabel": "guaranteed",
            "riskFlags": ["x" * 1000 for _ in range(50)],
            "dataState": "FAKE_LIVE", "source": "s" * 500,
        })
        self.assertIsNone(snapshot["entry_price"])
        self.assertIsNone(snapshot["stop_loss_price"])
        self.assertIsNone(snapshot["confidence_score"])
        self.assertIsNone(snapshot["confidence_label"])
        self.assertIsNone(snapshot["data_state"])
        self.assertLessEqual(len(json.loads(snapshot["risk_flags_json"])), 10)
        self.assertLessEqual(max(map(len, json.loads(snapshot["risk_flags_json"]))), 100)
        self.assertLessEqual(len(snapshot["source"]), 200)

    def test_additive_migration_preserves_existing_signal_history_rows(self):
        test_engine = create_engine("sqlite://")
        with test_engine.begin() as connection:
            connection.exec_driver_sql("CREATE TABLE signal_history (id INTEGER PRIMARY KEY, user_id VARCHAR, signal_id VARCHAR)")
            connection.exec_driver_sql("CREATE TABLE trade_intents (id INTEGER PRIMARY KEY)")
            connection.exec_driver_sql("INSERT INTO signal_history (id, user_id, signal_id) VALUES (1, 'user-1', 'signal-1')")
        with patch("app.main.engine", test_engine):
            _migrate_signal_history_outcomes()
        with test_engine.connect() as connection:
            columns = {row[1] for row in connection.exec_driver_sql("PRAGMA table_info(signal_history)").fetchall()}
            existing = connection.exec_driver_sql("SELECT user_id, signal_id FROM signal_history WHERE id=1").first()
        test_engine.dispose()
        for name in ("entry_price", "stop_loss_price", "take_profit_price", "confidence_score", "risk_flags_json", "data_state"):
            self.assertIn(name, columns)
        self.assertEqual(existing, ("user-1", "signal-1"))


if __name__ == "__main__":
    unittest.main()
