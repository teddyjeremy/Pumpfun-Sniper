import fs from "node:fs";
import path from "node:path";
import { creatorUpdateObservation } from "./creator-updates.mjs";
import { transactionMetadata } from "./transaction-metadata.mjs";
import { scheduleLaunchDecision } from "./launch-decision-timer.mjs";
import { launchCaptureDeadline, sessionTailDeadline, withinLaunchCaptureWindow } from "./capture-window.mjs";

import { parseApiKeys, rotateApiKeyIndex } from "./api-key-rotation.mjs";
import { captureAccountStateSnapshot } from "./account-state-snapshot.mjs";
import { captureTokenHolderSnapshot } from "./token-holder-inventory.mjs";
import { captureDasTokenAccountInventory } from "./das-token-account-inventory.mjs";
import { createMarketWindowTracker, createCurveReserveSnapshot } from "./market-window-metrics.mjs";
import { createAccountUpdateSubscriptionManager } from "./account-update-subscriptions.mjs";
import { capturePumpSdkQuote } from "./sdk-quote-capture.mjs";
import { createPythSolUsdPoller } from "./pyth-sol-usd.mjs";
import { createStreamGapTracker } from "./stream-gap-tracker.mjs";
import { holderTransferEvents } from "./holder-transfer-events.mjs";

const apiKeys = parseApiKeys([
  process.env.HELIUS_API_KEY,
  process.env.HELIUS_API_KEY_2,
  process.env.HELIUS_API_KEY_3,
  process.env.HELIUS_API_KEYS
]);
if (apiKeys.length === 0) {
  console.error("Missing Helius API keys. Configure HELIUS_API_KEY (and optionally HELIUS_API_KEY_2 / HELIUS_API_KEY_3).");
  process.exit(1);
}
let activeApiKeyIndex = 0;

const durationMinutes = Math.min(180, Math.max(1, Number.parseInt(process.env.COLLECTION_MINUTES ?? "30", 10) || 30));
const rawTradeEventCaptureSeconds = Number.parseInt(process.env.TRADE_EVENT_CAPTURE_SECONDS ?? "10", 10);
const tradeEventCaptureSeconds = Number.isFinite(rawTradeEventCaptureSeconds)
  ? (rawTradeEventCaptureSeconds === 0 ? 0 : Math.max(10, Math.min(1800, rawTradeEventCaptureSeconds)))
  : 10;
const tradeEventCaptureMs = tradeEventCaptureSeconds === 0
  ? Number.POSITIVE_INFINITY
  : tradeEventCaptureSeconds * 1000;
const programs = { pumpfun: "6EF8rrecthR5Dkzon8Nwu78hRvfCKubJ14M5uBEwF6P", pumpswap: "pAMMBay6oceH9fJKBRHGP5D4bD4sWpmSwMn52FMfXEA" };
const programIds = new Set(Object.values(programs));
const parsedStreamFilter = {
  programs: [programs.pumpfun, programs.pumpswap],
  instructionNames: ["create", "create_v2", "buy", "buy_exact_sol_in", "buy_exact_quote_in_v2", "buy_exact_quote_in_v3", "buy_v2", "buy_v3", "multi_hop_curve_swap", "sell", "sell_v2", "sell_v3", "migrate", "migrate_v2", "set_creator", "set_metaplex_creator", "admin_set_creator", "migrate_bonding_curve_creator", "create_pool", "deposit", "withdraw"],
  includeFailed: false,
  includeCpi: true
};
const collectionFilter = JSON.parse(fs.readFileSync(path.resolve("strategy/collection-filter-v0.2.json"), "utf8"));
const launchStates = new Map();
const recordMarketWindow = createMarketWindowTracker();
const filterStats = { launches_evaluated: 0, launches_passed: 0, launches_rejected: 0, mayhem_launches_excluded: 0, mayhem_trade_events_skipped: 0, mayhem_unknown_events_skipped: 0, detailed_transactions_retained: 0, detailed_transactions_skipped_after_decision: 0 };
let accountUpdateManager = null;
const pendingHolderSnapshotTasks = new Set();
function trackHolderSnapshotTask(task) {
  pendingHolderSnapshotTasks.add(task);
  void task.then(
    () => pendingHolderSnapshotTasks.delete(task),
    () => pendingHolderSnapshotTasks.delete(task)
  );
  return task;
}
function evaluateLaunch(state) {
  if (state.decided) return;
  state.decided = true;
  if (state.decisionTimer) {
    clearTimeout(state.decisionTimer);
    state.decisionTimer = null;
  }
  const rule = collectionFilter.entry_signal;
  state.passed = state.buyTransactions >= rule.successful_buy_transactions_min && state.buyers.size >= rule.distinct_buyers_min && state.sellTransactions <= rule.successful_sell_transactions_max;
  filterStats.launches_evaluated++;
  if (state.passed) filterStats.launches_passed++; else filterStats.launches_rejected++;
  stats.launches_evaluated = filterStats.launches_evaluated;
  stats.launches_passed = filterStats.launches_passed;
  stats.launches_rejected = filterStats.launches_rejected;
  state.decisionAt = now();
  state.decisionSlot = Number.isInteger(lastDeliveredSlot) ? lastDeliveredSlot : null;
  writeJsonl(streams.events, {
    type: "launch_filter_decision",
    mint: state.mint,
    launch_signature: state.launchSignature,
    launch_slot: state.launchSlot,
    launch_notification_received_at: new Date(state.startedAt).toISOString(),
    decision_at: state.decisionAt,
    decision_slot: state.decisionSlot,
    decision_slot_basis: "last_delivered_parsed_stream_slot_at_local_decision_boundary",
    stream_coverage_status: "unknown",
    stream_coverage_reason: "last_delivered_slot_is_not_a_provider_watermark_and_gap_free_delivery_is_not_proven",
    stream_reconnect_count_at_decision: stats.reconnects,
    account_stream_reconnect_count_at_decision: stats.account_socket_reconnects,
    decision_elapsed_ms: rule.decision_time_ms,
    successful_buy_transactions_2s: state.buyTransactions,
    distinct_buyers_2s: state.buyers.size,
    successful_sell_transactions_2s: state.sellTransactions,
    passed: state.passed,
    filter_version: collectionFilter.strategy_id
  });
  if (state.passed) {
    const reconciliationRequestedAt = state.decisionAt;
    const reconciliationTask = captureTokenHolderSnapshot({
      mint: state.mint,
      launchSlot: state.launchSlot,
      launchSignature: state.launchSignature,
      requestedAt: reconciliationRequestedAt,
      minimumContextSlot: state.decisionSlot,
      snapshotKind: "post_decision_reconciliation",
      apiKeys
    }).then(async snapshot => {
      writeJsonl(streams.holderReconciliationSnapshots, {
        ...snapshot,
        capture_basis: "post_first_stage_decision_independent_reconciliation",
        decision_at: state.decisionAt,
        decision_slot: state.decisionSlot,
        reconciliation_note: "Snapshot is a later RPC state anchor; it is not treated as the exact decision-time state. Replay must cover through its returned RPC context slot."
      });
      const das = await captureDasTokenAccountInventory({ mint: state.mint, apiKeys });
      const { accounts: dasAccounts = [], ...dasAudit } = das;
      writeJsonl(streams.holderDasInventoryAudits, {
        ...dasAudit, launch_signature: state.launchSignature,
        decision_at: state.decisionAt, decision_slot: state.decisionSlot,
        rpc_context_slot: snapshot.rpc_context_slot ?? null,
        rpc_snapshot_status: snapshot.status ?? "unknown",
        comparison_note: "DAS last_indexed_slot is an indexing watermark, not assumed equal to the RPC snapshot bank."
      });
      for (const account of dasAccounts) writeJsonl(streams.holderDasInventoryAccounts, {
        ...account, launch_signature: state.launchSignature,
        decision_at: state.decisionAt, decision_slot: state.decisionSlot,
        last_indexed_slot: das.last_indexed_slot,
        source: "helius_das_getTokenAccounts"
      });
    }).catch(error => writeJsonl(streams.holderReconciliationSnapshots, {
      schema_version: "pumpfun-token-holder-inventory-v1",
      snapshot_kind: "post_decision_reconciliation",
      mint: state.mint,
      launch_slot: state.launchSlot,
      launch_signature: state.launchSignature,
      requested_at: reconciliationRequestedAt,
      observed_at: now(),
      decision_at: state.decisionAt,
      decision_slot: state.decisionSlot,
      status: "unknown",
      enumeration_completeness: "unknown",
      reason_codes: ["post_decision_holder_snapshot_unhandled_error"],
      error: String(error?.message ?? error).slice(0, 240)
    }));
    trackHolderSnapshotTask(reconciliationTask);
    for (const [account, role] of [
      [state.mint, "mint"],
      [state.bondingCurve, "bonding_curve"],
      [state.associatedBondingCurve, "associated_bonding_curve"],
      [state.metadataAccount, "metaplex_metadata"]
    ]) {
      if (account) accountUpdateManager?.trackAccount({
        account, mint: state.mint, role,
        sourceSignature: state.launchSignature, sourceSlot: state.launchSlot
      });
    }
  }
}
const startedAt = new Date();
const sessionId = startedAt.toISOString().replaceAll(":", "-").replaceAll(".", "-");
const outputDir = path.resolve("data", sessionId);
fs.mkdirSync(outputDir, { recursive: true });

