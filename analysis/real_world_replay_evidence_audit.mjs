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
const decisions = [...launches, ...eventRows].filter(x => x.type === "launch_filter_decision" && x.passed === true);
const snapshotMints = new Set(snapshots.map(x => x.mint).filter(Boolean));
const executionTypes = new Map();
for (const row of execution) executionTypes.set(row.event_type, (executionTypes.get(row.event_type) ?? 0) + 1);
const measuredConfirmedFills = execution.filter(x =>
  ["fill", "partial_fill", "exit_fill"].includes(x.event_type)
  && x.evidence_class === "measured" && x.details?.confirmation_status === "confirmed");
const report = {
  schema_version: "pumpfun-real-world-replay-evidence-audit-v1",
  counts: {
    launch_filter_passes: decisions.length,
    raw_account_snapshots: snapshots.length,
    passed_launches_without_snapshot: decisions.filter(x => !snapshotMints.has(x.mint)).length,
    account_snapshots_without_exact_decision_slot: snapshots.filter(x => !Number.isInteger(x.decision_slot)).length,
    account_snapshots_same_decision_slot: snapshots.filter(x => Number.isInteger(x.decision_slot) && x.rpc_context_slot === x.decision_slot).length,
    account_snapshots_later_context_slot: snapshots.filter(x => Number.isInteger(x.triggering_slot) && Number.isInteger(x.rpc_context_slot) && x.rpc_context_slot > x.decision_slot).length,
    trade_events: trades.length,
    migrated_pool_events: poolEvents.length,
    point_in_time_market_snapshots: market.length,
    measured_sol_volume_window_snapshots: marketMetrics.length,
    execution_events: execution.length,
    execution_event_types: Object.fromEntries(executionTypes),
    measured_confirmed_fills: measuredConfirmedFills.length
  },
  qualification: {
    complete_market_and_security_evidence: false,
    historical_exact_slot_account_state: snapshots.length > 0 && snapshots.every(x => Number.isInteger(x.decision_slot) && x.rpc_context_slot === x.decision_slot),
    actual_strategy_execution_telemetry: measuredConfirmedFills.length > 0,
    full_real_world_replay_qualified: false
  },
  blockers: []
};
if (!market.length) report.blockers.push("point_in_time_sol_market_snapshots_missing");
if (!marketMetrics.length) report.blockers.push("measured_sol_volume_window_metrics_missing");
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
