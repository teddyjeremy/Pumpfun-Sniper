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
  launches: fs.createWriteStream(path.join(outputDir, "launches.jsonl"), { flags: "a" }),
  accountUpdates: fs.createWriteStream(path.join(outputDir, "account_updates.jsonl"), { flags: "a" })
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
  actionable_notifications_received: 0,
  non_actionable_notifications_skipped: 0,
  queue_overflow_dropped: 0,
  slot_notifications_received: 0,
  max_queue_depth: 0,
  unique_signatures: 0,
  transactions_fetched: 0,
  transactions_unavailable: 0,
  launches_detected: 0,
  account_subscriptions_requested: 0,
  account_subscriptions_acknowledged: 0,
  account_updates_received: 0,
  account_subscription_errors: 0,
  account_tracking_limit_reached: 0,
  failed_transactions: 0,
  rpc_errors: 0,
  last_notification_at: null,
  ended_at: null
};

const httpUrl = "https://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
const wsUrl = "wss://mainnet.helius-rpc.com/?api-key=" + encodeURIComponent(apiKey);
let rpcId = 1;
let stopping = false;
let acceptingNotifications = true;
let collectionDeadline = null;
let tailDeadline = null;
let socket = null;
let reconnectTimer = null;
let stopTimer = null;
let statusTimer = null;
let queueRunning = 0;
// Preserve every raw log notification, but only fetch transactions whose logs
// identify launches, trades, migrations, or liquidity operations.
const queues = { launch: [], trade: [] };
let queuedCount = 0;
const maxQueueDepth = 5000;
const signatures = new Map();
const trackedAccounts = new Set();
const maxWorkers = 8;
const maxTrackedAccounts = 900;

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

function allAccountKeys(tx) {
  const staticKeys = accountKeys(tx);
  const loaded = tx?.meta?.loadedAddresses ?? {};
  return [
    ...staticKeys,
    ...(loaded.writable ?? []),
    ...(loaded.readonly ?? [])
  ];
}

function resolveAccountIndex(index, keys) {
  return Number.isInteger(index) ? keys[index] ?? null : (typeof index === "string" ? index : null);
}

function instructions(tx) {
  const outer = tx?.transaction?.message?.instructions ?? [];
  const innerGroups = tx?.meta?.innerInstructions ?? [];
  const keys = allAccountKeys(tx);
  const all = [
    ...outer.map((ix, index) => ({ ...ix, outer: true, instruction_index: index })),
    ...innerGroups.flatMap((group) => (group.instructions ?? []).map((ix, innerIndex) => ({
      ...ix, outer: false, parent_index: group.index, inner_index: innerIndex
    })))
  ];
  return all.map((ix) => {
    const programId = ix.programId ?? resolveAccountIndex(ix.programIdIndex, keys);
    return {
      outer: ix.outer,
      instruction_index: ix.instruction_index ?? null,
      inner_index: ix.inner_index ?? null,
      parent_index: ix.parent_index ?? null,
      program_id: programId,
      program_id_index: ix.programIdIndex ?? null,
      accounts: Array.isArray(ix.accounts)
        ? ix.accounts.map((account) => resolveAccountIndex(account, keys))
        : null,
      account_indices: Array.isArray(ix.accounts) ? ix.accounts : null,
      data: ix.data ?? null,
      parsed: ix.parsed ?? null,
      stack_height: ix.stackHeight ?? null
    };
  });
}

