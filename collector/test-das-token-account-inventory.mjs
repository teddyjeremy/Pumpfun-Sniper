import assert from "node:assert/strict";
import { captureDasTokenAccountInventory } from "./das-token-account-inventory.mjs";

const mint = "Mint111111111111111111111111111111111111111";
const mk = (page, rows, total = 3, slot = 500) => ({
  page, limit: 2, total, last_indexed_slot: slot, token_accounts: rows
});
const row = (address, amount = "12") => ({ address, mint, owner: "Owner111111111111111111111111111111111111", amount });
const calls = [];
const paged = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["k1", "k2"],
  fetchImpl: async (_url, options) => {
    const body = JSON.parse(options.body);
    calls.push(body);
    return { ok: true, json: async () => ({ jsonrpc: "2.0", result: body.params.page === 1
      ? mk(1, [row("Account11111111111111111111111111111111111"), row("Account22222222222222222222222222222222222")])
      : mk(2, [row("Account33333333333333333333333333333333333", 0)]) }) };
  }
});
assert.equal(paged.indexed_view_status, "all_reported_pages_reconciled_through_last_indexed_slot");
assert.equal(paged.returned_account_count, 3);
assert.equal(paged.provider_enumeration_completeness, "unknown");
assert.equal(calls.length, 2);
assert.equal(calls[0].params.options.showZeroBalance, true);
assert.equal(calls[1].params.page, 2);
assert.equal(paged.accounts[2].amount_raw, "0");

const emptyIntermediate = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["k"],
  fetchImpl: async (_url, options) => {
    const p = JSON.parse(options.body).params.page;
    return { ok: true, json: async () => ({ result: p === 1 ? mk(1, [], 2) : mk(2, [row("Account44444444444444444444444444444444444"), row("Account55555555555555555555555555555555555")], 2) }) };
  }
});
assert.equal(emptyIntermediate.indexed_view_status, "unknown");
assert.ok(emptyIntermediate.reason_codes.includes("das_page_count_inconsistent_with_total"));

const changing = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["k"],
  fetchImpl: async (_url, options) => {
    const p = JSON.parse(options.body).params.page;
    return { ok: true, json: async () => ({ result: p === 1 ? mk(1, [row("Account66666666666666666666666666666666666"), row("Account77777777777777777777777777777777777")], 3, 500) : mk(2, [row("Account88888888888888888888888888888888888")], 3, 501) }) };
  }
});
assert.ok(changing.reason_codes.includes("das_total_or_indexed_slot_changed_between_pages"));

const duplicate = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["k"],
  fetchImpl: async () => ({ ok: true, json: async () => ({ result: { page: 1, limit: 2, total: 2, last_indexed_slot: 500, token_accounts: [row("Duplicate1111111111111111111111111111111111"), row("Duplicate1111111111111111111111111111111111")] } }) })
});
assert.ok(duplicate.reason_codes.includes("das_duplicate_token_account_address"));

const wrongMint = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["k"],
  fetchImpl: async () => ({ ok: true, json: async () => ({ result: { page: 1, limit: 2, total: 1, last_indexed_slot: 500, token_accounts: [{ ...row("Account99999999999999999999999999999999999"), mint: "OtherMint" }] } }) })
});
assert.ok(wrongMint.reason_codes.includes("das_token_account_row_invalid"));

const malformed = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["k"],
  fetchImpl: async () => ({ ok: true, json: async () => ({ result: { page: 1, limit: 2, total: 1, last_indexed_slot: 500, token_accounts: [row("Accountaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "1.5")] } }) })
});
assert.ok(malformed.reason_codes.includes("das_token_account_row_invalid"));

const capped = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["k"], maxPages: 1,
  fetchImpl: async () => ({ ok: true, json: async () => ({ result: mk(1, [row("Accountbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"), row("Accountcccccccccccccccccccccccccccccccccccc")], 3) }) })
});
assert.ok(capped.reason_codes.includes("das_page_limit_exhausted"));

let attempts = 0;
const retried = await captureDasTokenAccountInventory({
  mint, limit: 2, apiKeys: ["key-a", "key-b"], maxAttemptsPerPage: 2,
  fetchImpl: async (_url, options) => {
    attempts++;
    if (attempts === 1) return { ok: false, status: 503 };
    return { ok: true, json: async () => ({ result: mk(1, [row("Accountdddddddddddddddddddddddddddddddddddd")], 1) }) };
  }
});
assert.equal(retried.indexed_view_status, "all_reported_pages_reconciled_through_last_indexed_slot");
assert.equal(retried.retries, 1);
assert.equal(attempts, 2);

console.log("DAS token-account inventory tests passed");
