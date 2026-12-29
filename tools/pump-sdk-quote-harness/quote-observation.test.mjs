import test from "node:test";
import assert from "node:assert/strict";
import { makeQuoteObservation, OBSERVATION_SCHEMA, WSOL_MINT } from "./quote-observation.mjs";

const base = {
  mint: "Mint111", quoteMint: WSOL_MINT,
  tokenProgram: "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
  curveComplete: false, mayhemMode: false, cashbackCoin: false,
  slotBefore: 100, slotAfter: 101,
  buyLamports: "100000000", buyTokenOut: "500000000",
  exactBuyCostLamports: "99900000", sellTokenIn: "500000000",
  sellLamportsOut: "80000000",
};

test("emits official SDK observation but never authorization", () => {
  const row = makeQuoteObservation(base);
  assert.equal(row.schema_version, OBSERVATION_SCHEMA);
  assert.equal(row.provider_version, "4.3.2");
  assert.equal(row.execution_cost_evidence_complete, false);
  assert.equal(row.strategy_authorization, false);
});
test("labels non-atomic RPC context", () => {
  assert.equal(makeQuoteObservation(base).context_consistency, "non_atomic_separate_rpc_reads");
});
test("sell quote is not mislabeled as a post-buy round trip", () => {
  assert.equal(makeQuoteObservation(base).sell.scenario,
    "independent_current_state_sell_quote_not_post_buy_round_trip");
});
test("rejects reversed slot bounds", () => {
  assert.throws(() => makeQuoteObservation({ ...base, slotAfter: 99 }),
    /invalid_slot_observation_bounds/);
});
test("rejects floating point amounts", () => {
  assert.throws(() => makeQuoteObservation({ ...base, buyLamports: "0.1" }),
    /invalid_decimal_amount/);
});
