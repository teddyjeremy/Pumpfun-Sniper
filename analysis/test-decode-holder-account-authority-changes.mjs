import test from "node:assert/strict";
import { decodeAccountOwnerAuthorityChange } from "./decode-holder-account-authority-changes.mjs";

const mint = "Mint";
const oldOwner = "OwnerOld";
const newOwner = "OwnerNew";
const account = "TokenAccount";
const ix = (overrides = {}) => ({
  programId: "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  instructionName: "set_authority",
  instructionIndex: 2,
  innerInstructionIndex: 1,
  decoded: {
    accounts: [
      { name: "account", pubkey: account },
      { name: "current_authority", pubkey: oldOwner },
    ],
    args: { authorityType: "accountOwner", newAuthority: newOwner },
  },
  ...overrides,
});
const base = { mint, signature: "Sig", slot: 10, transaction_index: 3, instruction: ix() };
const row = decodeAccountOwnerAuthorityChange(base);
test.ok(row);
test.equal(row.token_account, account);
test.equal(row.current_authority, oldOwner);
test.equal(row.new_authority, newOwner);
test.equal(row.authority_type, "account_owner");
test.equal(row.ordering_usable, true);
test.equal(decodeAccountOwnerAuthorityChange({ ...base,
  instruction: ix({ decoded: { accounts: ix().decoded.accounts,
    args: { authorityType: "closeAccount", newAuthority: newOwner } } }) }), null);
test.equal(decodeAccountOwnerAuthorityChange({ ...base,
  instruction: ix({ decoded: { accounts: ix().decoded.accounts,
    args: { authorityType: "accountOwner", newAuthority: null } } }) }), null);
test.equal(decodeAccountOwnerAuthorityChange({ ...base,
  instruction: ix({ programId: "WrongProgram" }) }), null);
test.equal(decodeAccountOwnerAuthorityChange({ ...base,
  instruction: ix({ innerInstructionIndex: undefined }) }).ordering_usable, false);
console.log("holder account owner authority decoder tests passed");
