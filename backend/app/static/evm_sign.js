"use strict";
(function () {
  const $ = id => document.getElementById(id);
  const code = location.hash.slice(1);
  const CHAIN_PARAMS = {
    56: { chainId: "0x38", chainName: "BNB Smart Chain", nativeCurrency: { name: "BNB", symbol: "BNB", decimals: 18 },
          rpcUrls: ["https://bsc-dataseed.bnbchain.org"], blockExplorerUrls: ["https://bscscan.com"] }
  };
  const store = "huntx-evm-" + code.slice(0, 12);
  let session, wallet, order;

  const say = text => { $("status").textContent = text; };
  const wait = ms => new Promise(r => setTimeout(r, window.HUNTX_POLL_MS || ms));
  const hex = n => "0x" + BigInt(n).toString(16);
  const units = wei => { const s = BigInt(wei).toString().padStart(19, "0"); return (s.slice(0, -18) + "." + s.slice(-18)).replace(/\.?0+$/, ""); };
  const remember = v => { try { localStorage.setItem(store, v); } catch (e) { /* private mode */ } };
  const recall = () => { try { return localStorage.getItem(store); } catch (e) { return null; } };
  const eth = (method, params) => window.ethereum.request({ method, params });

  async function api(path, body) {
    const r = await fetch("/evm-sign/" + path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ code, ...body }) });
    const d = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(typeof d.detail === "string" ? d.detail : (d.detail && d.detail.message) || "Request failed (" + r.status + ")");
    return d;
  }
  function rows(list) {
    $("details").textContent = "";
    for (const [k, v] of list) {
      const dt = document.createElement("dt"), dd = document.createElement("dd");
      dt.textContent = k; dd.textContent = v; $("details").append(dt, dd);
    }
  }
  function summary(extra) {
    rows([["Network", session.asset === "BNB" ? "BNB Smart Chain" : "Ethereum"], ["Action", session.side + " " + (session.symbol || "token")],
          [session.side === "BUY" ? "You spend" : "You sell", session.amount + (session.side === "BUY" ? " " + session.asset : " tokens")],
          ["Token", session.token_address], ["HUNTX fee", "1% in " + session.asset], ["Fee wallet", session.fee_recipient]].concat(extra || []));
  }
  function button(label, action) {
    const b = $("send");
    b.hidden = false; b.disabled = false; b.textContent = label;
    b.onclick = async () => { b.disabled = true; try { await action(); } catch (e) { say(e.message || "Cancelled. Nothing was sent."); b.disabled = false; } };
  }

  async function onChain() {
    const want = hex(session.chain_id);
    if ((await eth("eth_chainId")) === want) return;
    try { await eth("wallet_switchEthereumChain", [{ chainId: want }]); }
    catch (e) {
      if (e.code !== 4902 || !CHAIN_PARAMS[session.chain_id]) throw e;
      await eth("wallet_addEthereumChain", [CHAIN_PARAMS[session.chain_id]]);
    }
    if ((await eth("eth_chainId")) !== want) throw new Error("Switch your wallet to the correct network and try again.");
  }
  const send = tx => eth("eth_sendTransaction", [{ from: wallet, to: tx.to, data: tx.data, value: hex(tx.value) }]);

  async function track(hash) {
    $("send").hidden = true; $("connect").hidden = true;
    for (let i = 0; i < 200; i++) {
      say("Sent: " + hash + "\nWaiting for chain finality. This can take about 15 minutes on Ethereum. No trade or fee is recorded until then.");
      try {
        const r = await api("submit", { tx_hash: hash });
        if (!r.pending) {
          const fee = r.huntx_fee;
          say(fee ? "Finalized on-chain.\nHUNTX fee: " + units(fee.fee_amount_wei) + " " + fee.asset + " (" + fee.status + ")\n" + r.explorer_url
                  : "Finalized and already recorded. Open HUNTX to see it.");
          return;
        }
      } catch (e) { say(e.message + "\nTransaction: " + hash); return; }
      await wait(15000);
    }
    say("Still waiting. Your trade will be recorded when you open trade history in HUNTX.\nDo not send it again.\n" + hash);
  }

  async function prepare() {
    say("Preparing a live quote and checking your risk limits…");
    await onChain();
    order = await api("order", { wallet_address: wallet });
    if (order.needs_approval) {
      say(order.message);
      button("Approve exactly " + session.amount + " tokens", async () => {
        const hash = await send(order.approval_transaction);
        say("Approval sent. Waiting for it to confirm…");
        for (let i = 0; i < 120; i++) {
          const receipt = await eth("eth_getTransactionReceipt", [hash]);
          if (receipt) {
            if (receipt.status !== "0x1") throw new Error("The approval failed on-chain.");
            return prepare();
          }
          await wait(3000);
        }
        throw new Error("Approval not confirmed yet. Reload this page later.");
      });
      return;
    }
    summary([["Wallet", wallet], ["Fee amount", units(order.estimated_huntx_fee_wei) + " " + order.huntx_fee_asset], ["Sent to", order.transaction.to]]);
    say("Review the details, then confirm in your wallet. The quote expires in 2 minutes.");
    button("Confirm " + session.side + " in wallet", async () => {
      if (Date.now() > Date.parse(order.expires_at)) { say("Quote expired. Getting a new one…"); return prepare(); }
      await onChain();
      const hash = await send(order.transaction);
      remember(hash);
      await track(hash);
    });
  }

  async function start() {
    if (!code) { say("Open this page from the HUNTX app."); return; }
    session = await api("session", {});
    summary();
    const sent = session.tx_hash || recall();
    if (sent) return track(sent);
    if (!window.ethereum) { say("No wallet found. Open this link inside your wallet's built-in browser (MetaMask or Trust Wallet)."); return; }
    say("Connect the wallet you want to trade from.");
    const c = $("connect");
    c.disabled = false;
    c.onclick = async () => {
      c.disabled = true;
      try {
        wallet = String((await eth("eth_requestAccounts"))[0] || "").toLowerCase();
        c.textContent = "Connected " + wallet.slice(0, 6) + "…" + wallet.slice(-4);
        await prepare();
      } catch (e) { say(e.message || "Connection cancelled."); c.disabled = false; }
    };
  }
  start().catch(e => say(e.message));
})();
