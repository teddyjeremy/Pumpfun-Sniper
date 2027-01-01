import assert from "node:assert/strict";
import { holderTransferEvents } from "./holder-transfer-events.mjs";

const rows = holderTransferEvents({
  mint: "MintA", signature: "Sig1", slot: 42, transactionIndex: 7,
  receivedAt: "2027-01-01T00:00:01Z", blockTime: 1800000000,
  transactionStatus: "successful",
  transfers: [
    { mint: "MintA", fromTokenAccount: "CurveAta", toTokenAccount: "NewAta",
      fromUserAccount: "Curve", toUserAccount: "Buyer", tokenAmount: 12.5,
      rawTokenAmount: { tokenAmount: "12500000", decimals: 6 } },
    { mint: "OtherMint", fromTokenAccount: "A", toTokenAccount: "B" },
    { mint: "MintA", fromUserAccount: "NoTokenAccount", toUserAccount: "Buyer" }
  ]
});
assert.equal(rows.length, 1);
assert.equal(rows[0].to_token_account, "NewAta");
assert.equal(rows[0].to_user_account, "Buyer");
assert.deepEqual(rows[0].raw_token_amount, { tokenAmount: "12500000", decimals: 6 });
assert.equal(rows[0].transaction_index, 7);
assert.equal(rows[0].transfer_index, 0);
assert.match(rows[0].transfer_semantics, /not complete mint history/);
assert.deepEqual(holderTransferEvents({ mint: "MintA", signature: "S", transfers: [] }), []);
console.log("holder transfer observation tests passed");
