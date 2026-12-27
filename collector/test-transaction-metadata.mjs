import assert from "node:assert/strict";
import { transactionMetadata } from "./transaction-metadata.mjs";

const preferred = transactionMetadata(
  { fee: 9000, feePayer: "parsed-payer", transactionIndex: 12, computeUnitsConsumed: 88000 },
  { fee: 7000, feePayer: "rpc-payer", blockTime: 123, transactionIndex: 10, computeUnitsConsumed: 77000 },
  ["account-zero"]
);
assert.deepEqual(preferred, {
  block_time: 123,
  transaction_index: 12,
  transaction_fee_lamports: 9000,
  transaction_fee_payer: "parsed-payer",
  transaction_compute_units_consumed: 88000,
  transaction_metadata_scope: "transaction_level_repeated_per_trade_event_deduplicate_by_signature"
});

const fallback = transactionMetadata(
  {},
  { fee: 5000, feePayer: "rpc-payer", blockTime: null },
  ["account-zero"]
);
assert.equal(fallback.transaction_fee_lamports, 5000);
assert.equal(fallback.transaction_fee_payer, "rpc-payer");
assert.equal(fallback.block_time, null);
assert.equal(fallback.transaction_index, null);
assert.equal(fallback.transaction_compute_units_consumed, null);

const payerFallback = transactionMetadata({ fee: 6000 }, {}, ["first-account"]);
assert.equal(payerFallback.transaction_fee_payer, "first-account");

console.log("Transaction metadata extraction tests passed.");
