import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "pumpfun-replay-audit-"));
try {
  const write = (name, rows) => {
    const file = path.join(dir, name);
    fs.writeFileSync(file, rows.map(x => JSON.stringify(x)).join("\n") + (rows.length ? "\n" : ""));
    return file;
  };
  const launches = write("launches.jsonl", [{ mint: "mint-a" }, { mint: "mint-b" }]);
  const events = write("events.jsonl", [
    { type: "launch_filter_decision", mint: "mint-a", passed: true },
    { type: "launch_filter_decision", mint: "mint-b", passed: false }
  ]);
  const snapshots = write("account_snapshots.jsonl", [{
    mint: "mint-a", triggering_slot: 10, decision_slot: 12, rpc_context_slot: 13
  }]);
  const trades = write("trade_events.jsonl", [{ mint: "mint-a", slot: 13 }]);
  const output = path.join(dir, "audit.json");
  const run = spawnSync(process.execPath, [
    "analysis/real_world_replay_evidence_audit.mjs",
    "--launches", launches, "--events", events, "--snapshots", snapshots,
    "--trade-events", trades, "--output", output
  ], { encoding: "utf8" });
  assert.equal(run.status, 0, run.stderr);
  const report = JSON.parse(fs.readFileSync(output, "utf8"));
  assert.equal(report.counts.launch_filter_passes, 1);
  assert.equal(report.counts.account_snapshots_later_context_slot, 1);
  const missingDecisionSlot = write("missing-decision-slot.jsonl", [{ mint: "mint-c", triggering_slot: 1, decision_slot: null, rpc_context_slot: 20 }]);
  const missingSlotRun = spawnSync(process.execPath, ["analysis/real_world_replay_evidence_audit.mjs", "--launches", launches, "--events", events, "--snapshots", missingDecisionSlot, "--trade-events", trades], { encoding: "utf8" });
  assert.equal(missingSlotRun.status, 0, missingSlotRun.stderr);
  const missingSlotReport = JSON.parse(missingSlotRun.stdout);
  assert.equal(missingSlotReport.counts.account_snapshots_later_context_slot, 0);
  assert.equal(missingSlotReport.counts.account_snapshots_without_exact_decision_slot, 1);
  assert.equal(report.qualification.full_real_world_replay_qualified, false);
  assert(report.blockers.includes("point_in_time_sol_market_snapshots_missing"));
  assert(report.blockers.includes("no_measured_confirmed_strategy_fills"));
} finally {
  fs.rmSync(dir, { recursive: true, force: true });
}
console.log("real-world replay evidence audit tests passed");
