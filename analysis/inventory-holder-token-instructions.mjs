import fs from "node:fs";
import path from "node:path";

const TOKEN_PROGRAMS = new Set([
  "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]);
const BALANCE_OR_LIFECYCLE_NAMES = new Set([
  "initialize_account", "initialize_account2", "initialize_account3",
  "transfer", "transfer_checked", "mint_to", "mint_to_checked",
  "burn", "burn_checked", "close_account", "sync_native",
  "reallocate", "initialize_immutable_owner", "set_authority",
]);
const MUTATION_NAMES = new Set([
  "initialize_account", "initialize_account2", "initialize_account3",
  "transfer", "transfer_checked", "mint_to", "mint_to_checked",
  "burn", "burn_checked", "close_account", "sync_native", "set_authority",
]);

export function inventoryTokenInstructions(transactions, completeMints) {
  const rows = [];
  for (const tx of transactions) {
    if (!completeMints.has(tx.mint)) continue;
    for (const ix of tx.parsed?.instructions ?? []) {
      if (!TOKEN_PROGRAMS.has(ix?.programId)) continue;
      const name = String(ix.instructionName || "").toLowerCase().replaceAll("-", "_");
      const inner = ix.innerInstructionIndex;
      const orderUsable = Number.isSafeInteger(tx.slot)
        && Number.isSafeInteger(tx.transaction_index)
        && Number.isSafeInteger(ix.instructionIndex)
        && (inner === null || Number.isSafeInteger(inner));
      rows.push({
        schema_version: "pumpfun-token-program-instruction-inventory-v1",
        mint: tx.mint, signature: tx.signature, slot: tx.slot,
        transaction_index: tx.transaction_index,
        instruction_index: Number.isSafeInteger(ix.instructionIndex) ? ix.instructionIndex : null,
        inner_instruction_index: Number.isSafeInteger(inner) ? inner : null,
        token_program: ix.programId,
        instruction_name: name || null,
        decoded: ix.decoded ?? null,
        raw_data: ix.rawData ?? null,
        raw_accounts: ix.rawAccounts ?? null,
        known_balance_or_lifecycle_instruction: BALANCE_OR_LIFECYCLE_NAMES.has(name),
        known_balance_mutation: MUTATION_NAMES.has(name),
        ordering_usable: orderUsable,
        source: "helius_parsed_events_scan_flat_instruction_tape",
      });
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
if (dir && process.argv[1]?.endsWith("/analysis/inventory-holder-token-instructions.mjs")) {
  const txs = readJsonl(path.join(dir, "holder_history_transactions.jsonl"));
  const audits = readJsonl(path.join(dir, "holder_history_scan_audit.jsonl"));
  const complete = new Set(audits.filter(x => x.history_scan_complete === true).map(x => x.mint));
  const rows = inventoryTokenInstructions(txs, complete);
  writeJsonl(path.join(dir, "holder_history_token_instruction_inventory.jsonl"), rows);
  const byName = {};
  for (const row of rows) {
    const key = row.instruction_name ?? "undecoded";
    byName[key] = (byName[key] ?? 0) + 1;
  }
  console.log(JSON.stringify({
    complete_mints: complete.size,
    token_program_instructions: rows.length,
    ordering_usable: rows.filter(x => x.ordering_usable).length,
    undecoded_or_unknown: rows.filter(x => !x.known_balance_or_lifecycle_instruction).length,
    instruction_counts: byName,
    status: "instruction_coverage_inventory_only_no_balance_replay"
  }, null, 2));
}
