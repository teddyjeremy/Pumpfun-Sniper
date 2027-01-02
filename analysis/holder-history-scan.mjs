import fs from "node:fs";
import path from "node:path";

const ENDPOINT = "https://mainnet.helius-rpc.com/v1/parsed-events/scan";
const TOKEN_PROGRAMS = new Set([
  "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb",
]);
const ASSOCIATED_TOKEN_PROGRAM = "ATokenGPvbdGVxr1b2hvZbsiqW5xWH25efTNsLJA8knL";

export async function scanMintHolderHistory({
  apiKey, mint, startSlot, endSlot, fetchImpl = fetch,
  maxPages = 1000, maxScannedTransactions = 10000,
  sleep = ms => new Promise(resolve => setTimeout(resolve, ms)),
}) {
  if (!apiKey) throw new Error("helius_api_key_missing");
  if (typeof mint !== "string" || !mint) throw new Error("mint_invalid");
  if (!Number.isSafeInteger(startSlot) || !Number.isSafeInteger(endSlot)
      || startSlot < 0 || endSlot < startSlot) throw new Error("slot_bounds_invalid");
  const url = ENDPOINT + "?api-key=" + encodeURIComponent(apiKey);
  const seenTokens = new Set();
  const transactions = [];
  const pages = [];
  let paginationToken = null;
  let terminalStop = null;
  let parserErrors = 0;
  let localMismatches = 0;
  let pagesRead = 0;
  let creditsCharged = 0;
  do {
    if (pagesRead >= maxPages) throw new Error("holder_history_page_limit_exceeded");
    const body = {
      address: mint,
      match: { mints: [{ mint }] },
      slot: { gte: startSlot, lte: endSlot },
      tokenAccounts: "all",
      commitment: "confirmed",
      status: "succeeded",
      sortOrder: "asc",
      returnShape: "transactions",
      limit: 100,
      budget: { maxScannedTransactions },
      ...(paginationToken ? { paginationToken } : {}),
    };
    let response;
    for (let attempt = 0; ; attempt++) {
      try {
        response = await fetchImpl(url, {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify(body),
        });
        if (response.ok) break;
        const error = new Error("helius_holder_history_http_" + response.status + ":" + (await response.text()).slice(0, 300));
        if (![429, 500, 502, 503, 504].includes(response.status) || attempt >= 4) throw error;
      } catch (error) {
        if (attempt >= 4 || !/429|500|502|503|504/.test(String(error))) throw error;
      }
      await sleep(Math.min(500 * (2 ** attempt), 8000));
    }
    const payload = await response.json();
    if (payload?.error) throw new Error("helius_holder_history_rpc_error:" + JSON.stringify(payload.error));
    const data = payload?.result ?? payload;
    if (!Array.isArray(data?.data) || !data?.scan || typeof data.scan.stoppedOn !== "string") {
      throw new Error("helius_holder_history_response_schema_invalid");
    }
    pagesRead++;
    const scanned = data.scan.scannedTransactions;
    if (Number.isFinite(scanned)) creditsCharged += Number(data.scan.creditsCharged ?? 0);
    pages.push({
      page: pagesRead,
      scanned_transactions: scanned ?? null,
      matched_transactions: data.scan.matchedTransactions ?? null,
      scanned_through_slot: data.scan.scannedThrough?.slot ?? null,
      stopped_on: data.scan.stoppedOn,
      credits_charged: data.scan.creditsCharged ?? null,
    });
    for (const item of data.data) {
      if (item?.parserStatus !== "OK" || !item?.parsed) {
        parserErrors++;
        continue;
      }
      const parsed = item.parsed;
      const signature = item.signature ?? parsed.signature ?? null;
      const slot = parsed.slot;
      if (!signature || !Number.isSafeInteger(slot) || slot < startSlot || slot > endSlot) {
        localMismatches++;
        continue;
      }
      // Keep full parsed transaction evidence. Transfer extraction is separate
      // and only accepts provider-decoded transfers explicitly tied to this mint.
      transactions.push({
        mint, signature, slot,
        transaction_index: Number.isSafeInteger(parsed.transactionIndex) ? parsed.transactionIndex : null,
        block_time: parsed.blockTime ?? null,
        parser_status: item.parserStatus,
        parsed,
        rawTransaction: item.rawTransaction ?? null,
        raw_transaction_status: item.rawTransaction ? "returned" : "missing",
        source: "helius_parsed_events_scan_mint_token_accounts_all",
      });
    }
    terminalStop = data.scan.stoppedOn;
    const next = data.paginationToken ?? null;
    if (next && seenTokens.has(next)) throw new Error("holder_history_repeated_pagination_token");
    if (next) seenTokens.add(next);
    paginationToken = next;
    if (!paginationToken && terminalStop !== "windowEnd") {
      throw new Error("holder_history_scan_stopped_without_window_end:" + terminalStop);
    }
  } while (paginationToken);

  // The Scan endpoint returns parsed transaction envelopes. Fetch the documented
  // Parse Transactions payload separately in batches to obtain getTransaction
  // metadata (pre/post token balances) without relying on undocumented Scan fields.
  const rawAudit = {
    requested_transactions: transactions.length, batches: 0, returned: 0, missing: 0,
    retries: 0, errors: [], duplicate_signatures: [],
    unexpected_signatures: [], conflicting_duplicate_signatures: [],
  };
  const rawBySignature = new Map();
  const conflictingRawSignatures = new Set();
  for (let offset = 0; offset < transactions.length; offset += 100) {
    const batch = transactions.slice(offset, offset + 100);
    const requested = new Set(batch.map(x => x.signature));
    rawAudit.batches++;
    try {
      const endpoint = url.replace("/scan?", "/transactions?");
      const requestBody = JSON.stringify({
        transactions: batch.map(x => x.signature),
        commitment: "confirmed",
        rawTransaction: "json",
      });
      let response = null;
      for (let attempt = 0; attempt < 5; attempt++) {
        try {
          response = await fetchImpl(endpoint, {
            method: "POST",
            headers: { "content-type": "application/json" },
            body: requestBody,
          });
          if (response.ok) break;
          const status = response.status;
          const detail = await response.text();
          if (![429, 500, 502, 503, 504].includes(status) || attempt === 4) {
            throw new Error("helius_parse_transactions_http_" + status + ":" + detail.slice(0, 240));
          }
        } catch (error) {
          const message = String(error?.message ?? error);
          const retryable = /429|500|502|503|504|fetch failed|network|timeout/i.test(message);
          if (!retryable || attempt === 4) throw error;
        }
        rawAudit.retries++;
        await sleep(Math.min(500 * (2 ** attempt), 8000));
      }
      if (!response?.ok) throw new Error("helius_parse_transactions_response_unavailable");
      const payload = await response.json();
      if (!Array.isArray(payload)) throw new Error("helius_parse_transactions_response_schema_invalid");
      for (const item of payload) {
        const signature = item?.signature;
        if (!signature || !requested.has(signature)) {
          if (signature && !rawAudit.unexpected_signatures.includes(signature)) {
            rawAudit.unexpected_signatures.push(signature);
          }
          continue;
        }
        if (item?.parserStatus !== "OK" || !item.rawTransaction) continue;
        if (conflictingRawSignatures.has(signature)) continue;
        if (rawBySignature.has(signature)) {
          const prior = JSON.stringify(rawBySignature.get(signature));
          const current = JSON.stringify(item.rawTransaction);
          if (prior !== current) {
            rawBySignature.delete(signature);
            conflictingRawSignatures.add(signature);
            rawAudit.conflicting_duplicate_signatures.push(signature);
          } else if (!rawAudit.duplicate_signatures.includes(signature)) {
            rawAudit.duplicate_signatures.push(signature);
          }
          continue;
        }
        rawBySignature.set(signature, item.rawTransaction);
      }
    } catch (error) {
      rawAudit.errors.push(String(error?.message ?? error).slice(0, 240));
    }
  }
  rawAudit.returned = rawBySignature.size;
  rawAudit.missing = transactions.length - rawBySignature.size;
  for (const tx of transactions) {
    tx.rawTransaction = rawBySignature.get(tx.signature) ?? null;
    tx.raw_transaction_status = conflictingRawSignatures.has(tx.signature)
      ? "conflicting_duplicate_raw_transaction_payload"
      : tx.rawTransaction ? "returned_by_parse_transactions" : "missing";
  }
  const transferRows = [];
  const accountCreationRows = [];
  for (const tx of transactions) {
    const parsed = tx.parsed;
    const transfers = Array.isArray(parsed.tokenTransfers) ? parsed.tokenTransfers : [];
    transfers.forEach((transfer, transferIndex) => {
      if (transfer?.mint !== mint) return;
      const from = transfer.fromTokenAccount ?? null;
      const to = transfer.toTokenAccount ?? null;
      if (!from && !to) return;
      transferRows.push({
        schema_version: "pumpfun-holder-transfer-history-v1",
        mint, signature: tx.signature, slot: tx.slot,
        transaction_index: tx.transaction_index,
        transfer_index: transferIndex,
        block_time: tx.block_time,
        from_token_account: from,
        to_token_account: to,
        from_user_account: transfer.fromUserAccount ?? null,
        to_user_account: transfer.toUserAccount ?? null,
        token_amount: transfer.tokenAmount ?? null,
        raw_token_amount: transfer.rawTokenAmount ?? null,
        token_standard: transfer.tokenStandard ?? null,
        source: tx.source,
        history_status: "bounded_scan_row",
      });
    });
    // Preserve account-creation instructions for subsequent schema-aware
    // decoding; do not guess account/owner positions from generic account arrays.
    for (const ix of parsed.instructions ?? []) {
      const name = String(ix?.instructionName ?? "").toLowerCase();
      const tokenInitialize = TOKEN_PROGRAMS.has(ix?.programId)
        && ["initialize_account", "initialize_account2", "initialize_account3"].includes(name);
      const tokenClose = TOKEN_PROGRAMS.has(ix?.programId) && name === "close_account";
      const associatedCreate = (ix?.programId === ASSOCIATED_TOKEN_PROGRAM
        && ["create", "create_idempotent"].includes(name))
        || /create_associated_token_account/.test(name);
      if (!tokenInitialize && !tokenClose && !associatedCreate) continue;
      accountCreationRows.push({
        mint, signature: tx.signature, slot: tx.slot,
        transaction_index: tx.transaction_index,
        instruction_index: ix.instructionIndex ?? null,
        inner_instruction_index: ix.innerInstructionIndex ?? null,
        program_id: ix.programId ?? null,
        instruction_name: ix.instructionName,
        accounts: ix.accounts ?? null,
        decoded: ix.decoded ?? null,
        source: tx.source,
        account_owner_decoding_status: "not_decoded_by_this_adapter",
      });
    }
  }
  const complete = terminalStop === "windowEnd" && parserErrors === 0 && localMismatches === 0;
  return {
    schema_version: "helius-mint-holder-history-scan-v1",
    mint, start_slot: startSlot, end_slot: endSlot,
    pages: pagesRead, terminal_stop: terminalStop,
    parser_errors: parserErrors, local_filter_mismatches: localMismatches,
    scanned_transactions: pages.reduce((n, p) => n + (Number(p.scanned_transactions) || 0), 0),
    matched_transactions: transactions.length,
    credits_charged: creditsCharged,
    raw_transaction_metadata_audit: rawAudit,
    history_scan_status: complete ? "bounded_history_exhausted_no_parser_errors" : "unknown",
    history_scan_complete: complete,
    token_accounts_filter: "all",
    transactions, transfer_rows: transferRows,
    account_creation_instruction_rows: accountCreationRows,
    limitations: [
      "A bounded scan only proves the provider exhausted this mint-address history within the supplied slot range; it does not prove correct provider parsing or chain-wide archive completeness.",
      "Only provider-decoded tokenTransfers explicitly carrying this mint are normalized as transfers.",
      "Account initialization instructions are preserved but not decoded into token-account/authority pairs by this adapter.",
      "No balances are replayed; missing account creation, closure, transfer, or ownership evidence prevents a complete holder ledger.",
      "Same-slot transaction ordering is retained only when transactionIndex is present; instruction ordering is not inferred from transfer array index.",
    ],
  };
}

