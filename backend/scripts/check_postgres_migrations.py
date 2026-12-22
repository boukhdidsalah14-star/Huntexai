"""Upgrade a legacy schema on a real PostgreSQL database, twice, and verify nothing is lost.

Usage: DATABASE_URL=postgresql+psycopg://.../empty_db python scripts/check_postgres_migrations.py
It drops and recreates the public schema, so point it at a throwaway database only.
"""
import os
import subprocess
import sys

from sqlalchemy import create_engine, inspect

URL = os.environ["DATABASE_URL"]
if not URL.startswith("postgresql") or not URL.rsplit("/", 1)[-1].startswith("huntx_migration"):
    sys.exit("Refusing to run: DATABASE_URL must be a PostgreSQL database named huntx_migration*.")

ADDED = {
    "trade_fee_ledger": ["native_asset", "fee_amount_atomic", "fee_basis_atomic", "network_fee_atomic",
                         "fee_recipient", "finality", "collected_at"],
    "risk_policies": ["user_configured"],
    "signal_history": ["current_price", "return_percent", "outcome_status"],
    "trade_intents": ["execution_signature"],
}


def start_app():
    subprocess.run([sys.executable, "-c", "import app.main"], check=True, env=os.environ)


engine = create_engine(URL)
with engine.begin() as conn:
    conn.exec_driver_sql("DROP SCHEMA public CASCADE")
    conn.exec_driver_sql("CREATE SCHEMA public")
start_app()
with engine.begin() as conn:
    # Recreate the pre-upgrade shape, with one existing fee row that must survive.
    for table, columns in ADDED.items():
        for column in columns:
            conn.exec_driver_sql(f"ALTER TABLE {table} DROP COLUMN {column}")
    conn.exec_driver_sql(
        "INSERT INTO trade_fee_ledger (user_id, trade_external_id, tx_signature, chain_id, side, fee_rate_bps, "
        "fee_base_usd, fee_amount_usd, status) VALUES ('u', 'legacy', 'sig', 'solana', 'BUY', 100, 10, 0.1, "
        "'ACCRUED_NOT_COLLECTED')")
start_app()
start_app()
inspector = inspect(engine)
for table, columns in ADDED.items():
    present = {c["name"] for c in inspector.get_columns(table)}
    missing = set(columns) - present
    assert not missing, f"{table} is missing {missing}"
with engine.connect() as conn:
    row = conn.exec_driver_sql("SELECT status, fee_amount_usd FROM trade_fee_ledger WHERE trade_external_id='legacy'").one()
assert row[0] == "ACCRUED_NOT_COLLECTED" and float(row[1]) == 0.1, row
print(f"PostgreSQL migration OK: {len(inspector.get_table_names())} tables, legacy row preserved.")
