import fs from "node:fs";
import path from "node:path";

const TOKEN_PROGRAMS = new Set([
  "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]);

function named(accounts, aliases) {
  if (!Array.isArray(accounts)) return null;
  const values = [...new Set(accounts
    .filter(x => x && aliases.includes(String(x.name || "").toLowerCase()))
    .map(x => x.pubkey).filter(x => typeof x === "string" && x))];
  return values.length === 1 ? values[0] : null;
}

export function decodeAccountClosure(row) {
  if (!row || !TOKEN_PROGRAMS.has(row.program_id)) return null;
  if (String(row.instruction_name || "").toLowerCase().replaceAll("-", "_") !== "close_account") return null;
  const accounts = row.decoded?.accounts;
  const account = named(accounts, ["account", "source", "token_account"]);
  const destination = named(accounts, ["destination", "lamport_destination", "rent_destination"]);
  const authority = named(accounts, ["owner", "authority", "owner_or_delegate", "multisig_authority"]);
  if (!account || !destination || !authority) return null;
  return {
    schema_version: "pumpfun-token-account-closure-v1",
    mint: row.mint,
    token_account: account,
    lamport_destination: destination,
    authority,
    token_program: row.program_id,
    signature: row.signature,
    slot: row.slot,
    transaction_index: Number.isSafeInteger(row.transaction_index) ? row.transaction_index : null,
    instruction_index: Number.isSafeInteger(row.instruction_index) ? row.instruction_index : null,
    inner_instruction_index: row.inner_instruction_index ?? null,
    mint_binding: "requires_prior_account_to_mint_binding",
    ordering_usable: Number.isSafeInteger(row.slot)
      && Number.isSafeInteger(row.transaction_index)
      && Number.isSafeInteger(row.instruction_index)
      && (row.inner_instruction_index === null || Number.isSafeInteger(row.inner_instruction_index)),
    closure_semantics: "account_closed_instruction_observed_balance_not_assumed_zero",
    source: row.source,
  };
}

export function decodeRows(rows) {
  return rows.map(decodeAccountClosure).filter(Boolean);
}

function readJsonl(file) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean).map(JSON.parse);
}
function writeJsonl(file, rows) {
  fs.writeFileSync(file, rows.map(x => JSON.stringify(x)).join("\n") + (rows.length ? "\n" : ""));
}
const dir = process.argv[2];
if (dir && process.argv[1]?.endsWith("/analysis/decode-holder-account-closures.mjs")) {
  const input = readJsonl(path.join(dir, "holder_history_account_creation_instructions.jsonl"));
  const audits = readJsonl(path.join(dir, "holder_history_scan_audit.jsonl"));
  const complete = new Set(audits.filter(x => x.history_scan_complete === true).map(x => x.mint));
  const rows = decodeRows(input.filter(x => complete.has(x.mint)));
  writeJsonl(path.join(dir, "holder_history_account_closures.jsonl"), rows);
  console.log(JSON.stringify({ instruction_rows: input.length, decoded_closures: rows.length,
    ordering_usable: rows.filter(x => x.ordering_usable).length,
    status: "closure_instruction_evidence_only_no_balance_replay" }, null, 2));
}
