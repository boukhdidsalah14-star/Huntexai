"""Does Jupiter quote the sale of a token the wallet does not hold yet? Automatic buying depends on it.

Run on the server: python scripts/check_sell_quote.py TOKEN_MINT WALLET_ADDRESS
Read-only: it requests two quotes and reads the mint. Nothing is signed, sent or spent.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    from app import main as m
    from app import solana_routes as sol
    from app import token_risk
    try:
        facts = token_risk.gather(argv[0], 5, argv[1], 500, rpc=m._solana_rpc, build=sol._jupiter_build,
                                  sol_price=m._sol_usd_price)
    except Exception as exc:
        print("FAILED:", str(getattr(exc, "detail", exc))[:300])
        return 1
    print("OK: buy and sell were both quoted. $5 round trip returns %.1f%%." % (100 * facts["returned"] / facts["spent"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
