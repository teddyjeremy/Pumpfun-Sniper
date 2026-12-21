import fs from "node:fs";
import path from "node:path";
import readline from "node:readline";

const sessionDir = process.argv[2];
const apiKey = process.env.HELIUS_API_KEY;
if (!sessionDir || !apiKey) {
  console.error("Usage: HELIUS_API_KEY=... node analysis/recover-parsed-gaps.mjs <session-directory>");
  process.exit(1);
}
const statusPath = path.join(sessionDir, "collector_status.json");
const eventsPath = path.join(sessionDir, "events.jsonl");
if (!fs.existsSync(statusPath) || !fs.existsSync(eventsPath)) throw new Error("Missing collector status/events files.");
const status = JSON.parse(fs.readFileSync(statusPath, "utf8"));
async function* readJsonl(file) {
  const input = fs.createReadStream(file, { encoding: "utf8" });
  const rl = readline.createInterface({ input, crlfDelay: Infinity });
  for await (const line of rl) {
    if (!line.trim()) continue;
    try { yield JSON.parse(line); } catch {}
  }
}
const events = [];
for await (const event of readJsonl(eventsPath)) events.push(event);
const programs = [
  "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
  "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
];
const rpcUrl = "https://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
const outputPath = path.join(sessionDir, "recovered_transactions.jsonl");
const existing = new Set();
const rawPath = path.join(sessionDir, "raw_transactions.jsonl");
if (fs.existsSync(rawPath)) {
  for await (const tx of readJsonl(rawPath)) if (tx.signature) existing.add(tx.signature);
}
if (fs.existsSync(outputPath)) {
  for await (const tx of readJsonl(outputPath)) if (tx.signature) existing.add(tx.signature);
}
const gaps = events.filter(e => e.type === "reconnect_scheduled" && e.last_delivered_slot !== null && e.last_delivered_slot !== undefined && Number.isFinite(Number(e.last_delivered_slot)));
const startSlot = gaps.length ? Math.max(0, Math.min(...gaps.map(e => Number(e.last_delivered_slot))) - 100) : null;
const checkpointSlot = status.last_delivered_slot == null ? NaN : Number(status.last_delivered_slot);
let finalSlot = Number.isFinite(checkpointSlot) ? checkpointSlot : null;
const stats = { recovery_attempted: gaps.length > 0, reconnect_gaps: gaps.length, start_slot: startSlot, end_slot: Number.isFinite(finalSlot) ? finalSlot : null, signatures_discovered: 0, signatures_fetched: 0, signatures_already_present: 0, transactions_unavailable: 0, rpc_errors: 0, complete: false };
const output = fs.createWriteStream(outputPath, { flags: "a" });
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
let requestId = 1;
async function rpc(method, params, retries = 5) {
  let lastError;
  for (let attempt = 0; attempt < retries; attempt++) {
    try {
      const response = await fetch(rpcUrl, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: requestId++, method, params }) });
      if (!response.ok) throw new Error("HTTP " + response.status);
      const body = await response.json();
      if (body.error) throw new Error(JSON.stringify(body.error));
      return body.result;
    } catch (error) {
      lastError = error;
      await sleep(Math.min(500 * (2 ** attempt), 8000));
    }
  }
  stats.rpc_errors++;
  throw lastError;
}
function accountKeys(tx) {
  const keys = tx?.transaction?.message?.accountKeys ?? [];
  return keys.map(k => typeof k === "string" ? k : k.pubkey).filter(Boolean);
}
function ixProgramId(ix, keys) {
  if (ix.programId) return ix.programId;
  if (Number.isInteger(ix.programIdIndex)) return keys[ix.programIdIndex] ?? null;
  return null;
}
try {
  if (!gaps.length || !Number.isFinite(finalSlot)) {
    stats.complete = true;
    stats.recovery_scan_complete = true;
    stats.reason = "no_reconnect_gap_with_known_slot_checkpoint";
    fs.writeFileSync(path.join(sessionDir, "recovery_status.json"), JSON.stringify({ ...stats, finished_at: new Date().toISOString() }, null, 2));
    console.log(JSON.stringify(stats, null, 2));
  } else {
  const currentSlot = await rpc("getSlot", [{ commitment: "confirmed" }]);
  finalSlot = Math.max(finalSlot, Number(currentSlot));
  stats.end_slot = finalSlot;
  const signatures = new Map();
  for (const program of programs) {
    let before;
    for (let page = 0; page < 10000; page++) {
      const batch = await rpc("getSignaturesForAddress", [program, { limit: 1000, commitment: "confirmed", ...(before ? { before } : {}) }]);
      if (!Array.isArray(batch) || batch.length === 0) break;
      for (const item of batch) {
        if (item.slot >= startSlot && item.slot <= finalSlot) signatures.set(item.signature, item);
      }
      const oldest = batch[batch.length - 1];
      if (oldest.slot < startSlot) break;
      before = oldest.signature;
    }
  }
  stats.signatures_discovered = signatures.size;
  for (const [signature, meta] of signatures) {
    if (existing.has(signature)) { stats.signatures_already_present++; continue; }
    let tx;
    try {
      tx = await rpc("getTransaction", [signature, { commitment: "confirmed", encoding: "jsonParsed", maxSupportedTransactionVersion: 0 }]);
    } catch { stats.transactions_unavailable++; continue; }
    if (!tx) { stats.transactions_unavailable++; continue; }
    const keys = accountKeys(tx);
    const outer = tx.transaction?.message?.instructions ?? [];
    const inner = (tx.meta?.innerInstructions ?? []).flatMap(group => group.instructions ?? []);
    const all = [...outer, ...inner];
    const matched = all.filter(ix => programs.includes(ixProgramId(ix, keys)));
    if (!matched.length) continue;
    const record = {
      type: "transaction",
      source: "helius_rpc_gap_recovery",
      recovered: true,
      signature,
      slot: tx.slot ?? meta.slot,
      block_time: tx.blockTime ?? null,
      notification_received_at: tx.blockTime ? new Date(tx.blockTime * 1000).toISOString() : null,
      fetched_at: new Date().toISOString(),
      timestamp_semantics: "chain_block_time_if_available; second_resolution; notification receipt time unavailable for recovered transactions",
      transaction_index: null,
      classification: [...new Set(matched.map(ix => String(ix.parsed?.type ?? ix.program ?? "program_instruction").toLowerCase()))],
      transaction_status: tx.meta?.err ? "failed" : "successful",
      failure_error: tx.meta?.err ?? null,
      account_keys_full: keys,
      facts: {
        fee_lamports: tx.meta?.fee ?? null,
        fee_payer: keys[0] ?? null,
        err: tx.meta?.err ?? null,
        status: tx.meta?.err ? "error" : "ok",
        native_transfers: [],
        token_transfers: [],
        instructions: all,
        pre_token_balances: tx.meta?.preTokenBalances ?? [],
        post_token_balances: tx.meta?.postTokenBalances ?? [],
        pre_balances: tx.meta?.preBalances ?? [],
        post_balances: tx.meta?.postBalances ?? [],
        compute_units_consumed: tx.meta?.computeUnitsConsumed ?? null
      },
      raw_rpc_result: tx,
      recovery_signature_status: meta.err ?? null,
      recovery_program_matches: [...new Set(matched.map(ix => ixProgramId(ix, keys)))]
    };
    output.write(JSON.stringify(record) + "\n");
    existing.add(signature);
    stats.signatures_fetched++;
    if (stats.signatures_fetched % 100 === 0) await sleep(100);
  }
  stats.recovery_scan_complete = true;
  stats.complete = stats.transactions_unavailable === 0 && stats.rpc_errors === 0;
  fs.writeFileSync(path.join(sessionDir, "recovery_status.json"), JSON.stringify({ ...stats, finished_at: new Date().toISOString(), note: "Signature-based overlap recovery; transaction_index is not populated. Slot-range discovery can include transactions outside the precise disconnect interval." }, null, 2));
  console.log(JSON.stringify(stats, null, 2));
  }
} catch (error) {
  fs.writeFileSync(path.join(sessionDir, "recovery_status.json"), JSON.stringify({ ...stats, finished_at: new Date().toISOString(), complete: false, error: String(error) }, null, 2));
  console.error("Gap recovery failed:", error);
  process.exitCode = 1;
} finally {
  output.end();
}
