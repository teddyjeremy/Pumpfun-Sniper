/** Track provider-documented inclusive Parsed Streams reconnect backfill bounds. */
export function createStreamGapTracker({ writeEvent, now = () => new Date().toISOString() } = {}) {
  let pending = null;
  let sequence = 0;
  return {
    onDisconnect({ lastSlot, code = null, reason = null } = {}) {
      if (pending) {
        pending.additional_disconnects = (pending.additional_disconnects ?? 0) + 1;
        pending.last_disconnect_at = now();
        pending.last_close_code = code;
        pending.last_close_reason = reason;
      } else {
        sequence += 1;
        pending = {
          gap_id: sequence,
          disconnected_at: now(),
          last_context_slot_before_disconnect: Number.isInteger(lastSlot) ? lastSlot : null,
          close_code: code,
          close_reason: reason,
          additional_disconnects: 0,
        };
      }
      writeEvent?.({
        type: "parsed_stream_gap_opened",
        ...pending,
        status: Number.isInteger(pending.last_context_slot_before_disconnect) ? "awaiting_first_post_reconnect_slot" : "unknown_missing_pre_disconnect_slot",
        recovery_policy: "helius_parsed_streams_inclusive_slot_backfill",
      });
      return { ...pending };
    },
    onNotification({ slot, signature } = {}) {
      if (!pending) return null;
      const firstSlot = Number.isInteger(slot) ? slot : null;
      const startSlot = pending.last_context_slot_before_disconnect;
      const validBounds = Number.isInteger(startSlot) && Number.isInteger(firstSlot) && firstSlot >= startSlot;
      const record = {
        type: "parsed_stream_gap_bounds",
        gap_id: pending.gap_id,
        disconnected_at: pending.disconnected_at,
        first_notification_after_reconnect_at: now(),
        last_context_slot_before_disconnect: startSlot,
        first_context_slot_after_reconnect: firstSlot,
        first_post_reconnect_signature: signature ?? null,
        backfill_slot_gte: validBounds ? startSlot : null,
        backfill_slot_lte: validBounds ? firstSlot : null,
        bounds_inclusive: true,
        status: validBounds ? "backfill_required" : "unknown_invalid_or_missing_slot_bounds",
        recovery_policy: "helius_parsed_streams_inclusive_slot_backfill",
        note: "Boundary slots are intentionally inclusive; deduplicate signatures and reapply the exact subscription filter.",
      };
      writeEvent?.(record);
      pending = null;
      return record;
    },
    onShutdown() {
      if (!pending) return null;
      const record = {
        type: "parsed_stream_gap_unbounded_at_shutdown",
        ...pending,
        status: "unknown_no_first_post_reconnect_slot",
      };
      writeEvent?.(record);
      pending = null;
      return record;
    },
    getPending() { return pending ? { ...pending } : null; },
  };
}
