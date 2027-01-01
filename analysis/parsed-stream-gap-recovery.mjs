import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";
import { pathToFileURL } from "node:url";

export const PROGRAMS = {
  pumpfun: "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
  pumpswap: "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA",
};
export const INSTRUCTIONS = {
  [PROGRAMS.pumpfun]: [
    "create", "create_v2", "buy", "buy_exact_sol_in",
    "buy_exact_quote_in_v2", "buy_exact_quote_in_v3", "buy_v2", "buy_v3",
    "sell", "sell_v2", "sell_v3", "migrate", "migrate_v2",
    "set_creator", "set_metaplex_creator", "admin_set_creator",
    "migrate_bonding_curve_creator",
  ],
  [PROGRAMS.pumpswap]: [
    "buy", "sell", "multi_hop_curve_swap", "create_pool", "deposit", "withdraw",
  ],
};
const ENDPOINT = "https://mainnet.helius-rpc.com/v1/parsed-events/scan";

export function collectGapRanges(events) {
  const ranges = [];
  const unresolved = [];
  for (const row of events) {
    if (row.type === "parsed_stream_gap_unbounded_at_shutdown") {
      unresolved.push({ gap_id: row.gap_id ?? null, reason: "gap_unbounded_at_shutdown" });
      continue;
    }
    if (row.type !== "parsed_stream_gap_bounds") continue;
    const start = row.backfill_slot_gte;
    const end = row.backfill_slot_lte;
    if (row.status !== "backfill_required" || !Number.isSafeInteger(start)
        || !Number.isSafeInteger(end) || start < 0 || end < start) {
      unresolved.push({ gap_id: row.gap_id ?? null, reason: "invalid_or_unknown_gap_bounds" });
      continue;
    }
    ranges.push({
      gap_id: row.gap_id,
      start_slot: start,
      end_slot: end,
      disconnected_at: row.disconnected_at ?? null,
      first_notification_after_reconnect_at: row.first_notification_after_reconnect_at ?? null,
      first_post_reconnect_signature: row.first_post_reconnect_signature ?? null,
    });
  }
  return { ranges, unresolved };
}

function hasMatchingInstruction(parsed, programId) {
  const allowed = new Set(INSTRUCTIONS[programId] ?? []);
  const instructions = Array.isArray(parsed?.instructions) ? parsed.instructions : [];
  return instructions.some(ix => ix?.programId === programId && allowed.has(ix?.instructionName));
}

async function requestJson(fetchImpl, url, body, { retries = 5, sleep = ms => new Promise(r => setTimeout(r, ms)) } = {}) {
  let lastError;
  for (let attempt = 0; attempt < retries; attempt++) {
    try {
      const response = await fetchImpl(url, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(body),
      });
      const text = await response.text();
      let data;
      try { data = JSON.parse(text); } catch { throw new Error("helius_scan_invalid_json:" + text.slice(0, 300)); }
      if (!response.ok) {
        const error = new Error("helius_scan_http_" + response.status + ":" + (data?.error ?? text.slice(0, 300)));
        error.status = response.status;
        if (![429, 500, 502, 503, 504].includes(response.status)) throw error;
        lastError = error;
      } else if (data?.error) {
        const error = new Error("helius_scan_rpc_error:" + JSON.stringify(data.error));
        // Invalid request and invalid IDL instruction names are not transient.
        if (String(data.error.code ?? "").includes("32602")) throw error;
        lastError = error;
      } else {
        return data;
      }
    } catch (error) {
      if (error.status && ![429, 500, 502, 503, 504].includes(error.status)) throw error;
      lastError = error;
    }
    if (attempt + 1 < retries) await sleep(Math.min(500 * (2 ** attempt), 8000));
  }
  throw lastError ?? new Error("helius_scan_retries_exhausted");
}

