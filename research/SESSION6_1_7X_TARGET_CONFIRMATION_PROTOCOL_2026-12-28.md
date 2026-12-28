# Session 6 1.7x net-target confirmation — supplementary preregistration

**Protocol version:** 1.0  
**Frozen:** 2026-12-28, after Run 13 development analysis and before opening Session 6  
**Status:** Do not execute until the exact Session 6 source artifact is identified and its integrity/completeness is verified.

## Purpose

One-shot confirmation of whether early external-buy entries can reach a **1.70x net return multiple** within 60 seconds or 5 minutes. This is a target-reachability test, not a strategy approval or a live-trading authorization.

Run 13 is development data. Its results must not be retuned against Session 6.

## Frozen candidate universe

- Normal-mode / non-Mayhem launches only.
- Require a valid observation at the relevant fixed snapshot.
- Use only a single exact linear reserve component for the mint; do not stitch disconnected components, branches, cycles or ambiguous paths.
- Reconstruct the exact reserve chain first, then collapse same-signature events to the final same-mint transaction state.
- Entry must be the first successful external buy after the snapshot's latest observed slot plus at least two slots, strictly before 10,000ms after launch.
- A wallet is external only if it differs from both the immutable declared launch creator and the per-TradeEvent creator role. Fail closed if the declared launch creator is missing.
- Retain all no-entry, missing-fee, fragmented-chain, incomplete-horizon and resolved cases. Unknown is never counted as a miss.

## Frozen snapshots and horizons

Evaluate all four snapshots; do not select a preferred snapshot using Session 6:
- 500ms
- 1,000ms
- 1,500ms
- 2,000ms

Evaluate two fixed hold horizons:
- 60,000ms after entry
- 300,000ms after entry

## Entry and net-return calculation

- Stake: $1 converted at $58/SOL.
- Buy quote: post-reserve state of the selected entry TradeEvent.
- Pump fees: protocol plus creator fee basis points from the corresponding TradeEvent.
- Adverse slippage: 100 bps on both buy and sell.
- Network fees: transaction_fee_lamports from the actual entry and exit TradeEvents.
- Net multiple at each valid same-component mark:
  `(sell_proceeds_after_pump_fee_and_slippage - entry_transaction_fee - exit_transaction_fee) / stake_lamports`.
- A confirmed 1.70x touch occurs if a valid mark at or before the horizon produces net multiple >= 1.70.
- Also record the first valid mark with net multiple <= 0.95 (a -5% net stop) and the first 1.70x target mark. Classify target-before-stop, stop-before-target, same-mark, target-without-prior-stop, or neither observed. A target reached only after the -5% stop is not a viable target-first path under this risk limit.
- The first observed valid mark at or after the horizon is the deadline mark. A target touch exactly at the deadline counts; a mark arriving after the deadline is only a delayed time-exit mark and does not count as a within-horizon touch.
- A non-touch is confirmed only if the entry's exact linear component has a valid first observed mark at or after the full horizon.
- If the exact component has no valid deadline mark, classify the non-touch as unknown/incomplete, not failure.

## Primary reporting

For each snapshot and horizon, report:
- candidate mints, actual entry attempts and no-entry abstentions;
- confirmed 1.70x touches;
- confirmed non-touches with a valid deadline mark;
- unknown/incomplete paths;
- entry-fee / quote failures;
- median and 90th-percentile maximum observed net multiple, clearly labelled as observed-path-only where coverage is incomplete.

Also report the matched mint set that has an eligible entry at all four snapshots. Keep each snapshot's entry and outcome paired by mint. Do not pool repeated snapshot entries as independent observations.

## Stop conditions

Do not run if:
- the Session 6 source run/artifact cannot be identified unambiguously;
- the artifact is incomplete, expired, or missing launches, events and trade_events;
- declared launch-creator identity cannot be established;
- the exact linear reserve chain or transaction-signature collapse is not applied;
- fee or deadline marks are missing and would have to be inferred.

## Prohibited actions

- No threshold fitting, feature selection, or snapshot selection on Session 6.
- No replacing unknown outcomes with zero, loss, or last-seen stale prices.
- No disconnected-state substitution.
- No rerunning variants to select a favourable result.
- No new Helius/RPC collection or historical backfill.
- No live trading, wallet signing, or execution changes.

## Interpretation

A few confirmed target touches do not prove that a rule selects them. The primary result is the confirmed-touch count alongside the complete non-touch and unknown denominators. Even a replicated reachability rate is not evidence of positive portfolio expectancy without a separately frozen entry/exit and execution-cost model.
