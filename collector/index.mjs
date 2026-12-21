import fs from "node:fs";
import path from "node:path";

const apiKey = process.env.HELIUS_API_KEY;
if (!apiKey) {
  console.error("Missing HELIUS_API_KEY environment variable.");
  process.exit(1);
}

const durationMinutes = Math.min(180, Math.max(1, Number.parseInt(process.env.COLLECTION_MINUTES ?? "30", 10) || 30));
const commitment = process.env.HELIUS_COMMITMENT ?? "processed";
const transactionCommitment = process.env.HELIUS_TX_COMMITMENT ?? "confirmed";
const programs = {
  pumpfun: "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P",
  pumpswap: "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA"
};

const startedAt = new Date();
const sessionId = startedAt.toISOString().replaceAll(":", "-").replaceAll(".", "-");
const outputDir = path.resolve("data", sessionId);
fs.mkdirSync(outputDir, { recursive: true });

const streams = {
  events: fs.createWriteStream(path.join(outputDir, "events.jsonl"), { flags: "a" }),
  transactions: fs.createWriteStream(path.join(outputDir, "raw_transactions.jsonl"), { flags: "a" }),
  launches: fs.createWriteStream(path.join(outputDir, "launches.jsonl"), { flags: "a" })
};

const stats = {
  session_id: sessionId,
  started_at: startedAt.toISOString(),
  planned_duration_minutes: durationMinutes,
  commitment,
  transaction_commitment: transactionCommitment,
  programs,
  websocket_connections: 0,
  reconnects: 0,
  notifications_received: 0,
  unique_signatures: 0,
  transactions_fetched: 0,
  transactions_unavailable: 0,
  launches_detected: 0,
  failed_transactions: 0,
  rpc_errors: 0,
  last_notification_at: null,
  ended_at: null
};

const httpUrl = "https://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
const wsUrl = "wss://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
let rpcId = 1;
let stopping = false;
let socket = null;
let reconnectTimer = null;
let stopTimer = null;
let statusTimer = null;
let queueRunning = 0;
const queue = [];
const signatures = new Map();
const maxWorkers = 5;

function writeJsonl(stream, value) {
  stream.write(JSON.stringify(value) + "\n");
}

function now() {
  return new Date().toISOString();
}

function classify(logs = []) {
  const text = logs.join("\n").toLowerCase();
  const labels = [];
  if (/\binstruction: create(?:_v2)?\b/.test(text) || /\binstruction: createv2\b/.test(text)) labels.push("create");
  if (/\binstruction: buy(?:_exact_sol_in)?\b/.test(text) || /\binstruction: buyexactsolin\b/.test(text)) labels.push("buy");
  if (/\binstruction: sell\b/.test(text)) labels.push("sell");
  if (/\binstruction: migrate\b/.test(text)) labels.push("migration");
  if (/\binstruction: create_pool\b/.test(text) || /\binstruction: createpool\b/.test(text)) labels.push("pool_create");
  if (/\binstruction: deposit\b/.test(text)) labels.push("liquidity_deposit");
  if (/\binstruction: withdraw\b/.test(text)) labels.push("liquidity_withdraw");
  return labels.length ? labels : ["program_transaction"];
}

function accountKeys(tx) {
  return (tx?.transaction?.message?.accountKeys ?? [])
    .map((key) => typeof key === "string" ? key : key?.pubkey ?? null)
    .filter(Boolean);
}

function instructions(tx) {
  const outer = tx?.transaction?.message?.instructions ?? [];
  const innerGroups = tx?.meta?.innerInstructions ?? [];
  const all = [
    ...outer.map((ix) => ({ ...ix, outer: true })),
    ...innerGroups.flatMap((group) => (group.instructions ?? []).map((ix) => ({ ...ix, outer: false, parent_index: group.index })))
  ];
  return all.map((ix) => ({
    outer: ix.outer,
    parent_index: ix.parent_index ?? null,
    program_id: ix.programId ?? null,
    program_id_index: ix.programIdIndex ?? null,
    accounts: ix.accounts ?? null,
    data: ix.data ?? null,
    parsed: ix.parsed ?? null,
    stack_height: ix.stackHeight ?? null
  }));
}

