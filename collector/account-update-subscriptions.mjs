/**
 * AccountSubscribe manager for point-in-time mint/curve state updates.
 * The manager records raw account data with the RPC context slot and never
 * treats receipt time as chain execution time.
 */
export function createAccountUpdateSubscriptionManager({
  send, writeAccountUpdate, writeEvent, now, stats
}) {
  const tracked = new Map();
  const pending = new Map();
  const active = new Map();
  let nextRequestId = 1_000_000;
  let socketOpen = false;
  let parsedSubscriptionActive = false;

  const increment = (key, amount = 1) => {
    stats[key] = (stats[key] ?? 0) + amount;
  };
  const emit = (type, fields = {}) => writeEvent({
    type, at: now(), ...fields
  });

  function hasPendingAccount(account) {
    for (const meta of pending.values()) if (meta.account === account) return true;
    return false;
  }

  function subscribe(account, associations) {
    if (!socketOpen || !parsedSubscriptionActive || !associations.length) return;
    if (hasPendingAccount(account)) return;
    const requestId = nextRequestId++;
    pending.set(requestId, { account, associations });
    increment("account_subscriptions_requested");
    try {
      send({
        jsonrpc: "2.0",
        id: requestId,
        method: "accountSubscribe",
        params: [account, { commitment: "confirmed", encoding: "base64" }]
      });
      emit("account_subscription_requested", {
        request_id: requestId, account, mint_count: associations.length
      });
    } catch (error) {
      pending.delete(requestId);
      increment("account_subscription_errors");
      emit("account_subscription_send_error", {
        request_id: requestId, account,
        error: String(error?.message ?? error).slice(0, 240)
      });
    }
  }

  function trackAccount({ account, mint, role, sourceSignature = null, sourceSlot = null }) {
    if (typeof account !== "string" || !account
        || typeof mint !== "string" || !mint
        || typeof role !== "string" || !role) return false;
    let associations = tracked.get(account);
    if (!associations) {
      associations = [];
      tracked.set(account, associations);
    }
    if (!associations.some(x => x.mint === mint && x.role === role)) {
      associations.push({ account, mint, role, sourceSignature, sourceSlot });
      stats.account_subscriptions_tracked = tracked.size;
    }
    subscribe(account, associations);
    return true;
  }

  function onSocketOpen() {
    socketOpen = true;
    parsedSubscriptionActive = false;
    pending.clear();
    active.clear();
    stats.account_subscriptions_active = 0;
    emit("account_subscription_socket_open", {
      tracked_accounts: tracked.size
    });
  }

  function onSubscriptionReady() {
    if (!socketOpen) return;
    parsedSubscriptionActive = true;
    for (const [account, associations] of tracked) {
      if (!activeHasAccount(account)) subscribe(account, associations);
    }
    emit("account_subscription_resubscribe_batch", {
      tracked_accounts: tracked.size
    });
  }

  function activeHasAccount(account) {
    for (const item of active.values()) if (item.account === account) return true;
    return false;
  }

  function onSocketClose() {
    const closedAt = now();
    const affected = new Map();
    for (const meta of active.values()) affected.set(meta.account, meta);
    for (const meta of pending.values()) affected.set(meta.account, meta);
    for (const meta of affected.values()) {
      increment("account_subscription_coverage_gaps");
      emit("account_subscription_coverage_gap", {
        account: meta.account,
        associations: meta.associations,
        acknowledged_at: meta.acknowledgedAt ?? null,
        last_context_slot: meta.lastContextSlot ?? null,
        last_received_at: meta.lastReceivedAt ?? null,
        disconnected_at: closedAt,
        reason: "websocket_closed_account_notification_continuity_unproven"
      });
    }
    socketOpen = false;
    parsedSubscriptionActive = false;
    pending.clear();
    active.clear();
    stats.account_subscriptions_active = 0;
  }

  function handleMessage(message) {
    if (pending.has(message?.id)) {
      const meta = pending.get(message.id);
      pending.delete(message.id);
      if (message.error || message.result == null) {
        increment("account_subscription_errors");
        emit("account_subscription_error", {
          request_id: message.id, account: meta.account,
          error: message.error ?? "Missing account subscription id"
        });
      } else {
        active.set(String(message.result), {
          ...meta, acknowledgedAt: now(), lastContextSlot: null, lastReceivedAt: null
        });
        stats.account_subscriptions_active = active.size;
        increment("account_subscriptions_acknowledged");
        emit("account_subscription_ack", {
          request_id: message.id, subscription_id: message.result,
          account: meta.account
        });
      }
      return true;
    }

    if (message?.method !== "accountNotification") return false;
    const subscriptionKey = String(message?.params?.subscription);
    const meta = active.get(subscriptionKey);
    if (!meta) {
      emit("account_update_unmatched_subscription", {
        subscription_id: message?.params?.subscription ?? null
      });
      return true;
    }
    const result = message?.params?.result ?? {};
    const contextSlot = result?.context?.slot;
    const value = result?.value ?? null;
    const data = Array.isArray(value?.data) ? value.data : [];
    increment("account_updates_received");
    meta.lastContextSlot = Number.isInteger(contextSlot) ? contextSlot : meta.lastContextSlot;
    meta.lastReceivedAt = now();
    for (const association of meta.associations) {
      writeAccountUpdate({
        schema_version: "pumpfun-live-account-update-v1",
        account: meta.account,
        mint: association.mint,
        role: association.role,
        source_signature: association.sourceSignature,
        source_slot: association.sourceSlot,
        slot: Number.isInteger(contextSlot) ? contextSlot : null,
        context_slot: Number.isInteger(contextSlot) ? contextSlot : null,
        received_at: now(),
        status: value ? "present" : "missing",
        value: value ? {
          owner: value.owner ?? null,
          lamports: value.lamports ?? null,
          executable: value.executable ?? null,
          rent_epoch: value.rentEpoch ?? null,
          data_base64: typeof data[0] === "string" ? data[0] : null,
          data_encoding: typeof data[1] === "string" ? data[1] : null
        } : null
      });
      increment("account_update_rows_written");
    }
    return true;
  }

  return {
    trackAccount,
    onSocketOpen,
    onSubscriptionReady,
    onSocketClose,
    handleMessage,
    get trackedAccountCount() { return tracked.size; },
    get activeSubscriptionCount() { return active.size; }
  };
}
