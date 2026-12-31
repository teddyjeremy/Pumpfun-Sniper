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

console.log("Market window and curve reserve snapshot tests passed.");