const streams = {
  events: fs.createWriteStream(path.join(outputDir, "events.jsonl"), { flags: "a" }),
  transactions: fs.createWriteStream(path.join(outputDir, "raw_transactions.jsonl"), { flags: "a" }),
  launches: fs.createWriteStream(path.join(outputDir, "launches.jsonl"), { flags: "a" }),
  tradeEvents: fs.createWriteStream(path.join(outputDir, "trade_events.jsonl"), { flags: "a" }),
  accountSnapshots: fs.createWriteStream(path.join(outputDir, "account_snapshots.jsonl"), { flags: "a" }),
  holderSnapshots: fs.createWriteStream(path.join(outputDir, "holder_snapshots.jsonl"), { flags: "a" }),
  holderReconciliationSnapshots: fs.createWriteStream(path.join(outputDir, "holder_reconciliation_snapshots.jsonl"), { flags: "a" }),
  holderDasInventoryAudits: fs.createWriteStream(path.join(outputDir, "holder_das_inventory_audits.jsonl"), { flags: "a" }),
  holderDasInventoryAccounts: fs.createWriteStream(path.join(outputDir, "holder_das_inventory_accounts.jsonl"), { flags: "a" }),
  poolEvents: fs.createWriteStream(path.join(outputDir, "pool_events.jsonl"), { flags: "a" }),
  marketMetrics: fs.createWriteStream(path.join(outputDir, "market_window_metrics.jsonl"), { flags: "a" }),
  marketSnapshots: fs.createWriteStream(path.join(outputDir, "market_snapshots.jsonl"), { flags: "a" }),
  accountUpdates: fs.createWriteStream(path.join(outputDir, "account_updates.jsonl"), { flags: "a" }),
  sdkQuotes: fs.createWriteStream(path.join(outputDir, "sdk_quote_observations.jsonl"), { flags: "a" }),
  solUsd: fs.createWriteStream(path.join(outputDir, "sol_usd_observations.jsonl"), { flags: "a" }),
  holderTransfers: fs.createWriteStream(path.join(outputDir, "holder_transfer_events.jsonl"), { flags: "a" })
};
const streamGapTracker = createStreamGapTracker({
  writeEvent: row => writeJsonl(streams.events, row),
  now
});
const pythSolUsdPoller = createPythSolUsdPoller({
  feedId: process.env.PYTH_SOL_USD_FEED_ID,
  apiKey: process.env.PYTH_API_KEY,
  writeObservation: row => writeJsonl(streams.solUsd, row),
  intervalMs: 1000
});
pythSolUsdPoller.start();
const stats = {
  session_id: sessionId,
  collector_mode: "helius_parsed_stream",
  started_at: startedAt.toISOString(),
  planned_duration_minutes: durationMinutes,
  endpoint: "wss://beta.helius-rpc.com",
  helius_api_key_count: apiKeys.length,
  commitment: "confirmed",
  details: "full",
  websocket_connections: 0,
  reconnects: 0,
  notifications_received: 0,
  helius_delivered_events: 0,
  estimated_helius_credits: 0,
  unique_signatures: 0,
  duplicate_notifications: 0,
  launches_detected: 0,
  trade_events_retained: 0,
  trade_events_outside_launch_window: 0,
  trade_events_skipped_outside_capture_window: 0,
  trade_event_capture_seconds: tradeEventCaptureSeconds,
  successful_transactions: 0,
  failed_transactions: 0,
  failure_by_error: {},
  failure_by_instruction: {},
  ...filterStats,
  subscription_errors: 0,
  account_subscriptions_tracked: 0,
  account_subscriptions_requested: 0,
  account_subscriptions_acknowledged: 0,
  account_subscriptions_active: 0,
  account_subscription_errors: 0,
  account_updates_received: 0,
  account_socket_connections: 0,
  account_socket_reconnects: 0,
  account_socket_errors: 0,
  account_update_rows_written: 0,
  last_notification_at: null,
  last_subscription_ack_at: null,
  last_disconnect: null,
  ended_at: null
};

const wsEndpoint = "wss://beta.helius-rpc.com/?api-key=";
const seenSignatures = new Set();
let socket = null;
let accountSocket = null;
let accountReconnectTimer = null;
let accountReconnectAttempt = 0;
let accountApiKeyIndex = apiKeys.length > 1 ? 1 : 0;
let reconnectTimer = null;
let stopTimer = null;
let tailTimer = null;
let statusTimer = null;
let stopping = false;
let acceptingNotifications = true;
let collectionDeadline = new Date(startedAt.getTime() + durationMinutes * 60000);
let tailDeadline = new Date(sessionTailDeadline(collectionDeadline.getTime(), 0));
let latestLaunchCaptureDeadlineMs = 0;
let reconnectAttempt = 0;
let nextRequestId = 1;
let subscriptionId = null;
let watchdogTimer = null;
let ackTimer = null;
let lastNotificationMs = Date.now();
let lastDeliveredSlot = null;
let lastNotificationSlot = null;
accountUpdateManager = createAccountUpdateSubscriptionManager({
  send: payload => {
    if (!accountSocket || accountSocket.readyState !== WebSocket.OPEN) {
      throw new Error("Account WebSocket is not open for accountSubscribe");
    }
    accountSocket.send(JSON.stringify(payload));
  },
  writeAccountUpdate: row => writeJsonl(streams.accountUpdates, row),
  writeEvent: row => writeJsonl(streams.events, row),
  now,
  stats
});
const STALL_TIMEOUT_MS = 25000;
const SUBSCRIPTION_ACK_TIMEOUT_MS = 15000;
const STABLE_CONNECTION_MS = 60000;

function now() { return new Date().toISOString(); }
function extendTailForLaunch(state) {
  const captureDeadline = launchCaptureDeadline(state, collectionDeadline.getTime(), tradeEventCaptureMs);
  if (captureDeadline === null || captureDeadline <= Date.now() || captureDeadline <= latestLaunchCaptureDeadlineMs) return;
  latestLaunchCaptureDeadlineMs = captureDeadline;
  tailDeadline = new Date(sessionTailDeadline(collectionDeadline.getTime(), latestLaunchCaptureDeadlineMs));
  if (tailTimer && Date.now() >= collectionDeadline.getTime()) {
    clearTimeout(tailTimer);
    tailTimer = setTimeout(() => {
      acceptingNotifications = false;
      void shutdown("duration_complete_with_capture_tail");
    }, Math.max(0, tailDeadline.getTime() - Date.now()));
  }
}
function writeJsonl(stream, value) { stream.write(JSON.stringify(value) + "\n"); }
function normalized(value) { return String(value ?? "").toLowerCase().replaceAll("_", "").replaceAll("-", ""); }
function parseMayhemFlag(value) {
  if (value === true || value === 1 || value === "1" || String(value).toLowerCase() === "true") return true;
  if (value === false || value === 0 || value === "0" || String(value).toLowerCase() === "false") return false;
  return null;
}

