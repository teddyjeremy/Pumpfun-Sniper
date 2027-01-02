import assert from "node:assert/strict";
import { scanMintHolderHistory } from "./holder-history-scan.mjs";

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
console.log("mint-scoped holder history scan tests passed");
