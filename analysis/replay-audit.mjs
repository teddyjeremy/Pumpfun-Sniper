import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";
import { once } from "node:events";

const dir = process.argv[2];
if (!dir) throw new Error("Usage: node analysis/replay-audit.mjs <session-directory>");
const txPath = path.join(dir, "raw_transactions.jsonl");
const launchPath = path.join(dir, "launches.jsonl");
if (!fs.existsSync(txPath) || !fs.existsSync(launchPath)) throw new Error("Missing raw_transactions.jsonl or launches.jsonl");

async function* jsonl(file) {
  const input = fs.createReadStream(file, { encoding: "utf8" });
  const rl = readline.createInterface({ input, crlfDelay: Infinity });
  let lineNo = 0;
  for await (const line of rl) {
    lineNo++;
    if (!line.trim()) continue;
    try { yield JSON.parse(line); }
    catch (e) { throw new Error(`Invalid JSON in ${file} line ${lineNo}: ${e.message}`); }
  }
}
const launches = [];
for await (const x of jsonl(launchPath)) {
  const t = Date.parse(x.notification_received_at ?? "");
  if (!x.mint || !Number.isFinite(t)) continue;
  launches.push({ ...x, t, accounts: new Set([x.mint, x.bonding_curve, x.associated_bonding_curve].filter(Boolean)), events: [] });
}
const stats = {
  launches_total: launches.length, transactions_total: 0, transactions_malformed: 0,
  matched_to_launch_windows: 0, matched_multiple_launches: 0, failed: 0, successful: 0,
  classifications: {}, slots_missing: 0, receipt_times_missing: 0,
  token_transfers: 0, native_transfers: 0, buys: 0, sells: 0,
  trade_events_with_amounts: 0, trade_events_without_amounts: 0,
  windows_with_events: 0, windows_empty: 0
};
const tapePath = path.join(dir, "reconstructed_tape.jsonl");
const tape = fs.createWriteStream(tapePath);
async function writeLine(stream, value) {
  if (!stream.write(JSON.stringify(value) + "\\n")) await once(stream, "drain");
}
for await (const tx of jsonl(txPath)) {
  stats.transactions_total++;
  if (!tx.signature) { stats.transactions_malformed++; continue; }
  const t = Date.parse(tx.notification_received_at ?? "");
  if (!Number.isFinite(t)) stats.receipt_times_missing++;
  if (tx.slot == null) stats.slots_missing++;
  const keys = tx.account_keys_full ?? tx.facts?.account_keys_full ?? [];
  const matched = launches.filter(l => Number.isFinite(t) && t >= l.t && t <= l.t + 10000 && keys.some(k => l.accounts.has(k)));
  if (!matched.length) continue;
  stats.matched_to_launch_windows++;
  if (matched.length > 1) stats.matched_multiple_launches++;
  const labels = Array.isArray(tx.classification) ? tx.classification : [];
  const failed = tx.transaction_status === "failed" || tx.facts?.status === "error" || tx.facts?.err != null;
  failed ? stats.failed++ : stats.successful++;
  for (const label of labels) stats.classifications[label] = (stats.classifications[label] ?? 0) + 1;
  const tokenTransfers = tx.facts?.token_transfers ?? tx.transaction?.tokenTransfers ?? [];
  const nativeTransfers = tx.facts?.native_transfers ?? tx.transaction?.nativeTransfers ?? [];
  stats.token_transfers += tokenTransfers.length;
  stats.native_transfers += nativeTransfers.length;
  const isBuy = labels.includes("buy"), isSell = labels.includes("sell");
  if (isBuy) stats.buys++;
  if (isSell) stats.sells++;
  const transferAmounts = tokenTransfers.map(x => Number(x.tokenAmount ?? x.amount)).filter(Number.isFinite);
  const solAmounts = nativeTransfers.map(x => Number(x.amount)).filter(Number.isFinite);
  const hasAmounts = transferAmounts.length > 0 && solAmounts.length > 0;
  if (isBuy || isSell) hasAmounts ? stats.trade_events_with_amounts++ : stats.trade_events_without_amounts++;
  for (const launch of matched) {
    const ev = {
      signature: tx.signature, slot: tx.slot ?? null, received_at: tx.notification_received_at,
      elapsed_ms: t - launch.t, status: failed ? "failed" : "successful",
      classification: labels, fee_lamports: tx.facts?.fee_lamports ?? null,
      token_transfers: tokenTransfers, native_transfers: nativeTransfers,
      matched_instructions: tx.matched_instructions ?? [],
      timestamp_basis: "local_confirmed_notification_receipt"
    };
    launch.events.push(ev);
    tape.write(JSON.stringify({ mint: launch.mint, launch_signature: launch.signature, ...ev }) + "\n");
  }
}
const windowsPath = path.join(dir, "coin_windows_10s.jsonl");
const windows = fs.createWriteStream(windowsPath);
for (const l of launches) {
  l.events.sort((a,b) => (a.elapsed_ms ?? 0) - (b.elapsed_ms ?? 0));
  l.events.length ? stats.windows_with_events++ : stats.windows_empty++;
  await writeLine(windows, {
    mint: l.mint, launch_signature: l.signature, launch_slot: l.slot ?? null,
    launch_received_at: l.notification_received_at, duration_ms: 10000,
    time_basis: "local_confirmed_notification_receipt",
    timing_warning: "Provisional observation-time reconstruction only; not exact chain-time replay. Same-slot transaction index is unavailable.",
    transaction_count: l.events.length, events: l.events
  }) + "\n");
}
await Promise.all([new Promise(r => tape.end(r)), new Promise(r => windows.end(r))]);
const report = {
  generated_at: new Date().toISOString(),
  session_directory: path.basename(dir),
  timing_limit: "Parsed Streams notifications are confirmed-only, blockTime is null, and transaction index is unavailable. Replay ordering is provisional receipt-time ordering.",
  ...stats,
  output_files: ["reconstructed_tape.jsonl", "coin_windows_10s.jsonl"]
};
fs.writeFileSync(path.join(dir, "replay_audit.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
