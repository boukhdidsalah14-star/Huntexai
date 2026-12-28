// Regression guard for Spider Wallet custody and explicit execution semantics.
const fs = require("fs");
const path = require("path");
const source = fs.readFileSync(path.join(__dirname, "..", "App.js"), "utf8");
const failures = [];
function requireText(label, pattern) {
  if (!pattern.test(source)) failures.push(label);
}
requireText("Spider Wallet key is stored with Expo SecureStore", /SecureStore\.setItemAsync\("huntx_spider_wallet_secret_v1"/);
requireText("Creating or importing never overwrites a stored key", /getItemAsync\("huntx_spider_wallet_secret_v1"\)\)\{await loadSpiderWallet\(\);return;\}[\s\S]*A Spider Wallet key is already stored/);
requireText("Spider Wallet restores the local key from SecureStore", /SecureStore\.getItemAsync\("huntx_spider_wallet_secret_v1"/);
requireText("Spider Wallet derives its public key from the restored secret", /Keypair\.fromSecretKey\(Buffer\.from\(saved,"base64"\)\)/);
requireText("Spider Wallet validates the key/address pair before signing", /keypair\.publicKey\.toBase58\(\)!==spiderWalletAddress/);
requireText("Spider Wallet signs the exact prepared transaction locally", /tx\.sign\(\[keypair\]\)/);
requireText("The server receives the public wallet address, not the private key", /wallet_address:spiderWalletAddress,token_mint:spiderTradeMint/);
requireText("Spider Wallet swaps require premium account access", /if\(!paid\|\|!authToken\).*Premium account access is required/s);
requireText("Biometric verification is respected before signing when enabled", /if\(biometricEnabled&&\!\(await onConfirmIdentity\(\)\)\)throw new Error\("Device verification was not completed\."\)/);
requireText("Execution checks finality before reporting a finalized trade", /if\(record\.pending\).*SUBMITTED, NOT YET FINAL/s);
const panel = fs.readFileSync(path.join(__dirname, "..", "AutoTradingPanel.js"), "utf8");
if (!/const running=data\.engine_enabled&&data\.status==="ACTIVE";/.test(panel) || !/running\?"ACTIVE"/.test(panel)) failures.push("Auto trading shows ACTIVE only when the server can execute");
if (/spiderWalletSecret|SecureStore/.test(panel)) failures.push("The auto-trading panel never touches the Spider Wallet key");
requireText("Spider Wallet is described as manual, not as the automatic signer", /Private key stays in this device[\s\S]{0,200}Automatic orders never use this wallet/);
if (failures.length) {
  console.error("Spider Wallet regression checks failed:\n- " + failures.join("\n- "));
  process.exit(1);
}
console.log("Spider Wallet checks passed: local custody, address binding, local signing, premium/biometric gates, finality handling, and truthful automation status.");
