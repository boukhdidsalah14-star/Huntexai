// The wallet owner's own controls. HUNTX's server is not involved: the owner signs in to Turnkey directly.
import { TurnkeyClient, OtpType } from "@turnkey/core";
import { IframeStamper } from "@turnkey/iframe-stamper";
import { Connection, PublicKey, SystemProgram, Transaction } from "@solana/web3.js";
import { toUnits, tokenTransfer } from "./transfer";

declare const __ORGANIZATION_ID__: string;
declare const __AUTH_PROXY_CONFIG_ID__: string;
declare const __RPC_URL__: string;

const DELEGATE_NAME = "huntx-delegate";
const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const say = (text: string) => { byId("status").textContent = text; };
// The app opens this page with the wallet's own Turnkey organisation. Signing in only works for its owner.
const organizationId = new URLSearchParams(location.search).get("org") || "";

const client = new TurnkeyClient({ organizationId: __ORGANIZATION_ID__, authProxyConfigId: __AUTH_PROXY_CONFIG_ID__ });
let otp = { otpId: "", otpEncryptionTargetBundle: "" };

function on(id: string, work: () => Promise<void>) {
  const button = byId<HTMLButtonElement>(id);
  button.onclick = async () => {
    button.disabled = true;
    try { await work(); }
    catch (error) { say(error instanceof Error ? error.message : "Something went wrong."); }
    finally { button.disabled = false; }
  };
}

const email = () => byId<HTMLInputElement>("email").value.trim();

on("send", async () => {
  if (!organizationId) throw new Error("Open this page from the app.");
  await client.init();
  otp = await client.initOtp({ otpType: OtpType.Email, contact: email() });
  say("Code sent.");
});

on("verify", async () => {
  const { verificationToken } = await client.verifyOtp({
    ...otp, otpCode: byId<HTMLInputElement>("code").value.trim(),
  });
  // Log in only. This page never creates an account or a wallet.
  await client.loginWithOtp({ verificationToken, organizationId });
  byId("signin").hidden = true;
  byId("actions").hidden = false;
  say("Signed in.");
});

const toHex = (bytes: Uint8Array) => Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
const fromHex = (hex: string) => Uint8Array.from(hex.match(/../g) || [], (b) => parseInt(b, 16));

// Signed by the signed-in owner, not by HUNTX: the delegate's policy does not allow transfers out.
on("withdraw", async () => {
  if (!__RPC_URL__) throw new Error("Sending is not set up. Use the recovery phrase instead.");
  const amount = byId<HTMLInputElement>("amount").value.trim();
  const mintText = byId<HTMLInputElement>("mint").value.trim();
  const to = new PublicKey(byId<HTMLInputElement>("to").value.trim());
  const { wallets } = await client.httpClient.getWallets({ organizationId });
  if (wallets.length !== 1) throw new Error("No single wallet was found.");
  const { accounts } = await client.httpClient.getWalletAccounts({ organizationId, walletId: wallets[0].walletId });
  if (accounts.length !== 1) throw new Error("No single account was found.");
  const from = new PublicKey(accounts[0].address);
  const connection = new Connection(__RPC_URL__, "confirmed");
  let instructions;
  if (!mintText) {
    instructions = [SystemProgram.transfer({ fromPubkey: from, toPubkey: to, lamports: Number(toUnits(amount, 9)) })];
  } else {
    const mint = new PublicKey(mintText);
    const { value } = await connection.getParsedTokenAccountsByOwner(from, { mint });
    const units = (item: (typeof value)[number]) => BigInt(item.account.data.parsed.info.tokenAmount.amount);
    const held = value.sort((x, y) => (units(x) < units(y) ? 1 : -1))[0];
    if (!held) throw new Error("This wallet does not hold that token.");
    const decimals: number = held.account.data.parsed.info.tokenAmount.decimals;
    const raw = toUnits(amount, decimals);
    if (raw > units(held)) throw new Error("The amount is more than the wallet holds.");
    instructions = tokenTransfer({ owner: from, source: held.pubkey, mint, to,
      tokenProgram: held.account.owner, amount: raw, decimals });
  }
  if (!confirm(`Send ${amount} ${mintText ? "of token " + mintText : "SOL"} to ${to.toBase58()}? This cannot be undone.`)) return;
  const latest = await connection.getLatestBlockhash();
  const transaction = new Transaction({ feePayer: from, ...latest }).add(...instructions);
  const { signedTransaction } = await client.httpClient.signTransaction({
    organizationId, signWith: from.toBase58(), type: "TRANSACTION_TYPE_SOLANA",
    unsignedTransaction: toHex(transaction.serialize({ requireAllSignatures: false, verifySignatures: false })),
  });
  const signature = await connection.sendRawTransaction(fromHex(signedTransaction));
  say("Sent. Confirming: " + signature);
  const result = await connection.confirmTransaction({ signature, ...latest });
  say(result.value.err ? "The transfer failed on-chain: " + signature : "Confirmed: " + signature);
});

on("reveal", async () => {
  const { wallets } = await client.httpClient.getWallets({ organizationId });
  if (wallets.length !== 1) throw new Error("No single wallet was found.");
  const container = byId("export");
  container.textContent = "";
  const stamper = new IframeStamper({
    iframeUrl: "https://export.turnkey.com", iframeContainer: container, iframeElementId: "turnkey-export",
  });
  const targetPublicKey = await stamper.init();
  const bundle = await client.exportWallet({ walletId: wallets[0].walletId, targetPublicKey, organizationId });
  if (!(await stamper.injectWalletExportBundle(bundle, organizationId))) throw new Error("The phrase could not be shown.");
  say("Write it down offline.");
});

on("revoke", async () => {
  if (!confirm("Remove HUNTX's access? Automatic trading and stop-loss will stop.")) return;
  const { users } = await client.httpClient.getUsers({ organizationId });
  const userIds = users.filter((user) => user.userName === DELEGATE_NAME).map((user) => user.userId);
  if (!userIds.length) { say("HUNTX has no access to this wallet."); return; }
  await client.httpClient.deleteUsers({ organizationId, userIds });
  say("Access removed. Also press Revoke in the app.");
});
