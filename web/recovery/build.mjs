// Builds dist/. TURNKEY_ORGANIZATION_ID and TURNKEY_AUTH_PROXY_CONFIG_ID are public identifiers, not secrets.
import { build } from "esbuild";
import { copyFileSync, mkdirSync } from "node:fs";

mkdirSync("dist", { recursive: true });
await build({
  entryPoints: ["src/recovery.ts"],
  bundle: true,
  minify: true,
  format: "esm",
  platform: "browser",
  outfile: "dist/recovery.js",
  define: {
    __ORGANIZATION_ID__: JSON.stringify(process.env.TURNKEY_ORGANIZATION_ID || ""),
    __AUTH_PROXY_CONFIG_ID__: JSON.stringify(process.env.TURNKEY_AUTH_PROXY_CONFIG_ID || ""),
  },
});
copyFileSync("index.html", "dist/index.html");
