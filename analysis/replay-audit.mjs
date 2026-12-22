import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";
import { once } from "node:events";

const dir = process.argv[2];
if (!dir) throw new Error("Usage: node analysis/replay-audit.mjs <session-directory>");
const txPath = path.join(dir, "raw_transactions.jsonl");
const launchPath = path.join(dir, "launches.jsonl");
const eventsPath = path.join(dir, "events.jsonl");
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
const excludedMayhemMints = new Set();
if (fs.existsSync(eventsPath)) {
  for await (const event of jsonl(eventsPath)) {
    if (event.type === "mayhem_launch_excluded" && event.mint) excludedMayhemMints.add(event.mint);
  }
}
const launchRecords = [];
const launchExclusions = { records_seen: 0, failed_create_attempts: 0, completion_tail_launches: 0, mayhem_launches: excludedMayhemMints.size, invalid_launch_records: 0, duplicate_successful_mints: 0 };
for await (const x of jsonl(launchPath)) {
  launchExclusions.records_seen++;
  const t = Date.parse(x.notification_received_at ?? "");
  if (!x.mint || !Number.isFinite(t)) { launchExclusions.invalid_launch_records++; continue; }
  if (x.failed === true) { launchExclusions.failed_create_attempts++; continue; }
  if (excludedMayhemMints.has(x.mint)) continue;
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
  mayhem_launches_excluded: launchExclusions.mayhem_launches,
  launches_total: launches.length, transactions_total: 0, transactions_malformed: 0,
  matched_to_launch_windows: 0, matched_multiple_launches: 0, failed: 0, successful: 0,
  classifications: {}, slots_missing: 0, receipt_times_missing: 0,
  token_transfers: 0, native_transfers: 0, buys: 0, sells: 0,
  trade_events_with_amounts: 0, trade_events_without_amounts: 0,
  compact_trade_events_read: 0, compact_trade_events_merged: 0,
  compact_trade_events_deduplicated: 0, compact_trade_events_unmatched_mint: 0,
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
      // The source transaction may be matched to multiple launch windows. These
      // are transaction-wide facts; retain the match set so downstream analyses
      // can reject ambiguous transfer attribution.
      matched_launch_mints: matched.map(x => x.mint),
      classification: labels, fee_lamports: tx.facts?.fee_lamports ?? parsed.fee ?? null,
      launch_bonding_curve: launch.bonding_curve ?? null,
      launch_associated_bonding_curve: launch.associated_bonding_curve ?? null,
      // TradeEvents are mint-specific. Never copy a different mint's TradeEvent
      // into this launch window just because the transaction also referenced
      // this launch's bonding-curve accounts.
      trade_instructions: tradeInstructions.filter(ix => ix?.decoded?.args?.mint === launch.mint),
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
// Merge the compact first-10-second TradeEvent tape. This restores price-path
// observations for launches whose full raw transactions were intentionally discarded.
const launchesByMint = new Map(launches.map(launch => [launch.mint, launch]));
const compactTradePath = path.join(dir, "trade_events.jsonl");
if (fs.existsSync(compactTradePath)) {
  const existingKeys = new Map();
  for (const launch of launches) {
    const keys = new Set();
    for (const event of launch.events) {
      for (const ix of (event.trade_instructions ?? [])) {
        if (!/tradeevent/i.test(String(ix?.instructionName ?? ix?.name ?? ""))) continue;
        keys.add([
          event.signature ?? "",
          ix.instructionIndex ?? "",
          ix.innerInstructionIndex ?? "",
          ix.decoded?.args?.user ?? "",
          ix.decoded?.args?.sol_amount ?? "",
          ix.decoded?.args?.token_amount ?? ""
        ].join("|"));
      }
    }
    existingKeys.set(launch.mint, keys);
  }
  for await (const record of jsonl(compactTradePath)) {
    stats.compact_trade_events_read++;
    const launch = launchesByMint.get(record.mint);
    if (!launch) { stats.compact_trade_events_unmatched_mint++; continue; }
    const key = [
      record.signature ?? "",
      record.instruction_index ?? "",
      record.inner_instruction_index ?? "",
      record.user ?? "",
      record.sol_amount ?? "",
      record.token_amount ?? ""
    ].join("|");
    const keys = existingKeys.get(record.mint);
    if (keys.has(key)) { stats.compact_trade_events_deduplicated++; continue; }
    keys.add(key);
    const args = {
      mint: record.mint,
      user: record.user,
      creator: record.creator,
      is_buy: record.is_buy,
      mayhem_mode: record.mayhem_mode,
      sol_amount: record.sol_amount,
      token_amount: record.token_amount,
      quote_amount: record.quote_amount,
      virtual_sol_reserves: record.virtual_sol_reserves,
      virtual_token_reserves: record.virtual_token_reserves,
      real_sol_reserves: record.real_sol_reserves,
      real_token_reserves: record.real_token_reserves,
      fee: record.fee,
      fee_basis_points: record.fee_basis_points,
      creator_fee: record.creator_fee,
      creator_fee_basis_points: record.creator_fee_basis_points,
      buyback_fee: record.buyback_fee,
      buyback_fee_basis_points: record.buyback_fee_basis_points,
      quote_transfer_fee: record.quote_transfer_fee,
      timestamp: record.timestamp
    };
    launch.events.push({
      signature: record.signature,
      slot: record.slot ?? null,
      received_at: record.received_at ?? null,
      elapsed_ms: Number(record.elapsed_ms),
      status: record.status ?? "successful",
      classification: record.classification ?? [],
      is_create_transaction: record.is_create_transaction === true,
      trade_instructions: [{
        programId: record.program_id ?? "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
        instructionName: record.instruction_name ?? "TradeEvent",
        instructionIndex: record.instruction_index ?? null,
        innerInstructionIndex: record.inner_instruction_index ?? null,
        decoded: { args }
      }],
      parsed_events: [],
      transaction_summary: null,
      parsed_data: null,
      token_transfers: [],
      native_transfers: [],
      matched_instructions: [{
        program_id: record.program_id ?? "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
        program_name: "pump",
        instruction_name: record.instruction_name ?? "TradeEvent",
        instruction_index: record.instruction_index ?? null,
        inner_instruction_index: record.inner_instruction_index ?? null
      }],
      timestamp_basis: record.timestamp_basis ?? "local_confirmed_notification_receipt",
      source: "compact_trade_events"
    });
    stats.compact_trade_events_merged++;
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
  ...stats, output_files: ["reconstructed_tape.jsonl", "coin_windows_10s.jsonl", ...(fs.existsSync(compactTradePath) ? ["trade_events.jsonl"] : [])]
};
fs.writeFileSync(path.join(dir, "replay_audit.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify(report, null, 2));