function extractCreateAccounts(tx, labels) {
  if (!labels.includes("create")) return null;
  const pumpCreate = instructions(tx).find((ix) =>
    ix.outer && ix.program_id === programs.pumpfun && Array.isArray(ix.accounts) && ix.accounts[0]
  );
  if (!pumpCreate) return null;
  // Current Pump.fun create/create_v2 IDL: mint, mint_authority,
  // bonding_curve, associated_bonding_curve are accounts 0..3.
  return {
    mint: pumpCreate.accounts[0] ?? null,
    bonding_curve: pumpCreate.accounts[2] ?? null,
    associated_bonding_curve: pumpCreate.accounts[3] ?? null,
    instruction_accounts: pumpCreate.accounts
  };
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

function enqueueSignature(signature, programName, notification, labels) {
  const existing = signatures.get(signature);
  if (existing) {
    if (!existing.programs.includes(programName)) existing.programs.push(programName);
    return;
  }
  const isLaunch = labels.includes("create");
  const isTrade = labels.some((label) => ["buy", "sell", "migration", "pool_create", "liquidity_deposit", "liquidity_withdraw"].includes(label));
  if (!isLaunch && !isTrade) {
    stats.non_actionable_notifications_skipped += 1;
    return;
  }
  const item = {
    signature,
    programs: [programName],
    slot: notification?.context?.slot ?? null,
    received_at: now(),
    classification_from_notification: labels
  };
  signatures.set(signature, item);
  stats.unique_signatures += 1;
  if (queuedCount >= maxQueueDepth) {
    stats.queue_overflow_dropped += 1;
    writeJsonl(streams.events, { type: "transaction_queue_overflow", signature, priority: isLaunch ? "launch" : "trade", slot: item.slot, received_at: item.received_at, queue_limit: maxQueueDepth });
    return;
  }
  (isLaunch ? queues.launch : queues.trade).push(item);
  queuedCount += 1;
  stats.max_queue_depth = Math.max(stats.max_queue_depth, queuedCount);
  pumpQueue();
}

function dequeueNext() {
  const item = queues.launch.shift() ?? queues.trade.shift() ?? null;
  if (item) queuedCount -= 1;
  return item;
}

async function fetchTransaction(item) {
  let transaction = null;
  let lastError = null;
  for (let attempt = 0; attempt < 8; attempt += 1) {
    try {
      transaction = await rpc("getTransaction", [
        item.signature,
        { commitment: transactionCommitment, encoding: "json", maxSupportedTransactionVersion: 1 }
      ]);
      if (transaction) break;
    } catch (error) {
      lastError = error;
      stats.rpc_errors += 1;
    }
    if (attempt < 7) {\n      const delayMs = Math.min(500 * (2 ** attempt), 8000);\n      await new Promise((resolve) => setTimeout(resolve, delayMs));\n    }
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
      error: lastError?.message ?? "getTransaction returned null after 8 attempts (approximately 31.5 seconds of retry delays)"
    });
    return;
  }

  stats.transactions_fetched += 1;
  if (transaction.meta?.err) stats.failed_transactions += 1;
  const logs = transaction.meta?.logMessages ?? [];
  const labels = classify(logs);
  const meta = transaction.meta ?? {};
  const keys = accountKeys(transaction);
  const fullKeys = allAccountKeys(transaction);
  const createAccounts = extractCreateAccounts(transaction, labels);
  const createdMint = createAccounts?.mint ?? null;
  const record = {
    type: "transaction",
    observed_in_completion_tail: new Date(item.received_at).getTime() > collectionDeadline.getTime(),
    signature: item.signature,
    programs: item.programs,
    slot: transaction.slot ?? item.slot,
    block_time: transaction.blockTime ?? null,
    notification_received_at: item.received_at,
    fetched_at: now(),
    commitment: transactionCommitment,
    classification: labels,
    created_mint: createdMint,
    account_keys_full: fullKeys,
    transaction: transaction.transaction,
    raw_rpc_result: transaction,
    facts: {
      account_keys: keys,
      account_keys_full: fullKeys,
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
    observed_in_completion_tail: new Date(item.received_at).getTime() > collectionDeadline.getTime(),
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
    if (createAccounts) {
      for (const address of [createAccounts.mint, createAccounts.bonding_curve, createAccounts.associated_bonding_curve]) {
        if (address) trackAccount(address, item.signature);
      }
    }
    writeJsonl(streams.launches, {
      signature: item.signature,
      mint: createdMint,
      bonding_curve: createAccounts?.bonding_curve ?? null,
      associated_bonding_curve: createAccounts?.associated_bonding_curve ?? null,
      create_instruction_accounts: createAccounts?.instruction_accounts ?? null,
      eligible_for_session_cohort: new Date(item.received_at).getTime() <= collectionDeadline.getTime(),
      observed_in_completion_tail: new Date(item.received_at).getTime() > collectionDeadline.getTime(),
      slot: record.slot,
      block_time: record.block_time,
      notification_received_at: item.received_at,
      fetched_at: record.fetched_at,
      programs: item.programs,
      account_keys: keys,
      account_keys_full: fullKeys,
      pre_token_balances: meta.preTokenBalances ?? [],
      post_token_balances: meta.postTokenBalances ?? [],
      log_messages: logs
    });
  }
}

function pumpQueue() {
  while (queueRunning < maxWorkers && queuedCount > 0) {
    const item = dequeueNext();
    if (!item) break;
    queueRunning += 1;
    fetchTransaction(item)
      .catch((error) => {
        stats.rpc_errors += 1;
        writeJsonl(streams.events, { type: "transaction_fetch_error", signature: item.signature, recorded_at: now(), error: error.message });
      })
      .finally(() => {
        queueRunning -= 1;
        pumpQueue();
      });
  }
}