function instructionAccounts(ix) {
  const decoded = ix?.decoded?.accounts;
  if (Array.isArray(decoded)) {
    return decoded.map((account, index) => ({
      name: account?.name ?? null,
      pubkey: account?.pubkey ?? null,
      index
    }));
  }
  return (ix?.rawAccounts ?? []).map((pubkey, index) => ({ name: null, pubkey, index }));
}

function extractLaunch(instructions) {
  const create = instructions.find((ix) =>
    ix?.programId === programs.pumpfun &&
    ["create", "createv2"].includes(normalized(ix?.instructionName))
  );
  if (!create) return null;
  const accounts = instructionAccounts(create);
  const find = (role) => accounts.find((account) => normalized(account.name) === role)?.pubkey ?? null;
  const mint = find("mint") ?? accounts.find((account) => account.index === 0)?.pubkey ?? null;
  const bondingCurve = find("bondingcurve") ?? accounts.find((account) => account.index === 2)?.pubkey ?? null;
  const associatedBondingCurve = find("associatedbondingcurve") ?? accounts.find((account) => account.index === 3)?.pubkey ?? null;
  return {
    mint,
    bonding_curve: bondingCurve,
    associated_bonding_curve: associatedBondingCurve,
    metadata_account: find("metadata"),
    creator: create?.decoded?.args?.creator ?? create?.decoded?.args?.coinCreator ?? null,
    creator_arg: create?.decoded?.args?.creator ?? create?.decoded?.args?.coinCreator ?? null,
    creator_arg_field: Object.prototype.hasOwnProperty.call(create?.decoded?.args ?? {}, "creator") ? "creator" : (Object.prototype.hasOwnProperty.call(create?.decoded?.args ?? {}, "coinCreator") ? "coinCreator" : null),
    create_payer: find("user"),
    is_mayhem_mode: parseMayhemFlag(create?.decoded?.args?.is_mayhem_mode),
    create_user: find("user"),
    create_instruction_name: create.instructionName ?? null,
    create_instruction_accounts: accounts
  };
}

function classify(instructions) {
  const labels = new Set();
  for (const ix of instructions) {
    const name = normalized(ix?.instructionName);
    const programId = ix?.programId;
    if (programId === programs.pumpfun) {
      if (name === "create" || name === "createv2") labels.add("create");
      else if (name.includes("buy")) labels.add("buy");
      else if (name.includes("sell")) labels.add("sell");
      else if (name.includes("migrate")) labels.add("migration");
    }
    if (programId === programs.pumpswap) {
      if (name.includes("createpool")) labels.add("pool_create");
      else if (name.includes("buy")) labels.add("buy");
      else if (name.includes("sell")) labels.add("sell");
      else if (name.includes("deposit")) labels.add("liquidity_deposit");
      else if (name.includes("withdraw")) labels.add("liquidity_withdraw");
    }
  }
  return [...labels];
}

