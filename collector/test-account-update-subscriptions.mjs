import assert from "node:assert/strict";
import { createAccountUpdateSubscriptionManager } from "./account-update-subscriptions.mjs";

const sent = [];
const updates = [];
const events = [];
const stats = {};
let clock = 0;
const manager = createAccountUpdateSubscriptionManager({
  send: payload => sent.push(payload),
  writeAccountUpdate: row => updates.push(row),
  writeEvent: row => events.push(row),
  now: () => `2026-12-31T15:00:0${clock++}Z`,
  stats
});

assert.equal(manager.trackAccount({
  account: "mint-account", mint: "Mint111111111111111111111111111111111",
  role: "mint", sourceSignature: "launch-1", sourceSlot: 100
}), true);
assert.equal(manager.trackedAccountCount, 1);
assert.equal(sent.length, 0, "subscriptions wait until the parsed stream is acknowledged");

manager.onSocketOpen();
manager.onSubscriptionReady();
assert.equal(sent.length, 1);
assert.equal(sent[0].method, "accountSubscribe");
assert.deepEqual(sent[0].params, [
  "mint-account", { commitment: "confirmed", encoding: "base64" }
]);
const requestId = sent[0].id;
assert.equal(manager.handleMessage({ jsonrpc: "2.0", id: requestId, result: 77 }), true);
assert.equal(manager.activeSubscriptionCount, 1);
assert.equal(stats.account_subscriptions_acknowledged, 1);

assert.equal(manager.handleMessage({
  jsonrpc: "2.0",
  method: "accountNotification",
  params: {
    subscription: 77,
    result: {
      context: { slot: 105 },
      value: {
        owner: "TokenProgram",
        lamports: 1234,
        executable: false,
        rentEpoch: 0,
        data: ["AQID", "base64"]
      }
    }
  }
}), true);
assert.equal(updates.length, 1);
assert.equal(updates[0].schema_version, "pumpfun-live-account-update-v1");
assert.equal(updates[0].slot, 105);
assert.equal(updates[0].mint, "Mint111111111111111111111111111111111");
assert.equal(updates[0].role, "mint");
assert.equal(updates[0].value.data_base64, "AQID");
assert.equal(stats.account_updates_received, 1);

manager.onSocketClose();
assert.equal(manager.activeSubscriptionCount, 0);
assert.equal(stats.account_subscription_coverage_gaps, 1);
const gap = events.find(x => x.type === "account_subscription_coverage_gap");
assert.equal(gap.account, "mint-account");
assert.equal(gap.last_context_slot, 105);
assert.equal(gap.reason, "websocket_closed_account_notification_continuity_unproven");
manager.onSocketOpen();
manager.onSubscriptionReady();
assert.equal(sent.length, 2, "tracked accounts are resubscribed after reconnect");
assert.equal(sent[1].method, "accountSubscribe");

const failedRequestId = sent[1].id;
manager.handleMessage({
  jsonrpc: "2.0", id: failedRequestId,
  error: { code: -32005, message: "subscription limit" }
});
assert.equal(stats.account_subscription_errors, 1);
assert.equal(manager.activeSubscriptionCount, 0);

console.log("Account update subscription tests passed.");