function trackAccount(pubkey, sourceSignature) {
  if (!pubkey || trackedAccounts.has(pubkey) || stopping || !acceptingNotifications) return;
  if (trackedAccounts.size >= maxTrackedAccounts) {
    stats.account_tracking_limit_reached += 1;
    writeJsonl(streams.events, { type: "account_tracking_limit_reached", account: pubkey, source_signature: sourceSignature, at: now(), max_tracked_accounts: maxTrackedAccounts });
    return;
  }
  trackedAccounts.add(pubkey);
  writeJsonl(streams.events, {
    type: "account_tracking_requested", account: pubkey,
    source_signature: sourceSignature, at: now(),
    tracked_account_count: trackedAccounts.size
  });
  if (socket?.readyState === WebSocket.OPEN) {
    const id = activeSocketRequestId++;
    activeAccountRequests.set(id, pubkey);
    socket.send(JSON.stringify({
      jsonrpc: "2.0", id, method: "accountSubscribe",
      params: [pubkey, { encoding: "base64", commitment }]
    }));
    stats.account_subscriptions_requested += 1;
  }
}

let activeSocketRequestId = 1000000;
const activeAccountRequests = new Map();

function connect() {
  if (stopping) return;
  stats.websocket_connections += 1;
  const currentSocket = new WebSocket(wsUrl);
  socket = currentSocket;
  let requestId = 1;
  const pending = new Map();
  const pendingAccounts = new Map();
  const subscriptionPrograms = new Map();
  const subscriptionAccounts = new Map();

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
    const slotRequestId = requestId++;
    pending.set(slotRequestId, "slot_clock");
    currentSocket.send(JSON.stringify({ jsonrpc: "2.0", id: slotRequestId, method: "slotSubscribe", params: [] }));
    for (const pubkey of trackedAccounts) {
      const id = requestId++;
      pendingAccounts.set(id, pubkey);
      stats.account_subscriptions_requested += 1;
      currentSocket.send(JSON.stringify({ jsonrpc: "2.0", id, method: "accountSubscribe", params: [pubkey, { encoding: "base64", commitment }] }));
    }
    writeJsonl(streams.events, {
      type: "websocket_connected",
      connected_at: now(),
      connection_number: stats.websocket_connections,
      commitment
    });
  });

  currentSocket.addEventListener("message", (event) => {
    if (!acceptingNotifications) return;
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
        type: "subscription_ack", program: programName, received_at: now(),
        subscription_id: message.result ?? null, error: message.error ?? null
      });
      return;
    }
    if (message.id && (pendingAccounts.has(message.id) || activeAccountRequests.has(message.id))) {
      const pubkey = pendingAccounts.get(message.id) ?? activeAccountRequests.get(message.id);
      pendingAccounts.delete(message.id);
      activeAccountRequests.delete(message.id);
      if (message.result != null) {
        subscriptionAccounts.set(message.result, pubkey);
        stats.account_subscriptions_acknowledged += 1;
      } else {
        stats.account_subscription_errors += 1;
      }
      writeJsonl(streams.events, {
        type: "account_subscription_ack", account: pubkey, received_at: now(),
        subscription_id: message.result ?? null, error: message.error ?? null
      });
      return;
    }
    if (message.method === "slotNotification") {
      stats.slot_notifications_received += 1;
      const result = message.params?.result ?? {};
      writeJsonl(streams.events, {
        type: "slot_notification",
        slot: result.slot ?? null,
        parent: result.parent ?? null,
        root: result.root ?? null,
        received_at: now()
      });
      return;
    }
    if (message.method === "accountNotification") {
      const pubkey = subscriptionAccounts.get(message.params?.subscription) ?? null;
      const result = message.params?.result;
      if (pubkey && result) {
        stats.account_updates_received += 1;
        writeJsonl(streams.accountUpdates, {
          account: pubkey, slot: result.context?.slot ?? null,
          received_at: now(), value: result.value ?? null
        });
      }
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
    const notificationLabels = classify(value.logs ?? []);
    if (notificationLabels.some((label) => ["create", "buy", "sell", "migration", "pool_create", "liquidity_deposit", "liquidity_withdraw"].includes(label))) {
      stats.actionable_notifications_received += 1;
    }
    enqueueSignature(signature, programName, result, notificationLabels);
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
    collection_deadline_at: collectionDeadline?.toISOString() ?? null,
    tail_deadline_at: tailDeadline?.toISOString() ?? null,
    phase: stopping ? "draining_or_finalizing" : (Date.now() >= collectionDeadline?.getTime() ? "completion_tail" : "collecting"),
    queued_transactions: queuedCount,
    queued_launches: queues.launch.length,
    queued_trades: queues.trade.length,
    tracked_accounts: trackedAccounts.size,
    active_workers: queueRunning
  };
  fs.writeFileSync(path.join(outputDir, "collector_status.json"), JSON.stringify(snapshot, null, 2));
}

