// Verifies HUNTX canonical USD formatting: a configured 200 dollars shows "$200.00".
// currency.js is an ES module used by the app; load it here without a bundler.
const fs = require("fs"), path = require("path"), vm = require("vm");
const file = path.join(__dirname, "..", "currency.js");
const source =
  fs.readFileSync(file, "utf8").replace(/\bexport\s+/g, "") +
  "\nmodule.exports = { formatUsd, toUsd, formatPercent };\n";
const sandbox = { module: { exports: {} }, exports: {} };
vm.createContext(sandbox);
vm.runInContext(source, sandbox);
const { formatUsd, toUsd, formatPercent } = sandbox.module.exports;
const assert = require("assert");
assert.strictEqual(formatUsd(200), "$200.00", "200 dollars must show $200.00");
assert.strictEqual(formatUsd("200"), "$200.00");
assert.strictEqual(formatUsd(2), "$2.00");
assert.notStrictEqual(formatUsd(200), "$2.00");
assert.strictEqual(formatUsd("2.5"), "$2.50");
assert.strictEqual(formatUsd(1234567.891), "$1,234,567.89");
assert.strictEqual(formatUsd(-12.3), "-$12.30");
assert.strictEqual(formatUsd(null), "—");
assert.strictEqual(formatUsd("not-a-number"), "—");
assert.strictEqual(toUsd("200"), 200);
assert.strictEqual(formatPercent(12.345), "+12.35%");
assert.strictEqual(formatPercent(null), "—");
console.log("Currency OK: USD canonical formatting and round-trip checks passed");