function recordNotification(message) {
  const result = message?.params?.result;
  const value = result?.value;
  const tx = value?.transaction;
  if (!tx?.signature) {
    writeJsonl(streams.events, { type: "malformed_parsed_notification", received_at: now(), message });
    return;
  }
  const receivedAt = now();
  const notificationSlot = tx.slot ?? result.context?.slot ?? null;
  if (Number.isInteger(notificationSlot)) {
    lastNotificationSlot = notificationSlot;
    streamGapTracker.onNotification({ slot: notificationSlot, signature: tx.signature });
    lastDeliveredSlot = Math.max(lastDeliveredSlot ?? 0, notificationSlot);
  }
  stats.notifications_received += 1;
  stats.last_notification_at = receivedAt;
  lastNotificationMs = Date.now();
  if (seenSignatures.has(tx.signature)) {
    stats.duplicate_notifications += 1;
    writeJsonl(streams.events, { type: "duplicate_parsed_notification", signature: tx.signature, received_at: receivedAt });
    return;
  }
  seenSignatures.add(tx.signature);
  stats.unique_signatures += 1;

  const instructions = value.instructions ?? [];
  const labels = classify(instructions);
  const launch = extractLaunch(instructions);
  const accountKeys = tx.accountKeys ?? value.accountKeys ?? tx.message?.accountKeys ?? [];
  const slot = tx.slot ?? result.context?.slot ?? null;
  const txMetadata = transactionMetadata(value, tx, accountKeys);
  if (slot !== null && slot !== undefined && Number.isFinite(Number(slot))) {
    lastDeliveredSlot = Math.max(lastDeliveredSlot ?? 0, Number(slot));
  }
  // Parsed Streams uses status="ok" for landed successes and status="error" plus
  // a structured error object for landed failures. Keep both: failed bot attempts
  // are valuable evidence, but report their causes separately from collector errors.
  const status = value.transactionStatus ?? tx.status ?? null;
  const error = value.error ?? tx.error ?? null;
  const failed = String(status ?? "").toLowerCase() === "error" || String(status ?? "").toLowerCase() === "failed" || error != null;
  for (const ix of instructions) {
    if (ix?.programId !== programs.pumpfun) continue;
    const observation = creatorUpdateObservation(ix, {
      signature: tx.signature,
      slot,
      receivedAt,
      transactionStatus: failed ? "failed" : "successful"
    });
    if (observation) writeJsonl(streams.events, observation);
  }
  if (failed) {
    stats.failed_transactions += 1;
    const errorKey = tx.error == null ? "error_missing" : JSON.stringify(tx.error);
    stats.failure_by_error[errorKey] = (stats.failure_by_error[errorKey] ?? 0) + 1;
  } else {
    stats.successful_transactions += 1;
  }
  const matchedIndexes = Array.isArray(value.matchedIndexes) ? value.matchedIndexes : [];
  const matchedInstructions = matchedIndexes.length
    ? matchedIndexes.map((index) => instructions[index]).filter(Boolean)
    : instructions.filter((ix) => programIds.has(ix?.programId));
  if (failed) {
    for (const ix of matchedInstructions) {
      const key = [ix?.programName ?? ix?.programId ?? "unknown", ix?.instructionName ?? "undecoded"].join(":");
      stats.failure_by_instruction[key] = (stats.failure_by_instruction[key] ?? 0) + 1;
    }
  }

  // Parsed Streams supplies complete instruction context, decoded transfers and fee data,
  // but its current schema reports blockTime as null and omits RPC pre/post balance arrays.
  const record = {
    type: "transaction",
    source: "helius_parsed_stream",
    timestamp_semantics: "local_confirmed_notification_receipt; blockTime is null in the current Parsed Streams schema",
    signature: tx.signature,
    programs: [...new Set(instructions.map((ix) => ix.programId).filter((id) => programIds.has(id)))],
    slot,
    block_time: tx.blockTime ?? null,
    notification_received_at: receivedAt,
    fetched_at: receivedAt,
    observed_in_completion_tail: Date.parse(receivedAt) > collectionDeadline.getTime(),
    commitment: "confirmed",
    classification: labels,
    transaction_status: failed ? "failed" : "successful",
    failure_error: failed ? error : null,
    matched_instructions: matchedInstructions.map((ix) => ({
      program_id: ix?.programId ?? null,
      program_name: ix?.programName ?? null,
      instruction_name: ix?.instructionName ?? null,
      instruction_index: ix?.instructionIndex ?? null,
      inner_instruction_index: ix?.innerInstructionIndex ?? null
    })),
    created_mint: launch?.mint ?? null,
    account_keys_full: accountKeys,
    transaction: tx,
    parsed_instructions: instructions,
    matched_indexes: value.matchedIndexes ?? [],
    facts: {
      fee_lamports: value.fee ?? tx.fee ?? null,
      fee_payer: value.feePayer ?? tx.feePayer ?? accountKeys[0] ?? null,
      err: error,
      status,
      native_transfers: value.nativeTransfers ?? tx.nativeTransfers ?? [],
      token_transfers: value.tokenTransfers ?? tx.tokenTransfers ?? [],
      instructions
    },
    raw_notification: message
  };
  if (launch?.mint) {
    const mayhemMode = launch.is_mayhem_mode;
    const launchState = { mint: launch.mint, bondingCurve: launch.bonding_curve, associatedBondingCurve: launch.associated_bonding_curve, metadataAccount: launch.metadata_account, pumpswapSnapshotCaptured: false, launchSignature: tx.signature, launchSlot: Number.isInteger(slot) ? slot : null, accounts: new Set([launch.mint, launch.bonding_curve, launch.associated_bonding_curve].filter(Boolean)), startedAt: Date.parse(receivedAt), buyTransactions: 0, sellTransactions: 0, buyers: new Set(), decided: false, passed: false, mayhemMode, decisionTimer: null };
    launchStates.set(launch.mint, launchState);
    extendTailForLaunch(launchState);
    // Start the security/account-state read immediately on launch detection,
    // before the two-second strategy decision. The returned RPC context and
    // response timestamp are preserved; any response arriving after the
    // decision is rejected by the downstream as-of gate.
    if (mayhemMode === false && Number.isInteger(slot)) {
      const quoteBuyLamports = Number.parseInt(process.env.SDK_QUOTE_BUY_LAMPORTS ?? "15000000", 10);
      const quoteApiKey = apiKeys[activeApiKeyIndex] ?? apiKeys[0];
      void capturePumpSdkQuote({
        mint: launchState.mint,
        buyLamports: quoteBuyLamports,
        apiKey: quoteApiKey,
        timeoutMs: 2500
      }).then(observation => {
        writeJsonl(streams.sdkQuotes, {
          ...observation,
          mint: launchState.mint,
          triggering_signature: launchState.launchSignature,
          triggering_slot: launchState.launchSlot,
          requested_at: receivedAt,
          requested_slot: Number.isInteger(slot) ? slot : null,
          quote_size_lamports: quoteBuyLamports,
          collector_capture: "read_only_official_pump_sdk_at_launch_detection"
        });
      }).catch(error => {
        writeJsonl(streams.sdkQuotes, {
          schema_version: "pumpfun-sdk-live-quote-observation-v1",
          mint: launchState.mint,
          triggering_signature: launchState.launchSignature,
          triggering_slot: launchState.launchSlot,
          requested_at: receivedAt,
          requested_slot: Number.isInteger(slot) ? slot : null,
          capture_status: "unknown",
          reason: "quote_capture_unhandled_error",
          detail: error?.message ?? String(error)
        });
      });
      launchState.securitySnapshotStarted = true;
      const holderRequestedAt = now();
      const baselineHolderTask = captureTokenHolderSnapshot({
        mint: launchState.mint,
        launchSlot: launchState.launchSlot,
        launchSignature: launchState.launchSignature,
        requestedAt: holderRequestedAt,
        apiKeys
      }).then(snapshot => {
        // Subscribe to every account returned by the launch-time inventory so
        // later balance changes are retained. This does not cover token
        // accounts created after the inventory or prove gap-free delivery.
        for (const account of snapshot.accounts ?? []) {
          if (account?.address) accountUpdateManager?.trackAccount({
            account: account.address,
            mint: launchState.mint,
            role: "holder_token_account",
            sourceSignature: launchState.launchSignature,
            sourceSlot: launchState.launchSlot
          });
        }
        writeJsonl(streams.holderSnapshots, {
          ...snapshot,
          capture_basis: "launch_detection_pre_decision_diagnostic",
          decision_boundary_note: "Inventory is only a provider RPC diagnostic. It is not a historical completeness proof or a circulating-supply classification."
        });
      }).catch(error => writeJsonl(streams.holderSnapshots, {
        schema_version: "pumpfun-token-holder-inventory-v1",
        mint: launchState.mint,
        launch_slot: launchState.launchSlot,
        requested_at: holderRequestedAt,
        observed_at: now(),
        status: "unknown",
        enumeration_completeness: "unknown",
        reason_codes: ["token_account_inventory_capture_unhandled_error"],
        error: String(error?.message ?? error).slice(0, 240)
      }));
      trackHolderSnapshotTask(baselineHolderTask);
      const requestedAt = now();
      void captureAccountStateSnapshot({
        mint: launchState.mint,
        bondingCurve: launchState.bondingCurve,
        associatedBondingCurve: launchState.associatedBondingCurve,
        extraAccounts: [launchState.metadataAccount].filter(Boolean),
        extraAccountRoles: launchState.metadataAccount
          ? { [launchState.metadataAccount]: "metaplex_metadata" } : {},
        snapshotKind: "pre_decision_launch",
        signature: launchState.launchSignature,
        launchSlot: launchState.launchSlot,
        decisionSlot: null,
        minimumContextSlot: launchState.launchSlot,
        observedAt: requestedAt,
        apiKeys
      }).then(snapshot => {
        writeJsonl(streams.accountSnapshots, {
          ...snapshot,
          first_stage_filter: "pending_at_capture_request",
          strategy_decision_at_capture_request: null,
          decision_boundary_note: "Snapshot was requested at launch detection; compare actual observed_at and rpc_context_slot with the later launch_filter_decision before using it."
        });
        writeJsonl(streams.events, {
          type: "launch_block_time_observation",
          mint: launchState.mint,
          launch_signature: launchState.launchSignature,
          launch_slot: launchState.launchSlot,
          launch_block_time_seconds: snapshot.launch_block_time_seconds,
          observed_at: snapshot.observed_at,
          observed_slot: snapshot.rpc_context_slot,
          source: "helius_getBlockTime_and_getMultipleAccounts_response",
          usable_only_if_asof_decision: true
        });
      }).catch(error => {
        writeJsonl(streams.accountSnapshots, {
          schema_version: "pumpfun-raw-account-state-snapshot-v1",
          mint: launchState.mint,
          triggering_signature: launchState.launchSignature,
          triggering_slot: launchState.launchSlot,
          requested_at: requestedAt,
          observed_at: now(),
          status: "unknown",
          reason_codes: ["snapshot_capture_unhandled_error"],
          error: String(error?.message ?? error).slice(0, 240)
        });
      });
    }
    // Evaluate at the fixed decision boundary even if no later transaction arrives.
    // A short grace lets notifications received at the 2-second boundary finish processing;
    // events received after the configured window are still excluded by the elapsed check below.
    if (mayhemMode === false && Date.parse(receivedAt) <= collectionDeadline.getTime()) {
      launchState.decisionTimer = scheduleLaunchDecision(
        launchState,
        collectionFilter.entry_signal.decision_time_ms,
        evaluateLaunch,
        50
      );
    }
    if (mayhemMode === true) {
      filterStats.mayhem_launches_excluded++;
      stats.mayhem_launches_excluded = filterStats.mayhem_launches_excluded;
      writeJsonl(streams.events, { type: "mayhem_launch_excluded", mint: launch.mint, detected_at: receivedAt, signature: tx.signature, detection_source: "Pump.fun create_v2.decoded.args.is_mayhem_mode" });
    }
  }
  const matchedStates = [...launchStates.values()].filter(state => accountKeys.some(key => state.accounts.has(typeof key === "string" ? key : key?.pubkey)));
  const pumpswapInstructions = instructions.filter(ix => ix?.programId === programs.pumpswap);
  if (pumpswapInstructions.length && matchedStates.length) {
    for (const state of matchedStates) {
      if (state.mayhemMode !== false || !withinLaunchCaptureWindow(Date.parse(receivedAt) - state.startedAt, tradeEventCaptureMs)) continue;
      writeJsonl(streams.poolEvents, {
        schema_version: "pumpfun-pumpswap-pool-event-v1",
        mint: state.mint,
        signature: tx.signature,
        slot: Number.isInteger(slot) ? slot : null,
        transaction_index: txMetadata?.transaction_index ?? txMetadata?.transactionIndex ?? null,
        instruction_order: pumpswapInstructions.map(ix => ({
          instruction_name: ix.instructionName ?? null,
          instruction_index: ix.instructionIndex ?? null,
          inner_instruction_index: ix.innerInstructionIndex ?? null,
          accounts: instructionAccounts(ix),
          decoded_args: ix.decoded?.args ?? null
        })),
        transaction_status: failed ? "failed" : "successful",
        failure_error: failed ? error : null,
        transaction_fee_lamports: value.fee ?? tx.fee ?? null,
        native_transfers: value.nativeTransfers ?? tx.nativeTransfers ?? [],
        token_transfers: value.tokenTransfers ?? tx.tokenTransfers ?? [],
        received_at: receivedAt,
        timestamp_basis: "confirmed_notification_receipt_with_chain_slot"
      });
    }
  }
  // Preserve the first observed migrated-pool/vault account bytes for each
  // admitted mint. This is a raw snapshot at its returned RPC context slot,
  // not an assertion that it equals the transaction inclusion slot.
  for (const state of matchedStates) {
    if (!state.passed || state.mayhemMode !== false || state.pumpswapSnapshotCaptured) continue;
    const poolIx = instructions.find(ix => ix?.programId === programs.pumpswap
      && ["createpool", "buy", "sell", "deposit", "withdraw"].includes(normalized(ix?.instructionName)));
    if (!poolIx) continue;
    const poolAccounts = instructionAccounts(poolIx);
    const selectedPoolAccounts = poolAccounts
      .filter(account => account.pubkey && /pool|vault|mint|tokenaccount|globalconfig/i.test(String(account.name ?? "")));
    const extraAccounts = selectedPoolAccounts.map(account => account.pubkey);
    const extraAccountRoles = {};
    for (const account of selectedPoolAccounts) {
      const name = normalized(account.name);
      extraAccountRoles[account.pubkey] = name.includes("pool") ? "pumpswap_pool"
        : name.includes("base") && (name.includes("vault") || name.includes("tokenaccount")) ? "pool_base_vault"
        : name.includes("quote") && (name.includes("vault") || name.includes("tokenaccount")) ? "pool_quote_vault"
        : name.includes("lpmint") ? "lp_mint"
        : name.includes("basemint") ? "base_mint"
        : name.includes("quotemint") ? "quote_mint"
        : name.includes("mint") ? "pool_mint"
        : name.includes("config") ? "pumpswap_global_config" : "unknown";
    }
    if (!extraAccounts.length) extraAccounts.push(...poolAccounts.map(account => account.pubkey).filter(Boolean).slice(0, 8));
    state.pumpswapSnapshotCaptured = true;
    void captureAccountStateSnapshot({
      mint: state.mint,
      bondingCurve: state.bondingCurve,
      associatedBondingCurve: state.associatedBondingCurve,
      extraAccounts,
      extraAccountRoles,
      snapshotKind: "first_observed_pumpswap_pool",
      signature: tx.signature,
      launchSlot: state.launchSlot,
      decisionSlot: Number.isInteger(slot) ? slot : lastDeliveredSlot,
      observedAt: receivedAt,
      apiKeys
    }).then(snapshot => writeJsonl(streams.accountSnapshots, snapshot))
      .catch(error => writeJsonl(streams.accountSnapshots, {
        schema_version: "pumpfun-raw-account-state-snapshot-v1",
        mint: state.mint, snapshot_kind: "first_observed_pumpswap_pool",
        triggering_signature: tx.signature, triggering_slot: state.launchSlot,
        decision_slot: Number.isInteger(slot) ? slot : lastDeliveredSlot,
        observed_at: receivedAt, status: "unknown",
        reason_codes: ["pool_snapshot_capture_unhandled_error"],
        error: String(error?.message ?? error).slice(0, 240)
      }));
  }

  // Keep every decoded Pump.fun TradeEvent for every admitted launch's first 10 seconds,
  // even when the larger raw transaction payload is discarded by the storage filter.
  // This compact tape is the price-path evidence needed to evaluate rejected launches too.
  for (const ix of instructions) {
    if (ix?.programId !== programs.pumpfun || ix?.instructionName !== "TradeEvent") continue;
    const args = ix?.decoded?.args ?? {};
    const state = launchStates.get(args.mint);
    if (!state) continue;
    const eventMayhem = parseMayhemFlag(args.mayhem_mode);
    if (eventMayhem === true && state.mayhemMode !== true) {
      state.mayhemMode = true;
      filterStats.mayhem_launches_excluded += 1;
      stats.mayhem_launches_excluded = filterStats.mayhem_launches_excluded;
      writeJsonl(streams.events, { type: "mayhem_launch_excluded", mint: state.mint, detected_at: receivedAt, signature: tx.signature, detection_source: "Pump.fun TradeEvent.decoded.args.mayhem_mode" });
    } else if (eventMayhem === false && state.mayhemMode === null) {
      state.mayhemMode = false;
      extendTailForLaunch(state);
    }
    const elapsedMs = Date.parse(receivedAt) - state.startedAt;
    if (state.mayhemMode === false && !state.decided && !state.decisionTimer && state.startedAt <= collectionDeadline.getTime()) {
      state.decisionTimer = scheduleLaunchDecision(
        state,
        collectionFilter.entry_signal.decision_time_ms - elapsedMs,
        evaluateLaunch,
        50
      );
    }
    if (state.mayhemMode === true) {
      filterStats.mayhem_trade_events_skipped += 1;
      stats.mayhem_trade_events_skipped = filterStats.mayhem_trade_events_skipped;
      continue;
    }
    if (state.mayhemMode !== false) {
      filterStats.mayhem_unknown_events_skipped += 1;
      stats.mayhem_unknown_events_skipped = filterStats.mayhem_unknown_events_skipped;
      continue;
    }
    if (elapsedMs > 10000) stats.trade_events_outside_launch_window += 1;
    if (elapsedMs < 0 || elapsedMs > tradeEventCaptureMs) {
      if (elapsedMs > tradeEventCaptureMs) stats.trade_events_skipped_outside_capture_window += 1;
      continue;
    }
    writeJsonl(streams.tradeEvents, {
      mint: args.mint,
      signature: tx.signature,
      slot,
      // Parsed Streams may omit transactionIndex; preserve it when supplied so
      // downstream replay can resolve same-slot ordering without guessing.
      ...txMetadata,
      received_at: receivedAt,
      elapsed_ms: elapsedMs,
      timestamp_basis: "local_confirmed_notification_receipt",
      commitment: "confirmed",
      status: failed ? "failed" : "successful",
      classification: labels,
      is_create_transaction: labels.includes("create"),
      instruction_name: ix.instructionName,
      trade_instruction_name: args.ix_name ?? null,
      program_id: ix.programId,
      instruction_index: ix.instructionIndex ?? null,
      inner_instruction_index: ix.innerInstructionIndex ?? null,
      user: args.user ?? null,
      quote_mint: args.quote_mint ?? null,
      virtual_quote_reserves: args.virtual_quote_reserves ?? null,
      real_quote_reserves: args.real_quote_reserves ?? null,
      creator: args.creator ?? null,
      trade_event_creator: args.creator ?? null,
      trade_event_creator_semantics: "creator value emitted on this trade; may be updated after launch and is not a canonical original-deployer identity",
      is_buy: args.is_buy ?? null,
      mayhem_mode: args.mayhem_mode ?? null,
      sol_amount: args.sol_amount ?? null,
      token_amount: args.token_amount ?? null,
      quote_amount: args.quote_amount ?? null,
      virtual_sol_reserves: args.virtual_sol_reserves ?? null,
      virtual_token_reserves: args.virtual_token_reserves ?? null,
      real_sol_reserves: args.real_sol_reserves ?? null,
      real_token_reserves: args.real_token_reserves ?? null,
      fee: args.fee ?? null,
      fee_basis_points: args.fee_basis_points ?? null,
      creator_fee: args.creator_fee ?? null,
      creator_fee_basis_points: args.creator_fee_basis_points ?? null,
      buyback_fee: args.buyback_fee ?? null,
      buyback_fee_basis_points: args.buyback_fee_basis_points ?? null,
      cashback: args.cashback ?? null,
      cashback_fee_basis_points: args.cashback_fee_basis_points ?? null,
      holder_rewards: args.holder_rewards ?? null,
      holder_rewards_bps: args.holder_rewards_bps ?? null,
      block0_fee: args.block0_fee ?? null,
      quote_transfer_fee: args.quote_transfer_fee ?? null,
      timestamp: args.timestamp ?? null
    });
    const marketMetric = recordMarketWindow({
      mint: args.mint,
      timestampSeconds: args.timestamp,
      solAmountLamports: args.sol_amount,
      signature: tx.signature,
      slot,
      transactionIndex: txMetadata?.transaction_index,
      instructionIndex: ix.instructionIndex,
      innerInstructionIndex: ix.innerInstructionIndex,
      isBuy: args.is_buy
    });
    if (marketMetric) writeJsonl(streams.marketMetrics, marketMetric);
    const curveSnapshot = createCurveReserveSnapshot({
      mint: args.mint, signature: tx.signature, slot, timestampSeconds: args.timestamp,
      transactionIndex: txMetadata?.transaction_index,
      instructionIndex: ix.instructionIndex,
      innerInstructionIndex: ix.innerInstructionIndex,
      virtualSolReserves: args.virtual_sol_reserves,
      virtualTokenReserves: args.virtual_token_reserves,
      realSolReserves: args.real_sol_reserves,
      realTokenReserves: args.real_token_reserves,
      tokenDecimals: 6, isBuy: args.is_buy
    });
    if (curveSnapshot) writeJsonl(streams.marketSnapshots, curveSnapshot);
    stats.trade_events_retained += 1;
  }

  const tokenTransfers = value.tokenTransfers ?? tx.tokenTransfers ?? [];
  const nativeTransfers = value.nativeTransfers ?? tx.nativeTransfers ?? [];
  // Retain compact transfer observations for every known launch mint, including
  // launches rejected by the first-stage entry filter. This may reveal token
  // accounts created after the initial inventory. It remains a partial tape:
  // Parsed Streams is subscribed to Pump.fun/PumpSwap, not every SPL transfer.
  if (!failed && tokenTransfers.length) {
    const transferMints = new Set(tokenTransfers.map(item => item?.mint).filter(Boolean));
    for (const mint of transferMints) {
      const state = launchStates.get(mint);
      if (!state || state.mayhemMode !== false) continue;
      const elapsed = Date.parse(receivedAt) - state.startedAt;
      if (!withinLaunchCaptureWindow(elapsed, tradeEventCaptureMs)) continue;
      const rows = holderTransferEvents({
        mint, transfers: tokenTransfers, signature: tx.signature,
        slot: Number.isInteger(slot) ? slot : null,
        transactionIndex: txMetadata?.transaction_index ?? null,
        receivedAt, blockTime: tx.blockTime ?? null,
        transactionStatus: "successful"
      });
      for (const row of rows) writeJsonl(streams.holderTransfers, row);
    }
  }
  let retainDetailed = false;
  for (const state of matchedStates) {
    if (state.mayhemMode !== false) continue;
    const elapsed = Date.parse(receivedAt) - state.startedAt;
    if (!withinLaunchCaptureWindow(elapsed, tradeEventCaptureMs)) continue;
    if (elapsed <= collectionFilter.entry_signal.decision_time_ms) {
      if (state.decided || failed || labels.includes("create")) continue;
      retainDetailed = true;
      const mintTransfers = tokenTransfers.filter(item => item.mint === state.mint);
      if (labels.includes("buy") && !labels.includes("sell")) {
        const recipients = new Set(mintTransfers.map(item => item.toUserAccount).filter(Boolean));
        const buyers = [...recipients].filter(buyer => nativeTransfers.some(item => item.fromUserAccount === buyer && Number.isFinite(Number(item.amount)) && Number(item.amount) > 0));
        if (buyers.length) { state.buyTransactions++; for (const buyer of buyers) state.buyers.add(buyer); }
      } else if (labels.includes("sell") && !labels.includes("buy") && mintTransfers.length) {
        state.sellTransactions++;
      }
    } else if (!state.decided) {
      evaluateLaunch(state);
      if (state.passed) retainDetailed = true;
    } else if (state.passed) { retainDetailed = true; }
  }
  if (retainDetailed) { writeJsonl(streams.transactions, record); filterStats.detailed_transactions_retained++; stats.detailed_transactions_retained = filterStats.detailed_transactions_retained; }
  else if (matchedStates.length) { filterStats.detailed_transactions_skipped_after_decision++; stats.detailed_transactions_skipped_after_decision = filterStats.detailed_transactions_skipped_after_decision; }
  writeJsonl(streams.events, {
    type: "parsed_transaction_summary",
    signature: tx.signature,
    slot,
    received_at: receivedAt,
    classification: labels,
    failed,
    fee_lamports: tx.fee ?? null,
    account_keys: accountKeys,
    token_transfer_count: (tx.tokenTransfers ?? []).length,
    native_transfer_count: (tx.nativeTransfers ?? []).length
  });

  if (launch) {
    stats.launches_detected += 1;
    const eligible = Date.parse(receivedAt) <= collectionDeadline.getTime();
    writeJsonl(streams.launches, {
      signature: tx.signature,
      mint: launch.mint,
      bonding_curve: launch.bonding_curve,
      associated_bonding_curve: launch.associated_bonding_curve,
      creator: launch.creator ?? null,
      creator_arg: launch.creator_arg ?? null,
      creator_arg_field: launch.creator_arg_field ?? null,
      create_user: launch.create_user ?? null,
      create_payer: launch.create_payer ?? launch.create_user ?? null,
      creator_identity_semantics: "creator_arg is the creator pubkey supplied to create/create_v2; create_payer is the transaction signer/payer and may differ. Preserve both separately.",
      create_instruction_name: launch.create_instruction_name,
      create_instruction_accounts: launch.create_instruction_accounts,
      eligible_for_session_cohort: eligible,
      observed_in_completion_tail: !eligible,
      slot,
      block_time: tx.blockTime ?? null,
      notification_received_at: receivedAt,
      fetched_at: receivedAt,
      timestamp_basis: "local_confirmed_notification_receipt",
      observed_in_completion_tail: !eligible,
      programs: record.programs,
      account_keys: accountKeys,
      account_keys_full: accountKeys,
      failed,
      mayhem_mode: launchStates.get(launch.mint)?.mayhemMode ?? null
    });
  }
}