async function rpc(method, params) {
  const response = await fetch(httpUrl, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ jsonrpc: "2.0", id: rpcId++, method, params }),
    signal: AbortSignal.timeout(20000)
  });
  if (!response.ok) throw new Error("HTTP " + response.status + " from Helius RPC");
  const payload = await response.json();
  if (payload.error) throw new Error(payload.error.message ?? JSON.stringify(payload.error));
  return payload.result;
}

function enqueueSignature(signature, programName, notification) {
  const existing = signatures.get(signature);
  if (existing) {
    if (!existing.programs.includes(programName)) existing.programs.push(programName);
    return;
  }
  const item = {
    signature,
    programs: [programName],
    slot: notification?.context?.slot ?? null,
    received_at: now()
  };
  signatures.set(signature, item);
  stats.unique_signatures += 1;
  queue.push(item);
  pumpQueue();
}

async function fetchTransaction(item) {
  let transaction = null;
  let lastError = null;
  for (let attempt = 0; attempt < 5 && !stopping; attempt += 1) {
    try {
      transaction = await rpc("getTransaction", [
        item.signature,
        { commitment: transactionCommitment, encoding: "json", maxSupportedTransactionVersion: 0 }
      ]);
      if (transaction) break;
    } catch (error) {
      lastError = error;
      stats.rpc_errors += 1;
    }
    await new Promise((resolve) => setTimeout(resolve, 250 * (attempt + 1)));
  }

  if (!transaction) {
    stats.transactions_unavailable += 1;
    writeJsonl(streams.events, {
      type: "transaction_unavailable",
      signature: item.signature,
      programs: item.programs,
      slot: item.slot,
      notification_received_at: item.received_at,
      recorded_at: now(),
      error: lastError?.message ?? "getTransaction returned null after retries"
    });
    return;
  }

  stats.transactions_fetched += 1;
  if (transaction.meta?.err) stats.failed_transactions += 1;
  const logs = transaction.meta?.logMessages ?? [];
  const labels = classify(logs);
  const meta = transaction.meta ?? {};
  const keys = accountKeys(transaction);
  const record = {
    type: "transaction",
    signature: item.signature,
    programs: item.programs,
    slot: transaction.slot ?? item.slot,
    block_time: transaction.blockTime ?? null,
    notification_received_at: item.received_at,
    fetched_at: now(),
    commitment: transactionCommitment,
    classification: labels,
    transaction: transaction.transaction,
    facts: {
      account_keys: keys,
      fee_lamports: meta.fee ?? null,
      compute_units_consumed: meta.computeUnitsConsumed ?? null,
      err: meta.err ?? null,
      pre_balances: meta.preBalances ?? [],
      post_balances: meta.postBalances ?? [],
      pre_token_balances: meta.preTokenBalances ?? [],
      post_token_balances: meta.postTokenBalances ?? [],
      loaded_addresses: meta.loadedAddresses ?? null,
      log_messages: logs,
      instructions: instructions(transaction)
    }
  };

  writeJsonl(streams.transactions, record);
  writeJsonl(streams.events, {
    type: "transaction_summary",
    signature: item.signature,
    programs: item.programs,
    slot: record.slot,
    block_time: record.block_time,
    notification_received_at: item.received_at,
    fetched_at: record.fetched_at,
    classification: labels,
    failed: Boolean(meta.err),
    fee_lamports: meta.fee ?? null,
    compute_units_consumed: meta.computeUnitsConsumed ?? null,
    account_keys: keys,
    pre_token_balances: meta.preTokenBalances ?? [],
    post_token_balances: meta.postTokenBalances ?? []
  });

  if (labels.includes("create")) {
    stats.launches_detected += 1;
    writeJsonl(streams.launches, {
      signature: item.signature,
      slot: record.slot,
      block_time: record.block_time,
      notification_received_at: item.received_at,
      fetched_at: record.fetched_at,
      programs: item.programs,
      account_keys: keys,
      pre_token_balances: meta.preTokenBalances ?? [],
      post_token_balances: meta.postTokenBalances ?? [],
      log_messages: logs
    });
  }
}

function pumpQueue() {
  while (queueRunning < maxWorkers && queue.length > 0) {
    const item = queue.shift();
    queueRunning += 1;
    fetchTransaction(item)
      .catch((error) => {
        stats.rpc_errors += 1;
        writeJsonl(streams.events, {
          type: "transaction_fetch_error",
          signature: item.signature,
          recorded_at: now(),
          error: error.message
        });
      })
      .finally(() => {
        queueRunning -= 1;
        pumpQueue();
      });
  }
}

