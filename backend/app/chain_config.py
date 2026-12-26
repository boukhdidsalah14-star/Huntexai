"""Public HUNTX fee-recipient configuration.

These are public receiving addresses, not signing credentials. This module only
reads the operator's recipients; it does not enable fee transfers or
claim that accrued fees have been collected. Trading adapters remain gated
independently per chain.
"""
import os

# No defaults: whoever runs the server must name their own wallets, and trading stays off until they do.
SOLANA_FEE_RECIPIENT = os.getenv("HUNTX_FEE_RECIPIENT_SOLANA", "").strip()
ETHEREUM_FEE_RECIPIENT = os.getenv("HUNTX_FEE_RECIPIENT_ETHEREUM", "").strip()
BSC_FEE_RECIPIENT = os.getenv("HUNTX_FEE_RECIPIENT_BSC", "").strip()

# Configured recipient addresses do not imply that trading or fee collection
# is implemented on that network.
CURRENT_CHAIN_CONFIG = {
    "solana": {
        "network": "mainnet-beta",
        "fee_recipient": SOLANA_FEE_RECIPIENT,
        "trading_status": "manual_trading_with_atomic_fee_needs_live_test",
    },
    "ethereum": {
        "chain_id": 1,
        "fee_recipient": ETHEREUM_FEE_RECIPIENT,
        "trading_status": "backend_adapter_only_needs_live_test",
    },
    "bsc": {
        "chain_id": 56,
        "fee_recipient": BSC_FEE_RECIPIENT,
        "trading_status": "backend_adapter_only_needs_live_test",
    },
}

# Deliberately unconfigured. A future owner can add chain-specific adapters,
# recipient addresses, asset allowlists and confirmation policies.
FUTURE_CHAIN_TARGETS = {
    "base": {"chain_id": 8453, "status": "future_owner_configuration"},
    "robinhood_chain": {"chain_id": None, "status": "future_owner_configuration"},
}