function connectAccountUpdates() {
  if (stopping) return;
  stats.account_socket_connections = (stats.account_socket_connections ?? 0) + 1;
  const endpoint = "wss://mainnet.helius-rpc.com/?api-key=";
  const current = new WebSocket(endpoint + encodeURIComponent(apiKeys[accountApiKeyIndex]));
  accountSocket = current;
  const openedAt = Date.now();
  const openTimeout = setTimeout(() => {
    if (!stopping && current.readyState !== WebSocket.OPEN) {
      stats.account_socket_errors = (stats.account_socket_errors ?? 0) + 1;
      writeJsonl(streams.events, { type: "account_update_socket_open_timeout", at: now() });
      try { current.close(4003, "account websocket open timeout"); } catch {}
    }
  }, 15000);

  current.addEventListener("open", () => {
    clearTimeout(openTimeout);
    accountReconnectAttempt = 0;
    accountUpdateManager.onSocketOpen();
    accountUpdateManager.onSubscriptionReady();
    writeJsonl(streams.events, {
      type: "account_update_socket_connected",
      at: now(),
      connection_number: stats.account_socket_connections,
      api_key_index: accountApiKeyIndex
    });
  });

  current.addEventListener("message", event => {
    let message;
    try { message = JSON.parse(typeof event.data === "string" ? event.data : String(event.data)); }
    catch {
      writeJsonl(streams.events, { type: "invalid_account_websocket_json", at: now() });
      return;
    }
    if (!accountUpdateManager.handleMessage(message) && message.error) {
      writeJsonl(streams.events, {
        type: "account_update_rpc_error", at: now(), error: message.error
      });
    }
  });

  current.addEventListener("error", event => {
    stats.account_socket_errors = (stats.account_socket_errors ?? 0) + 1;
    const error = event?.error ?? event;
    const detail = {
      type: "account_update_socket_error",
      at: now(),
      error_name: error?.name ?? null,
      error_message: String(error?.message ?? event?.message ?? error ?? "unknown websocket error").slice(0, 500),
      error_code: error?.code ?? null,
      endpoint_host: "mainnet.helius-rpc.com",
      api_key_index: accountApiKeyIndex
    };
    stats.last_account_socket_error = detail;
    writeJsonl(streams.events, detail);
    console.error("Account update websocket error:", JSON.stringify(detail));
    try { current.close(4004, "account websocket error"); } catch {}
  });

  current.addEventListener("close", event => {
    clearTimeout(openTimeout);
    accountUpdateManager.onSocketClose();
    writeJsonl(streams.events, {
      type: "account_update_socket_disconnected",
      at: now(),
      connection_duration_ms: Date.now() - openedAt,
      code: event.code,
      reason: event.reason ?? "",
      was_clean: event.wasClean ?? null,
      api_key_index: accountApiKeyIndex
    });
    if (stopping) return;
    const usageCapReached = /usage cap|quota exceeded|rate limit/i.test(event.reason ?? "");
    if (usageCapReached && apiKeys.length > 1) {
      const previous = accountApiKeyIndex;
      accountApiKeyIndex = rotateApiKeyIndex(accountApiKeyIndex, apiKeys.length);
      writeJsonl(streams.events, {
        type: "account_update_api_key_rotated",
        at: now(), reason: "provider_usage_cap",
        previous_key_index: previous, next_key_index: accountApiKeyIndex
      });
    }
    accountReconnectAttempt += 1;
    stats.account_socket_reconnects = (stats.account_socket_reconnects ?? 0) + 1;
    const delay = usageCapReached ? 1000 : Math.min(1000 * (2 ** Math.min(accountReconnectAttempt - 1, 5)), 30000);
    accountReconnectTimer = setTimeout(connectAccountUpdates, delay);
  });
}

