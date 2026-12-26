import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from app import evm_routes as evm


class FeeWalletRequiredTests(unittest.TestCase):
    def test_there_is_no_default_recipient(self):
        env = {k: v for k, v in os.environ.items() if not k.startswith("HUNTX_FEE_RECIPIENT")}
        code = ("from app import chain_config as c;"
                "print(repr([c.SOLANA_FEE_RECIPIENT, c.ETHEREUM_FEE_RECIPIENT, c.BSC_FEE_RECIPIENT]))")
        out = subprocess.run([sys.executable, "-c", code], env=env, cwd=Path(__file__).resolve().parents[1],
                             capture_output=True, text=True, check=True).stdout.strip()
        self.assertEqual(out, "['', '', '']")

    def test_evm_trading_reports_the_missing_wallet(self):
        for chain in ("ethereum", "bsc"):
            with mock.patch.dict(evm.CHAINS[chain], {"fee_recipient": ""}):
                self.assertIn("HUNTX_FEE_RECIPIENT_" + chain.upper(), evm.missing_config(chain))


if __name__ == "__main__":
    unittest.main()
