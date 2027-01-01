import assert from "node:assert/strict";
import { decodeAccountInitializationInstruction, decodeRows } from "./decode-holder-account-initializations.mjs";

const token = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
const base = {
  mint: "MintA", signature: "Sig1", slot: 101, transaction_index: 4,
  instruction_index: 2, inner_instruction_index: 1, program_id: token,
  instruction_name: "initialize_account3", source: "helius_parsed_events_scan_mint_token_accounts_all",
  decoded: { args: { owner: "OwnerA" }, accounts: [
    { name: "account", pubkey: "AtaA" }, { name: "mint", pubkey: "MintA" }
  ] }
};
const row = decodeAccountInitializationInstruction(base);
assert.equal(row.token_account, "AtaA");
assert.equal(row.mint, "MintA");
assert.equal(row.token_owner, "OwnerA");
assert.equal(row.balance_replay_usable, true);

assert.equal(decodeAccountInitializationInstruction({ ...base, program_id: "NotToken" }), null);
assert.equal(decodeAccountInitializationInstruction({ ...base, decoded: null }), null);
assert.equal(decodeAccountInitializationInstruction({ ...base,
  decoded: { args: {}, accounts: [{ name: "account", pubkey: "AtaA" }, { name: "mint", pubkey: "MintA" }] }
}), null);
assert.equal(decodeAccountInitializationInstruction({ ...base, transaction_index: null }).balance_replay_usable, false);
assert.equal(decodeAccountInitializationInstruction({ ...base,
  decoded: { args: {}, accounts: [
    { name: "account", pubkey: "AtaA" }, { name: "mint", pubkey: "MintA" },
    { name: "owner", pubkey: "OwnerA" }, { name: "owner", pubkey: "OwnerB" }
  ] }
}), null);
assert.equal(decodeRows([base, { ...base, signature: "Sig2", instruction_name: "transfer" }]).length, 1);
console.log("holder account initialization decoder tests passed");
