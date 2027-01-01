import assert from "node:assert/strict";
import {decodeSupplyMutation,decodeRows} from "./decode-holder-token-supply-mutations.mjs";
const token="TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
const base={mint:"MintA",signature:"Sig",slot:5,transaction_index:2,
 instruction:{programId:token,instructionName:"mint_to_checked",instructionIndex:1,innerInstructionIndex:0,
 decoded:{args:{amount:"9007199254740993000"},accounts:[
 {name:"mint",pubkey:"MintA"},{name:"account",pubkey:"Ata"},{name:"authority",pubkey:"Auth"}]}}};
const row=decodeSupplyMutation(base);
assert.equal(row.direction,"credit");
assert.equal(row.amount_raw,"9007199254740993000");
assert.equal(row.token_account,"Ata");
assert.equal(row.ordering_usable,true);
assert.equal(decodeSupplyMutation({...base,instruction:{...base.instruction,instructionName:"burn_checked"}}).direction,"debit");
assert.equal(decodeSupplyMutation({...base,instruction:{...base.instruction,decoded:{...base.instruction.decoded,accounts:base.instruction.decoded.accounts.map(x=>x.name==="mint"?{...x,pubkey:"Other"}:x)}}}),null);
assert.equal(decodeSupplyMutation({...base,instruction:{...base.instruction,decoded:{args:{amount:"1.5"},accounts:base.instruction.decoded.accounts}}}),null);
assert.equal(decodeSupplyMutation({...base,instruction:{...base.instruction,instructionIndex:null}}).ordering_usable,false);
const tx={mint:"MintA",signature:"Sig",slot:5,transaction_index:2,parsed:{instructions:[base.instruction]}};
assert.equal(decodeRows([tx],new Set(["MintA"])).length,1);
assert.equal(decodeRows([tx],new Set()).length,0);
console.log("holder token supply mutation decoder tests passed");
