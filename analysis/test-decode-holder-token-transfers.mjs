import assert from "node:assert/strict";
import { decodeTokenTransferInstruction, decodeTransactionTransfers } from "./decode-holder-token-transfers.mjs";
const program = "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA";
const base = {
  mint:"MintA", signature:"Sig", slot:101, transaction_index:3,
  instruction:{programId:program,instructionName:"transfer_checked",instructionIndex:2,innerInstructionIndex:1,
    decoded:{args:{amount:"9007199254740993000"},accounts:[
      {name:"source",pubkey:"Src"},{name:"mint",pubkey:"MintA"},
      {name:"destination",pubkey:"Dst"},{name:"authority",pubkey:"Auth"}]}}
};
const row=decodeTokenTransferInstruction(base);
assert.equal(row.amount_raw,"9007199254740993000");
assert.equal(row.source_token_account,"Src");
assert.equal(row.ordering_usable,true);
const idlAuthority = decodeTokenTransferInstruction({...base,instruction:{...base.instruction,decoded:{...base.instruction.decoded,accounts:base.instruction.decoded.accounts.map(x=>x.name==="authority"?{...x,name:"owner_or_delegate"}:x)}}});
assert.equal(idlAuthority.authority,"Auth");
assert.equal(decodeTokenTransferInstruction({...base,instruction:{...base.instruction,decoded:{...base.instruction.decoded,accounts:base.instruction.decoded.accounts.map(x=>x.name==="mint"?{...x,pubkey:"Other"}:x)}}}),null);
assert.equal(decodeTokenTransferInstruction({...base,instruction:{...base.instruction,programId:"Unknown"}}),null);
assert.equal(decodeTokenTransferInstruction({...base,instruction:{...base.instruction,decoded:{args:{amount:"1.2"},accounts:base.instruction.decoded.accounts}}}),null);
assert.equal(decodeTokenTransferInstruction({...base,instruction:{...base.instruction,instructionIndex:null}}).ordering_usable,false);
assert.equal(decodeTokenTransferInstruction({...base,instruction:{...base.instruction,instructionName:"transfer"}}).mint_binding,"requires_account_initialization_or_baseline_binding");
const tx={signature:"Sig",slot:101,transaction_index:3,parsed:{instructions:[base.instruction,{...base.instruction,instructionName:"mint_to"}]}};
assert.equal(decodeTransactionTransfers(tx,"MintA").length,1);
console.log("decoded holder transfer instruction tests passed");
