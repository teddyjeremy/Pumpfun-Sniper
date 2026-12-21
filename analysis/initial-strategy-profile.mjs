import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";

const dir = process.argv[2];
if (!dir) throw new Error("Usage: node analysis/initial-strategy-profile.mjs <session-directory>");
const inputPath = path.join(dir, "coin_windows_10s.jsonl");
if (!fs.existsSync(inputPath)) throw new Error(`Missing ${inputPath}`);

const configPath = new URL("../strategy/collection-filter-v0.2.json", import.meta.url);
const config = JSON.parse(fs.readFileSync(configPath, "utf8"));
const input = fs.createReadStream(inputPath, { encoding: "utf8" });
const rl = readline.createInterface({ input, crlfDelay: Infinity });
const launches = [];

for await (const line of rl) {
  if (!line.trim()) continue;
  const w = JSON.parse(line);
  const seen = new Set();
  const buys = [];
  const sells = [];
  for (const event of (w.events ?? [])) {
    if (!event.signature || seen.has(event.signature)) continue;
    seen.add(event.signature);
    if (event.status !== "successful") continue;
    const labels = event.classification ?? [];
    if (labels.includes("create")) continue;
    if (labels.includes("buy") && !labels.includes("sell")) {
      const matching = (event.token_transfers ?? []).filter(t =>
        t.mint === w.mint && t.toUserAccount
      );
      const buyers = new Set();
      for (const transfer of matching) {
        const buyer = transfer.toUserAccount;
        const nativeOutflows = (event.native_transfers ?? []).filter(n =>
          n.fromUserAccount === buyer && Number.isFinite(Number(n.amount)) && Number(n.amount) > 0
        );
        if (nativeOutflows.length) buyers.add(buyer);
      }
      if (buyers.size) buys.push({ elapsed_ms: Number(event.elapsed_ms), buyers: [...buyers] });
    } else if (labels.includes("sell") && !labels.includes("buy")) {
      const hasMintTransfer = (event.token_transfers ?? []).some(t => t.mint === w.mint);
      if (hasMintTransfer) sells.push({ elapsed_ms: Number(event.elapsed_ms) });
    }
  }
  const decisionMs = config.entry_signal.decision_time_ms;
  const earlyBuys = buys.filter(x => x.elapsed_ms >= 0 && x.elapsed_ms <= decisionMs);
  const earlySells = sells.filter(x => x.elapsed_ms >= 0 && x.elapsed_ms <= decisionMs);
  const distinctBuyers = new Set(earlyBuys.flatMap(x => x.buyers));
  const passed = earlyBuys.length >= config.entry_signal.successful_buy_transactions_min &&
    distinctBuyers.size >= config.entry_signal.distinct_buyers_min &&
    earlySells.length <= config.entry_signal.successful_sell_transactions_max;
  launches.push({
    mint: w.mint,
    launch_signature: w.launch_signature,
    successful_buys_2s: earlyBuys.length,
    distinct_buyers_2s: distinctBuyers.size,
    successful_sells_2s: earlySells.length,
    candidate: passed
  });
}

const quantile = (values, q) => {
  if (!values.length) return null;
  const sorted = [...values].sort((a, b) => a - b);
  const pos = (sorted.length - 1) * q;
  const lo = Math.floor(pos), hi = Math.ceil(pos);
  return sorted[lo] + (sorted[hi] - sorted[lo]) * (pos - lo);
};
const values = key => launches.map(x => x[key]);
const candidates = launches.filter(x => x.candidate);
const report = {
  strategy_id: config.strategy_id,
  source: path.basename(dir),
  timing_basis: "local_confirmed_notification_receipt",
  timing_warning: "Receipt-time order is provisional and is not exact chain execution order.",
  launches: launches.length,
  candidate_launches: candidates.length,
  candidate_rate_pct: launches.length ? Number((100 * candidates.length / launches.length).toFixed(2)) : 0,
  distributions: Object.fromEntries(["successful_buys_2s", "distinct_buyers_2s", "successful_sells_2s"].map(key => [key, {
    p25: quantile(values(key), 0.25), median: quantile(values(key), 0.5),
    p75: quantile(values(key), 0.75), p90: quantile(values(key), 0.9)
  }])),
  candidate_mints: candidates.map(x => x.mint),
  candidates,
  limitations: [
    "Native outflow is used only as evidence that a buyer-side native transfer exists; it is not treated as verified swap cost.",
    "Failed transactions are excluded from executed buy and sell counts.",
    "Launch create transactions are excluded from the early-buy signal to avoid counting creator launch activity as independent demand.",
    "No profitability claim is made; price-based exits require validated swap price reconstruction."
  ]
};
const out = path.join(dir, "initial_strategy_profile.json");
fs.writeFileSync(out, JSON.stringify(report, null, 2));
console.log(JSON.stringify({
  strategy_id: report.strategy_id,
  launches: report.launches,
  candidate_launches: report.candidate_launches,
  candidate_rate_pct: report.candidate_rate_pct,
  distributions: report.distributions,
  output: out
}, null, 2));