function connect() {
  if (stopping) return;
  stats.websocket_connections += 1;
  const current = new WebSocket(wsEndpoint + encodeURIComponent(apiKeys[activeApiKeyIndex]));
  socket = current;
  const requestId = nextRequestId++;
  let openedAt = null;
  clearTimeout(ackTimer);
  clearInterval(watchdogTimer);

  current.addEventListener("open", () => {
    openedAt = now();
    lastNotificationMs = Date.now();
    subscriptionId = null;
    ackTimer = setTimeout(() => {
      if (!subscriptionId && !stopping) {
        writeJsonl(streams.events, { type: "subscription_ack_timeout", at: now(), timeout_ms: SUBSCRIPTION_ACK_TIMEOUT_MS });
        console.error("Parsed Streams subscription acknowledgement timed out.");
        try { current.close(4001, "subscription acknowledgement timeout"); } catch {}
      }
    }, SUBSCRIPTION_ACK_TIMEOUT_MS);
    watchdogTimer = setInterval(() => {
      if (stopping || current !== socket || current.readyState !== WebSocket.OPEN) return;
      const silenceMs = Date.now() - lastNotificationMs;
      if (subscriptionId && silenceMs > STALL_TIMEOUT_MS) {
        writeJsonl(streams.events, { type: "stream_stall_detected", at: now(), silence_ms: silenceMs, last_notification_at: stats.last_notification_at, last_delivered_slot: lastDeliveredSlot });
        console.error("Parsed Streams stalled; reconnecting after", silenceMs, "ms without a transaction notification.");
        try { current.close(4002, "notification inactivity watchdog"); } catch {}
      }
    }, 5000);
    current.send(JSON.stringify({
      jsonrpc: "2.0",
      id: requestId,
      method: "parsedTransactionSubscribe",
      params: [
        parsedStreamFilter,
        { commitment: "confirmed", details: "full" }
      ]
    }));
    writeJsonl(streams.events, {
      type: "parsed_stream_connected",
      connected_at: openedAt,
      connection_number: stats.websocket_connections,
      endpoint: "wss://beta.helius-rpc.com"
    });
  });

  current.addEventListener("message", (event) => {
    if (!acceptingNotifications) return;
    let message;
    try { message = JSON.parse(typeof event.data === "string" ? event.data : String(event.data)); }
    catch {
      writeJsonl(streams.events, { type: "invalid_websocket_json", received_at: now() });
      return;
    }
    if (message.id === requestId) {
      if (message.error || message.result == null) {
        stats.subscription_errors += 1;
        writeJsonl(streams.events, { type: "parsed_subscription_error", received_at: now(), error: message.error ?? "Missing subscription id" });
        console.error("Parsed Streams subscription failed:", JSON.stringify(message.error ?? message));
        void shutdown("parsed_stream_subscription_failed");
      } else {
        subscriptionId = message.result;
        clearTimeout(ackTimer);
        stats.last_subscription_ack_at = now();
        writeJsonl(streams.events, { type: "parsed_subscription_ack", subscription_id: subscriptionId, received_at: stats.last_subscription_ack_at });
        console.log("Parsed Streams subscription acknowledged:", subscriptionId);
      }
      return;
    }
    if (accountUpdateManager.handleMessage(message)) return;
    if (message.method === "parsedTransactionNotification") {
      stats.helius_delivered_events++;
      stats.estimated_helius_credits = stats.helius_delivered_events;
      recordNotification(message);
    } else if (message.error) writeJsonl(streams.events, { type: "parsed_stream_rpc_error", received_at: now(), error: message.error });
  });

  current.addEventListener("error", event => {
    const error = event?.error ?? event;
    const detail = {
      type: "websocket_error",
      at: now(),
      error_name: error?.name ?? null,
      error_message: String(error?.message ?? event?.message ?? error ?? "unknown websocket error").slice(0, 500),
      error_code: error?.code ?? null,
      endpoint_host: "beta.helius-rpc.com",
      api_key_index: activeApiKeyIndex
    };
    stats.last_parsed_socket_error = detail;
    writeJsonl(streams.events, detail);
    console.error("Parsed Streams websocket error:", JSON.stringify(detail));
  });

  current.addEventListener("close", (event) => {
    stats.last_disconnect = {
      at: now(),
      connected_at: openedAt,
      connection_duration_ms: openedAt ? Date.now() - Date.parse(openedAt) : null,
      code: event.code,
      reason: event.reason ?? "",
      was_clean: event.wasClean ?? null,
      subscription_id: subscriptionId
    };
    writeJsonl(streams.events, {
      type: "parsed_stream_disconnected",
      ...stats.last_disconnect
    });
    console.error("Parsed Streams disconnected:", JSON.stringify(stats.last_disconnect));
    clearTimeout(ackTimer);
    clearInterval(watchdogTimer);
    if (!stopping) {
      const connectionDurationMs = openedAt ? Date.now() - Date.parse(openedAt) : 0;
      const usageCapReached = /usage cap|quota exceeded|rate limit/i.test(event.reason ?? "");
      if (usageCapReached && apiKeys.length > 1) {
        const previousKeyIndex = activeApiKeyIndex;
        activeApiKeyIndex = rotateApiKeyIndex(activeApiKeyIndex, apiKeys.length);
        reconnectAttempt = 0;
        writeJsonl(streams.events, {
          type: "helius_api_key_rotated",
          at: now(),
          reason: "provider_usage_cap",
          previous_key_index: previousKeyIndex,
          next_key_index: activeApiKeyIndex,
          configured_key_count: apiKeys.length
        });
      } else if (connectionDurationMs >= STABLE_CONNECTION_MS) reconnectAttempt = 0;
      reconnectAttempt += 1;
      const delay = usageCapReached ? 1000 : Math.min(1000 * (2 ** Math.min(reconnectAttempt - 1, 5)), 30000);
      stats.reconnects += 1;
      streamGapTracker.onDisconnect({
        lastSlot: lastNotificationSlot,
        code: event.code,
        reason: event.reason ?? ""
      });
      writeJsonl(streams.events, { type: "reconnect_scheduled", at: now(), attempt: reconnectAttempt, delay_ms: delay, last_delivered_slot: lastDeliveredSlot, last_notification_slot: lastNotificationSlot, connection_duration_ms: connectionDurationMs });
      reconnectTimer = setTimeout(connect, delay);
    }
  });
}

