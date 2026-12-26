// The wallet owner's own controls. HUNTX's server is not involved: the owner signs in to Turnkey directly.
import { TurnkeyClient, OtpType } from "@turnkey/core";
import { IframeStamper } from "@turnkey/iframe-stamper";

declare const __ORGANIZATION_ID__: string;
declare const __AUTH_PROXY_CONFIG_ID__: string;

const DELEGATE_NAME = "huntx-delegate";
const byId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const say = (text: string) => { byId("status").textContent = text; };
// The app opens this page with the wallet's own Turnkey organisation. Signing in only works for its owner.
const organizationId = new URLSearchParams(location.search).get("org") || "";

const client = new TurnkeyClient({ organizationId: __ORGANIZATION_ID__, authProxyConfigId: __AUTH_PROXY_CONFIG_ID__ });
let otpId = "";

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
  otpId = await client.initOtp({ otpType: OtpType.Email, contact: email() });
  say("Code sent.");
});

on("verify", async () => {
  const { verificationToken } = await client.verifyOtp({
    otpId, otpCode: byId<HTMLInputElement>("code").value.trim(), contact: email(), otpType: OtpType.Email,
  });
  // Log in only. This page never creates an account or a wallet.
  await client.loginWithOtp({ verificationToken, organizationId });
  byId("signin").hidden = true;
  byId("actions").hidden = false;
  say("Signed in.");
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
