import assert from "node:assert/strict";
import { scanMintHolderHistory, holderHistoryScanBounds } from "./holder-history-scan.mjs";

function response(body, status = 200) {
  return { ok: status >= 200 && status < 300, status,
    text: async () => JSON.stringify(body), json: async () => body };
}
function parsed(signature, slot, extra = {}) {
  return { signature, parserStatus: "OK", rawTransaction: { meta: { preTokenBalances: [], postTokenBalances: [] } }, parsed: {
    signature, slot, transactionIndex: 3, blockTime: 1800000000,
    tokenTransfers: [{
      mint: "MintA", fromTokenAccount: "SourceAta", toTokenAccount: "NewAta",
      fromUserAccount: "SourceOwner", toUserAccount: "Buyer",
      tokenAmount: 1.25, rawTokenAmount: { tokenAmount: "125", decimals: 2 }
    }],
    instructions: [{
      programId: "ATokenProgram", instructionName: "create_associated_token_account",
      instructionIndex: 2, accounts: { mint: "MintA", account: "NewAta", wallet: "Buyer" }
    }, {
      programId: "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL",
      instructionName: "create_idempotent", instructionIndex: 3,
      accounts: { mint: "MintA", account: "NewAta", wallet: "Buyer" }
    }],
    ...extra
  }};
}

const calls = [];
const first = {
  data: [parsed("Sig1", 101)],
  paginationToken: "next",
  scan: { stoppedOn: "limit", scannedTransactions: 100, matchedTransactions: 1, creditsCharged: 11 }
};
const second = {
  data: [],
  scan: { stoppedOn: "windowEnd", scannedTransactions: 5, matchedTransactions: 0, creditsCharged: 10 }
};
const result = await scanMintHolderHistory({
  apiKey: "test-key", mint: "MintA", startSlot: 101, endSlot: 110,
  fetchImpl: async (_url, init) => {
    const body = JSON.parse(init.body);
    calls.push(body);
    if (Array.isArray(body.transactions)) return response([parsed("Sig1", 101)]);
    return response(calls.filter(x => !Array.isArray(x.transactions)).length === 1 ? first : second);
  },
  sleep: async () => {}
});
assert.equal(calls.length, 3);
assert.equal(calls[0].address, "MintA");
assert.deepEqual(calls[0].match.mints, [{ mint: "MintA" }]);
assert.equal(calls[0].tokenAccounts, "all");
assert.equal(calls[2].rawTransaction, "json");
assert.deepEqual(calls[2].transactions, ["Sig1"]);
assert.deepEqual(calls[0].slot, { gte: 101, lte: 110 });
assert.equal(result.history_scan_complete, true);
assert.equal(result.matched_transactions, 1);
assert.equal(result.transfer_rows.length, 1);
assert.equal(result.transfer_rows[0].to_token_account, "NewAta");
assert.equal(result.transfer_rows[0].raw_token_amount.tokenAmount, "125");
assert.equal(result.account_creation_instruction_rows.length, 2);
assert.equal(result.transactions[0].raw_transaction_status, "returned_by_parse_transactions");
assert.equal(result.raw_transaction_metadata_audit.returned, 1);
assert.equal(result.account_creation_instruction_rows[0].account_owner_decoding_status, "not_decoded_by_this_adapter");

await assert.rejects(() => scanMintHolderHistory({
  apiKey: "x", mint: "MintA", startSlot: 10, endSlot: 9
}), /slot_bounds_invalid/);

await assert.rejects(() => scanMintHolderHistory({
  apiKey: "x", mint: "MintA", startSlot: 1, endSlot: 2,
  fetchImpl: async () => response({ data: [], scan: { stoppedOn: "budget" } }),
  sleep: async () => {}
}), /window_end/);

const bad = await scanMintHolderHistory({
  apiKey: "x", mint: "MintA", startSlot: 1, endSlot: 2,
  fetchImpl: async () => response({
    data: [{ signature: "Bad", parserStatus: "ERROR", parserError: "bad parser" }],
    scan: { stoppedOn: "windowEnd", scannedTransactions: 1, matchedTransactions: 1 }
  }),
  sleep: async () => {}
});
assert.equal(bad.history_scan_complete, false);
assert.equal(bad.parser_errors, 1);

const scanOnce = () => response({
  data: [parsed("Sig1", 101)],
  scan: { stoppedOn: "windowEnd", scannedTransactions: 1, matchedTransactions: 1, creditsCharged: 11 }
});
let parseAttempts = 0;
const retried = await scanMintHolderHistory({
  apiKey: "test-key", mint: "MintA", startSlot: 101, endSlot: 110,
  fetchImpl: async url => {
    if (url.includes("/transactions?")) {
      parseAttempts++;
      return parseAttempts === 1 ? response({ error: "temporary" }, 503) : response([parsed("Sig1", 101)]);
    }
    return scanOnce();
  },
  sleep: async () => {}
});
assert.equal(parseAttempts, 2);
assert.equal(retried.raw_transaction_metadata_audit.retries, 1);
assert.equal(retried.raw_transaction_metadata_audit.returned, 1);

const conflict = await scanMintHolderHistory({
  apiKey: "test-key", mint: "MintA", startSlot: 101, endSlot: 110,
  fetchImpl: async url => url.includes("/transactions?")
    ? response([
        { signature: "Sig1", parserStatus: "OK", rawTransaction: { marker: "A" } },
        { signature: "Sig1", parserStatus: "OK", rawTransaction: { marker: "B" } },
      ])
    : scanOnce(),
  sleep: async () => {}
});
assert.equal(conflict.transactions[0].rawTransaction, null);
assert.equal(conflict.transactions[0].raw_transaction_status, "conflicting_duplicate_raw_transaction_payload");
assert.deepEqual(conflict.raw_transaction_metadata_audit.conflicting_duplicate_signatures, ["Sig1"]);

const unexpected = await scanMintHolderHistory({
  apiKey: "test-key", mint: "MintA", startSlot: 101, endSlot: 110,
  fetchImpl: async url => url.includes("/transactions?")
    ? response([
        { signature: "OtherSig", parserStatus: "OK", rawTransaction: { marker: "other" } },
        { signature: "Sig1", parserStatus: "OK", rawTransaction: { marker: "valid" } },
      ])
    : scanOnce(),
  sleep: async () => {}
});
assert.equal(unexpected.raw_transaction_metadata_audit.returned, 1);
assert.deepEqual(unexpected.raw_transaction_metadata_audit.unexpected_signatures, ["OtherSig"]);
assert.equal(unexpected.transactions[0].rawTransaction.marker, "valid");


const bounds = holderHistoryScanBounds({
  snapshot: { rpc_context_slot: 100 },
  decision: { decision_slot: 103 },
  reconciliationSnapshot: { snapshot_kind: "post_decision_reconciliation",
    status: "captured_diagnostic", context_slots_match: true,
    decision_slot: 103, rpc_context_slot: 108 }
});
assert.deepEqual(bounds, { ok: true, start_slot: 101, end_slot: 108,
  baseline_context_slot: 100, decision_slot: 103, reconciliation_context_slot: 108 });
const missingAnchor = holderHistoryScanBounds({
  snapshot: { rpc_context_slot: 100 }, decision: { decision_slot: 103 },
  reconciliationSnapshot: { status: "captured_diagnostic", context_slots_match: true,
    decision_slot: 103, rpc_context_slot: 108 }
});
assert.equal(missingAnchor.ok, false);
assert.equal(missingAnchor.reason, "missing_or_incoherent_post_decision_reconciliation_snapshot");

console.log("mint-scoped holder history scan tests passed");