function readJsonl(file) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, "utf8").split(/\r?\n/).filter(Boolean).map(JSON.parse);
}
function writeJsonl(file, rows) {
  fs.writeFileSync(file, rows.map(row => JSON.stringify(row)).join("\n") + (rows.length ? "\n" : ""));
}

export function holderHistoryScanBounds({ snapshot, decision, reconciliationSnapshot }) {
  const baselineSlot = snapshot?.rpc_context_slot;
  const decisionSlot = decision?.decision_slot;
  const reconciliationSlot = reconciliationSnapshot?.rpc_context_slot;
  if (!Number.isSafeInteger(baselineSlot) || !Number.isSafeInteger(decisionSlot)
      || !Number.isSafeInteger(reconciliationSlot)
      || reconciliationSnapshot?.status !== "captured_diagnostic"
      || reconciliationSnapshot?.context_slots_match !== true
      || reconciliationSlot <= baselineSlot
      || reconciliationSnapshot?.decision_slot !== decisionSlot
      || reconciliationSnapshot?.snapshot_kind !== "post_decision_reconciliation") {
    return { ok: false, reason: "missing_or_incoherent_post_decision_reconciliation_snapshot",
      baseline_context_slot: baselineSlot ?? null, decision_slot: decisionSlot ?? null,
      reconciliation_context_slot: reconciliationSlot ?? null,
      reconciliation_snapshot_status: reconciliationSnapshot?.status ?? "missing" };
  }
  return { ok: true, start_slot: baselineSlot + 1, end_slot: reconciliationSlot,
    baseline_context_slot: baselineSlot, decision_slot: decisionSlot,
    reconciliation_context_slot: reconciliationSlot };
}

