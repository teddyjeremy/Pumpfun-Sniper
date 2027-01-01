# Official Pump SDK Per-Launch Quote Capture — 2027-01-01

## Objective

Integrate the existing pinned read-only Pump SDK quote harness into the Parsed Streams launch collector without signing, simulating, or submitting transactions. Preserve the actual quote snapshot time and bank context so the full eligibility gate can reject quotes that arrive after the strategy decision or are stale.

## Implementation

### Launch-time capture

Added `collector/sdk-quote-capture.mjs`. At normal-mode Pump.fun launch detection, Parsed Streams starts a bounded child process running the pinned official SDK harness. It uses the configured Helius RPC key and requests a 0.015 SOL exact-in buy quote by default (configurable with `SDK_QUOTE_BUY_LAMPORTS`). The process is read-only and is killed after 2.5 seconds.

The collector writes each result to `sdk_quote_observations.jsonl`, preserving:
- Launch signature and launch slot.
- Local request timestamp and request slot.
- SDK observation timestamp and snapshot slot.
- Pinned SDK version, quote mint and token program.
- Hashes and raw bytes of mint, bonding curve, global and fee-config account states.
- Exact buy input and SDK-computed token output.
- Independent sell quote for the same token amount as the buy output.

Observations completed after the two-second decision boundary are not eligible as decision-time evidence. The gate's existing as-of timestamp and slot selection excludes them. Quote failures remain unknown.

### Quote harness changes

The harness now automatically computes a sell quote for the buy-output token amount when a buy amount is supplied without a separate sell amount. This is explicitly labelled an independent current-state sell quote, not a post-buy round trip.

The SDK quote schema now carries an observation timestamp. No transaction is signed or sent.

### Conservative execution-evidence adapter

Added `analysis/build_sdk_execution_evidence.py`. It translates only valid, pre-decision, same-bank-context official SDK observations into indicative buy/sell quote statuses.

It deliberately leaves these fields UNKNOWN:
- Buy/sell price impact.
- Round-trip impact.
- Net reward/risk.

The adapter requires quote age <=1,000 ms and both quote sides. The production gate therefore cannot approve a candidate based only on two indicative SDK calculations. A real transaction simulation or defensible post-buy curve/exit model, fee accounting and execution-risk evidence are still required.

### Workflow integration

The collection workflow now:
- Installs pinned SDK dependencies before Parsed Streams collection.
- Runs SDK harness unit tests.
- Starts per-launch quote capture through the collector.
- Builds `execution_evidence.jsonl` from raw SDK observations before running the full eligibility gate.
- Includes raw quote observations in the uploaded collection artifact.

## Validation

- Full eligibility gate and adapter tests: run 53168777327, success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53168777327
- Collector validation: run 53168777289, success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53168777289
- Official SDK harness tests: run 53168678112, success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53168678112
- Earlier collector syntax/regression run: 53168678068, success.
  https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/53168678068

An earlier adapter test correctly exposed that the adapter was not independently enforcing the one-second freshness limit. The adapter was corrected to enforce <=1,000 ms itself, and the later full-gate run passed.

## Limitations and next work

1. The SDK's independent current-state sell quote is not a same-position post-buy round trip. No position is opened.
2. A quote response that arrives after the two-second strategy decision is retained for diagnostics but excluded from eligibility.
3. Price impact and net reward/risk remain unknown; the execution gate remains fail-closed.
4. The quote RPC call is launched concurrently with launch security snapshot work. Its timing, response rate, and quote-age distribution must be measured on a fresh collection before assuming it is fast enough.
5. Market-cap USD and 30-second USD-volume evidence are still missing.
6. Creator-distribution coverage and provider-backed gap-free stream completeness remain unresolved. Both continue to block production eligibility.
7. No fresh collection, strategy replay, wallet replay, or live transaction was run as part of this integration.

This is an evidence-capture improvement, not strategy approval or proof of executable profitability.
