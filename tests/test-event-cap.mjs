import test from "node:test";
import assert from "node:assert/strict";
import { DEFAULT_MAX_HELIUS_EVENTS, parseMaxHeliusEvents, eventCapReached } from "../collector/event-cap.mjs";

test("defaults to a conservative 100,000 delivered-event cap", () => {
  assert.equal(parseMaxHeliusEvents(undefined), DEFAULT_MAX_HELIUS_EVENTS);
});

test("accepts a configured positive integer cap", () => {
  assert.equal(parseMaxHeliusEvents("15"), 15);
});

test("rejects zero, negative, fractional, malformed and unsafe caps", () => {
  for (const value of ["0", "-1", "1.5", "abc", "9007199254740992"]) {
    assert.throws(() => parseMaxHeliusEvents(value), /MAX_HELIUS_EVENTS/);
  }
});

test("stops exactly at the cap, not before it", () => {
  assert.equal(eventCapReached(9, 10), false);
  assert.equal(eventCapReached(10, 10), true);
  assert.equal(eventCapReached(11, 10), true);
});