async function scanSignatureOrder({ apiKey, gap, programId, fetchImpl = fetch, maxPages = 1000, sleep }) {
  const url = ENDPOINT + "?api-key=" + encodeURIComponent(apiKey);
  const seenTokens = new Set();
  const indexes = new Map();
  let token = null, pages = 0, terminalStop = null, errors = 0;
  do {
    if (pages >= maxPages) throw new Error("signature_order_page_limit_exceeded");
    const body = {
      address: programId,
      match: { programs: [{ programId, instructions: INSTRUCTIONS[programId] }] },
      slot: { gte: gap.start_slot, lte: gap.end_slot },
      commitment: "confirmed", status: "succeeded", sortOrder: "asc",
      returnShape: "signatures", limit: 100,
      budget: { maxScannedTransactions: 10000 },
      ...(token ? { paginationToken: token } : {}),
    };
    const response = await requestJson(fetchImpl, url, body, { sleep });
    const data = response?.result ?? response;
    if (!Array.isArray(data?.data) || !data?.scan || typeof data.scan.stoppedOn !== "string") {
      throw new Error("helius_signature_scan_response_schema_invalid");
    }
    pages++;
    for (const row of data.data) {
      if (!row?.signature || !Number.isSafeInteger(row.slot)
          || row.slot < gap.start_slot || row.slot > gap.end_slot
          || !Number.isSafeInteger(row.transactionIndex) || row.transactionIndex < 0) {
        errors++;
        continue;
      }
      const key = row.signature + ":" + row.slot;
      const prior = indexes.get(key);
      if (prior !== undefined && prior !== row.transactionIndex) errors++;
      else indexes.set(key, row.transactionIndex);
    }
    terminalStop = data.scan.stoppedOn;
    const next = data.paginationToken ?? null;
    if (next && seenTokens.has(next)) throw new Error("helius_signature_scan_repeated_pagination_token");
    if (next) seenTokens.add(next);
    token = next;
    if (!token && terminalStop !== "windowEnd") {
      throw new Error("helius_signature_scan_stopped_without_terminal_window_end:" + terminalStop);
    }
  } while (token);
  return { indexes, pages, terminal_stop: terminalStop, errors,
    complete: terminalStop === "windowEnd" && errors === 0 };
}

