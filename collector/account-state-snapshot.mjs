/**
 * Slot-linked raw Solana account snapshots for point-in-time replay.
 *
 * RPC reads are explicitly labelled with their returned context slot. A read
 * later than the triggering transaction is not historical state at that slot.
 * Raw account bytes are retained so pinned decoders can be applied offline.
 */
import { createHash } from "node:crypto";

const ENDPOINT = "https://mainnet.helius-rpc.com/?api-key=";

function keysFromEnv(env = process.env) {
  const values = [env.HELIUS_API_KEY, env.HELIUS_API_KEY_2, env.HELIUS_API_KEY_3,
    ...(env.HELIUS_API_KEYS ?? "").split(/[;,\s]+/)];
  return [...new Set(values.map(x => String(x ?? "").trim()).filter(Boolean))];
}

async function rpc(url, method, params, fetchImpl = fetch) {
  const response = await fetchImpl(url, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params })
  });
  if (!response.ok) throw new Error("rpc_http_" + response.status);
  const body = await response.json();
  if (body.error) throw new Error("rpc_" + (body.error.code ?? "error") + ":" + (body.error.message ?? "unknown"));
  return body.result;
}

export async function captureAccountStateSnapshot({
  mint, bondingCurve = null, associatedBondingCurve = null, extraAccounts = [], extraAccountRoles = {}, snapshotKind = "launch",
  signature = null, launchSlot, decisionSlot = null, minimumContextSlot = null, observedAt = new Date().toISOString(),
  apiKeys = keysFromEnv(), fetchImpl = fetch
}) {
  const base = {
    schema_version: "pumpfun-raw-account-state-snapshot-v1",
    capture_id: createHash("sha256").update([mint, signature, launchSlot, observedAt].join("|")).digest("hex"),
    mint, bonding_curve: bondingCurve, associated_bonding_curve: associatedBondingCurve,
    snapshot_kind: snapshotKind, extra_account_addresses: extraAccounts, extra_account_roles: extraAccountRoles,
    triggering_signature: signature, triggering_slot: Number.isInteger(launchSlot) ? launchSlot : null,
    decision_slot: Number.isInteger(decisionSlot) ? decisionSlot : null,
    minimum_context_slot: Number.isInteger(minimumContextSlot) ? minimumContextSlot : (Number.isInteger(decisionSlot) ? decisionSlot : launchSlot),
    requested_at: observedAt, observed_at: null, rpc_context_slot: null, launch_block_time_seconds: null,
    launch_block_time_source: "solana_getBlockTime",
    account_state_semantics: "getMultipleAccounts_confirmed_at_returned_context_slot_not_guaranteed_to_equal_triggering_slot",
    status: "unknown", reason_codes: [], accounts: []
  };
  if (!mint || !Number.isInteger(launchSlot) || launchSlot < 0) {
    return { ...base, reason_codes: ["mint_or_launch_slot_missing"] };
  }
  if (!apiKeys.length) return { ...base, reason_codes: ["helius_rpc_key_missing"] };
  const addresses = [...new Set([mint, bondingCurve, associatedBondingCurve, ...extraAccounts].filter(Boolean))].slice(0, 16);
  let lastError = "rpc_unavailable";
  for (let index = 0; index < apiKeys.length; index++) {
    const url = ENDPOINT + encodeURIComponent(apiKeys[index]);
    try {
      const [accountResult, blockTime] = await Promise.all([
        rpc(url, "getMultipleAccounts", [addresses, {
          encoding: "base64", commitment: "confirmed", minContextSlot: Number.isInteger(minimumContextSlot) ? minimumContextSlot : (Number.isInteger(decisionSlot) ? decisionSlot : launchSlot)
        }], fetchImpl),
        rpc(url, "getBlockTime", [launchSlot], fetchImpl)
      ]);
      const contextSlot = accountResult?.context?.slot;
      const values = accountResult?.value;
      if (!Number.isInteger(contextSlot) || !Array.isArray(values) || values.length !== addresses.length) {
        throw new Error("rpc_account_response_shape_invalid");
      }
      const roleByAddress = new Map([
        [mint, "mint"], [bondingCurve, "bonding_curve"],
        [associatedBondingCurve, "associated_bonding_curve"],
        ...Object.entries(extraAccountRoles ?? {})
      ].filter(([address]) => address));
      const accounts = values.map((account, i) => {
        if (!account) return { address: addresses[i], role: roleByAddress.get(addresses[i]) ?? "unknown", status: "missing" };
        const encoded = Array.isArray(account.data) ? account.data[0] : null;
        const bytes = typeof encoded === "string" ? Buffer.from(encoded, "base64") : Buffer.alloc(0);
        return {
          address: addresses[i], role: roleByAddress.get(addresses[i]) ?? "unknown", status: "present", owner: account.owner ?? null,
          lamports: account.lamports ?? null, executable: account.executable ?? null,
          rent_epoch: account.rentEpoch ?? null, data_encoding: "base64",
          data_base64: encoded, data_length: bytes.length,
          data_sha256: bytes.length ? createHash("sha256").update(bytes).digest("hex") : null
        };
      });
      return {
        ...base,
        rpc_context_slot: contextSlot,
        // Observation time is when the RPC response was received, not when the
        // request was initiated. This prevents a delayed response from being
        // backdated to the strategy decision boundary.
        observed_at: new Date().toISOString(),
        rpc_key_index: index,
        launch_block_time_seconds: Number.isInteger(blockTime) ? blockTime : null,
        accounts,
        status: accounts.every(a => a.status === "present") ? "captured" : "partial",
        reason_codes: [
          ...(Number.isInteger(decisionSlot) && contextSlot > decisionSlot ? ["rpc_state_context_after_decision_slot"] : []),
          ...(!Number.isInteger(decisionSlot) && Number.isInteger(minimumContextSlot) && contextSlot > minimumContextSlot ? ["rpc_state_context_after_minimum_context_slot"] : []),
          ...(Number.isInteger(blockTime) ? [] : ["launch_block_time_unavailable"]),
          ...(accounts.some(a => a.status !== "present") ? ["one_or_more_accounts_missing"] : [])
        ]
      };
    } catch (error) {
      lastError = String(error?.message ?? error).slice(0, 240);
      const quota = /usage cap|quota exceeded|rate limit|429/i.test(lastError);
      if (!quota) break;
    }
  }
  return { ...base, observed_at: new Date().toISOString(), reason_codes: ["account_state_rpc_failed"], error: lastError };
}

