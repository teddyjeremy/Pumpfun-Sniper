import assert from "node:assert/strict";
import { createCurveReserveSnapshot, createMarketWindowTracker } from "./market-window-metrics.mjs";

const record = createMarketWindowTracker();
const first = record({
  mint: "mint-1", timestampSeconds: 100, solAmountLamports: "1000000000",
  signature: "sig-1", slot: 10, isBuy: true
});
assert.equal(first.volume_last_30s_lamports, "1000000000");
assert.equal(first.volume_since_first_captured_trade_lamports, "1000000000");
assert.equal(first.quote_asset, "native_SOL");
assert.equal(first.timestamp_basis, "pumpfun_trade_event_onchain_timestamp");
assert.equal(first.evidence_class, "measured");

const second = record({
  mint: "mint-1", timestampSeconds: 130, solAmountLamports: "2000000000",
  signature: "sig-2", slot: 11, isBuy: false
});
assert.equal(second.volume_last_30s_lamports, "3000000000");
assert.equal(second.event_count_last_30s, 2);

const third = record({
  mint: "mint-1", timestampSeconds: 131, solAmountLamports: "500000000",
  signature: "sig-3", slot: 12, isBuy: true
});
assert.equal(third.volume_last_30s_lamports, "2500000000");
assert.equal(third.volume_since_first_captured_trade_lamports, "3500000000");
assert.equal(third.event_count_last_30s, 2);

const snapshot = createCurveReserveSnapshot({
  mint: "mint-1", signature: "sig-3", slot: 12, timestampSeconds: 131,
  virtualSolReserves: "30000000000",
  virtualTokenReserves: "1000000000000000",
  realSolReserves: "5000000000",
  realTokenReserves: "250000000000000",
  tokenDecimals: 6, isBuy: true
});
assert.equal(snapshot.schema_version, "pumpfun-curve-reserve-snapshot-v1");
assert.equal(snapshot.slot, 12);
assert.equal(snapshot.as_of_chain_timestamp_seconds, 131);
assert.equal(snapshot.virtual_sol_reserves_lamports, "30000000000");
assert.equal(snapshot.virtual_token_reserves_raw, "1000000000000000");
assert.equal(snapshot.evidence_class, "measured");
assert.equal(snapshot.state_basis, "post_instruction_virtual_reserves_from_trade_event");
assert.ok(Math.abs(snapshot.curve_implied_spot_price_sol_per_token - 3e-8) < 1e-15);
assert.equal(createCurveReserveSnapshot({
  mint: "mint-1", slot: 12, virtualSolReserves: "0",
  virtualTokenReserves: "1000000000000000"
}), null);


// A later chain event delivered first must not leak into an earlier event's
// point-in-time volume totals.
const outOfOrder = createMarketWindowTracker();
outOfOrder({
  mint: "mint-2", timestampSeconds: 130, solAmountLamports: "2000000000",
  signature: "later", slot: 12, transactionIndex: 2, isBuy: true
});
const earlier = outOfOrder({
  mint: "mint-2", timestampSeconds: 100, solAmountLamports: "1000000000",
  signature: "earlier", slot: 10, transactionIndex: 1, isBuy: true
});
assert.equal(earlier.volume_last_30s_lamports, "1000000000");
assert.equal(earlier.volume_since_first_captured_trade_lamports, "1000000000");
assert.equal(earlier.event_count_last_30s, 1);

// Same-slot events without transaction ordering are excluded rather than
// assumed to be prior merely because their notification arrived first.
const ambiguous = createMarketWindowTracker();
ambiguous({
  mint: "mint-3", timestampSeconds: 200, solAmountLamports: "1000000000",
  signature: "same-slot-a", slot: 20, isBuy: true
});
const ambiguousResult = ambiguous({
  mint: "mint-3", timestampSeconds: 200, solAmountLamports: "500000000",
  signature: "same-slot-b", slot: 20, isBuy: true
});
assert.equal(ambiguousResult.volume_last_30s_lamports, "500000000");
assert.equal(ambiguousResult.ordering_coverage, "partial");
assert.equal(ambiguousResult.ambiguous_same_slot_events_excluded, 1);

// With transaction indices, same-slot ordering is exact even when notifications
// arrive out of order.
const ordered = createMarketWindowTracker();
ordered({
  mint: "mint-4", timestampSeconds: 300, solAmountLamports: "2000000000",
  signature: "tx-2", slot: 30, transactionIndex: 2, isBuy: true
});
const firstInSlot = ordered({
  mint: "mint-4", timestampSeconds: 300, solAmountLamports: "1000000000",
  signature: "tx-1", slot: 30, transactionIndex: 1, isBuy: true
});
assert.equal(firstInSlot.volume_since_first_captured_trade_lamports, "1000000000");
const secondInSlot = ordered({
  mint: "mint-4", timestampSeconds: 300, solAmountLamports: "2000000000",
  signature: "tx-2", slot: 30, transactionIndex: 2, isBuy: true
});
assert.equal(secondInSlot.volume_since_first_captured_trade_lamports, "3000000000");
assert.equal(secondInSlot.ordering_coverage, "complete");

console.log("Market window and curve reserve snapshot tests passed.");