function writeStatus(phase) {
  const snapshot = {
    ...stats,
    phase,
    elapsed_seconds: Math.round((Date.now() - startedAt.getTime()) / 1000),
    collection_deadline_at: collectionDeadline.toISOString(),
    tail_deadline_at: tailDeadline.toISOString(),
    latest_launch_capture_deadline_at: latestLaunchCaptureDeadlineMs ? new Date(latestLaunchCaptureDeadlineMs).toISOString() : null,
    last_delivered_slot: lastDeliveredSlot,
    last_notification_slot: lastNotificationSlot,
    pending_stream_gap: streamGapTracker.getPending(),
    notification_silence_seconds: Math.round((Date.now() - lastNotificationMs) / 1000),
    subscription_id: subscriptionId,
    helius_api_key_count: apiKeys.length,
    active_helius_api_key_index: activeApiKeyIndex,
    websocket_open: socket?.readyState === WebSocket.OPEN,
    account_websocket_open: accountSocket?.readyState === WebSocket.OPEN,
    account_api_key_index: accountApiKeyIndex,
    seen_signature_count: seenSignatures.size
  };
  fs.writeFileSync(path.join(outputDir, "collector_status.json"), JSON.stringify(snapshot, null, 2));
}

async function shutdown(reason) {
  if (stopping) return;
  stopping = true;
  for (const state of launchStates.values()) {
    if (state.decisionTimer) clearTimeout(state.decisionTimer);
    state.decisionTimer = null;
  }
  acceptingNotifications = false;
  clearTimeout(ackTimer);
  clearInterval(watchdogTimer);
  clearTimeout(stopTimer);
  clearTimeout(tailTimer);
  clearTimeout(reconnectTimer);
  clearTimeout(accountReconnectTimer);
  clearInterval(statusTimer);
  accountUpdateManager?.onSocketClose();
  pythSolUsdPoller.stop();
  streamGapTracker.onShutdown();
  writeJsonl(streams.events, { type: "collector_stopping", reason, at: now() });
  try { socket?.close(); } catch {}
  try { accountSocket?.close(); } catch {}
  stats.ended_at = now();
  stats.stop_reason = reason;
  writeStatus("finalizing");
  await Promise.allSettled([...pendingHolderSnapshotTasks]);
  await Promise.all(Object.values(streams).map((stream) => new Promise((resolve, reject) => {
    stream.end((error) => error ? reject(error) : resolve());
  })));
  console.log(JSON.stringify({ output_dir: outputDir, ...stats, last_delivered_slot: lastDeliveredSlot }, null, 2));
}

