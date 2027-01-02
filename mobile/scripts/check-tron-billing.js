const assert=require("assert");
const fs=require("fs"),path=require("path");
const app=fs.readFileSync(path.join(__dirname,"..","App.js"),"utf8");
const tron=fs.readFileSync(path.join(__dirname,"..","..","backend","app","tron.py"),"utf8");
const routes=fs.readFileSync(path.join(__dirname,"..","..","backend","app","tron_routes.py"),"utf8");
const render=fs.readFileSync(path.join(__dirname,"..","..","backend","render.yaml"),"utf8");
assert(app.includes("/billing/tron/plan")&&app.includes("/billing/tron/invoice")&&app.includes("/billing/tron/submit"),"mobile subscription UI must use the USDT TRC-20 endpoints");
assert(app.includes("USDT ON TRON (TRC-20)")&&app.includes("TRON transaction hash"),"mobile must clearly identify the payment asset and network");
assert(tron.includes('os.getenv("TRON_PAYMENT_ADDRESS", "").strip()'),"merchant receiver must be explicitly configured");
assert(!tron.includes("DEFAULT_RECEIVER"),"production must not fall back to a hardcoded merchant wallet");
assert(render.includes("- key: TRON_PAYMENT_ADDRESS"),"Render Blueprint must expose the required merchant address setting");
assert(routes.includes("TRON (TRC-20)")&&routes.includes("exactly"),"backend invoice must identify exact TRC-20 payment instructions");

assert(app.includes("<SubscriptionControls authToken={authToken} paid={paid}/>"),"signed-in account screen must expose the verified USDT TRC-20 checkout");
assert(!app.includes("Premium subscriptions and payment processing will be enabled in a later release."),"stale deferred-payment copy must be removed");
assert(!app.includes("finalized USDC payment on Solana")&&!app.includes("one-time USDC invoices on Solana"),"stale Solana USDC subscription copy must not remain");
console.log("USDT TRC-20 billing endpoints and live account checkout wiring OK");
