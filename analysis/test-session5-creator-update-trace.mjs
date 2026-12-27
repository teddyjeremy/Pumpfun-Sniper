import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import {
  buildCreatorTransitionIntervals,
  collectCreatorTransitionCandidates,
  decodeCreatorFieldUpdateEvents,
  decodeMigrateBondingCurveCreatorEvents,
  encodeBase58,
  parseJsonlContent,
  signaturePageCoversInterval,
  inspectCreatorTransitionTransaction,
  retryDelayMs
} from "./trace_session5_creator_update_transactions.mjs";

assert.deepEqual(parseJsonlContent('{"a":1}\n{"b":2}{"c":3}'), [
  { a: 1 }, { b: 2 }, { c: 3 }
]);

const migrationEvent = Buffer.alloc(176);
migrationEvent.set(Buffer.from("9ba768dcd56cf303", "hex"), 0);
migrationEvent.writeBigInt64LE(1798284512n, 8);
const mintBytes = Buffer.alloc(32, 1);
const curveBytes = Buffer.alloc(32, 2);
const sharingBytes = Buffer.alloc(32, 3);
const oldCreatorBytes = Buffer.alloc(32, 4);
const newCreatorBytes = Buffer.alloc(32, 3);
migrationEvent.set(mintBytes, 16);
migrationEvent.set(curveBytes, 48);
migrationEvent.set(sharingBytes, 80);
migrationEvent.set(oldCreatorBytes, 112);
migrationEvent.set(newCreatorBytes, 144);
const decodedMigration = decodeMigrateBondingCurveCreatorEvents([
  "Program data: " + migrationEvent.toString("base64")
]);
assert.equal(decodedMigration.length, 1);
assert.equal(decodedMigration[0].mint, encodeBase58(mintBytes));
assert.equal(decodedMigration[0].bonding_curve, encodeBase58(curveBytes));
assert.equal(decodedMigration[0].sharing_config, encodeBase58(sharingBytes));
assert.equal(decodedMigration[0].old_creator, encodeBase58(oldCreatorBytes));
assert.equal(decodedMigration[0].new_creator, encodeBase58(newCreatorBytes));
assert.equal(decodedMigration[0].new_creator_equals_sharing_config, true);

const setCreatorEvent = Buffer.alloc(112);
setCreatorEvent.set(createHash("sha256").update("event:SetCreatorEvent").digest().subarray(0, 8), 0);
setCreatorEvent.writeBigInt64LE(1798284513n, 8);
setCreatorEvent.set(mintBytes, 16);
setCreatorEvent.set(curveBytes, 48);
setCreatorEvent.set(oldCreatorBytes, 80);
const migratePoolEvent = Buffer.alloc(176);
migratePoolEvent.set(createHash("sha256").update("event:MigratePoolCoinCreatorEvent").digest().subarray(0, 8), 0);
migratePoolEvent.writeBigInt64LE(1798284514n, 8);
migratePoolEvent.set(mintBytes, 16);
migratePoolEvent.set(curveBytes, 48);
migratePoolEvent.set(sharingBytes, 80);
migratePoolEvent.set(oldCreatorBytes, 112);
migratePoolEvent.set(newCreatorBytes, 144);
const otherCreatorEvents = decodeCreatorFieldUpdateEvents([
  "Program data: " + setCreatorEvent.toString("base64"),
  "Program data: " + migratePoolEvent.toString("base64")
]);
assert.equal(otherCreatorEvents.length, 2);
assert.equal(otherCreatorEvents[0].event_type, "SetCreatorEvent");
assert.equal(otherCreatorEvents[0].new_creator, encodeBase58(oldCreatorBytes));
assert.equal(otherCreatorEvents[1].event_type, "MigratePoolCoinCreatorEvent");
assert.equal(otherCreatorEvents[1].old_creator, encodeBase58(oldCreatorBytes));
assert.equal(otherCreatorEvents[1].new_creator, encodeBase58(newCreatorBytes));
assert.equal(otherCreatorEvents[1].new_creator_equals_sharing_config, true);

const tradeRows = [
  { mint: "mint-x", slot: 3, signature: "new-trade", creator: "new-creator",
    user: "wallet-b", classification: ["buy"], is_buy: true },
  { mint: "mint-x", slot: 1, signature: "create", creator: "launch-creator",
    user: "buyer", classification: ["create", "buy"], is_create_transaction: true },
  { mint: "mint-x", slot: 2, signature: "old-trade", creator: "launch-creator",
    user: "wallet-a", classification: ["sell"], is_buy: false }
];
const intervals = buildCreatorTransitionIntervals(tradeRows, [
  { mint: "mint-x", bonding_curve: "curve-x" }
]);
assert.equal(intervals.length, 1);
assert.equal(intervals[0].launch_creator, "launch-creator");
assert.equal(intervals[0].new_trade_event_creator, "new-creator");
assert.equal(intervals[0].last_old_creator_slot, 2);
assert.equal(intervals[0].last_old_creator_signature, "old-trade");
assert.equal(intervals[0].first_new_creator_slot, 3);
assert.deepEqual(intervals[0].query_addresses, ["mint-x", "curve-x"]);
assert.deepEqual(intervals[0].known_trade_signatures, ["old-trade", "new-trade"]);

const candidates = collectCreatorTransitionCandidates([
  { interval: intervals[0], address: "mint-x", signatures: [
    { signature: "old-trade", slot: 2 },
    { signature: "update-sig", slot: 3 },
    { signature: "too-old", slot: 1 }
  ]},
  { interval: intervals[0], address: "curve-x", signatures: [
    { signature: "update-sig", slot: 3 },
    { signature: "new-trade", slot: 3 }
  ]}
]);
assert.equal(candidates.length, 2);
assert.ok(candidates.some((candidate) => candidate.signature === "old-trade"));
const updateCandidate = candidates.find((candidate) => candidate.signature === "update-sig");
assert.deepEqual(updateCandidate.address_sources, ["mint-x", "curve-x"]);
assert.equal(updateCandidate.interval.mint, "mint-x");

const fullPageCovered = Array.from({ length: 1000 }, (_, index) => ({ slot: 1000 - index }));
const fullPageAtBoundary = Array.from({ length: 1000 }, (_, index) => ({ slot: 1009 - index }));
assert.equal(signaturePageCoversInterval(fullPageCovered, 10), true);
assert.equal(signaturePageCoversInterval(fullPageAtBoundary, 10), false);
assert.equal(signaturePageCoversInterval([{ slot: 20 }], 10), true);

const inspection = inspectCreatorTransitionTransaction({
  slot: 3,
  transaction: { message: {
    accountKeys: [
      { pubkey: "launch-creator", signer: true },
      { pubkey: "new-creator", signer: false }
    ],
    instructions: [{ programId: "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P", data: "abc", accounts: [0, 1] }]
  }},
  meta: { err: null, logMessages: ["Program log: Instruction: SetCreator"] }
}, intervals[0], "update-sig");
assert.equal(inspection.status, "success");
assert.equal(inspection.launch_creator_is_signer, true);
assert.equal(inspection.new_creator_is_signer, false);
assert.equal(inspection.creator_update_log_matches.length, 1);
assert.equal(inspection.pump_program_instruction_count, 1);
assert.equal(inspectCreatorTransitionTransaction(null, intervals[0], "missing").status, "not_found");

console.log("Session-5 creator update trace tests passed.");
\nassert.equal(retryDelayMs(0, 5000), 5000);\nassert.ok(retryDelayMs(0, 0) >= 1600 && retryDelayMs(0, 0) <= 2400);\nassert.ok(retryDelayMs(10, null) <= 72000);\n