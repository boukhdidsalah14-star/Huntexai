"""Compose and verify the single user-signed Solana transaction: Jupiter swap + 1% SOL fee.

Pure functions, no network. The swap instructions come from Jupiter Swap API v2 ``/build``.
"""
import base64

from solders.address_lookup_table_account import AddressLookupTableAccount
from solders.hash import Hash
from solders.instruction import AccountMeta, Instruction
from solders.message import MessageV0, to_bytes_versioned
from solders.pubkey import Pubkey
from solders.signature import Signature
from solders.system_program import TransferParams, transfer
from solders.transaction import VersionedTransaction

MAX_TRANSACTION_BYTES = 1232
MAX_COMPUTE_UNITS = 1_400_000
COMPUTE_BUDGET = Pubkey.from_string("ComputeBudget111111111111111111111111111111")
# Some wallets (Phantom) append read-only assertion instructions from this program before signing.
LIGHTHOUSE = "L2TExMFKdjpN9kozasaurPirfHy9P8sbXoAN1qA3S95"


class CompositionError(ValueError):
    """The router response or the signed transaction cannot be trusted."""


TOKEN_PROGRAM = Pubkey.from_string("TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA")
ASSOCIATED_TOKEN_PROGRAM = Pubkey.from_string("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL")


def associated_token_address(owner, mint):
    return str(Pubkey.find_program_address(
        [bytes(Pubkey.from_string(owner)), bytes(TOKEN_PROGRAM), bytes(Pubkey.from_string(mint))],
        ASSOCIATED_TOKEN_PROGRAM)[0])


def _instruction(raw, payer):
    accounts = []
    for a in raw["accounts"]:
        key = Pubkey.from_string(a["pubkey"])
        if a["isSigner"] and key != payer:
            raise CompositionError("The route requires a signer other than your wallet.")
        accounts.append(AccountMeta(key, bool(a["isSigner"]), bool(a["isWritable"])))
    return Instruction(Pubkey.from_string(raw["programId"]), base64.b64decode(raw["data"]), accounts)


def compose(build, wallet, fee_recipient, fee_lamports, unit_limit=MAX_COMPUTE_UNITS):
    """Return (MessageV0, lookup_tables). The fee is atomic with the swap.

    With ``fee_lamports`` a System transfer is appended (BUY). With ``fee_lamports=None`` the
    swap instruction itself must pay ``fee_recipient`` (Jupiter platform fee, SELL).
    """
    try:
        payer = Pubkey.from_string(wallet)
        tables = {k: list(v) for k, v in (build.get("addressesByLookupTableAddress") or {}).items()}
        alts = [AddressLookupTableAccount(Pubkey.from_string(k), [Pubkey.from_string(x) for x in v])
                for k, v in tables.items()]
        instructions = [Instruction(COMPUTE_BUDGET, bytes([2]) + int(unit_limit).to_bytes(4, "little"), [])]
        for raw in build.get("computeBudgetInstructions") or []:
            ix = _instruction(raw, payer)
            if ix.program_id != COMPUTE_BUDGET or bytes(ix.data)[:1] != b"\x03":
                raise CompositionError("Unexpected compute budget instruction from the router.")
            instructions.append(ix)
        route = list(build.get("setupInstructions") or []) + [build["swapInstruction"]]
        if build.get("cleanupInstruction"):
            route.append(build["cleanupInstruction"])
        route += list(build.get("otherInstructions") or [])
        instructions += [_instruction(raw, payer) for raw in route]
        if fee_lamports is None:
            if fee_recipient not in [a["pubkey"] for a in build["swapInstruction"]["accounts"]]:
                raise CompositionError("The router did not include the HUNTX fee account in the swap.")
        else:
            instructions.append(transfer(TransferParams(
                from_pubkey=payer, to_pubkey=Pubkey.from_string(fee_recipient), lamports=int(fee_lamports))))
        blockhash = Hash.from_bytes(bytes(build["blockhashWithMetadata"]["blockhash"]))
        message = MessageV0.try_compile(payer, instructions, alts, blockhash)
    except CompositionError:
        raise
    except Exception as exc:
        raise CompositionError("The router returned an unusable transaction plan: " + str(exc)[:120])
    if message.header.num_required_signatures != 1:
        raise CompositionError("The transaction must require only your wallet's signature.")
    return message, tables


def unsigned_transaction(message):
    tx = VersionedTransaction.populate(message, [Signature.default()])
    raw = bytes(tx)
    if len(raw) > MAX_TRANSACTION_BYTES:
        raise CompositionError("The swap plus fee is too large for one Solana transaction.")
    return base64.b64encode(raw).decode()


def message_b64(message):
    return base64.b64encode(to_bytes_versioned(message)).decode()


def _decompile(message, tables):
    keys = [str(k) for k in message.account_keys]
    writable, readonly = [], []
    for lookup in getattr(message, "address_table_lookups", []):
        table = tables.get(str(lookup.account_key))
        if table is None:
            raise CompositionError("The signed transaction uses an unknown address lookup table.")
        writable += [table[i] for i in lookup.writable_indexes]
        readonly += [table[i] for i in lookup.readonly_indexes]
    keys += writable + readonly
    return [(keys[ix.program_id_index], tuple(keys[i] for i in ix.accounts), bytes(ix.data))
            for ix in message.instructions]


def verify_signed(signed_b64, expected_message_b64, wallet, tables):
    """Return the transaction signature if the wallet signed exactly what HUNTX composed."""
    try:
        tx = VersionedTransaction.from_bytes(base64.b64decode(signed_b64, validate=True))
        expected_raw = base64.b64decode(expected_message_b64)
        # Drop the version prefix byte before parsing the stored v0 message.
        expected = MessageV0.from_bytes(expected_raw[1:])
        message = tx.message
        if not isinstance(message, MessageV0):
            raise CompositionError("Unexpected transaction version.")
        if (message.header.num_required_signatures != 1 or len(tx.signatures) != 1
                or str(message.account_keys[0]) != wallet):
            raise CompositionError("The transaction was not signed by the wallet on this order.")
        signature = tx.signatures[0]
        if not signature.verify(Pubkey.from_string(wallet), to_bytes_versioned(message)):
            raise CompositionError("The wallet signature is invalid.")
        if message.recent_blockhash != expected.recent_blockhash:
            raise CompositionError("The signed transaction was altered (blockhash).")
        if to_bytes_versioned(message) != expected_raw:
            signed = [i for i in _decompile(message, tables) if i[0] != LIGHTHOUSE]
            if signed != _decompile(expected, tables):
                raise CompositionError("The signed transaction differs from the one you were asked to approve.")
        return str(signature)
    except CompositionError:
        raise
    except Exception:
        raise CompositionError("The signed transaction could not be decoded.")
