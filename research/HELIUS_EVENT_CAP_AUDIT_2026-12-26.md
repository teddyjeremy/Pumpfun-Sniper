# Parsed Streams Helius event-cap audit and fix — 2026-12-26

## Finding

A static review found that `.github/workflows/collect-data.yml` set `MAX_HELIUS_EVENTS=100000`, and the README described a hard client-side cap, but `collector/parsed-stream.mjs` did not read that environment variable or stop on a delivered-event threshold. It only incremented `helius_delivered_events` and `estimated_helius_credits`.

This was a real cost-control gap: the configured value was descriptive environment state, not an enforced limit. No new Helius collection was run during this audit.

## Correction

- Added `collector/event-cap.mjs` with a default of 100,000 delivered events.
- The cap parser rejects zero, negative, fractional, malformed and unsafe-integer values rather than silently disabling the cap.
- Parsed Streams now processes the notification that reaches the cap, records a `helius_event_cap_reached` event, marks `helius_event_cap_reached=true` in status, and shuts down with stop reason `helius_event_cap_reached`.
- The configured cap is included in the collector start event and periodic/final `collector_status.json`.
- README wording now describes the configurable enforced cap and clarifies that the client-side estimate is not a substitute for checking Helius dashboard billing.
- Added Node tests for the default, configured value, invalid values and exact threshold behavior; wired them into the validation workflow.

## Validation

- The collector change passed syntax validation in run [#473](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939000012).
- The first run including the new tests exposed an over-escaped digit matcher in the helper. That failure was corrected; it was caught by the new test rather than reaching a collection.
- Corrected validation run [#476](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939063672) completed successfully, including the new Node tests and the existing Python reconstruction suite.

## Operational decision

Do not start the pending metadata-validation collection until run #476 is green. The manual collection workflow now exposes `max_helius_events` as an input. For the first budgeted test, set it to 5,000 delivered events rather than the 100,000 default, and record the actual delivered-event count/estimated credits. The cap limits delivered notifications; it does not guarantee a fixed duration or an exact bill.

No strategy rules, thresholds, wallet behavior or execution permissions were changed. The repository remains paper/research-only; no wallet signing or live trading.


The collection workflow's new `max_helius_events` input and positive-integer validation were added after the initial helper test passed. Its validation run [#478](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51939123244) completed successfully, confirming the workflow input and positive-integer guard.
