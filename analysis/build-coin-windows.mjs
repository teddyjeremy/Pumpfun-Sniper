import fs from "node:fs";
import path from "node:path";

const sessionDir = process.argv[2];
if (!sessionDir) {
  console.error("Usage: node analysis/build-coin-windows.mjs <session-directory>");
  process.exit(1);
}

const transactionFile = path.join(sessionDir, "raw_transactions.jsonl");
const launchFile = path.join(sessionDir, "launches.jsonl");
if (!fs.existsSync(transactionFile) || !fs.existsSync(launchFile)) {
  console.error("Session directory must contain raw_transactions.jsonl and launches.jsonl");
  process.exit(1);
}

function readJsonl(file) {
  const content = fs.readFileSync(file, "utf8");
  return content.split(/\r?\n/).filter(Boolean).map((line, index) => {
    try { return JSON.parse(line); }
    catch (error) { throw new Error(`Invalid JSON at ${file} line ${index + 1}: ${error.message}`); }
  });
}

const transactions = readJsonl(transactionFile);
const eventsFile = path.join(sessionDir, "events.jsonl");
const excludedMayhemMints = new Set(
  fs.existsSync(eventsFile)
    ? readJsonl(eventsFile).filter(event => event.type === "mayhem_launch_excluded").map(event => event.mint).filter(Boolean)
    : []
);
const allLaunches = readJsonl(launchFile);
const launches = allLaunches.filter(launch => !excludedMayhemMints.has(launch.mint));
const mayhemLaunchesExcluded = allLaunches.length - launches.length;
const accountUpdatesFile = path.join(sessionDir, "account_updates.jsonl");
const decodedAccountUpdatesFile = path.join(sessionDir, "decoded_account_updates.jsonl");
const accountUpdates = fs.existsSync(decodedAccountUpdatesFile)
  ? readJsonl(decodedAccountUpdatesFile)
  : (fs.existsSync(accountUpdatesFile) ? readJsonl(accountUpdatesFile) : []);
const accountUpdateTimes = accountUpdates.map((update) => ({
  update,
  time: Date.parse(update.received_at ?? "")
})).filter((entry) => Number.isFinite(entry.time));

const transactionTimes = transactions.map((tx) => ({
  tx,
  time: Date.parse(tx.notification_received_at ?? "")
})).filter((entry) => Number.isFinite(entry.time));

const output = path.join(sessionDir, "coin_windows_10s.jsonl");
const stream = fs.createWriteStream(output);
let windows = 0;
let windowsWithoutMint = 0;

for (const launch of launches) {
  const mint = launch.mint;
  const start = Date.parse(launch.notification_received_at ?? "");
  if (!mint || !Number.isFinite(start)) {
    windowsWithoutMint += 1;
    stream.write(JSON.stringify({
      type: "coin_window_unresolved",
      launch_signature: launch.signature,
      mint: mint ?? null,
      reason: !mint ? "mint_not_extracted" : "invalid_launch_notification_timestamp"
    }) + "\n");
    continue;
  }

  const end = start + 10000;
  const trackedAddresses = new Set([mint, launch.bonding_curve, launch.associated_bonding_curve].filter(Boolean));
  const matchingAccountUpdates = accountUpdateTimes
    .filter(({ update, time }) => time >= start && time <= end && trackedAddresses.has(update.account))
    .sort((a, b) => a.time - b.time)
    .map(({ update }) => update);
  const matching = transactionTimes
    .filter(({ tx, time }) => {
      const keys = tx.account_keys_full ?? tx.facts?.account_keys_full ?? [];
      return time >= start && time <= end && [...trackedAddresses].some((address) => keys.includes(address));
    })
    .sort((a, b) => a.time - b.time)
    .map(({ tx }) => ({
      signature: tx.signature,
      matched_tracked_accounts: [...trackedAddresses].filter((address) =>
        (tx.account_keys_full ?? tx.facts?.account_keys_full ?? []).includes(address)
      ),
      slot: tx.slot,
      block_time: tx.block_time,
      notification_received_at: tx.notification_received_at,
      fetched_at: tx.fetched_at,
      classification: tx.classification,
      failed: Boolean(tx.facts?.err),
      fee_lamports: tx.facts?.fee_lamports ?? null,
      compute_units_consumed: tx.facts?.compute_units_consumed ?? null,
      pre_token_balances: tx.facts?.pre_token_balances ?? [],
      post_token_balances: tx.facts?.post_token_balances ?? [],
      account_keys_full: tx.account_keys_full ?? tx.facts?.account_keys_full ?? [],
      instructions: tx.facts?.instructions ?? [],
      raw_transaction: tx.raw_rpc_result ?? tx.transaction
    }));

  stream.write(JSON.stringify({
    type: "coin_window_10s",
    mint,
    bonding_curve: launch.bonding_curve ?? null,
    associated_bonding_curve: launch.associated_bonding_curve ?? null,
    launch_signature: launch.signature,
    start_at: new Date(start).toISOString(),
    end_at: new Date(end).toISOString(),
    duration_ms: 10000,
    window_time_basis: "local_notification_receipt_time",
    timing_warning: "For Parsed Streams, notifications are confirmed-only and blockTime is null; this is a provisional observation window, not an exact chain-execution-time window.",
    transaction_count: matching.length,
    account_update_count: matchingAccountUpdates.length,
    account_updates: matchingAccountUpdates,
    transactions: matching
  }) + "\n");
  windows += 1;
}

stream.end(() => {
  console.log(JSON.stringify({
    output,
    launches_seen: allLaunches.length,
    mayhem_launches_excluded: mayhemLaunchesExcluded,
    launches_after_mayhem_filter: launches.length,
    windows_written: windows,
    windows_unresolved: windowsWithoutMint,
    raw_transactions_available: transactions.length,
    account_updates_available: accountUpdates.length,
    account_updates_source: fs.existsSync(decodedAccountUpdatesFile) ? "decoded_account_updates.jsonl" : "account_updates.jsonl"
  }, null, 2));
});
