/**
 * Point-in-time token-account inventory diagnostic.
 *
 * Enumerates SPL Token and Token-2022 accounts for a mint using getProgramAccounts.
 * Raw rows and per-program context slots are retained. This is NOT a proof of
 * complete historical ownership or circulating supply: provider truncation,
 * account changes between the two program scans, and stream gaps remain possible.
 */
import { createHash } from "node:crypto";

const ENDPOINT = "https://mainnet.helius-rpc.com/?api-key=";
export const TOKEN_PROGRAMS = Object.freeze({
  spl_token: "TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA",
  token_2022: "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"
});

async function rpc(url, method, params, fetchImpl) {
  const response = await fetchImpl(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
    signal: AbortSignal.timeout(15000)
  });
  if (!response.ok) throw new Error("rpc_http_" + response.status);
  const body = await response.json();
  if (body.error) throw new Error("rpc_" + (body.error.code ?? "error") + ":" + (body.error.message ?? "unknown"));
  return body.result;
}

export async function captureTokenHolderSnapshot({
  mint, launchSlot, launchSignature = null, requestedAt = new Date().toISOString(),
  minimumContextSlot = launchSlot, snapshotKind = "launch_baseline",
  apiKeys = [], fetchImpl = fetch
}) {
  const base = {
    schema_version: "pumpfun-token-holder-inventory-v1",
    snapshot_kind: snapshotKind,
    capture_id: createHash("sha256").update([mint, launchSlot, minimumContextSlot, snapshotKind, requestedAt].join("|")).digest("hex"),
    mint, launch_slot: Number.isInteger(launchSlot) ? launchSlot : null,
    minimum_context_slot: Number.isInteger(minimumContextSlot) ? minimumContextSlot : null,
    launch_signature: launchSignature, requested_at: requestedAt,
    observed_at: null, status: "unknown", enumeration_completeness: "unknown",
    completeness_reason: "RPC getProgramAccounts response has no independently verified provider truncation or historical coverage proof",
    programs: {}, accounts: [], beneficial_ownership_status: "unknown",
    circulating_supply_status: "unknown"
  };
  if (typeof mint !== "string" || !mint || !Number.isInteger(launchSlot) || launchSlot < 0
      || !Number.isInteger(minimumContextSlot) || minimumContextSlot < launchSlot) {
    return { ...base, reason_codes: ["mint_or_launch_slot_invalid"] };
  }
  if (!apiKeys.length) return { ...base, reason_codes: ["helius_rpc_key_missing"] };
  let lastError = "rpc_unavailable";
  for (let keyIndex = 0; keyIndex < apiKeys.length; keyIndex++) {
    const url = ENDPOINT + encodeURIComponent(apiKeys[keyIndex]);
    try {
      const results = await Promise.all(Object.entries(TOKEN_PROGRAMS).map(async ([name, programId]) => {
        const result = await rpc(url, "getProgramAccounts", [programId, {
          encoding: "base64",
          commitment: "confirmed",
          withContext: true,
          minContextSlot: minimumContextSlot,
          filters: [{ memcmp: { offset: 0, bytes: mint } }]
        }], fetchImpl);
        const contextSlot = result?.context?.slot;
        const values = result?.value;
        if (!Number.isInteger(contextSlot) || !Array.isArray(values)) {
          throw new Error("token_account_inventory_response_shape_invalid:" + name);
        }
        if (contextSlot < minimumContextSlot) {
          throw new Error("token_account_inventory_context_below_minimum:" + name);
        }
        return { name, contextSlot, values };
      }));
      const slots = results.map(x => x.contextSlot);
      const accounts = results.flatMap(({ name, values }) => values.map(row => {
        const programId = TOKEN_PROGRAMS[name];
        const encoded = Array.isArray(row.account?.data) && row.account.data[1] === "base64"
          ? row.account.data[0] : null;
        if (typeof row.pubkey !== "string" || !row.pubkey
            || row.account?.owner !== programId
            || typeof encoded !== "string"
            || !/^(?:[A-Za-z0-9+/]{4})*(?:[A-Za-z0-9+/]{2}==|[A-Za-z0-9+/]{3}=)?$/.test(encoded)) {
          throw new Error("token_account_inventory_row_invalid:" + name);
        }
        const bytes = Buffer.from(encoded, "base64");
        if (!bytes.length || bytes.toString("base64") !== encoded) {
          throw new Error("token_account_inventory_account_data_invalid:" + name);
        }
        return {
          address: row.pubkey, token_program: name, account_program_owner: row.account.owner,
          lamports: Number.isSafeInteger(row.account.lamports) ? row.account.lamports : null,
          data_base64: encoded,
          data_length: bytes.length,
          data_sha256: createHash("sha256").update(bytes).digest("hex")
        };
      }));
      const addresses = accounts.map(row => row.address);
      if (new Set(addresses).size !== addresses.length) {
        throw new Error("token_account_inventory_duplicate_account_address");
      }
      const observedAt = new Date().toISOString();
      const sameSlot = slots.every(x => x === slots[0]);
      return {
        ...base,
        observed_at: observedAt,
        rpc_key_index: keyIndex,
        programs: Object.fromEntries(results.map(x => [x.name, {
          context_slot: x.contextSlot, returned_account_count: x.values.length,
          rpc_method: "getProgramAccounts", filter: "token_account_mint_memcmp_offset_0"
        }])),
        rpc_context_slot: sameSlot ? slots[0] : null,
        context_slots_match: sameSlot,
        accounts,
        status: sameSlot ? "captured_diagnostic" : "incomparable_program_snapshots",
        reason_codes: [
          ...(!sameSlot ? ["token_program_context_slots_differ"] : []),
          "rpc_enumeration_completeness_not_independently_proven",
          "beneficial_ownership_and_circulating_supply_not_established"
        ]
      };
    } catch (error) {
      lastError = String(error?.message ?? error).slice(0, 240);
      if (!/usage cap|quota exceeded|rate limit|429/i.test(lastError)) break;
    }
  }
  return { ...base, observed_at: new Date().toISOString(), reason_codes: ["token_account_inventory_rpc_failed"], error: lastError };
}
