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
async function writeLine(stream, value) {
  if (!stream.write(JSON.stringify(value) + "\n")) await once(stream, "drain");
}
const launchRecords = [];
const launchExclusions = { records_seen: 0, failed_create_attempts: 0, completion_tail_launches: 0, invalid_launch_records: 0, duplicate_successful_mints: 0 };
for await (const x of jsonl(launchPath)) {
  launchExclusions.records_seen++;
  const t = Date.parse(x.notification_received_at ?? "");
  if (!x.mint || !Number.isFinite(t)) { launchExclusions.invalid_launch_records++; continue; }
  if (x.failed === true) { launchExclusions.failed_create_attempts++; continue; }
  if (x.eligible_for_session_cohort === false || x.observed_in_completion_tail === true) { launchExclusions.completion_tail_launches++; continue; }
  launchRecords.push({ ...x, t });
}
const uniqueLaunches = new Map();
for (const x of launchRecords.sort((a,b)=>a.t-b.t)) {
  if (uniqueLaunches.has(x.mint)) { launchExclusions.duplicate_successful_mints++; continue; }
  uniqueLaunches.set(x.mint, x);
}
const launches = [...uniqueLaunches.values()].map(x => ({
  ...x, accounts: new Set([x.mint, x.bonding_curve, x.associated_bonding_curve].filter(Boolean)), events: []
}));
const launchesByAccount = new Map();
for (const launch of launches) {
  for (const account of launch.accounts) {
    if (!launchesByAccount.has(account)) launchesByAccount.set(account, []);
    launchesByAccount.get(account).push(launch);
  }
}
const stats = {
  launch_records_seen: launchExclusions.records_seen,
  failed_create_attempts_excluded: launchExclusions.failed_create_attempts,
  completion_tail_launches_excluded: launchExclusions.completion_tail_launches,
  duplicate_successful_mints_excluded: launchExclusions.duplicate_successful_mints,
  invalid_launch_records_excluded: launchExclusions.invalid_launch_records,
  launches_total: launches.length, transactions_total: 0, transactions_malformed: 0,
  matched_to_launch_windows: 0, matched_multiple_launches: 0, failed: 0, successful: 0,
  classifications: {}, slots_missing: 0, receipt_times_missing: 0,
  token_transfers: 0, native_transfers: 0, buys: 0, sells: 0,
  trade_events_with_amounts: 0, trade_events_without_amounts: 0,
  windows_with_events: 0, windows_empty: 0
};
const tape = fs.createWriteStream(path.join(dir, "reconstructed_tape.jsonl"));
for await (const tx of jsonl(txPath)) {
  stats.transactions_total++;
  if (!tx.signature) { stats.transactions_malformed++; continue; }
  const t = Date.parse(tx.notification_received_at ?? "");
  if (!Number.isFinite(t)) stats.receipt_times_missing++;
  if (tx.slot == null) stats.slots_missing++;
  const keys = tx.account_keys_full ?? tx.facts?.account_keys_full ?? [];
  const matchedSet = new Set();
  if (Number.isFinite(t)) {
    for (const account of keys) {
      for (const launch of launchesByAccount.get(account) ?? []) {
        if (t >= launch.t && t <= launch.t + 10000) matchedSet.add(launch);
      }
    }
  }
  const matched = [...matchedSet];
  if (!matched.length) continue;
  stats.matched_to_launch_windows++;
  if (matched.length > 1) stats.matched_multiple_launches++;
  const labels = Array.isArray(tx.classification) ? tx.classification : [];
  // Parsed Streams keeps decoded transfer arrays on notification.value, beside
  // value.transaction. Older collector code looked only inside value.transaction,
  // which silently discarded these arrays during the first replay.
  const parsed = tx.raw_notification?.params?.result?.value ?? tx.parsed_value ?? {};
  const firstPopulatedArray = (...values) => {
    const arrays = values.filter(Array.isArray);
    return arrays.find(value => value.length > 0) ?? arrays[0] ?? [];
  };
  const tokenTransfers = firstPopulatedArray(
    tx.facts?.token_transfers, parsed.tokenTransfers, parsed.token_transfers,
    parsed.transaction?.tokenTransfers, tx.transaction?.tokenTransfers
  );
  const nativeTransfers = firstPopulatedArray(
    tx.facts?.native_transfers, parsed.nativeTransfers, parsed.native_transfers,
    parsed.transaction?.nativeTransfers, tx.transaction?.nativeTransfers
  );
  const parsedInstructions = tx.parsed_instructions ?? parsed.instructions ?? parsed.transaction?.instructions ?? [];
  const tradeInstructions = Array.isArray(parsedInstructions)
    ? parsedInstructions.filter(ix => /tradeevent/i.test(String(ix?.instructionName ?? ix?.name ?? ix?.decoded?.name ?? "")))
    : [];
  const statusValue = String(parsed.transactionStatus ?? parsed.status ?? tx.transaction_status ?? tx.facts?.status ?? "").toLowerCase();
  const failed = statusValue === "error" || statusValue === "failed" ||
    tx.transaction_status === "failed" || parsed.error != null || tx.facts?.err != null;
  failed ? stats.failed++ : stats.successful++;
  for (const label of labels) stats.classifications[label] = (stats.classifications[label] ?? 0) + 1;
  stats.token_transfers += tokenTransfers.length;
  stats.native_transfers += nativeTransfers.length;
  const isBuy = labels.includes("buy"), isSell = labels.includes("sell");
  if (isBuy) stats.buys++;
  if (isSell) stats.sells++;
  const tokenAmounts = tokenTransfers.map(x => {
    const raw = x.rawTokenAmount;
    return Number(x.tokenAmount ?? x.amount ?? (raw && typeof raw === "object" ? raw.tokenAmount : raw));
  }).filter(Number.isFinite);
  const solAmounts = nativeTransfers.map(x => Number(x.amount)).filter(Number.isFinite);
  if (isBuy || isSell) {
    if (tokenAmounts.length && solAmounts.length) stats.trade_events_with_amounts++;
    else stats.trade_events_without_amounts++;
  }
  for (const launch of matched) {
    const ev = {
      signature: tx.signature, slot: tx.slot ?? null, received_at: tx.notification_received_at,
      elapsed_ms: t - launch.t, status: failed ? "failed" : "successful",
      classification: labels, fee_lamports: tx.facts?.fee_lamports ?? parsed.fee ?? null,
      launch_bonding_curve: launch.bonding_curve ?? null,
      launch_associated_bonding_curve: launch.associated_bonding_curve ?? null,
      trade_instructions: tradeInstructions,
      parsed_events: parsed.events ?? parsed.parsedEvents ?? parsed.parsed_events ?? [],
      transaction_summary: parsed.summary ?? null,
      parsed_data: parsed.parsedData ?? parsed.parsed_data ?? null,
      token_transfers: tokenTransfers, native_transfers: nativeTransfers,
      matched_instructions: tx.matched_instructions ?? [],
      timestamp_basis: "local_confirmed_notification_receipt"
    };
    launch.events.push(ev);
    await writeLine(tape, { mint: launch.mint, launch_signature: launch.signature, ...ev });
  }
}
const windows = fs.createWriteStream(path.join(dir, "coin_windows_10s.jsonl"));
for (const l of launches) {
  l.events.sort((a,b) => (a.elapsed_ms ?? 0) - (b.elapsed_ms ?? 0));
  if (l.events.length) stats.windows_with_events++; else stats.windows_empty++;
  await writeLine(windows, {
    mint: l.mint, launch_signature: l.signature, launch_slot: l.slot ?? null,
    bonding_curve: l.bonding_curve ?? null, associated_bonding_curve: l.associated_bonding_curve ?? null,
    creator: l.creator ?? null, create_user: l.create_user ?? null,
    launch_received_at: l.notification_received_at, duration_ms: 10000,
    time_basis: "local_confirmed_notification_receipt",
    timing_warning: "Provisional receipt-time reconstruction only; not exact chain-time replay. Same-slot transaction index is unavailable.",
    transaction_count: l.events.length, events: l.events
  });
}
await Promise.all([new Promise(r => tape.end(r)), new Promise(r => windows.end(r))]);
const report = {
  generated_at: new Date().toISOString(), session_directory: path.basename(dir),
  timing_limit: "Parsed Streams notifications are confirmed-only, blockTime is null, and transaction index is unavailable. Ordering is provisional receipt-time ordering.",
  ...stats, output_files: ["reconstructed_tape.jsonl", "coin_windows_10s.jsonl"]
};
fs.writeFileSync(path.join(dir, "replay_audit.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
