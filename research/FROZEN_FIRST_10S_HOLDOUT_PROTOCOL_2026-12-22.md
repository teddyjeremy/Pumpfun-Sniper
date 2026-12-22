# Frozen First-10s Holdout Protocol

Date frozen: 2026-12-22  
Purpose: obtain one new, untouched normal-mode Pump.fun session and compare it against the previously analyzed Dec 21 baseline using the fixed-$1 curve replay.

## Frozen rules — do not retune on this holdout

### Strict Early Impulse v0.3

Using only the first 500ms after launch notification:
1. At least five successful external buy transactions.
2. At least four distinct external buyers.
3. Zero external sell transactions.
4. At least 8 SOL total external buy volume.
5. Largest external buyer contributes at least 4 SOL and at least 40% of external buy volume.
6. Creator buy volume no more than 1 SOL.

Creator trades are not counted as external buyers or external buy volume. The screen remains unchanged for this holdout. The replay trigger is the first external buy at or after 500ms, with the hypothetical $1 curve buy placed at the first unambiguous later observed reserve state.

### Atomic multi-wallet batch context

One first-500ms transaction containing at least two distinct external buyers. This remains diagnostic context only; it is not an approved entry signal or copy-trading rule.

### Broad external-buy baseline

Every eligible external buy is evaluated as a diagnostic control. It is not a proposed strategy.

## Collection budget

Run .github/workflows/collect-frozen-holdout.yml manually:
- Default duration: 15 minutes.
- Allowed duration: 10–30 minutes.
- Default hard cap: 25,000 Helius Parsed Stream notifications/events.
- Allowed cap: 10,000–30,000.
- Parsed Streams only, confirmed commitment.
- Pump.fun only.
- Mayhem mode excluded fail-closed; unknown mode skipped.
- No automatic RPC gap recovery.
- Ten-second completion tail after the collection duration.
- No wallet connection, signing, or live trading.

The collector stops at the first of the duration plus tail or the hard event cap. Estimated Helius credits are recorded from delivered notifications; actual billing should still be checked in the Helius dashboard.

## Replay procedure

After collection completes, note:
- Collection workflow run ID.
- Exact raw artifact name, normally pumpfun-holdout-raw-RUN_ID-1.

Find the baseline replay artifact from the Dec 21 dataset. It must contain price_movement_profile.json; its name follows the replay workflow pattern pumpfun-replay-audit-SOURCE_RUN_ID.

Then run .github/workflows/replay-frozen-holdout.yml with both run IDs and exact artifact names. It downloads artifacts only; it does not call Helius. It reconstructs the holdout tape and applies the frozen fixed-$1 quote model.

## Execution model

- Fixed $1 stake; approximate sizing conversion $58/SOL (curve calculations remain in lamports and token base units).
- Pump buyExactSolIn quote and constant-product sell quote.
- Per-event protocol and creator fees.
- 65,000 lamports per entry/exit transaction as the base network-fee scenario.
- TP +8%, SL -5%, otherwise last unambiguous state before 10 seconds.
- Same-receipt-time cross-signature states excluded; transaction index is not assumed.
- Configured delays are minimum delays; the first later observed state at/after the delay is used.

The model does not guarantee execution. It omits mempool ordering, actual bot landing latency, rent/account creation costs, failed hypothetical submissions, dynamic priority-fee bidding, platform fees and token sellability. Stop-loss overshoot must be reported, not hidden by assuming fills at the threshold.

## Decision rules

- Do not change thresholds after looking at holdout results.
- Report screen pass count, entry-eligible count, no-entry count, median/mean, positive fraction, TP/SL/time exits, worst trade, and per-delay receipt-gap statistics.
- Compare baseline and holdout separately; do not pool them to conceal a failed replication.
- If the holdout fails, record the failure and do not retune against it. A future new session would be a new validation set.
- Do not combine modules or promote a strategy from this one additional session.

## Workflow files

- Collection: .github/workflows/collect-frozen-holdout.yml
- Replay: .github/workflows/replay-frozen-holdout.yml
- Fixed-$1 replay implementation: analysis/fixed-dollar-curve-replay.py
