#!/usr/bin/env node
/**
 * Audit whether an archive contains the minimum evidence for a real-world replay.
 * This tool never upgrades simulated data into measured evidence.
 */
import fs from "node:fs";
import readline from "node:readline";

async function rows(file) {
  if (!file || !fs.existsSync(file)) return [];
  const out = [];
  const input = readline.createInterface({ input: fs.createReadStream(file), crlfDelay: Infinity });
  for await (const line of input) {
    if (!line.trim()) continue;
    try { out.push(JSON.parse(line)); } catch { out.push({ __parse_error: true }); }
  }
  return out;
}
function arg(name) {
  const i = process.argv.indexOf("--" + name);
  return i >= 0 ? process.argv[i + 1] : null;
}
const launches = await rows(arg("launches"));
const eventRows = await rows(arg("events"));
const snapshots = await rows(arg("snapshots"));
const trades = await rows(arg("trade-events"));
const poolEvents = await rows(arg("pool-events"));
const market = await rows(arg("market-snapshots"));
const marketMetrics = await rows(arg("market-metrics"));
const execution = await rows(arg("execution-events"));
const accountUpdates = await rows(arg("account-updates"));
let collectorStats = {};
const statsPath = arg("stats");
if (statsPath && fs.existsSync(statsPath)) {
  try { collectorStats = JSON.parse(fs.readFileSync(statsPath, "utf8")); } catch {}
}
const accountUpdateRoles = new Map();
for (const row of accountUpdates) accountUpdateRoles.set(row.role, (accountUpdateRoles.get(row.role) ?? 0) + 1);
const decisions = [...launches, ...eventRows].filter(x => x.type === "launch_filter_decision" && x.passed === true);
const snapshotMints = new Set(snapshots.map(x => x.mint).filter(Boolean));
const executionTypes = new Map();
for (const row of execution) executionTypes.set(row.event_type, (executionTypes.get(row.event_type) ?? 0) + 1);
const measuredConfirmedFills = execution.filter(x =>
  ["fill", "partial_fill", "exit_fill"].includes(x.event_type)
  && x.evidence_class === "measured" && x.details?.confirmation_status === "confirmed");
