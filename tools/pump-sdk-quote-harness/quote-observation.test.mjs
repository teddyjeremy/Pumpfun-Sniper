import test from "node:test";
import assert from "node:assert/strict";
import { makeQuoteObservation, OBSERVATION_SCHEMA, WSOL_MINT, NATIVE_SOL_MINT, isSupportedSolQuoteMint } from "./quote-observation.mjs";

const base = {
  mint: "Mint111", quoteMint: WSOL_MINT,
  tokenProgram: "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
  curveComplete: false, mayhemMode: false, cashbackCoin: false,
  slotBefore: 100, slotAfter: 100,
  accountHashes: {
    mint: "a".repeat(64), bonding_curve: "b".repeat(64),
    global: "c".repeat(64), fee_config: "d".repeat(64),
  },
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
test("labels single bank context and preserves state hashes", () => {
  const row = makeQuoteObservation(base);
  assert.equal(row.context_consistency, "single_bank_context_getMultipleAccountsInfoAndContext");
  assert.equal(row.account_sha256.bonding_curve, "b".repeat(64));
});
test("sell quote is not mislabeled as a post-buy round trip", () => {
  assert.equal(makeQuoteObservation(base).sell.scenario,
    "independent_current_state_sell_quote_not_post_buy_round_trip");
});
test("rejects mismatched account context slots", () => {
  assert.throws(() => makeQuoteObservation({ ...base, slotAfter: 101 }),
    /quote_accounts_not_from_one_bank_context/);
});
test("rejects invalid account hash", () => {
  assert.throws(() => makeQuoteObservation({
    ...base, accountHashes: { ...base.accountHashes, global: "bad" },
  }), /invalid_account_state_hashes/);
});
test("rejects floating point amounts", () => {
  assert.throws(() => makeQuoteObservation({ ...base, buyLamports: "0.1" }),
    /invalid_decimal_amount/);
});

test("accepts native SOL system-program quote mint used by Pump curves", () => {
  const row = makeQuoteObservation({ ...base, quoteMint: NATIVE_SOL_MINT });
  assert.equal(row.quote_mint, NATIVE_SOL_MINT);
});

test("accepts only native-SOL quote mint encodings", () => {
  assert.equal(isSupportedSolQuoteMint(NATIVE_SOL_MINT), true);
  assert.equal(isSupportedSolQuoteMint(WSOL_MINT), true);
  assert.equal(isSupportedSolQuoteMint("EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v"), false);
});
