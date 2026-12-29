import os

# Legacy trading tests exercise the dormant routes; test_trading_gate covers the closed default.
os.environ.setdefault("TRADING_ENABLED", "true")
