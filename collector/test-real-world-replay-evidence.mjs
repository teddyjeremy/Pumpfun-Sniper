import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { captureAccountStateSnapshot, validateAccountStateSnapshot } from "./account-state-snapshot.mjs";
import { appendExecutionEvent, calculateExecutionLatency, makeExecutionEvent, quoteOutputSlippageBps, quoteToFillSlippageBps, validateExecutionEvent } from "./execution-ledger.mjs";
import { createMarketWindowTracker, createCurveReserveSnapshot } from "./market-window-metrics.mjs";

const fakeFetch = async (_url, options) => {
  const request = JSON.parse(options.body);
  if (request.method === "getBlockTime") {
    return { ok: true, json: async () => ({ result: 1_798_000_000 }) };
  }
  return {
    ok: true,
    json: async () => ({
      result: {
        context: { slot: 101 },
        value: [
          { owner: "Tokenkeg", lamports: 1, executable: false, rentEpoch: 1, data: [Buffer.from([1,2,3]).toString("base64"), "base64"] },
          { owner: "Pump", lamports: 2, executable: false, rentEpoch: 1, data: [Buffer.from([4,5,6]).toString("base64"), "base64"] }
        ]
      }
    })
  };
};

const snapshot = await captureAccountStateSnapshot({
  mint: "mint", bondingCurve: "curve", launchSlot: 100, minimumContextSlot: 100,
  apiKeys: ["test-key"], fetchImpl: fakeFetch
});
assert.equal(snapshot.status, "captured");
assert.equal(snapshot.rpc_context_slot, 101);
assert.equal(snapshot.minimum_context_slot, 100);
assert.ok(Date.parse(snapshot.observed_at) >= Date.parse(snapshot.requested_at));
assert(snapshot.reason_codes.includes("rpc_state_context_after_minimum_context_slot"));
assert.equal(validateAccountStateSnapshot(snapshot, { expectedMint: "mint" }).length, 0);
assert(validateAccountStateSnapshot(snapshot, { expectedMint: "mint", decisionSlot: 100 }).includes("account_state_after_decision_slot"));

const quote = makeExecutionEvent({
  eventId: "e1", tradeId: "t1", mint: "mint", eventType: "quote",
  occurredAt: "2026-12-31T00:00:00.000Z", evidenceClass: "measured",
  details: {
    quote_source: "test-sdk", quote_asset: "SOL", route_id: "curve:1", quote_id: "q1",
    input_amount_raw: "1000000", expected_output_amount_raw: "500000",
    minimum_output_amount_raw: "490000", price_impact_bps: 85,
    slippage_tolerance_bps: 200, fees: { protocol_lamports: 1000, creator_lamports: 200 }
  }
});
assert.deepEqual(validateExecutionEvent(quote), []);
assert.equal(quoteToFillSlippageBps({ side: "buy", quotedPrice: 2, fillPrice: 2.02 }), 100);
assert.equal(quoteToFillSlippageBps({ side: "sell", quotedPrice: 2, fillPrice: 1.98 }), 100);
assert.equal(quoteToFillSlippageBps({ side: "buy", quotedPrice: 0, fillPrice: 1 }), null);
assert.equal(quoteOutputSlippageBps({ quotedOutputRaw: "1000000", actualOutputRaw: "990000" }), 100);
assert.equal(quoteOutputSlippageBps({ quotedOutputRaw: "1000000", actualOutputRaw: "1010000" }), -100);
const journalPath = path.join(fs.mkdtempSync(path.join(os.tmpdir(), "pumpfun-ledger-")), "execution.jsonl");
assert.equal(appendExecutionEvent(journalPath, quote), "e1");
assert.equal(fs.readFileSync(journalPath, "utf8").trim().split("\n").length, 1);
fs.rmSync(path.dirname(journalPath), { recursive: true, force: true });

const unconfirmed = {
  schema_version: "pumpfun-execution-event-v1", event_id: "e2", trade_id: "t1",
  mint: "mint", event_type: "fill", occurred_at: "2026-12-31T00:00:00Z",
  evidence_class: "measured", details: {
    signature: "sig", actual_input_amount_raw: "1", actual_output_amount_raw: "2",
    inclusion_slot: 101, confirmation_status: "processed"
  }
};
assert(validateExecutionEvent(unconfirmed).includes("measured_fill_not_confirmed"));
assert.deepEqual(calculateExecutionLatency({
  signalAt: "2026-12-31T00:00:00.000Z",
  submitAt: "2026-12-31T00:00:00.010Z",
  inclusionAt: "2026-12-31T00:00:00.050Z",
  confirmationAt: "2026-12-31T00:00:00.090Z"
}), {
  signal_to_submit_ms: 10, submit_to_inclusion_ms: 40,
  inclusion_to_confirmation_ms: 40, signal_to_confirmation_ms: 90,
  basis: "observed_executor_wall_clock_timestamps"
});
const recordMarketWindow = createMarketWindowTracker();
const m1 = recordMarketWindow({ mint: "mint", timestampSeconds: 100, solAmountLamports: "2000000000", signature: "s1", slot: 1, isBuy: true });
const m2 = recordMarketWindow({ mint: "mint", timestampSeconds: 120, solAmountLamports: "3000000000", signature: "s2", slot: 2, isBuy: false });
assert.equal(m1.volume_last_30s_sol, 2);
assert.equal(m2.volume_last_30s_sol, 5);
const m3 = recordMarketWindow({ mint: "mint", timestampSeconds: 131, solAmountLamports: "1000000000", signature: "s3", slot: 3, isBuy: true });
assert.equal(m3.volume_last_30s_sol, 4);
assert.equal(m3.volume_since_first_captured_trade_sol, 6);
assert.equal(m3.timestamp_basis, "pumpfun_trade_event_onchain_timestamp");
const curve = createCurveReserveSnapshot({ mint: "mint", signature: "s3", slot: 3, timestampSeconds: 131, virtualSolReserves: "3000000000", virtualTokenReserves: "1000000000000000", realSolReserves: "1000000000", realTokenReserves: "500000000000000", tokenDecimals: 6, isBuy: true });
assert.equal(curve.state_basis, "post_instruction_virtual_reserves_from_trade_event");
assert.equal(curve.virtual_sol_reserves_lamports, "3000000000");
assert.equal(curve.quote_asset, "native_SOL");
assert.equal(curve.evidence_class, "measured");
assert(curve.limitations.some(x => x.includes("Does not calculate market capitalization")));

console.log("account-state snapshot and execution ledger tests passed");