async function main() {
  const [dir] = process.argv.slice(2);
  if (!dir) throw new Error("usage: node analysis/holder-history-scan.mjs <data-directory>");
  const launches = readJsonl(path.join(dir, "launches.jsonl"));
  const events = readJsonl(path.join(dir, "events.jsonl"));
  const snapshots = readJsonl(path.join(dir, "holder_snapshots.jsonl"));
  const reconciliationSnapshots = readJsonl(path.join(dir, "holder_reconciliation_snapshots.jsonl"));
  const decisions = events.filter(row => row.type === "launch_filter_decision");
  const keys = [process.env.HELIUS_API_KEY, process.env.HELIUS_API_KEY_2, process.env.HELIUS_API_KEY_3].filter(Boolean);
  if (!keys.length) throw new Error("helius_api_key_missing");
  const launchByMint = new Map(launches.map(row => [row.mint, row]));
  const snapshotByMint = new Map(snapshots.map(row => [row.mint, row]));
  const reconciliationByMint = new Map(reconciliationSnapshots.map(row => [row.mint, row]));
  const decisionByMint = new Map(decisions.map(row => [row.mint, row]));
  const audits = [], transfers = [], creations = [], transactions = [];
  let keyIndex = 0;
  for (const [mint, launch] of launchByMint) {
    const snapshot = snapshotByMint.get(mint);
    const decision = decisionByMint.get(mint);
    if (decision?.passed !== true) continue;
    const reconciliationSnapshot = reconciliationByMint.get(mint);
    const bounds = holderHistoryScanBounds({ snapshot, decision, reconciliationSnapshot });
    if (!bounds.ok) {
      audits.push({ mint, history_scan_status: "unknown", history_scan_complete: false,
        reason: bounds.reason, baseline_context_slot: bounds.baseline_context_slot,
        decision_slot: bounds.decision_slot,
        reconciliation_context_slot: bounds.reconciliation_context_slot,
        reconciliation_snapshot_status: bounds.reconciliation_snapshot_status });
      continue;
    }
    const { baseline_context_slot: baselineSlot, decision_slot: decisionSlot,
      reconciliation_context_slot: reconciliationSlot } = bounds;
    try {
      const result = await scanMintHolderHistory({
        apiKey: keys[keyIndex++ % keys.length], mint,
        startSlot: bounds.start_slot, endSlot: bounds.end_slot,
      });
      const { transactions: txRows, transfer_rows: transferRows, account_creation_instruction_rows: creationRows, ...audit } = result;
      audits.push({ ...audit, launch_signature: launch.signature ?? null, launch_slot: launch.slot ?? null,
        baseline_context_slot: baselineSlot, decision_slot: decisionSlot,
        reconciliation_context_slot: reconciliationSlot,
        reconciliation_snapshot_observed_at: reconciliationSnapshot.observed_at,
        reconciliation_snapshot_kind: reconciliationSnapshot.snapshot_kind });
      transactions.push(...txRows);
      transfers.push(...transferRows.map(row => ({ ...row, history_scan_complete: result.history_scan_complete })));
      creations.push(...creationRows);
    } catch (error) {
      audits.push({
        mint, launch_signature: launch.signature ?? null, launch_slot: launch.slot ?? null,
        baseline_context_slot: baselineSlot, decision_slot: decisionSlot,
        reconciliation_context_slot: reconciliationSlot,
        history_scan_status: "unknown", history_scan_complete: false,
        reason: "mint_history_scan_failed", error: error?.message ?? String(error),
      });
    }
  }
  writeJsonl(path.join(dir, "holder_history_scan_audit.jsonl"), audits);
  writeJsonl(path.join(dir, "holder_history_transactions.jsonl"), transactions);
  writeJsonl(path.join(dir, "holder_history_transfers.jsonl"), transfers);
  writeJsonl(path.join(dir, "holder_history_account_creation_instructions.jsonl"), creations);
  console.log(JSON.stringify({
    mints: audits.length,
    bounded_history_exhausted: audits.filter(x => x.history_scan_complete).length,
    unknown: audits.filter(x => !x.history_scan_complete).length,
    transfer_rows: transfers.length,
    account_creation_instruction_rows: creations.length,
    status: "diagnostic_only_no_balance_replay",
  }, null, 2));
}

if (import.meta.url === `file://${process.argv[1]}`) {
  main().catch(error => { console.error(error); process.exitCode = 1; });
}
