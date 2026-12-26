import unittest

from app.chain_config import (
    CURRENT_CHAIN_CONFIG,
    FUTURE_CHAIN_TARGETS,
)


class ChainConfigurationTests(unittest.TestCase):
    def test_only_selected_three_chains_have_recipients(self):
        self.assertEqual(set(CURRENT_CHAIN_CONFIG), {"solana", "ethereum", "bsc"})
        self.assertEqual(
            CURRENT_CHAIN_CONFIG["solana"]["fee_recipient"],
            "GqPh42YttGBWoarA4oqCWcCD8izWATg65QweEDEkQsGr",
        )
        expected_evm = "0x52294E36286795126E649b682c0Ce5Cb92271852"
        self.assertEqual(CURRENT_CHAIN_CONFIG["ethereum"]["fee_recipient"], expected_evm)
        self.assertEqual(CURRENT_CHAIN_CONFIG["bsc"]["fee_recipient"], expected_evm)

    def test_evm_chains_are_not_misrepresented_as_trading_ready(self):
        self.assertEqual(CURRENT_CHAIN_CONFIG["ethereum"]["trading_status"], "backend_adapter_only_needs_live_test")
        self.assertEqual(CURRENT_CHAIN_CONFIG["bsc"]["trading_status"], "backend_adapter_only_needs_live_test")

    def test_base_and_robinhood_are_future_owner_configuration(self):
        self.assertEqual(FUTURE_CHAIN_TARGETS["base"]["status"], "future_owner_configuration")
        self.assertEqual(FUTURE_CHAIN_TARGETS["robinhood_chain"]["status"], "future_owner_configuration")
        self.assertIsNone(FUTURE_CHAIN_TARGETS["robinhood_chain"]["chain_id"])


if __name__ == "__main__":
    unittest.main()