const requiredMarketFields = [
  "market_cap_usd", "volume_since_launch_usd", "volume_last_30s_usd",
  "quote_reserve_raw", "token_reserve_raw", "external_net_sol_flow_lamports",
  "recent_5_external_net_sol_flow_lamports", "creator_net_sell_lamports",
  "normalized_external_net_sol_flow", "normalized_recent_5_net_flow",
  "recent_5_buy_count", "recent_5_sell_count", "unique_external_buyers",
  "price_change_30s", "realized_volatility_30s", "top_buyer_share", "curve_progress"
];
const completeMarketStates = market.filter(row =>
  row.schema_version === "pumpfun-market-state-v1"
  && requiredMarketFields.every(field => row.coverage?.[field] === "complete")
);
const curveReserveSnapshots = market.filter(row =>
  ["pumpfun-curve-reserve-snapshot-v1", "pumpfun-curve-reserve-snapshot-v2"].includes(row.schema_version)
);
const report = {
  schema_version: "pumpfun-real-world-replay-evidence-audit-v2",
  counts: {
    launch_filter_passes: decisions.length,
    raw_account_snapshots: snapshots.length,
    live_account_update_rows: accountUpdates.length,
    live_account_update_unique_accounts: new Set(accountUpdates.map(x => x.account).filter(Boolean)).size,
    live_account_update_unique_mints: new Set(accountUpdates.map(x => x.mint).filter(Boolean)).size,
    live_account_update_roles: Object.fromEntries(accountUpdateRoles),
    live_account_update_rows_missing_context_slot: accountUpdates.filter(x => !Number.isInteger(x.context_slot ?? x.slot)).length,
    account_subscription_errors: collectorStats.account_subscription_errors ?? 0,
    account_subscription_reconnects: collectorStats.reconnects ?? 0,
    passed_launches_without_snapshot: decisions.filter(x => !snapshotMints.has(x.mint)).length,
    account_snapshots_without_exact_decision_slot: snapshots.filter(x => !Number.isInteger(x.decision_slot)).length,
    account_snapshots_same_decision_slot: snapshots.filter(x => Number.isInteger(x.decision_slot) && x.rpc_context_slot === x.decision_slot).length,
    account_snapshots_later_context_slot: snapshots.filter(x => Number.isInteger(x.decision_slot) && Number.isInteger(x.rpc_context_slot) && x.rpc_context_slot > x.decision_slot).length,
    trade_events: trades.length,
    migrated_pool_events: poolEvents.length,
    market_snapshot_rows: market.length,
    curve_reserve_snapshots: curveReserveSnapshots.length,
    complete_market_state_snapshots: completeMarketStates.length,
    unqualified_market_snapshot_rows: market.length - completeMarketStates.length,
    measured_sol_volume_window_metrics: marketMetrics.length,
    market_window_metrics_observed_ordered_only: marketMetrics.filter(x => x.ordering_coverage === "observed_ordered_only").length,
    market_window_metrics_partial_ordering: marketMetrics.filter(x => x.ordering_coverage === "partial").length,
    market_window_metrics_stream_completeness_unknown: marketMetrics.filter(x => x.stream_completeness === "unknown_live_stream_no_slot_watermark").length,
    execution_events: execution.length,
    execution_event_types: Object.fromEntries(executionTypes),
    measured_confirmed_fills: measuredConfirmedFills.length
  },
  qualification: {
    complete_market_and_security_evidence: false,
    historical_exact_slot_account_state: snapshots.length > 0 && snapshots.every(x => Number.isInteger(x.decision_slot) && x.rpc_context_slot === x.decision_slot),
    actual_strategy_execution_telemetry: measuredConfirmedFills.length > 0,
    live_account_update_stream_complete: false,
    full_real_world_replay_qualified: false
  },
  blockers: []
};
if (!curveReserveSnapshots.length) report.blockers.push("point_in_time_curve_reserve_snapshots_missing");
if (!completeMarketStates.length) report.blockers.push("complete_market_state_snapshots_missing");
if (!marketMetrics.length) report.blockers.push("measured_sol_volume_window_metrics_missing");
if (!accountUpdates.length) report.blockers.push("live_account_updates_missing");
else if (report.counts.account_subscription_errors || report.counts.account_subscription_reconnects) report.blockers.push("live_account_update_stream_has_gaps");
else report.blockers.push("live_account_update_stream_completeness_unproven");
if (report.counts.market_window_metrics_stream_completeness_unknown) report.blockers.push("market_window_stream_completeness_unproven");
if (report.counts.market_window_metrics_partial_ordering) report.blockers.push("market_window_same_slot_ordering_partial");
if (!snapshots.length) report.blockers.push("raw_account_snapshots_missing");
if (report.counts.account_snapshots_later_context_slot) report.blockers.push("account_reads_returned_after_decision_slot");
if (report.counts.account_snapshots_without_exact_decision_slot) report.blockers.push("exact_decision_slot_missing_for_account_reads");
if (report.counts.passed_launches_without_snapshot) report.blockers.push("some_first_stage_passes_have_no_account_snapshot");
if (!measuredConfirmedFills.length) report.blockers.push("no_measured_confirmed_strategy_fills");
if (!executionTypes.has("quote")) report.blockers.push("no_execution_quote_telemetry");
if (!executionTypes.has("failure") && !executionTypes.has("exit_failure")) report.blockers.push("no_transaction_failure_telemetry");
if (!trades.length) report.blockers.push("trade_event_tape_missing");
if (!poolEvents.length) report.blockers.push("migrated_pool_event_tape_missing");
console.log(JSON.stringify(report, null, 2));
if (arg("output")) fs.writeFileSync(arg("output"), JSON.stringify(report, null, 2) + "\n");
