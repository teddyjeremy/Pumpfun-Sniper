# Parsed Stream Coverage Gate — 2027-01-01

## Problem

The collector's decision slot is the highest slot delivered to the local Parsed Streams process by the decision boundary. It is not a provider watermark and does not prove that every relevant transaction through that slot was delivered. Reconnects, provider lag, and unobserved gaps can therefore make an apparently complete event sequence incomplete.

## Changes

At every `launch_filter_decision`, `collector/parsed-stream.mjs` now records:
- `stream_coverage_status: "unknown"`
- A reason explaining that the last delivered slot is not a provider watermark and gap-free delivery is not proven.
- Parsed and account-stream reconnect counts at the decision boundary.

The full eligibility gate now requires `stream_coverage_status == "pass"`. Missing or unknown coverage is UNKNOWN and blocks entry. Explicit provider/collector failure is FAIL. A local last-delivered slot alone cannot satisfy the gate.

The tests distinguish:
- Explicitly verified coverage (PASS fixture).
- Unknown coverage (blocks the candidate).
- Existing tests that isolate other gates use explicit PASS fixtures rather than inheriting a fake unknown state.

## Validation

- Full eligibility gate run 53159941341: success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53159941341
- Collector validation run 53159941605: success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53159941605

An earlier run on an intermediate commit failed two positive fixtures because those fixtures had not yet been updated to explicitly represent verified coverage. The fixtures were corrected; the later full-gate and collector runs passed.

## Remaining work

The collector does not yet have a provider watermark or a defensible gap-free completeness proof. It therefore records UNKNOWN for real collection. This is intentional and means real candidates remain blocked until a source-backed coverage mechanism is implemented and tested. Do not change this default to PASS merely to increase candidate count.

No fresh collection, strategy replay, or live trade was run.
