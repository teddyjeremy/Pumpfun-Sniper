import assert from "node:assert/strict";
import {
  launchCaptureDeadline,
  sessionTailDeadline,
  withinLaunchCaptureWindow
} from "./capture-window.mjs";

const collectionDeadline = 600_000;
assert.equal(
  launchCaptureDeadline({ mayhemMode: false, startedAt: 590_000 }, collectionDeadline, 1_800_000),
  2_390_000,
  "late eligible launches receive their full per-mint capture window"
);
assert.equal(
  launchCaptureDeadline({ mayhemMode: true, startedAt: 590_000 }, collectionDeadline, 1_800_000),
  null,
  "Mayhem launches do not extend capture"
);
assert.equal(
  launchCaptureDeadline({ mayhemMode: false, startedAt: 610_000 }, collectionDeadline, 1_800_000),
  null,
  "launches observed after the discovery deadline do not extend capture"
);
assert.equal(
  launchCaptureDeadline({ mayhemMode: false, startedAt: 10_000 }, collectionDeadline, Number.POSITIVE_INFINITY),
  null,
  "unbounded session capture keeps the existing session-tail policy"
);
assert.equal(sessionTailDeadline(collectionDeadline, 2_390_000), 2_400_000);
assert.equal(sessionTailDeadline(collectionDeadline, 0), 610_000);
assert.equal(withinLaunchCaptureWindow(0, 1_800_000), true);
assert.equal(withinLaunchCaptureWindow(1_800_000, 1_800_000), true);
assert.equal(withinLaunchCaptureWindow(1_800_001, 1_800_000), false);
assert.equal(withinLaunchCaptureWindow(-1, 1_800_000), false);

console.log("per-mint capture window tests passed");
