/**
 * Helius DAS mint-scoped token-account inventory audit.
 *
 * This is a separately indexed diagnostic view, not an atomic RPC snapshot and
 * not proof of complete on-chain enumeration, beneficial ownership or supply.
 * Uses documented page-based getTokenAccounts pagination to avoid relying on
 * undocumented cursor termination semantics for this method.
 */
const ENDPOINT = "https://mainnet.helius-rpc.com/?api-key=";

function exactAmount(value) {
  if (typeof value === "string" && /^\\d+$/.test(value)) return value;
  if (Number.isSafeInteger(value) && value >= 0) return String(value);
  return null;
}

async function requestPage({ mint, page, limit, apiKey, fetchImpl, timeoutMs }) {
  const response = await fetchImpl(ENDPOINT + encodeURIComponent(apiKey), {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      jsonrpc: "2.0", id: "das-holder-" + page, method: "getTokenAccounts",
      params: { mint, page, limit, options: { showZeroBalance: true } }
    }),
    signal: AbortSignal.timeout(timeoutMs)
  });
  if (!response.ok) throw new Error("das_http_" + response.status);
  const body = await response.json();
  if (body?.error) throw new Error("das_rpc_" + (body.error.code ?? "error") + ":" + (body.error.message ?? "unknown"));
  if (!body?.result || !Array.isArray(body.result.token_accounts)) {
    throw new Error("das_response_shape_invalid");
  }
  return body.result;
}

export async function captureDasTokenAccountInventory({
  mint, apiKeys = [], fetchImpl = fetch, requestedAt = new Date().toISOString(),
  limit = 1000, maxPages = 20, timeoutMs = 15000, maxAttemptsPerPage = 5
}) {
  const base = {
    schema_version: "helius-das-token-account-inventory-v1",
    source: "helius_das_getTokenAccounts",
    mint, requested_at: requestedAt, observed_at: null,
    requested_page_size: limit, pages_requested: 0, pages_returned: 0,
    last_indexed_slot: null, total_reported: null, returned_account_count: 0,
    indexed_view_status: "unknown",
    provider_enumeration_completeness: "unknown",
    accounts: [],
    reason_codes: []
  };
  if (typeof mint !== "string" || !mint || !Array.isArray(apiKeys) || apiKeys.length === 0
      || !Number.isInteger(limit) || limit < 1 || limit > 1000
      || !Number.isInteger(maxPages) || maxPages < 1
      || !Number.isInteger(timeoutMs) || timeoutMs < 1
      || !Number.isInteger(maxAttemptsPerPage) || maxAttemptsPerPage < 1) {
    return { ...base, observed_at: new Date().toISOString(), reason_codes: ["das_input_invalid"] };
  }

  let keyCursor = 0;
  let retries = 0;
  let total = null;
  let indexedSlot = null;
  const accounts = [];
  const seen = new Set();
  let pagesReturned = 0;
  let failure = null;

  for (let page = 1; page <= maxPages; page++) {
    let result = null;
    let pageError = null;
    for (let attempt = 0; attempt < maxAttemptsPerPage; attempt++) {
      const key = apiKeys[keyCursor % apiKeys.length];
      keyCursor++;
      try {
        result = await requestPage({ mint, page, limit, apiKey: key, fetchImpl, timeoutMs });
        break;
      } catch (error) {
        pageError = String(error?.message ?? error).slice(0, 240);
        const retryable = /das_http_(429|5\\d\\d)|timeout|network|fetch failed|temporar/i.test(pageError);
        if (!retryable || attempt + 1 >= maxAttemptsPerPage) break;
        retries++;
        await new Promise(resolve => setTimeout(resolve, Math.min(2000, 200 * (2 ** attempt))));
      }
    }
    if (!result) { failure = pageError ?? "das_page_failed"; break; }

    pagesReturned++;
    const pageTotal = result.total;
    const pageLimit = result.limit;
    const pageSlot = result.last_indexed_slot;
    if (!Number.isSafeInteger(pageTotal) || pageTotal < 0
        || !Number.isInteger(pageLimit) || pageLimit !== limit
        || !Number.isSafeInteger(pageSlot) || pageSlot < 0
        || (result.page !== undefined && result.page !== page)) {
      failure = "das_pagination_metadata_invalid";
      break;
    }
    if (total === null) { total = pageTotal; indexedSlot = pageSlot; }
    else if (total !== pageTotal || indexedSlot !== pageSlot) {
      failure = "das_total_or_indexed_slot_changed_between_pages";
      break;
    }

    if (result.token_accounts.length > limit) {
      failure = "das_page_exceeds_requested_limit";
      break;
    }
    for (const row of result.token_accounts) {
      const amount = exactAmount(row?.amount);
      if (typeof row?.address !== "string" || !row.address
          || row.mint !== mint || typeof row.owner !== "string" || !row.owner
          || amount === null) {
        failure = "das_token_account_row_invalid";
        break;
      }
      if (seen.has(row.address)) {
        failure = "das_duplicate_token_account_address";
        break;
      }
      seen.add(row.address);
      accounts.push({
        address: row.address, mint: row.mint, owner: row.owner,
        amount_raw: amount,
        delegated_amount_raw: row.delegated_amount === undefined ? null : exactAmount(row.delegated_amount),
        frozen: typeof row.frozen === "boolean" ? row.frozen : null,
        burnt: typeof row.burnt === "boolean" ? row.burnt : null
      });
      if (row.delegated_amount !== undefined && exactAmount(row.delegated_amount) === null) {
        failure = "das_delegated_amount_invalid";
        break;
      }
    }
    if (failure) break;
    if (accounts.length === total) break;
    if (accounts.length > total || result.token_accounts.length === 0) {
      failure = "das_page_count_inconsistent_with_total";
      break;
    }
  }

  const complete = !failure && total !== null && accounts.length === total;
  if (!complete && !failure) failure = pagesReturned >= maxPages ? "das_page_limit_exhausted" : "das_total_not_reached";
  return {
    ...base,
    observed_at: new Date().toISOString(),
    pages_requested: pagesReturned,
    pages_returned: pagesReturned,
    last_indexed_slot: indexedSlot,
    total_reported: total,
    returned_account_count: accounts.length,
    accounts,
    retries,
    key_slots_used: keyCursor,
    indexed_view_status: complete ? "all_reported_pages_reconciled_through_last_indexed_slot" : "unknown",
    provider_enumeration_completeness: "unknown",
    reason_codes: complete
      ? ["das_reported_total_reconciled", "indexed_view_is_not_atomic_rpc_snapshot", "provider_enumeration_completeness_not_proven"]
      : ["das_inventory_incomplete", failure ?? "das_unknown_failure"]
  };
}
