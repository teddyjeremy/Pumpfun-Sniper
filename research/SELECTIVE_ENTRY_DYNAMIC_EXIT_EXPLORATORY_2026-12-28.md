# Selective entry and event-driven exit exploratory replay — 2026-12-28

## Research objective

The strategy is selective. The objective is not to trade every launch, maximize trades per hour, or make the market-wide average profitable. It is to isolate a small subset of favourable launches and remain flat when no candidate clears the evidence gates.

This report tests one fixed exploratory entry screen and one event-driven exit hypothesis on the existing Session5 and Run13 archives. It is not a live strategy, a profitability claim, or permission to execute trades.

## Frozen research definitions

### Candidate entry screen

- Use the earliest reconstructed linear reserve component per mint.
- Evaluate the decision at chain position 1 (the second observed state in that component).
- Calculate cumulative external net SOL flow from the causal chain prefix, excluding launch creator and event-creator wallets.
- Normalize by current virtual SOL reserves expressed in SOL:

  `cumulative_external_net_sol / (post_virtual_sol_reserves / 1e9)`

- Candidate if the ratio is strictly greater than 2%.
- One decision per mint. Do not count disconnected components from the same mint as independent candidates.

This is a chain-position rule, not a verified launch-age rule. Transaction block-time/transaction-index evidence is not sufficient here to claim that every selected decision meets the desired five-minute maximum entry age.

### Dynamic exit hypothesis

After entry, inspect each later state in the same exact reserve chain. Exit at the first observed state where the most recent five external chain events have non-positive net SOL flow:

`recent_5_event_external_net_sol <= 0`

The five-event window contains the most recent five external events, not necessarily the last five total chain events.

There is no maximum holding time. If the trigger is not observed before the archive ends, the position remains unresolved and is not force-closed or scored as a loss/win.

## Dataset and corrected counts

The paired dataset summaries show:

| Dataset | Exact linear components | Decision states | Resolved states | Isolated components |
|---|---:|---:|---:|---:|
| Session5 | 129 | 10,363 | 10,234 | 19 |
| Run13 | 378 | 41,966 | 41,588 | 0 |

For this experiment, only the earliest per-mint component with a decision at position 1 and a next successor is retained:

| Session | Unique-mint position-1 decisions | Resolved first-successor outcomes | Candidates at >2% |
|---|---:|---:|---:|
| Session5 | 84 | 84 | 41 |
| Run13 | 282 | 282 | 103 |

Correction to earlier conversational shorthand: the relevant unique-mint sample sizes are **84 for Session5 and 282 for Run13**, not 97 and 321. The 97/321-style counts were not the correct resolved decision denominators.

## Entry screen results

First-successor net returns include observed protocol and creator fees and deduct a fixed 65,000-lamport network-fee proxy on each side (about 75.4 bps round trip at the illustrative 0.017241379 SOL stake). They do not include priority fees beyond that proxy, actual impact, slippage haircuts, failed transactions, or quote-to-fill delay.

| Session | Cohort | N | Mean net bps | Median net bps | Positive rate |
|---|---|---:|---:|---:|---:|
| Session5 | All eligible | 84 | -107.8 | -321.1 | 33.3% |
| Session5 | >2% candidate | 41 | +139.4 | +47.7 | 58.5% |
| Run13 | All eligible | 282 | -155.3 | -309.7 | 29.1% |
| Run13 | >2% candidate | 103 | +170.8 | +145.6 | 68.0% |

The 2% screen materially improves the first-successor cohort in both datasets, while rejecting more than half the Session5 opportunities and nearly two thirds of Run13 opportunities. It is a candidate-screen hypothesis, not an approved entry rule.

The Session5 candidate cohort remains weak in the downside tail: p10 approximately -411 bps and worst observed outcome approximately -1,468 bps after the simple network-fee proxy. Run13 candidate p10 is approximately -426 bps and worst approximately -1,309 bps. A positive average does not remove severe individual losses.

## Dynamic exit results

The dynamic exit is compared with selling at the first observed successor. All values below include the same protocol/creator fee treatment and simple round-trip network-fee proxy.

| Session | Exit approach | Resolved exits | Unresolved | Mean net bps | Median net bps | Positive rate |
|---|---|---:|---:|---:|---:|---:|
| Session5 | First successor | 41 | 0 | +139 | +48 | 58.5% |
| Session5 | Recent-five flow exhaustion | 41 | 0 | +2,090 | +862 | 73.2% |
| Run13 | First successor | 103 | 0 | +171 | +146 | 68.0% |
| Run13 | Recent-five flow exhaustion | 97 | 6 | +2,465 | +630 | 60.8% |

The flow-exhaustion exit triggered after a median of 11 later chain states in Session5 and 9 in Run13. These are event counts, **not elapsed seconds**. Six Run13 candidates had no observed trigger by archive end and remain unresolved.

