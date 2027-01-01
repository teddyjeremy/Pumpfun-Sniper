import fs from "node:fs";
import path from "node:path";

const TOKEN_PROGRAMS = new Set([
  "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]);
function unique(accounts, aliases) {
  if (!Array.isArray(accounts)) return null;
  const values=[...new Set(accounts.filter(x=>x&&aliases.includes(String(x.name||"").toLowerCase()))
    .map(x=>x.pubkey).filter(x=>typeof x==="string"&&x))];
  return values.length===1?values[0]:null;
}
function amount(decoded) {
  const values=[decoded?.args?.amount,decoded?.args?.tokenAmount,decoded?.args?.amount_raw]
    .filter(x=>x!==undefined&&x!==null).map(String);
  return values.length&&values.every(x=>/^(0|[1-9][0-9]*)$/.test(x))&&new Set(values).size===1?values[0]:null;
}
export function decodeSupplyMutation({mint,signature,slot,transaction_index,instruction}) {
  const program=instruction?.programId;
  const name=String(instruction?.instructionName||"").toLowerCase().replaceAll("-","_");
  if(!TOKEN_PROGRAMS.has(program)||!["mint_to","mint_to_checked","burn","burn_checked"].includes(name)) return null;
  const accounts=instruction.decoded?.accounts;
  const instructionMint=unique(accounts,["mint"]);
  const tokenAccount=unique(accounts,["account","token_account"]);
  const authority=unique(accounts,["authority","owner","mint_authority","burn_authority"]);
  const raw=amount(instruction.decoded);
  if(instructionMint!==mint||!tokenAccount||!authority||raw===null) return null;
  const direction=name.startsWith("mint_to")?"credit":"debit";
  return {
    schema_version:"pumpfun-token-supply-mutation-v1",mint,signature,slot,transaction_index,
    instruction_index:Number.isSafeInteger(instruction.instructionIndex)?instruction.instructionIndex:null,
    inner_instruction_index:Number.isSafeInteger(instruction.innerInstructionIndex)?instruction.innerInstructionIndex:null,
    token_program:program,instruction_name:name,direction,token_account:tokenAccount,
    authority,amount_raw:raw,mint_binding:"explicit_instruction_mint",
    ordering_usable:Number.isSafeInteger(slot)&&Number.isSafeInteger(transaction_index)
      &&Number.isSafeInteger(instruction.instructionIndex)
      &&(instruction.innerInstructionIndex===null||Number.isSafeInteger(instruction.innerInstructionIndex)),
    source:"helius_parsed_events_scan_decoded_token_instruction"
  };
}
export function decodeRows(transactions,completeMints) {
  const rows=[];
  for(const tx of transactions) {
    if(!completeMints.has(tx.mint)) continue;
    for(const instruction of tx.parsed?.instructions??[]) {
      const row=decodeSupplyMutation({mint:tx.mint,signature:tx.signature,slot:tx.slot,
        transaction_index:tx.transaction_index,instruction});
      if(row) rows.push(row);
    }
  }
  return rows;
}
function readJsonl(file){if(!fs.existsSync(file))return[];return fs.readFileSync(file,"utf8").split(/\r?\n/).filter(Boolean).map(JSON.parse);}
function writeJsonl(file,rows){fs.writeFileSync(file,rows.map(x=>JSON.stringify(x)).join("\n")+(rows.length?"\n":""));}
const dir=process.argv[2];
if(dir&&process.argv[1]?.endsWith("/analysis/decode-holder-token-supply-mutations.mjs")){
 const txs=readJsonl(path.join(dir,"holder_history_transactions.jsonl"));
 const audits=readJsonl(path.join(dir,"holder_history_scan_audit.jsonl"));
 const complete=new Set(audits.filter(x=>x.history_scan_complete===true).map(x=>x.mint));
 const rows=decodeRows(txs,complete);
 writeJsonl(path.join(dir,"holder_history_supply_mutations.jsonl"),rows);
 console.log(JSON.stringify({complete_mints:complete.size,mutations:rows.length,
  credits:rows.filter(x=>x.direction==="credit").length,debits:rows.filter(x=>x.direction==="debit").length,
  ordering_usable:rows.filter(x=>x.ordering_usable).length,
  status:"supply_mutation_evidence_only_no_balance_replay"},null,2));
}
