// Fails if JSX would render a bare string/whitespace directly inside a non-<Text> parent
// (including fragments). React Native crashes the whole screen with
// "Text strings must be rendered within a <Text> component" when that happens.
// JSX rule: whitespace-only text that contains a newline is dropped; anything else is kept.
const fs = require("fs"), path = require("path");
const parser = require("@babel/parser"), traverse = require("@babel/traverse").default;
const files = ["App.js", "AutoTradingPanel.js", "BubbleMap.js", "CandleChart.js", "Home.js", "NotificationSettings.js", "Tools.js", "TraceView.js", "SpiderWalletCard.js", "SignalLevels.js", "WalletAlerts.js", "ui.js"];
const tag = n => { if (n.type === "JSXFragment") return "<>"; const o = n.openingElement.name; return o.type === "JSXIdentifier" ? o.name : o.type === "JSXMemberExpression" ? o.object.name + "." + o.property.name : "?"; };
const problems = [];
let current = "";
const visit = p => {
  const name = tag(p.node);
  if (["Text", "Animated.Text", "Title", "Hint"].includes(name)) return; // Title and Hint wrap their children in <Text>
  for (const c of p.node.children) {
    if (c.type !== "JSXText") continue;
    const blank = c.value.trim() === "";
    if (blank && c.value.includes("\n")) continue;
    problems.push(`${current}:${c.loc.start.line} bare ${blank ? "whitespace" : "text"} ${JSON.stringify(c.value.slice(0, 30))} inside <${name}>`);
  }
};
for (current of files) {
  const src = fs.readFileSync(path.join(__dirname, "..", current), "utf8");
  traverse(parser.parse(src, { sourceType: "module", plugins: ["jsx"] }), { JSXElement: visit, JSXFragment: visit });
}
if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
console.log("JSX OK: no bare text or whitespace outside <Text>");
