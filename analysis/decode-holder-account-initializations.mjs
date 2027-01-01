import fs from "node:fs";
import path from "node:path";

const TOKEN_PROGRAMS = new Set([
  "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]);
const INIT_NAMES = new Set(["initialize_account", "initialize_account2", "initialize_account3"]);

function namedPubkey(accounts, aliases) {
  if (!Array.isArray(accounts)) return null;
  const matches = accounts.filter(x => x && aliases.includes(String(x.name || "").toLowerCase()));
  const keys = [...new Set(matches.map(x => x.pubkey).filter(x => typeof x === "string" && x))];
  return keys.length === 1 ? keys[0] : null;
}

export function decodeAccountInitializationInstruction(row) {
  if (!row || !TOKEN_PROGRAMS.has(row.program_id)) return null;
  const name = String(row.instruction_name || "").toLowerCase().replaceAll("-", "_");
  if (!INIT_NAMES.has(name)) return null;
  const decoded = row.decoded;
  const accounts = decoded?.accounts;
  if (!Array.isArray(accounts)) return null;
  const account = namedPubkey(accounts, ["account", "token_account", "associated_token"]);
  const mint = namedPubkey(accounts, ["mint"]);
  let owner = namedPubkey(accounts, ["owner", "wallet", "token_owner"]);
  if (!owner && ["initialize_account2", "initialize_account3"].includes(name)) {
    const argOwner = decoded?.args?.owner;
    if (typeof argOwner === "string" && argOwner) owner = argOwner;
  }
  if (!account || !mint || !owner) return null;
  return {
    schema_version: "pumpfun-token-account-initialization-v1",
    mint,
    token_account: account,
    token_owner: owner,
    token_program: row.program_id,
    signature: row.signature,
    slot: row.slot,
    transaction_index: Number.isSafeInteger(row.transaction_index) ? row.transaction_index : null,
    instruction_index: Number.isSafeInteger(row.instruction_index) ? row.instruction_index : null,
    inner_instruction_index: Number.isSafeInteger(row.inner_instruction_index) ? row.inner_instruction_index : null,
    instruction_name: name,
    source: row.source,
    initialization_proof: "helius_idl_named_token_program_initialize_instruction",
    balance_replay_usable: Number.isSafeInteger(row.slot)
      && Number.isSafeInteger(row.transaction_index)
      && Number.isSafeInteger(row.instruction_index)
      && (row.inner_instruction_index === null || Number.isSafeInteger(row.inner_instruction_index)),
  };
}

export function decodeRows(rows) {
  const out = [];
  for (const row of rows) {
    const decoded = decodeAccountInitializationInstruction(row);
    if (decoded) out.push(decoded);
  }
  return out;
}

function readJsonl(file) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean).map(JSON.parse);
}
function writeJsonl(file, rows) {
  fs.writeFileSync(file, rows.map(x => JSON.stringify(x)).join("\n") + (rows.length ? "\n" : ""));
}
const dir = process.argv[2];
if (dir && process.argv[1]?.endsWith("/analysis/decode-holder-account-initializations.mjs")) {
  const input = readJsonl(path.join(dir, "holder_history_account_creation_instructions.jsonl"));
  const decoded = decodeRows(input);
  writeJsonl(path.join(dir, "holder_history_account_initializations.jsonl"), decoded);
  console.log(JSON.stringify({ instruction_rows: input.length, decoded_initializations: decoded.length,
    replay_usable_order_rows: decoded.filter(x => x.balance_replay_usable).length,
    status: "initialization_evidence_only_no_balance_replay" }, null, 2));
}
