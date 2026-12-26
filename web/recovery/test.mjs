import assert from "node:assert";
import { build } from "esbuild";
import { Keypair } from "@solana/web3.js";
import * as spl from "@solana/spl-token";

await build({ entryPoints: ["src/transfer.ts"], bundle: true, format: "esm", platform: "node",
  outfile: "dist-test/transfer.mjs", external: ["@solana/web3.js", "buffer"] });
const { tokenTransfer, toUnits, associatedAccount } = await import("./dist-test/transfer.mjs");

const plain = (i) => ({ program: i.programId.toBase58(), data: Array.from(i.data),
  keys: i.keys.map((k) => [k.pubkey.toBase58(), k.isSigner, k.isWritable]) });
const [owner, mint, to] = [0, 1, 2].map(() => Keypair.generate().publicKey);
for (const program of [spl.TOKEN_PROGRAM_ID, spl.TOKEN_2022_PROGRAM_ID]) {
  const source = spl.getAssociatedTokenAddressSync(mint, owner, false, program);
  const destination = spl.getAssociatedTokenAddressSync(mint, to, false, program);
  assert.strictEqual(associatedAccount(owner, mint, program).toBase58(), source.toBase58());
  const ours = tokenTransfer({ owner, source, mint, to, tokenProgram: program, amount: 1500000n, decimals: 6 });
  const theirs = [
    spl.createAssociatedTokenAccountIdempotentInstruction(owner, destination, to, mint, program),
    spl.createTransferCheckedInstruction(source, mint, destination, owner, 1500000n, 6, [], program),
  ];
  assert.deepStrictEqual(ours.map(plain), theirs.map(plain));
}
assert.strictEqual(toUnits("1.5", 6), 1500000n);
for (const bad of ["0", "-1", "1.1234567", "1e3", ""]) assert.throws(() => toUnits(bad, 6));
console.log("Token transfer OK");