async function shutdown(reason) {
  if (stopping) return;
  stopping = true;
  acceptingNotifications = false;
  clearTimeout(stopTimer);
  clearTimeout(reconnectTimer);
  clearInterval(statusTimer);
  writeJsonl(streams.events, {
    type: "collector_stopping",
    reason,
    at: now(),
    queued_at_shutdown: queuedCount,
    active_workers_at_shutdown: queueRunning
  });
  try { socket?.close(); } catch {}

  // Do not abandon signatures already observed. RPC retries continue during drain.
  let lastProgressAt = Date.now();
  while (queuedCount > 0 || queueRunning > 0) {
    await new Promise((resolve) => setTimeout(resolve, 1000));
    if (Date.now() - lastProgressAt >= 15000) {
      console.log(JSON.stringify({
        phase: "draining",
        queued_transactions: queuedCount,
        queued_launches: queues.launch.length,
        queued_trades: queues.trade.length,
        active_workers: queueRunning,
        transactions_fetched: stats.transactions_fetched,
        transactions_unavailable: stats.transactions_unavailable,
        rpc_errors: stats.rpc_errors
      }));
      lastProgressAt = Date.now();
      writeStatus();
    }
  }

  writeJsonl(streams.events, {
    type: "collector_drain_complete",
    at: now(),
    transactions_fetched: stats.transactions_fetched,
    transactions_unavailable: stats.transactions_unavailable,
    rpc_errors: stats.rpc_errors
  });
  stats.ended_at = now();
  stats.stop_reason = reason;
  stats.collection_deadline_at = collectionDeadline?.toISOString() ?? null;
  stats.tail_deadline_at = tailDeadline?.toISOString() ?? null;
  stats.final_queue_depth = queuedCount;
  stats.final_active_workers = queueRunning;
  writeStatus();
  await Promise.all(Object.values(streams).map((stream) => new Promise((resolve, reject) => {
    stream.end((error) => error ? reject(error) : resolve());
  })));
  console.log(JSON.stringify({ output_dir: outputDir, ...stats }, null, 2));
}

process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("SIGTERM", () => void shutdown("SIGTERM"));

collectionDeadline = new Date(startedAt.getTime() + durationMinutes * 60 * 1000);
tailDeadline = new Date(collectionDeadline.getTime() + 10000);

writeJsonl(streams.events, {
  type: "collector_started",
  started_at: startedAt.toISOString(),
  duration_minutes: durationMinutes,
  collection_deadline_at: collectionDeadline.toISOString(),
  post_deadline_observation_tail_seconds: 10,
  commitment,
  programs
});
connect();
statusTimer = setInterval(() => {
  writeStatus();
  console.log(JSON.stringify({
    phase: "collecting",
    elapsed_seconds: Math.round((Date.now() - startedAt.getTime()) / 1000),
    notifications_received: stats.notifications_received,
    actionable_notifications_received: stats.actionable_notifications_received,
    non_actionable_notifications_skipped: stats.non_actionable_notifications_skipped,
    queue_overflow_dropped: stats.queue_overflow_dropped,
    slot_notifications_received: stats.slot_notifications_received,
    unique_signatures: stats.unique_signatures,
    transactions_fetched: stats.transactions_fetched,
    account_updates_received: stats.account_updates_received,
    account_subscriptions_acknowledged: stats.account_subscriptions_acknowledged,
    tracked_accounts: trackedAccounts.size,
    queued_transactions: queuedCount,
    queued_launches: queues.launch.length,
    queued_trades: queues.trade.length,
    active_workers: queueRunning,
    reconnects: stats.reconnects
  }));
}, 15000);

stopTimer = setTimeout(() => {
  writeJsonl(streams.events, {
    type: "collection_deadline_reached",
    at: now(),
    message: "The eligible launch cohort is closed. Raw program notifications continue for 10 seconds to complete observation for launches admitted before the deadline."
  });
  console.log("Collection deadline reached; closing the eligible launch cohort and retaining a 10-second raw-data tail. Tail-period launches are marked ineligible.");
  // Program-level subscriptions still record all program notifications in this short
  // tail. Account subscriptions already created for tracked launches also remain active.
  setTimeout(() => {
    acceptingNotifications = false;
    void shutdown("duration_complete_with_10s_tail");
  }, 10000);
}, durationMinutes * 60 * 1000);

console.log("Collecting Pump.fun and PumpSwap transactions for " + durationMinutes + " minutes, followed by a 10-second completion tail.");
