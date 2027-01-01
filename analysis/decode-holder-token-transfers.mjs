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
