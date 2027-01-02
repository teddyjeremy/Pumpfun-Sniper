import assert from "node:assert/strict";
import { captureTokenHolderSnapshot, TOKEN_PROGRAMS } from "./token-holder-inventory.mjs";

const mint = "So11111111111111111111111111111111111111112";
const calls = [];
const fetchImpl = async (_url, options) => {
  const body = JSON.parse(options.body);
  calls.push(body);
  const program = body.params[0];
  const slot = body.params[1].minContextSlot;
  return {
    ok: true,
    json: async () => ({ result: {
      context: { slot },
      value: [{
        pubkey: program === TOKEN_PROGRAMS.spl_token ? "TokenAccount1111111111111111111111111111111" : "TokenAccount2222222222222222222222222222222",
        account: { owner: program, lamports: 2039280, data: [Buffer.alloc(165).toString("base64"), "base64"] }
      }]
    } })
  };
};
const row = await captureTokenHolderSnapshot({
  mint, launchSlot: 99, minimumContextSlot: 105, snapshotKind: "post_decision_reconciliation",
  apiKeys: ["test-key"], fetchImpl, requestedAt: "2027-01-01T00:00:00.000Z"
});
assert.equal(calls.length, 2);
assert.equal(row.status, "captured_diagnostic");
assert.equal(row.rpc_context_slot, 105);
assert.equal(row.minimum_context_slot, 105);
assert.equal(row.snapshot_kind, "post_decision_reconciliation");
assert.equal(row.accounts.length, 2);
assert.equal(row.enumeration_completeness, "unknown");
assert.equal(row.beneficial_ownership_status, "unknown");
assert.equal(row.circulating_supply_status, "unknown");
assert.ok(row.reason_codes.includes("rpc_enumeration_completeness_not_independently_proven"));

const mismatchFetch = async (_url, options) => {
  const body = JSON.parse(options.body);
  const slot = body.params[0] === TOKEN_PROGRAMS.spl_token ? 100 : 101;
  return { ok: true, json: async () => ({ result: { context: { slot }, value: [] } }) };
};
const mismatch = await captureTokenHolderSnapshot({
  mint, launchSlot: 99, apiKeys: ["test-key"], fetchImpl: mismatchFetch
});
assert.equal(mismatch.status, "incomparable_program_snapshots");
assert.equal(mismatch.rpc_context_slot, null);
assert.ok(mismatch.reason_codes.includes("token_program_context_slots_differ"));

const failed = await captureTokenHolderSnapshot({
  mint, launchSlot: 99, apiKeys: ["test-key"],
  fetchImpl: async () => ({ ok: false, status: 429 })
});
assert.equal(failed.status, "unknown");
assert.ok(failed.reason_codes.includes("token_account_inventory_rpc_failed"));


const belowMinimum = await captureTokenHolderSnapshot({
  mint, launchSlot: 99, minimumContextSlot: 105, apiKeys: ["test-key"],
  fetchImpl: async () => ({ ok: true, json: async () => ({ result: {
    context: { slot: 104 }, value: []
  } }) })
});
assert.equal(belowMinimum.status, "unknown");
assert.match(belowMinimum.error, /context_below_minimum/);


const malformedOwner = await captureTokenHolderSnapshot({
  mint, launchSlot: 99, apiKeys: ["test-key"],
  fetchImpl: async (_url, options) => {
    const body = JSON.parse(options.body);
    const program = body.params[0];
    return { ok: true, json: async () => ({ result: { context: { slot: 105 }, value: [{
      pubkey: "TokenAccount1111111111111111111111111111111",
      account: { owner: TOKEN_PROGRAMS.spl_token, lamports: 1,
        data: [Buffer.alloc(165).toString("base64"), "base64"] }
    }] } }) };
  }
});
assert.equal(malformedOwner.status, "unknown");
assert.match(malformedOwner.error, /token_account_inventory_row_invalid/);

const wrongEncoding = await captureTokenHolderSnapshot({
  mint, launchSlot: 99, apiKeys: ["test-key"],
  fetchImpl: async (_url, options) => {
    const body = JSON.parse(options.body);
    const program = body.params[0];
    return { ok: true, json: async () => ({ result: { context: { slot: 105 }, value: [{
      pubkey: "TokenAccount3333333333333333333333333333333",
      account: { owner: program, lamports: 1,
        data: [Buffer.alloc(165).toString("base64"), "base58"] }
    }] } }) };
  }
});
assert.equal(wrongEncoding.status, "unknown");
assert.match(wrongEncoding.error, /token_account_inventory_row_invalid/);

console.log("token holder inventory capture tests passed");
