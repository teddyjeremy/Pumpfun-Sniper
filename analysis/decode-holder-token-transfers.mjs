import fs from "node:fs";
import path from "node:path";

const TOKEN_PROGRAMS = new Set([
  "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]);

function uniqueNamed(accounts, aliases) {
  if (!Array.isArray(accounts)) return null;
  const values = [...new Set(accounts.filter(a => a && aliases.includes(String(a.name || "").toLowerCase()))
    .map(a => a.pubkey).filter(x => typeof x === "string" && x))];
  return values.length === 1 ? values[0] : null;
}
function rawAmount(decoded) {
  const candidates = [decoded?.args?.amount, decoded?.args?.tokenAmount, decoded?.args?.amount_raw];
  const values = candidates.filter(x => x !== undefined && x !== null).map(String);
  if (!values.length || values.some(x => !/^(0|[1-9][0-9]*)$/.test(x)) || new Set(values).size !== 1) return null;
  return values[0];
}
export function decodeTokenTransferInstruction({ mint, signature, slot, transaction_index, instruction }) {
  const program = instruction?.programId;
  const name = String(instruction?.instructionName || "").toLowerCase().replaceAll("-", "_");
  if (!TOKEN_PROGRAMS.has(program) || !["transfer", "transfer_checked"].includes(name)) return null;
  const decoded = instruction.decoded;
  const accounts = decoded?.accounts;
  if (!Array.isArray(accounts)) return null;
  const source = uniqueNamed(accounts, ["source", "source_account"]);
  const destination = uniqueNamed(accounts, ["destination", "destination_account"]);
  const authority = uniqueNamed(accounts, ["authority", "owner", "multisig_authority"]);
  const instructionMint = uniqueNamed(accounts, ["mint"]);
  const amount = rawAmount(decoded);
  if (!source || !destination || !authority || !amount) return null;
  if (name === "transfer_checked" && instructionMint !== mint) return null;
  return {
    schema_version: "pumpfun-token-transfer-instruction-v1",
    mint, signature, slot, transaction_index,
    instruction_index: Number.isSafeInteger(instruction.instructionIndex) ? instruction.instructionIndex : null,
    inner_instruction_index: Number.isSafeInteger(instruction.innerInstructionIndex) ? instruction.innerInstructionIndex : null,
    token_program: program, instruction_name: name,
    source_token_account: source, destination_token_account: destination,
    authority, amount_raw: amount,
    mint_binding: name === "transfer_checked" ? "explicit_instruction_mint" : "requires_account_initialization_or_baseline_binding",
    ordering_usable: Number.isSafeInteger(slot) && Number.isSafeInteger(transaction_index)
      && Number.isSafeInteger(instruction.instructionIndex)
      && (instruction.innerInstructionIndex === undefined || instruction.innerInstructionIndex === null
        || Number.isSafeInteger(instruction.innerInstructionIndex)),
    source_evidence: "helius_parsed_events_scan_decoded_token_instruction",
  };
}
export function decodeTransactionTransfers(tx, mint) {
  const rows = [];
  for (const instruction of tx?.parsed?.instructions ?? []) {
    const row = decodeTokenTransferInstruction({
      mint, signature: tx.signature, slot: tx.slot,
      transaction_index: tx.transaction_index, instruction,
    });
    if (row) rows.push(row);
  }
  return rows;
}

function readJsonl(file) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean).map(JSON.parse);
}
function writeJsonl(file, rows) {
  fs.writeFileSync(file, rows.map(row => JSON.stringify(row)).join("\n") + (rows.length ? "\n" : ""));
}
const dir = process.argv[2];
if (dir && process.argv[1]?.endsWith("/analysis/decode-holder-token-transfers.mjs")) {
  const transactions = readJsonl(path.join(dir, "holder_history_transactions.jsonl"));
  const audits = readJsonl(path.join(dir, "holder_history_scan_audit.jsonl"));
  const completeMints = new Set(audits.filter(x => x.history_scan_complete === true).map(x => x.mint));
  const rows = [];
  for (const tx of transactions) {
    if (!completeMints.has(tx.parsed?.tokenTransfers?.[0]?.mint) && !tx.parsed) continue;
    const mintCandidates = [...new Set((tx.parsed?.tokenTransfers ?? []).map(x => x?.mint).filter(Boolean))];
    for (const mint of mintCandidates) {
      if (!completeMints.has(mint)) continue;
      rows.push(...decodeTransactionTransfers(tx, mint));
    }
  }
  writeJsonl(path.join(dir, "holder_history_transfer_instructions.jsonl"), rows);
  console.log(JSON.stringify({ transaction_rows: transactions.length,
    complete_mint_count: completeMints.size, decoded_transfer_instructions: rows.length,
    ordering_usable: rows.filter(x => x.ordering_usable).length,
    status: "instruction_level_transfer_evidence_only_no_balance_replay" }, null, 2));
}
