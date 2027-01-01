import assert from "node:assert/strict";
import { inventoryTokenInstructions } from "./inventory-holder-token-instructions.mjs";
const spl="TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
const token22="TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb";
const txs=[{
  mint:"MintA",signature:"SigA",slot:10,transaction_index:2,
  parsed:{instructions:[
    {programId:spl,instructionName:"transfer_checked",instructionIndex:1,innerInstructionIndex:null,decoded:{args:{amount:"10"}}},
    {programId:token22,instructionName:"close_account",instructionIndex:1,innerInstructionIndex:0,decoded:{accounts:[]}},
    {programId:spl,instructionName:null,instructionIndex:2,innerInstructionIndex:null,rawData:"0xdead"},
    {programId:"Other",instructionName:"transfer",instructionIndex:3,innerInstructionIndex:null}
  ]}
}];
const rows=inventoryTokenInstructions(txs,new Set(["MintA"]));
assert.equal(rows.length,3);
assert.equal(rows[0].known_balance_mutation,true);
assert.equal(rows[0].ordering_usable,true);
assert.equal(rows[1].inner_instruction_index,0);
assert.equal(rows[2].instruction_name,null);
assert.equal(rows[2].known_balance_or_lifecycle_instruction,false);
assert.equal(inventoryTokenInstructions(txs,new Set()).length,0);
const missing=inventoryTokenInstructions([{...txs[0],transaction_index:null}],new Set(["MintA"]));
assert.equal(missing.every(x=>!x.ordering_usable),true);
console.log("holder token instruction inventory tests passed");