export async function scanGapProgram({
  apiKey, gap, programId, fetchImpl = fetch, maxPages = 1000,
  sleep = ms => new Promise(r => setTimeout(r, ms)),
}) {
  if (!apiKey) throw new Error("helius_api_key_missing");
  if (!gap || !Number.isSafeInteger(gap.start_slot) || !Number.isSafeInteger(gap.end_slot)
      || gap.end_slot < gap.start_slot) throw new Error("gap_slot_bounds_invalid");
  if (!INSTRUCTIONS[programId]) throw new Error("program_not_configured_for_recovery");
  const url = ENDPOINT + "?api-key=" + encodeURIComponent(apiKey);
  const pageTokens = new Set();
  const results = [];
  const summaries = [];
  let paginationToken;
  let pages = 0;
  let parserErrors = 0;
  let localFilterMismatches = 0;
  let terminalStop = null;
  let scannedThroughSlot = null;

  do {
    if (pages >= maxPages) throw new Error("recovery_page_limit_exceeded");
    const body = {
      address: programId,
      match: { programs: [{ programId, instructions: INSTRUCTIONS[programId] }] },
      slot: { gte: gap.start_slot, lte: gap.end_slot },
      commitment: "confirmed",
      status: "succeeded",
      sortOrder: "asc",
      returnShape: "transactions",
      limit: 100,
      budget: { maxScannedTransactions: 10000 },
      ...(paginationToken ? { paginationToken } : {}),
    };
    const response = await requestJson(fetchImpl, url, body, { sleep });
    const data = response?.result ?? response;
    if (!Array.isArray(data?.data) || !data?.scan || typeof data.scan.stoppedOn !== "string") {
      throw new Error("helius_scan_response_schema_invalid");
    }
    pages += 1;
    summaries.push({
      page: pages,
      scanned_transactions: data.scan.scannedTransactions ?? null,
      matched_transactions: data.scan.matchedTransactions ?? null,
      stopped_on: data.scan.stoppedOn,
      scanned_through_slot: data.scan.scannedThrough?.slot ?? null,
      credits_charged: data.scan.creditsCharged ?? null,
    });
    if (Number.isSafeInteger(data.scan.scannedThrough?.slot)) {
      scannedThroughSlot = Math.max(scannedThroughSlot ?? 0, data.scan.scannedThrough.slot);
    }
    for (const item of data.data) {
      if (item?.parserStatus !== "OK" || !item?.parsed) {
        parserErrors += 1;
        results.push({ signature: item?.signature ?? null, parserStatus: item?.parserStatus ?? "MISSING", parserError: item?.parserError ?? null });
        continue;
      }
      const parsedSlot = item.parsed.slot;
      if (!Number.isSafeInteger(parsedSlot) || parsedSlot < gap.start_slot || parsedSlot > gap.end_slot) {
        localFilterMismatches += 1;
        continue;
      }
      if (!hasMatchingInstruction(item.parsed, programId)) {
        localFilterMismatches += 1;
        continue;
      }
      results.push({
        signature: item.signature ?? item.parsed.signature ?? null,
        parserStatus: item.parserStatus,
        parsed: item.parsed,
        matched_program: programId,
        recovery_source: "helius_parsed_events_scan",
      });
    }

    terminalStop = data.scan.stoppedOn;
    const next = data.paginationToken ?? null;
    if (next && pageTokens.has(next)) throw new Error("helius_scan_repeated_pagination_token");
    if (next) pageTokens.add(next);
    if (next) {
      paginationToken = next;
    } else {
      paginationToken = null;
      if (terminalStop !== "windowEnd") {
        throw new Error("helius_scan_stopped_without_terminal_window_end:" + terminalStop);
      }
    }
  } while (paginationToken);

  // Parsed Events signatures shape is the authoritative source of transactionIndex.
  // Only pay for a second bounded scan if the parsed transaction payload omitted it
  // and multiple transactions share a slot, where cross-transaction order matters.
  const bySlot = new Map();
  for (const row of results) {
    if (!row?.parsed || !Number.isSafeInteger(row.parsed.slot)) continue;
    const list = bySlot.get(row.parsed.slot) ?? [];
    list.push(row);
    bySlot.set(row.parsed.slot, list);
  }
  const needsIndex = [...bySlot.values()].some(list =>
    new Set(list.map(x => x.signature).filter(Boolean)).size > 1
      && list.some(x => !Number.isSafeInteger(x.parsed?.transactionIndex)));
  let signatureOrder = { needed: false, pages: 0, errors: 0, complete: true, terminal_stop: "not_required" };
  if (needsIndex) {
    signatureOrder = { ...(await scanSignatureOrder({ apiKey, gap, programId, fetchImpl, maxPages, sleep })), needed: true };
    for (const row of results) {
      if (!row?.parsed || !row.signature) continue;
      const index = signatureOrder.indexes.get(row.signature + ":" + row.parsed.slot);
      if (Number.isSafeInteger(index)) {
        row.parsed.transactionIndex = index;
        row.transaction_index_source = "parsed_events_signatures_return_shape";
      }
    }
    // Any still-missing index in a shared slot remains ambiguous and blocks a complete scan.
    for (const list of bySlot.values()) {
      if (new Set(list.map(x => x.signature).filter(Boolean)).size > 1
          && list.some(x => !Number.isSafeInteger(x.parsed?.transactionIndex))) {
        signatureOrder.complete = false;
      }
    }
  }
  // windowEnd is the provider's terminal proof that the bounded address history
  // was exhausted. scannedThrough may legitimately be below end_slot when empty.
  const complete = terminalStop === "windowEnd"
    && parserErrors === 0 && localFilterMismatches === 0 && signatureOrder.complete;
  return {
    program_id: programId,
    gap_id: gap.gap_id,
    start_slot: gap.start_slot,
    end_slot: gap.end_slot,
    pages,
    scanned_through_slot: scannedThroughSlot,
    terminal_stop: terminalStop,
    parser_errors: parserErrors,
    local_filter_mismatches: localFilterMismatches,
    signature_order_enrichment: {
      needed: signatureOrder.needed, pages: signatureOrder.pages,
      errors: signatureOrder.errors, complete: signatureOrder.complete,
      terminal_stop: signatureOrder.terminal_stop,
    },
    matched_rows: results.length,
    complete,
    status: complete ? "pass" : "unknown",
    page_summaries: summaries,
    results,
  };
}

