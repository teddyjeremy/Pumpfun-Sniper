import assert from "node:assert/strict";
import { creatorUpdateObservation } from "../collector/creator-updates.mjs";

const setCreator = creatorUpdateObservation({
  instructionName: "set_creator",
  instructionIndex: 2,
  decoded: {
    args: { creator: "NewCreator111" },
    accounts: [
      { name: "mint", pubkey: "Mint111" },
      { name: "bonding_curve", pubkey: "Curve111" }
    ]
  }
}, { signature: "Sig1", slot: 100, receivedAt: "2026-12-26T00:00:00Z", transactionStatus: "successful" });

assert.equal(setCreator.mint, "Mint111");
assert.equal(setCreator.new_creator, "NewCreator111");
assert.equal(setCreator.new_creator_source, "decoded_instruction_argument");
assert.equal(setCreator.has_explicit_new_creator_argument, true);
assert.equal(setCreator.requires_followup_trade_confirmation, true);

const setMetaplex = creatorUpdateObservation({
  instructionName: "set_metaplex_creator",
  decoded: {
    args: {},
    accounts: [{ name: "mint", pubkey: "Mint222" }]
  }
}, { signature: "Sig2", slot: 101, transactionStatus: "successful" });

assert.equal(setMetaplex.mint, "Mint222");
assert.equal(setMetaplex.new_creator, null);
assert.equal(setMetaplex.requires_followup_trade_confirmation, true);

const legacyAdmin = creatorUpdateObservation({
  instructionName: "admin_set_creator",
  decoded: { args: { creator: "LegacyCreator" }, accounts: [{ name: "mint", pubkey: "Mint333" }] }
}, { signature: "Sig3", transactionStatus: "failed" });

assert.equal(legacyAdmin.creator_update_type, "admin_set_creator_legacy");
assert.equal(legacyAdmin.transaction_status, "failed");
assert.equal(legacyAdmin.mint, "Mint333");

assert.equal(creatorUpdateObservation({ instructionName: "admin_cto" }, { signature: "Sig4" }), null);
console.log("Creator update parser tests passed.");
