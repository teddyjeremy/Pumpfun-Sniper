import assert from "node:assert/strict";
import { createStreamGapTracker } from "./stream-gap-tracker.mjs";

const events = [];
let clock = 0;
const tracker = createStreamGapTracker({
  writeEvent: row => events.push(row),
  now: () => new Date(1798761600000 + clock++ * 1000).toISOString(),
});

const opened = tracker.onDisconnect({ lastSlot: 100, code: 1006, reason: "network" });
assert.equal(opened.last_context_slot_before_disconnect, 100);
const bounded = tracker.onNotification({ slot: 105, signature: "first-after-reconnect" });
assert.equal(bounded.backfill_slot_gte, 100);
assert.equal(bounded.backfill_slot_lte, 105);
assert.equal(bounded.bounds_inclusive, true);
assert.equal(bounded.status, "backfill_required");
assert.equal(tracker.getPending(), null);

tracker.onDisconnect({ lastSlot: null, code: 1006 });
const missingStart = tracker.onNotification({ slot: 110, signature: "next" });
assert.equal(missingStart.status, "unknown_invalid_or_missing_slot_bounds");
assert.equal(missingStart.backfill_slot_gte, null);

tracker.onDisconnect({ lastSlot: 120 });
const invalid = tracker.onNotification({ slot: 119, signature: "out-of-order" });
assert.equal(invalid.status, "unknown_invalid_or_missing_slot_bounds");

tracker.onDisconnect({ lastSlot: 130 });
tracker.onDisconnect({ lastSlot: 131, code: 1001, reason: "restart before notification" });
assert.equal(tracker.getPending().last_context_slot_before_disconnect, 130);
assert.equal(tracker.getPending().additional_disconnects, 1);
const pending = tracker.onShutdown();
assert.equal(pending.status, "unknown_no_first_post_reconnect_slot");
assert.equal(tracker.getPending(), null);
assert.equal(events.filter(x => x.type === "parsed_stream_gap_bounds").length, 3);
console.log("Parsed Streams reconnect gap-boundary tests passed.");