export async function recoverGapRanges({
  apiKeys, gaps, liveSignatures = new Set(), fetchImpl = fetch,
  maxPages = 1000, sleep = ms => new Promise(r => setTimeout(r, ms)),
}) {
  const ledger = [];
  const recovered = new Map();
  const alreadyLive = new Set();
  const keyList = [...new Set((apiKeys ?? []).filter(Boolean))];
  if (!keyList.length) throw new Error("helius_api_key_missing");
  let keyIndex = 0;
  for (const gap of gaps) {
    const programRuns = [];
    for (const programId of Object.values(PROGRAMS)) {
      const run = await scanGapProgram({
        apiKey: keyList[keyIndex++ % keyList.length],
        gap, programId, fetchImpl, maxPages, sleep,
      });
      programRuns.push(run);
      for (const item of run.results) {
        if (!item.signature) continue;
        if (liveSignatures.has(item.signature)) {
          alreadyLive.add(item.signature);
          continue;
        }
        const prior = recovered.get(item.signature);
        if (prior) {
          prior.matched_programs = [...new Set([...(prior.matched_programs ?? [prior.matched_program]), programId])];
          prior.gap_ids = [...new Set([...(prior.gap_ids ?? []), gap.gap_id])];
        } else {
          recovered.set(item.signature, {
            ...item,
            gap_ids: [gap.gap_id],
            matched_programs: [programId],
          });
        }
      }
    }
    ledger.push({
      gap_id: gap.gap_id,
      start_slot: gap.start_slot,
      end_slot: gap.end_slot,
      program_scans: programRuns.map(({ results, ...summary }) => summary),
      complete: programRuns.every(run => run.complete),
      status: programRuns.every(run => run.complete) ? "pass" : "unknown",
    });
  }
  const complete = ledger.every(row => row.complete);
  return {
    schema_version: "helius-parsed-stream-gap-recovery-v1",
    recovery_status: gaps.length === 0 ? "not_required" : complete ? "pass" : "unknown",
    stream_coverage_status: "unknown",
    stream_coverage_reason: "gap recovery does not independently prove complete provider delivery outside the measured disconnect intervals",
    gaps_processed: ledger.length,
    gaps_complete: ledger.filter(row => row.complete).length,
    gaps_unknown: ledger.filter(row => !row.complete).length,
    unique_recovered_signatures: recovered.size,
    signatures_already_present_live: alreadyLive.size,
    gap_ledger: ledger,
    recovered_transactions: [...recovered.values()],
  };
}

async function* readJsonl(file) {
  if (!fs.existsSync(file)) return;
  const input = fs.createReadStream(file, { encoding: "utf8" });
  const rl = readline.createInterface({ input, crlfDelay: Infinity });
  for await (const line of rl) if (line.trim()) yield JSON.parse(line);
}

function parseKeys(env) {
  return [...new Set([
    env.HELIUS_API_KEY, env.HELIUS_API_KEY_2, env.HELIUS_API_KEY_3,
    ...(env.HELIUS_API_KEYS ?? "").split(","),
  ].map(x => x?.trim()).filter(Boolean))];
}

async function main() {
  const sessionDir = process.argv[2];
  if (!sessionDir) throw new Error("Usage: node analysis/recover-parsed-stream-gaps.mjs <session-directory>");
  const events = [];
  for await (const row of readJsonl(path.join(sessionDir, "events.jsonl"))) events.push(row);
  const { ranges, unresolved } = collectGapRanges(events);
  const liveSignatures = new Set();
  for await (const row of readJsonl(path.join(sessionDir, "raw_transactions.jsonl"))) {
    if (row.signature) liveSignatures.add(row.signature);
  }
  const result = await recoverGapRanges({
    apiKeys: parseKeys(process.env), gaps: ranges, liveSignatures,
  });
  result.unresolved_gap_records = unresolved;
  result.recovery_status = unresolved.length ? "unknown"
    : result.recovery_status === "not_required" ? "not_required"
    : result.recovery_status === "pass" ? "pass" : "unknown";
  result.finished_at = new Date().toISOString();
  fs.writeFileSync(path.join(sessionDir, "recovered_parsed_transactions.jsonl"),
    result.recovered_transactions.map(row => JSON.stringify(row)).join("\n") + (result.recovered_transactions.length ? "\n" : ""));
  const { recovered_transactions, ...summary } = result;
  fs.writeFileSync(path.join(sessionDir, "gap_recovery_ledger.json"), JSON.stringify(summary, null, 2) + "\n");
  console.log(JSON.stringify({
    recovery_status: result.recovery_status,
    stream_coverage_status: result.stream_coverage_status,
    gaps_processed: result.gaps_processed,
    gaps_complete: result.gaps_complete,
    gaps_unknown: result.gaps_unknown,
    unique_recovered_signatures: result.unique_recovered_signatures,
    signatures_already_present_live: result.signatures_already_present_live,
    unresolved_gap_records: unresolved.length,
  }, null, 2));
}

if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  main().catch(error => {
    const sessionDir = process.argv[2];
    if (sessionDir) {
      fs.mkdirSync(sessionDir, { recursive: true });
      fs.writeFileSync(path.join(sessionDir, "gap_recovery_ledger.json"), JSON.stringify({
        schema_version: "helius-parsed-stream-gap-recovery-v1",
        recovery_status: "unknown",
        stream_coverage_status: "unknown",
        error: String(error?.message ?? error),
        finished_at: new Date().toISOString(),
      }, null, 2) + "\\n");
    }
    console.error("Parsed Streams gap recovery failed:", error);
    process.exitCode = 1;
  });
}
