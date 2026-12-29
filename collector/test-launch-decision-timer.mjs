import assert from "node:assert/strict";
import { scheduleLaunchDecision } from "./launch-decision-timer.mjs";

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

{
  const state = { decided: false };
  let calls = 0;
  scheduleLaunchDecision(state, 5, (value) => {
    calls += 1;
    value.decided = true;
  }, 5);
  await wait(25);
  assert.equal(calls, 1, "decision must run without a later transaction");
  assert.equal(state.decided, true);
}

{
  const state = { decided: false };
  let calls = 0;
  const timer = scheduleLaunchDecision(state, 5, () => { calls += 1; }, 5);
  state.decided = true;
  clearTimeout(timer);
  await wait(25);
  assert.equal(calls, 0, "an event-driven decision must not be repeated by the timer");
}

{
  const state = { decided: true };
  let calls = 0;
  const timer = scheduleLaunchDecision(state, 5, () => { calls += 1; }, 5);
  assert.equal(timer, null, "already-decided launches must not schedule a timer");
  await wait(15);
  assert.equal(calls, 0);
}

console.log("launch decision timer tests passed");
