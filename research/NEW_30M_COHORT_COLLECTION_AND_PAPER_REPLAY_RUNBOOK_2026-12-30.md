# New 30-Minute Cohort: Collection and Paper Replay Runbook

Date: 2026-12-30
Repository: `teddyjeremy/Pumpfun-Sniper`
Branch: `main`
Frozen strategy: `research/FROZEN_TRADER_RULEBOOK_30M_COHORT_V0_1_2026-12-30.md` (Section 16 numeric baseline)

## 1. Collection run — fixed inputs

Use the existing **Collect Pump.fun data** workflow:

- `duration_minutes = 30`: discover launches for 30 minutes.
- `collector_mode = parsed`: Helius Parsed Streams, confirmed commitment.
- `trade_event_capture_seconds = 1800`: retain each eligible normal-mode mint's TradeEvent tape for 30 minutes after its launch.
- Do not select standard mode for this cohort.
- Do not change the strategy thresholds during collection.

The collector intentionally stays open beyond the 30-minute launch-discovery window until the last eligible mint's 30-minute capture expires, plus its completion tail. A run can therefore take up to approximately 60 minutes plus reconnect/drain overhead.

## 2. What is retained

Expected artifact directory contains:

- `launches.jsonl`: launch, mint, bonding curve, creator fields and launch eligibility.
- `trade_events.jsonl`: decoded Pump.fun TradeEvents for each eligible normal-mode mint during its per-mint capture window. This includes user, buy/sell, SOL/token amounts, quote mint, reserve fields, fee fields, creator event value, slot and receipt time.
- `events.jsonl`: stream health, filter decisions, reconnects, exclusions and event summaries.
- `raw_transactions.jsonl`: full parsed transaction payloads for the existing 2-second selected cohort.
- `collector_status.json`: capture duration, counts, reconnects and final stop reason.

The current first-2-second detailed-payload filter is unchanged: at least 5 successful buys, 4 distinct buyers and at most 1 sell. It is a **storage/detail-selection rule**, not the strategy entry rule. Compact TradeEvents are retained for the 30-minute tape independently of that decision. Do not mistake a filter rejection for a strategy loss or a no-signal coin.

## 3. Cohort integrity checks before replay

Reject or mark incomplete any mint/session with:

1. Missing mint or launch timestamp.
2. Mayhem mode true or unknown.
3. Missing/invalid TradeEvent timestamps or duplicate event identity not reconciled.
4. Capture duration below 1,800 seconds without an explicit stream/session termination explanation.
5. Unresolved reconnect gaps that overlap the signal or position lifecycle.
6. Non-continuous reserve chain, ambiguous same-slot ordering, or missing buy/sell direction/amount.
7. Migration during the capture: stop the bonding-curve strategy at migration and classify post-migration observations separately.

Use local confirmed-notification receipt time consistently for this cohort. Do not mix it with block time or assume it is exact execution time. Preserve slot and transaction metadata when available. Any replay whose entry/exit depends on ambiguous event order is unresolved, not a fabricated fill.

## 4. Paper replay — frozen baseline

Replay the Section 16 rules unchanged across every research-eligible mint:

- Family A: independent-demand continuation.
- Family B: post-sell absorption.
- Family C: pullback/reclaim.
- Family-specific exact thresholds and arbitration are taken from Section 16 of the frozen rulebook.
- Apply G0–G3 hard gates, wallet/creator checks, quote freshness, impact and conservative net reward/risk checks.
- Paper notional: $1 equivalent per position; maximum 3 simultaneous positions; one position per mint; no averaging down.
- Apply the frozen structural, distribution, buyer-failure, hard-loss, trailing, profit-lock and time exits.
- Stop the bonding-curve replay at migration.

Run and report A-only, B-only, C-only and Combined against the old-strict comparator on the exact same tapes. Do not tune thresholds until the frozen baseline has a complete report.

## 5. Required ledgers

Every signal must receive a row, including signals that do not become paper positions:

- `signals.jsonl`: mint, family, as-of time/slot, each threshold value, pass/fail/unknown reason, hard-gate result and candidate arbitration.
- `paper_trades.jsonl`: entry trigger, entry quote/reserve, simulated fill, size, exit trigger, exit quote/reserve, simulated fill, gross/net PnL, fees, slippage, holding time and final state.
- `missed_opportunities.jsonl`: blocked/capacity/rejected signals and whether a later **executable** entry/exit sequence would have been profitable after the same cost model.
- `unresolved.jsonl`: missing quote, ambiguous ordering, capture gaps, migration ambiguity and any unavailable evidence.
- `summary.json`: trades, wins/losses, net expectancy, profit factor, drawdown, exposure, family breakdown, reason-code counts, fee/slippage contribution, missed profitable opportunities, missed losses and unresolved count.

A chart-only price increase is not a missed profitable trade. A missed opportunity requires a plausible entry and exit supported by reserve-based executable quotes and the same fees, slippage, latency and impact assumptions used for taken paper trades.

## 6. Improvement loop

1. Freeze and report V0.2 baseline first.
2. Inspect every loss and every missed profitable opportunity.
3. Attribute each outcome to entry family, wallet concentration, creator distribution, curve/reserve movement, quote impact, latency, fee drag, migration and portfolio-capacity conflict.
4. Change one mechanism per version. Keep V0.2 results immutable and run V0.3 on the same tapes.
5. Report both improvements and regressions: net expectancy, drawdown, trade count, missed winners and missed losses.
6. No online self-learning and no changing thresholds during a capture.

## 7. Known limitation to disclose in every report

The compact TradeEvent tape contains per-trade user and curve/fee fields, but the full parsed transaction payload is currently retained only for the existing 2-second detailed-selection cohort. Wallet identity and concentration rules can be evaluated from TradeEvent users and launch creator attribution where evidence is complete; signer/fee-payer/transfer-level wallet-network claims must be marked unavailable for mints without full raw payloads. Never silently substitute one identity field for another.

## 8. Run acceptance

A collection is not “ready” merely because GitHub Actions says success. It is ready for replay only after the artifact is downloaded and the cohort-integrity checks above pass. Record the exact workflow run ID, artifact name, eligible mint count, per-mint event count, capture coverage and unresolved gaps in the replay report.
