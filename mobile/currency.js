// HUNTX canonical money unit: USD as a decimal number of dollars (NOT cents).
// Every monetary API field (*_usd, balance, price, fee, P/L, subscription price)
// uses this unit. Convert cents once at the boundary where a provider returns
// cents (cents / 100). Never multiply or divide a stored USD value by 100.

export function toUsd(value) {
  if (value === null || value === undefined || value === "") return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

export function formatUsd(value, options = {}) {
  const n = toUsd(value);
  if (n === null) return "—";
  const decimals = Number.isInteger(options.decimals) ? options.decimals : 2;
  const sign = n < 0 ? "-" : "";
  const abs = Math.abs(n);
  const fixed = abs.toFixed(decimals);
  const [whole, frac] = fixed.split(".");
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
  if (decimals === 0) return sign + "$" + grouped;
  return sign + "$" + grouped + "." + frac;
}

export function formatPercent(value, decimals = 2) {
  const n = toUsd(value);
  if (n === null) return "—";
  return (n > 0 ? "+" : "") + n.toFixed(decimals) + "%";
}
