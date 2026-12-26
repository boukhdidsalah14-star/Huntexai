// Builds dist/. TURNKEY_ORGANIZATION_ID and TURNKEY_AUTH_PROXY_CONFIG_ID are public identifiers, not secrets.
import { build } from "esbuild";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";

const rpc = process.env.SOLANA_RPC_URL || "";

mkdirSync("dist", { recursive: true });
await build({
  entryPoints: ["src/recovery.ts"],
  bundle: true,
  minify: true,
  format: "esm",
  platform: "browser",
  outfile: "dist/recovery.js",
  define: {
    global: "globalThis",
    __RPC_URL__: JSON.stringify(rpc),
    __ORGANIZATION_ID__: JSON.stringify(process.env.TURNKEY_ORGANIZATION_ID || ""),
    __AUTH_PROXY_CONFIG_ID__: JSON.stringify(process.env.TURNKEY_AUTH_PROXY_CONFIG_ID || ""),
  },
});
// The page may only talk to Turnkey and, for sending, the one RPC server it was built with.
const origin = rpc ? " " + new URL(rpc).origin : "";
writeFileSync("dist/index.html", readFileSync("index.html", "utf8").replace(" __RPC_ORIGIN__", origin));
