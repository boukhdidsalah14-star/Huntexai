import os
import unittest
from unittest.mock import patch

from app.trading_routes import _auto_enabled


class AutomatedTradingSafetyTests(unittest.TestCase):
    def test_environment_flag_cannot_enable_missing_execution_worker(self):
        with patch.dict(os.environ, {"AUTO_TRADING_ENABLED": "true"}, clear=False):
            self.assertFalse(_auto_enabled())

    def test_unset_flag_is_disabled(self):
        with patch.dict(os.environ, {"AUTO_TRADING_ENABLED": "false"}, clear=False):
            self.assertFalse(_auto_enabled())


if __name__ == "__main__":
    unittest.main()