function connect() {
  if (stopping) return;
  stats.websocket_connections += 1;
  const currentSocket = new WebSocket(wsUrl);
  socket = currentSocket;
  let requestId = 1;
  const pending = new Map();
  const subscriptionPrograms = new Map();

  currentSocket.addEventListener("open", () => {
    for (const [programName, programId] of Object.entries(programs)) {
      const id = requestId++;
      pending.set(id, programName);
      currentSocket.send(JSON.stringify({
        jsonrpc: "2.0",
        id,
        method: "logsSubscribe",
        params: [{ mentions: [programId] }, { commitment }]
      }));
    }
    writeJsonl(streams.events, {
      type: "websocket_connected",
      connected_at: now(),
      connection_number: stats.websocket_connections,
      commitment
    });
  });

  currentSocket.addEventListener("message", (event) => {
    let message;
    try {
      message = JSON.parse(typeof event.data === "string" ? event.data : String(event.data));
    } catch {
      return;
    }

    if (message.id && pending.has(message.id)) {
      const programName = pending.get(message.id);
      pending.delete(message.id);
      if (message.result != null) subscriptionPrograms.set(message.result, programName);
      writeJsonl(streams.events, {
        type: "subscription_ack",
        program: programName,
        received_at: now(),
        subscription_id: message.result ?? null,
        error: message.error ?? null
      });
      return;
    }

    const result = message.params?.result;
    const value = result?.value;
    const signature = value?.signature;
    if (!signature) return;

    const programName = subscriptionPrograms.get(message.params?.subscription) ?? "unknown";
    stats.notifications_received += 1;
    stats.last_notification_at = now();
    writeJsonl(streams.events, {
      type: "logs_notification",
      signature,
      program: programName,
      slot: result.context?.slot ?? null,
      err: value.err ?? null,
      logs: value.logs ?? [],
      received_at: stats.last_notification_at
    });
    enqueueSignature(signature, programName, result);
  });

  currentSocket.addEventListener("error", () => {
    writeJsonl(streams.events, { type: "websocket_error", at: now() });
  });

  currentSocket.addEventListener("close", (event) => {
    writeJsonl(streams.events, {
      type: "websocket_closed",
      at: now(),
      code: event.code,
      reason: event.reason ?? ""
    });
    if (!stopping) {
      stats.reconnects += 1;
      reconnectTimer = setTimeout(connect, Math.min(1000 * stats.reconnects, 15000));
    }
  });
}

function writeStatus() {
  const snapshot = {
    ...stats,
    elapsed_seconds: Math.round((Date.now() - startedAt.getTime()) / 1000),
    queued_transactions: queue.length,
    active_workers: queueRunning
  };
  fs.writeFileSync(path.join(outputDir, "collector_status.json"), JSON.stringify(snapshot, null, 2));
}

async function shutdown(reason) {
  if (stopping) return;
  stopping = true;
  clearTimeout(stopTimer);
  clearTimeout(reconnectTimer);
  clearInterval(statusTimer);
  writeJsonl(streams.events, { type: "collector_stopping", reason, at: now() });
  try { socket?.close(); } catch {}
  while (queue.length > 0 || queueRunning > 0) {
    await new Promise((resolve) => setTimeout(resolve, 200));
  }
  stats.ended_at = now();
  stats.stop_reason = reason;
  writeStatus();
  await Promise.all(Object.values(streams).map((stream) => new Promise((resolve) => stream.end(resolve))));
  console.log(JSON.stringify({ output_dir: outputDir, ...stats }, null, 2));
}

process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("SIGTERM", () => void shutdown("SIGTERM"));

writeJsonl(streams.events, {
  type: "collector_started",
  started_at: startedAt.toISOString(),
  duration_minutes: durationMinutes,
  commitment,
  programs
});
connect();
statusTimer = setInterval(writeStatus, 10000);
stopTimer = setTimeout(async () => {
  await shutdown("duration_complete");
}, durationMinutes * 60 * 1000);

console.log("Collecting Pump.fun and PumpSwap transactions for " + durationMinutes + " minutes.");
