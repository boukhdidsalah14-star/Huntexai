"""Show which features have their settings. Prints variable names only, never values.

Run on the server: python scripts/check_setup.py
A feature marked SET still has to be tested: this does not check that a key works.
"""
import os

FEATURES = (
    ("Database", ["DATABASE_URL"]),
    ("Sign-in", ["NEON_AUTH_BASE_URL", "NEON_AUTH_JWKS_URL"]),
    ("Account deletion removes sign-in", ["NEON_API_KEY", "NEON_PROJECT_ID", "NEON_BRANCH_ID"]),
    ("YOUR fee wallets (otherwise fees go to the seller)",
     ["HUNTX_FEE_RECIPIENT_SOLANA", "HUNTX_FEE_RECIPIENT_ETHEREUM", "HUNTX_FEE_RECIPIENT_BSC"]),
    ("Solana trading", ["SOLANA_RPC_URL", "JUPITER_API_KEY"]),
    ("Ethereum and BNB trading", ["ZEROX_API_KEY", "ETHEREUM_RPC_URL", "BSC_RPC_URL"]),
    ("Spider Wallet signing", ["TURNKEY_API_PUBLIC_KEY", "TURNKEY_API_PRIVATE_KEY", "TURNKEY_ORGANIZATION_ID"]),
    ("Scheduled signals", ["CRON_SECRET"]),
    ("AI chat", ["OPENAI_API_KEY"]),
    ("X search", ["X_BEARER_TOKEN"]),
    ("Web search (either one)", ["BRAVE_SEARCH_API_KEY|SEARXNG_URL"]),
    ("Subscriptions", ["PAYMENT_WALLET_ADDRESS", "PLAN_PRICE_USDC", "PLAN_DAYS", "PAYMENT_WEBHOOK_SECRET"]),
)


def missing(names, env):
    return [n for n in names if not any(env.get(part, "").strip() for part in n.split("|"))]


def main(env=os.environ):
    for feature, names in FEATURES:
        absent = missing(names, env)
        print("%-8s %s%s" % ("MISSING" if absent else "SET", feature, ": " + ", ".join(absent) if absent else ""))


if __name__ == "__main__":
    main()
