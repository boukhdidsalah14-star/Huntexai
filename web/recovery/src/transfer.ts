// Instructions for moving a token out of the wallet. Kept separate so they can be checked against
// Solana's own library (see test.mjs).
import { PublicKey, SystemProgram, TransactionInstruction } from "@solana/web3.js";
import { Buffer } from "buffer";

export const ASSOCIATED_TOKEN_PROGRAM = new PublicKey("ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL");

export function associatedAccount(owner: PublicKey, mint: PublicKey, tokenProgram: PublicKey) {
  return PublicKey.findProgramAddressSync(
    [owner.toBytes(), tokenProgram.toBytes(), mint.toBytes()], ASSOCIATED_TOKEN_PROGRAM)[0];
}

// "1.5" with 6 decimals is 1500000. Text arithmetic, so no amount is ever rounded.
export function toUnits(text: string, decimals: number): bigint {
  const match = /^(\d+)(?:\.(\d+))?$/.exec(text);
  if (!match || (match[2] || "").length > decimals) throw new Error("Enter a valid amount.");
  const units = BigInt(match[1] + (match[2] || "").padEnd(decimals, "0"));
  if (units <= 0n || units >= 1n << 64n) throw new Error("Enter a valid amount.");
  return units;
}

export function tokenTransfer(input: {
  owner: PublicKey; source: PublicKey; mint: PublicKey; to: PublicKey;
  tokenProgram: PublicKey; amount: bigint; decimals: number;
}): TransactionInstruction[] {
  const { owner, source, mint, to, tokenProgram, amount, decimals } = input;
  const destination = associatedAccount(to, mint, tokenProgram);
  const meta = (pubkey: PublicKey, isSigner: boolean, isWritable: boolean) => ({ pubkey, isSigner, isWritable });
  // Creates the receiver's token account only if it does not exist yet (the sender pays its rent).
  const create = new TransactionInstruction({
    programId: ASSOCIATED_TOKEN_PROGRAM, data: Buffer.from([1]),
    keys: [meta(owner, true, true), meta(destination, false, true), meta(to, false, false), meta(mint, false, false),
      meta(SystemProgram.programId, false, false), meta(tokenProgram, false, false)],
  });
  const data = new Uint8Array(10);
  data[0] = 12; // TransferChecked
  new DataView(data.buffer).setBigUint64(1, amount, true);
  data[9] = decimals;
  const transfer = new TransactionInstruction({
    programId: tokenProgram, data: Buffer.from(data),
    keys: [meta(source, false, true), meta(mint, false, false), meta(destination, false, true), meta(owner, true, false)],
  });
  return [create, transfer];
}