process.on("SIGINT", () => void shutdown("SIGINT"));
process.on("SIGTERM", () => void shutdown("SIGTERM"));

writeJsonl(streams.events, {
  type: "collector_started",
  collector_mode: "helius_parsed_stream",
  started_at: startedAt.toISOString(),
  duration_minutes: durationMinutes,
  estimated_credit_per_delivered_event: 1,
  parsed_stream_filter: parsedStreamFilter,
  collection_deadline_at: collectionDeadline.toISOString(),
  post_deadline_observation_tail_policy: tradeEventCaptureSeconds === 0 ? "10-second session tail" : "until latest eligible mint capture deadline plus 10 seconds",
  trade_event_capture_seconds: tradeEventCaptureSeconds,
  trade_event_capture_policy: tradeEventCaptureSeconds === 0 ? "until_collection_end_and_tail" : "per_launch_window",
  endpoint: "wss://beta.helius-rpc.com",
  commitment: "confirmed",
  programs,
  helius_api_key_count: apiKeys.length
});
connectAccountUpdates();
connect();
statusTimer = setInterval(() => {
  const phase = Date.now() >= collectionDeadline.getTime() ? "completion_tail" : "collecting";
  writeStatus(phase);
  console.log(JSON.stringify({
    phase,
    elapsed_seconds: Math.round((Date.now() - startedAt.getTime()) / 1000),
    notifications_received: stats.notifications_received,
    helius_delivered_events: stats.helius_delivered_events,
    estimated_helius_credits: stats.estimated_helius_credits,
    unique_signatures: stats.unique_signatures,
    launches_detected: stats.launches_detected,
    successful_transactions: stats.successful_transactions,
    failed_transactions: stats.failed_transactions,
    failure_rate_percent: stats.notifications_received
      ? Number((stats.failed_transactions / stats.notifications_received * 100).toFixed(2))
      : 0,
    top_failure_reasons: Object.entries(stats.failure_by_error).sort((a, b) => b[1] - a[1]).slice(0, 5),
    reconnects: stats.reconnects,
    subscription_errors: stats.subscription_errors,
    last_notification_at: stats.last_notification_at,
    last_subscription_ack_at: stats.last_subscription_ack_at,
    last_disconnect: stats.last_disconnect,
    last_delivered_slot: lastDeliveredSlot,
    notification_silence_seconds: Math.round((Date.now() - lastNotificationMs) / 1000)
  }));
}, 15000);

stopTimer = setTimeout(() => {
  writeJsonl(streams.events, {
    type: "collection_deadline_reached",
    at: now(),
    message: "The launch cohort is closed. Continue observing until the last eligible mint's capture window ends, then retain a 10-second completion tail."
  });
  console.log("Collection deadline reached; continuing through the last eligible mint capture deadline plus the 10-second completion tail.");
  tailTimer = setTimeout(() => {
    acceptingNotifications = false;
    void shutdown("duration_complete_with_capture_tail");
  }, Math.max(0, tailDeadline.getTime() - Date.now()));
}, durationMinutes * 60000);

console.log("Collecting filtered Pump.fun create/buy/sell transactions through Helius Parsed Streams for " + durationMinutes + " minutes of launch discovery; compact reserve-event capture is " + (tradeEventCaptureSeconds === 0 ? "unbounded until session end" : tradeEventCaptureSeconds + " seconds per launch") + ", with a post-discovery tail through the last eligible mint's capture deadline.");
