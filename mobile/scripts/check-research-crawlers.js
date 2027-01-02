const fs = require("fs");
const path = require("path");

const pairs = [
  ["../web/trend-to-memecoin-crawler.html", "trendMemecoinCrawlerHtml.js", "TREND_MEMECOIN_CRAWLER_HTML"],
  ["../web/x-social-crawler.html", "xSocialCrawlerHtml.js", "X_SOCIAL_CRAWLER_HTML"],
  ["../web/global-search-crawler.html", "globalSearchCrawlerHtml.js", "GLOBAL_SEARCH_CRAWLER_HTML"],
  ["../web/wallet-research-crawler.html", "walletResearchCrawlerHtml.js", "WALLET_RESEARCH_CRAWLER_HTML"],
];
const app = fs.readFileSync(path.join(__dirname, "..", "App.js"), "utf8");
const required = {
  "trend-to-memecoin-crawler.html": [
    ["independent trend lab identity", "INDEPENDENT CRAWLER"],
    ["live crawler status hook", "huntxTrendCrawlerSet"],
    ["subject discovery guidance", "animal, meme, character"],
    ["animated crawler core", "@keyframes pulse"],
    ["evidence-first trace label", "EVIDENCE FIRST"],
  ],
  "x-social-crawler.html": [
    ["independent X crawler identity", "X SOCIAL INTELLIGENCE"],
    ["crawler update hook", "huntxCrawlerSet"],
  ],
  "global-search-crawler.html": [
    ["independent global crawler identity", "GLOBAL SEARCH ENGINE"],
    ["crawler update hook", "huntxCrawlerSet"],
  ],
  "wallet-research-crawler.html": [
    ["independent wallet crawler identity", "WALLET RESEARCH"],
    ["crawler update hook", "huntxCrawlerSet"],
  ],
};
for (const [sourcePath, bundlePath, symbol] of pairs) {
  const source = fs.readFileSync(path.join(__dirname, "..", sourcePath), "utf8");
  const bundle = fs.readFileSync(path.join(__dirname, "..", bundlePath), "utf8");
  const match = bundle.match(/String\.raw\x60([\s\S]*?)\x60;/);
  if (!match) throw new Error(bundlePath + " must export a String.raw HTML template.");
  if (match[1] !== source) throw new Error(bundlePath + " is out of sync with " + sourcePath + ".");
  const importName = bundlePath.split("/").pop().replace(".js", "");
  if (!app.includes('import ' + symbol + ' from "./' + importName + '";')) {
    throw new Error("App.js is missing the " + symbol + " import.");
  }
  if (!app.includes(symbol)) throw new Error("App.js does not use " + symbol + ".");
  for (const [label, marker] of required[sourcePath.split("/").pop()] || []) {
    if (!source.includes(marker)) throw new Error(sourcePath + " is missing " + label + " (" + marker + ").");
  }
  if (source.includes("https://") || source.includes("http://")) {
    throw new Error(sourcePath + " must remain self-contained and must not load a remote crawler page.");
  }
  console.log("OK independent crawler: " + sourcePath + " ↔ " + bundlePath);
}

for (const marker of [
  '["trendlab","Trend-to-Memecoin"',
  '"/intelligence/memecoin-search?"',
  "huntx_trend_memecoin_history_v1",
  "mode=discover",
  "SEARCH OPPORTUNITIES",
]) {
  if (!app.includes(marker)) throw new Error("App.js is missing Trend-to-Memecoin integration marker: " + marker);
}
console.log("OK Trend-to-Memecoin search, dedicated history and screen integration.");
