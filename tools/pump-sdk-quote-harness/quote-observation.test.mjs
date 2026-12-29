import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { makeQuoteObservation, OBSERVATION_SCHEMA, WSOL_MINT, NATIVE_SOL_MINT, isSupportedSolQuoteMint } from "./quote-observation.mjs";

const raw = {
  mint: Buffer.from("mint-account"),
  bonding_curve: Buffer.from("curve-account"),
  global: Buffer.from("global-account"),
  fee_config: Buffer.from("fee-config-account"),
};
const sha = (name) => createHash("sha256").update(raw[name]).digest("hex");
const accountHashes = {
  mint: sha("mint"), bonding_curve: sha("bonding_curve"),
  global: sha("global"), fee_config: sha("fee_config"),
};
const accountState = {
  mint: { owner: "TokenProgram111", data_base64: raw.mint.toString("base64"), sha256: accountHashes.mint },
  bonding_curve: { owner: "PumpProgram111", data_base64: raw.bonding_curve.toString("base64"), sha256: accountHashes.bonding_curve },
  global: { owner: "PumpProgram111", data_base64: raw.global.toString("base64"), sha256: accountHashes.global },
  fee_config: { owner: "PumpFees111", data_base64: raw.fee_config.toString("base64"), sha256: accountHashes.fee_config },
};

const base = {
  mint: "Mint111", quoteMint: WSOL_MINT,
  tokenProgram: "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
  curveComplete: false, mayhemMode: false, cashbackCoin: false,
  slotBefore: 100, slotAfter: 100, accountHashes, accountState,
  snapshotBlockhash: "blockhash-100", snapshotBlockhashStatus: "available",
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
  assert.equal(row.account_sha256.bonding_curve, accountHashes.bonding_curve);
  assert.equal(row.account_state.bonding_curve.data_base64, accountState.bonding_curve.data_base64);
  assert.equal(row.snapshot_blockhash, "blockhash-100");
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

test("rejects raw account bytes that do not match their stored hash", () => {
  const corrupted = {
    ...base,
    accountState: {
      ...base.accountState,
      bonding_curve: {
        ...base.accountState.bonding_curve,
        data_base64: Buffer.from("tampered").toString("base64"),
      },
    },
  };
  assert.throws(() => makeQuoteObservation(corrupted),
    /raw_account_state_hash_mismatch:bonding_curve/);
});

test("allows unavailable blockhash only with explicit status", () => {
  const row = makeQuoteObservation({
    ...base, snapshotBlockhash: null, snapshotBlockhashStatus: "rpc_error",
  });
  assert.equal(row.snapshot_blockhash, null);
  assert.equal(row.snapshot_blockhash_status, "rpc_error");
});
