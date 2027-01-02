import fs from "node:fs";
import path from "node:path";

const TOKEN_PROGRAMS = new Set([
  "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]);

function uniqueNamed(accounts, aliases) {
  if (!Array.isArray(accounts)) return null;
  const values = [...new Set(accounts
    .filter(x => x && aliases.includes(String(x.name || "").toLowerCase()))
    .map(x => x.pubkey).filter(x => typeof x === "string" && x))];
  return values.length === 1 ? values[0] : null;
}
function normalizeAuthorityType(value) {
  return String(value ?? "").replace(/[^a-z]/gi, "").toLowerCase();
}
export function decodeAccountOwnerAuthorityChange({ mint, signature, slot, transaction_index, instruction }) {
  const program = instruction?.programId;
  const name = String(instruction?.instructionName || "").toLowerCase().replaceAll("-", "_");
  if (!TOKEN_PROGRAMS.has(program) || name !== "set_authority") return null;
  const decoded = instruction.decoded;
  const accounts = decoded?.accounts;
  const args = decoded?.args;
  const type = normalizeAuthorityType(args?.authorityType ?? args?.authority_type);
  if (type !== "accountowner") return null;
  const tokenAccount = uniqueNamed(accounts, ["account", "token_account"]);
  const currentAuthority = uniqueNamed(accounts, ["current_authority", "authority", "owner_or_delegate", "owner"]);
  const newAuthority = args?.newAuthority ?? args?.new_authority;
  if (!tokenAccount || !currentAuthority || typeof newAuthority !== "string" || !newAuthority) return null;
  return {
    schema_version: "pumpfun-token-account-owner-authority-change-v1",
    mint, signature, slot, transaction_index,
    instruction_index: Number.isSafeInteger(instruction.instructionIndex) ? instruction.instructionIndex : null,
    inner_instruction_index: Number.isSafeInteger(instruction.innerInstructionIndex) ? instruction.innerInstructionIndex : null,
    token_program: program,
    instruction_name: "set_authority",
    authority_type: "account_owner",
    token_account: tokenAccount,
    current_authority: currentAuthority,
    new_authority: newAuthority,
    mint_binding: "requires_prior_account_to_mint_binding",
    ordering_usable: Number.isSafeInteger(slot) && Number.isSafeInteger(transaction_index)
      && Number.isSafeInteger(instruction.instructionIndex)
      && (instruction.innerInstructionIndex === null || Number.isSafeInteger(instruction.innerInstructionIndex)),
    source: "helius_parsed_events_scan_decoded_token_instruction",
  };
}
export function decodeRows(transactions, completeMints) {
  const rows = [];
  for (const tx of transactions) {
    if (!completeMints.has(tx.mint)) continue;
    for (const instruction of tx.parsed?.instructions ?? []) {
      const row = decodeAccountOwnerAuthorityChange({
        mint: tx.mint, signature: tx.signature, slot: tx.slot,
        transaction_index: tx.transaction_index, instruction,
      });
      if (row) rows.push(row);
    }
  }
  return rows;
}
function readJsonl(file) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean).map(JSON.parse);
}
function writeJsonl(file, rows) {
  fs.writeFileSync(file, rows.map(x => JSON.stringify(x)).join("\n") + (rows.length ? "\n" : ""));
}
const dir = process.argv[2];
if (dir && process.argv[1]?.endsWith("/analysis/decode-holder-account-authority-changes.mjs")) {
  const transactions = readJsonl(path.join(dir, "holder_history_transactions.jsonl"));
  const audits = readJsonl(path.join(dir, "holder_history_scan_audit.jsonl"));
  const complete = new Set(audits.filter(x => x.history_scan_complete === true).map(x => x.mint));
  const rows = decodeRows(transactions, complete);
  writeJsonl(path.join(dir, "holder_history_authority_changes.jsonl"), rows);
  console.log(JSON.stringify({ complete_mints: complete.size, owner_authority_changes: rows.length,
    ordering_usable: rows.filter(x => x.ordering_usable).length,
    status: "account_owner_authority_evidence_only" }, null, 2));
}
