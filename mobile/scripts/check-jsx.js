// Fails if JSX would render a bare string/whitespace directly inside a non-<Text> parent
// (including fragments). React Native crashes the whole screen with
// "Text strings must be rendered within a <Text> component" when that happens.
// JSX rule: whitespace-only text that contains a newline is dropped; anything else is kept.
// Scans App.js and every .js file under src/.
const fs = require("fs"), path = require("path");
const parser = require("@babel/parser"), traverse = require("@babel/traverse").default;
const root = path.join(__dirname, "..");
const collect = dir => fs.readdirSync(dir, { withFileTypes: true }).flatMap(e => {
  const full = path.join(dir, e.name);
  return e.isDirectory() ? collect(full) : e.name.endsWith(".js") ? [full] : [];
});
const files = [path.join(root, "App.js"), ...(fs.existsSync(path.join(root, "src")) ? collect(path.join(root, "src")) : [])];
const tag = n => { if (n.type === "JSXFragment") return "<>"; const o = n.openingElement.name; return o.type === "JSXIdentifier" ? o.name : o.type === "JSXMemberExpression" ? o.object.name + "." + o.property.name : "?"; };
const problems = [];
for (const file of files) {
  const rel = path.relative(root, file);
  const ast = parser.parse(fs.readFileSync(file, "utf8"), { sourceType: "module", plugins: ["jsx"] });
  const visit = p => {
    const name = tag(p.node);
    if (name === "Text" || name === "Animated.Text") return;
    for (const c of p.node.children) {
      if (c.type !== "JSXText") continue;
      const blank = c.value.trim() === "";
      if (blank && c.value.includes("\n")) continue;
      problems.push(`${rel}:${c.loc.start.line} bare ${blank ? "whitespace" : "text"} ${JSON.stringify(c.value.slice(0, 30))} inside <${name}>`);
    }
  };
  traverse(ast, { JSXElement: visit, JSXFragment: visit });
}
if (problems.length) { console.error(problems.join("\n")); process.exit(1); }
console.log("JSX OK (" + files.length + " files): no bare text or whitespace outside <Text>");
