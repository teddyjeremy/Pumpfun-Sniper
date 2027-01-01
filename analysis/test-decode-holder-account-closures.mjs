import assert from "node:assert/strict";
import { decodeAccountClosure, decodeRows } from "./decode-holder-account-closures.mjs";
const token = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
const base = {
  mint:"MintA", signature:"Sig", slot:101, transaction_index:4,
  instruction_index:2, inner_instruction_index:1, program_id:token,
  instruction_name:"close_account", source:"helius_parsed_events_scan_mint_token_accounts_all",
  decoded:{accounts:[
    {name:"account",pubkey:"TokenAccountA"},
    {name:"destination",pubkey:"WalletA"},
    {name:"owner",pubkey:"OwnerA"}
  ]}
};
const row=decodeAccountClosure(base);
assert.equal(row.token_account,"TokenAccountA");
assert.equal(row.lamport_destination,"WalletA");
assert.equal(row.ordering_usable,true);
assert.equal(row.mint_binding,"requires_prior_account_to_mint_binding");
assert.equal(row.closure_semantics,"account_closed_instruction_observed_balance_not_assumed_zero");
assert.equal(decodeAccountClosure({...base,program_id:"Unknown"}),null);
assert.equal(decodeAccountClosure({...base,decoded:{accounts:base.decoded.accounts.slice(0,2)}}),null);
assert.equal(decodeAccountClosure({...base,instruction_index:null}).ordering_usable,false);
assert.equal(decodeRows([base,{...base,instruction_name:"transfer"}]).length,1);
console.log("holder account closure decoder tests passed");
