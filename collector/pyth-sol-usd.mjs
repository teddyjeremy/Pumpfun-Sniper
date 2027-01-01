/**
 * Timestamped SOL/USD oracle observations from the official Pyth Hermes API.
 * Feed ID is mandatory configuration and is never guessed. This module records
 * source publication time separately from local receipt time; it does not
 * backfill historical prices or claim gap-free oracle coverage.
 */
const BASE = "https://pyth.dourolabs.app/hermes/v2/updates/price/latest";

export function normalizePythSolUsd(payload, { feedId, receivedAt = new Date().toISOString() } = {}) {
  const target = String(feedId ?? "").replace(/^0x/i, "").toLowerCase();
  if (!/^[0-9a-f]{64}$/.test(target)) return { status: "unknown", reason: "configured_pyth_sol_usd_feed_id_invalid" };
  const row = (payload?.parsed ?? []).find(item => String(item?.id ?? "").replace(/^0x/i, "").toLowerCase() === target);
  if (!row?.price || !Number.isInteger(row.price.expo) || !Number.isFinite(Number(row.price.price)) || !Number.isInteger(row.price.publish_time)) {
    return { status: "unknown", reason: "pyth_sol_usd_feed_missing_or_malformed" };
  }
  const price = Number(row.price.price) * (10 ** row.price.expo);
  const confidence = Number(row.price.conf) * (10 ** row.price.expo);
  if (!Number.isFinite(price) || price <= 0 || !Number.isFinite(confidence) || confidence < 0) {
    return { status: "unknown", reason: "pyth_sol_usd_price_invalid" };
  }
  const received = Date.parse(receivedAt);
  const published = row.price.publish_time * 1000;
  if (!Number.isFinite(received) || published > received + 2000 || received - published > 5000) {
    return { status: "unknown", reason: "pyth_sol_usd_price_stale_or_future" };
  }
  return {
    schema_version: "pyth-sol-usd-observation-v1",
    status: "pass", provider: "pyth_hermes",
    feed_id: target, symbol: row.metadata?.symbol ?? null,
    price_usd: price, confidence_usd: confidence, exponent: row.price.expo,
    publish_time: row.price.publish_time,
    observed_at: new Date(published).toISOString(),
    received_at: receivedAt,
    source_slot: Number.isInteger(row.metadata?.slot) ? row.metadata.slot : null,
    evidence_class: "oracle_published_price",
    limitations: ["SOL/USD oracle only; not token price, circulating supply, or market volume.",
      "Polling observations do not prove complete oracle or chain-event coverage."]
  };
}

export function createPythSolUsdPoller({ feedId, apiKey, writeObservation, intervalMs = 1000, fetchImpl = fetch } = {}) {
  let timer = null;
  let busy = false;
  let stopped = false;
  async function poll() {
    if (stopped || busy) return;
    if (!apiKey) {
      writeObservation?.({ schema_version: "pyth-sol-usd-observation-v1", status: "unknown", reason: "pyth_api_key_not_configured", received_at: new Date().toISOString() });
      return;
    }
    if (!/^[0-9a-f]{64}$/i.test(String(feedId ?? "").replace(/^0x/i, ""))) {
      writeObservation?.({ schema_version: "pyth-sol-usd-observation-v1", status: "unknown", reason: "pyth_sol_usd_feed_id_not_configured", received_at: new Date().toISOString() });
      return;
    }
    busy = true;
    const receivedAt = new Date().toISOString();
    try {
      const url = new URL(BASE);
      url.searchParams.append("ids[]", String(feedId).replace(/^0x/i, ""));
      url.searchParams.set("parsed", "true");
      const headers = apiKey ? { authorization: "Bearer " + apiKey } : {};
      const response = await fetchImpl(url, { headers, signal: AbortSignal.timeout(2500) });
      if (!response.ok) throw new Error("pyth_http_" + response.status);
      const normalized = normalizePythSolUsd(await response.json(), { feedId, receivedAt: new Date().toISOString() });
      writeObservation?.(normalized);
    } catch (error) {
      writeObservation?.({ schema_version: "pyth-sol-usd-observation-v1", status: "unknown",
        reason: String(error?.message ?? error).slice(0, 200), provider: "pyth_hermes", received_at: receivedAt });
    } finally { busy = false; }
  }
  return {
    start() { if (timer) return; stopped = false; void poll(); timer = setInterval(() => void poll(), Math.max(500, intervalMs)); },
    stop() { stopped = true; if (timer) clearInterval(timer); timer = null; }
  };
}