The mean is strongly right-skewed. The five largest positive Session5 outcomes account for about 56% of the cohort's positive-return sum; the five largest Run13 outcomes account for about 29%. The lower tail remains severe: Session5 p10 about -974 bps, worst about -6,131 bps; Run13 p10 about -1,603 bps, worst about -4,532 bps. These are not safe or stable return distributions.

A simple alternative exit that waited for cumulative normalized buying pressure to fall back below its entry threshold was poor in both sessions: resolved exits were deeply negative with no positive outcomes in this exploratory sample. Cumulative flow is therefore a candidate-entry context, while short-window flow exhaustion is the more promising exit hypothesis to investigate.

## Chronology and validation warning

Session5's source archive predates Run13. The 2% threshold was first explored while inspecting Run13, then applied retrospectively to Session5. Therefore Session5 is **not** a forward holdout for that threshold. Both datasets have now been inspected, and the recent-five exit trigger was explored after inspecting both. The apparent consistency is useful for hypothesis generation but is not independent out-of-sample validation.

The chronological half-splits within each session are also not independent holdouts. They are descriptive stability checks only.

## Why this is not yet a profitable strategy

1. Constant-product reserve quotes are approximations, not official Pump.fun SDK quotes or signed fills.
2. A sell is assumed possible at the observed reserve state; actual execution occurs later and may suffer price impact, slippage, priority fees, failed transactions, or unavailable liquidity.
3. The fixed network-fee proxy is not a complete transaction-cost model.
4. The decision at chain position 1 has not been verified against the intended launch-age entry limit.
5. The screen has not yet been combined with the fail-closed security, sellability, execution-cost, and portfolio-capacity contract.
6. The dynamic exit trigger is selected on already-inspected data; it requires a frozen future-session test.
7. No whole-portfolio replay has yet handled concurrent candidates, capital reservations, simultaneous exit pressure, or opportunity overlap.

## Next experiment

1. Preserve the >2% entry feature and recent-five non-positive-flow exit as **frozen hypotheses**, not live rules.
2. Locate an already archived, chronologically later, raw session that has not been used to choose either threshold. Do not perform RPC collection or backfill.
3. Rebuild its paired SOL-only exact reserve chains and wallet as-of context from the immutable archive.
4. Run the frozen entry/exit definitions without tuning. Report candidate count, candidate coverage, unresolved positions, net return distribution, downside tail, and cost sensitivity.
5. Add the five-minute launch-age eligibility and security/sellability/execution/capacity gates only where the archive contains valid point-in-time evidence. Unknown remains abstain.
6. If the frozen rules survive that test, proceed to a chronological whole-portfolio replay and then compare dynamic continuation-value exits against the recent-five flow-exhaustion baseline.

Do not target a minimum trade count. Five qualifying opportunities in an hour would be acceptable; zero is also acceptable when no candidate clears the gates.

No new RPC, backfill, live trading, signing, deployment, or Session6 access was used. Existing archives remain unchanged.


## Exit confirmation sensitivity

The paired dataset now records both the recent-five external buy count and sell count, plus the number of external events actually present in the window. The replay requires a **complete five-external-event window** before any flow-exhaustion trigger can fire; a shorter partial window is not treated as five events.

A second variant required at least two external sells within that same five-event window, in addition to non-positive net flow:

| Session | Exit variant | Resolved / candidate | Mean net bps | Median net bps | Positive rate | p10 net bps | CVaR10 net bps |
|---|---|---:|---:|---:|---:|---:|---:|
| Session5 | Non-positive flow, full window | 41 / 41 | +2,090 | +862 | 73.2% | -974 | -2,228 |
| Session5 | Same + at least 2 sells | 41 / 41 | +2,138 | +862 | 65.9% | -653 | -2,164 |
| Run13 | Non-positive flow, full window | 97 / 103 | +2,465 | +629 | 60.8% | -1,603 | -2,479 |
| Run13 | Same + at least 2 sells | 96 / 103 | +2,417 | +685 | 61.5% | -1,612 | -2,650 |

The extra sell-count condition does not improve all measures consistently. It slightly improves some Session5 downside quantiles but reduces the positive rate; Run13 shows mixed or slightly weaker tail results. **Do not promote the two-sell condition as a required rule.** Keep it as a sensitivity feature for later frozen testing.

The full-window check did not change the reported resolved counts or outcomes in these two archives, which means the previously observed triggers already had five external events available. It is still necessary to enforce the condition so future or partial data cannot trigger prematurely.

## Latest implementation and validation

- Added `analysis/dynamic_strategy_selective_replay.py` and `tests/test_dynamic_strategy_selective_replay.py`.
- Added causal recent-five external buy/sell counts and window completeness to `analysis/dynamic_strategy_paired_dataset.py`.
- Extended the archive-only workflow to replay both the base trigger and the two-sell sensitivity variant for Run13 and Session5.
- The latest full repository validation completed with **376 tests passed, 5 skipped**.
- The paired Run13 and Session5 archive workflow completed successfully, including both replay variants.
- No new RPC or backfill was used.