export function validateAccountStateSnapshot(row, { expectedMint, decisionSlot = null } = {}) {
  const errors = [];
  if (!row || row.schema_version !== "pumpfun-raw-account-state-snapshot-v1") errors.push("snapshot_schema_invalid");
  if (expectedMint && row?.mint !== expectedMint) errors.push("snapshot_mint_mismatch");
  if (!Number.isInteger(row?.triggering_slot) || row.triggering_slot < 0) errors.push("triggering_slot_missing");
  if (row?.decision_slot !== null && row?.decision_slot !== undefined && (!Number.isInteger(row.decision_slot) || row.decision_slot < 0)) errors.push("decision_slot_invalid");
  if (!Number.isInteger(row?.rpc_context_slot) || row.rpc_context_slot < 0) errors.push("rpc_context_slot_missing");
  if (Number.isInteger(decisionSlot) && Number.isInteger(row?.rpc_context_slot) && row.rpc_context_slot > decisionSlot) {
    errors.push("account_state_after_decision_slot");
  }
  if (!Array.isArray(row?.accounts) || row.accounts.length === 0) errors.push("account_rows_missing");
  for (const account of row?.accounts ?? []) {
    if (account.status === "present" && (!account.data_base64 || !/^[0-9a-f]{64}$/.test(account.data_sha256 ?? ""))) {
      errors.push("raw_account_data_integrity_missing");
    }
  }
  return errors;
}
