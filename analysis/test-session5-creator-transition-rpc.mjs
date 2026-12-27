import assert from "node:assert/strict";
import { buildLaunchCreatorMap, buildTargets, inspectTransaction } from "./fetch_session5_creator_transition_transactions.mjs";

const rows = [
  {
    mint: "mint-x", slot: 10, signature: "transition-sig",
    is_create_transaction: false, classification: ["buy"],
    creator: "updated-creator", user: "wallet-b", is_buy: true
  },
  {
    mint: "mint-x", slot: 1, signature: "create-sig",
    is_create_transaction: true, classification: ["create", "buy"],
    creator: "launch-creator", user: "bundled-buyer", is_buy: true
  },
  {
    mint: "mint-x", slot: 11, signature: "creator-sell-sig",
    is_create_transaction: false, classification: ["sell"],
    creator: "updated-creator", user: "launch-creator", is_buy: false,
    sol_amount: 500
  }
];

assert.equal(buildLaunchCreatorMap(rows).get("mint-x"), "launch-creator");
const targets = buildTargets(rows, new Set(["create-sig"]));
assert.equal(targets.length, 2);
const transition = targets.find((x) => x.signature === "transition-sig");
assert.ok(transition.target_kinds.includes("creator_field_transition_first_event"));
const mismatch = targets.find((x) => x.signature === "creator-sell-sig");
assert.ok(mismatch.target_kinds.includes("launch_creator_mismatch_sell"));
assert.equal(mismatch.launch_creator_wallet, "launch-creator");

const inspection = inspectTransaction({
  slot: 11,
  transaction: { message: {
    accountKeys: [
      { pubkey: "launch-creator", signer: true },
      { pubkey: "other", signer: false }
    ],
    instructions: [{ programId: "pump-program" }]
  }},
  meta: { err: null, logMessages: ["Program log: Instruction: SetCreator"] }
}, mismatch);
assert.equal(inspection.status, "success");
assert.equal(inspection.launch_creator_is_fee_payer, true);
assert.equal(inspection.launch_creator_is_signer, true);
assert.equal(inspection.creator_update_log_matches.length, 1);
assert.equal(inspectTransaction(null, mismatch).status, "not_found");

console.log("Session-5 creator transition RPC parser tests passed.");
