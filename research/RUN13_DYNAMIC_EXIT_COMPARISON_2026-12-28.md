# Run 13 dynamic-exit comparison — 2026-12-28

## Status

Completed in GitHub Actions run [52258194561](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52258194561), using only the already-approved Run 13 archive from run [52148521337](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52148521337). The full validation job passed, including 244 Python unit tests, archived data preparation, exact reserve reconstruction, and all three dynamic policy replays.

Artifact: `run13-dynamic-exit-comparison` (three JSON files for 50, 100 and 200 bps slippage).

## Cohort and execution protocol

- The cohort uses the collector's recorded `collection_deadline_at`, not the later workflow `ended_at`. A launch is included only when its launch receipt time + 10 minutes is at or before that collection deadline.
- This reproduces the audited 281 complete non-Mayhem launch cohort exactly.
- Only each mint's first ten minutes of TradeEvents are retained. The resulting tape contains 25,755 TradeEvent rows; 25,056 successful positive reserve rows enter the replay loader.
- Reserve chains are reconstructed with exact reserve matching. No disconnected components are stitched.
- Entry rule is unchanged: first external buy after the maximum slot observed in the first two seconds plus a two-slot wait, and strictly before ten seconds. `screen-mode all` applies no v0.2 feature gate.
- 205 mints had usable successful trade rows; 115 had no eligible entry candidate; 90 entries were matched. All 90 entry candidates belonged to a unique linear reserve chain.
- Immutable declared launch-creator identity was available for all 90 entries. No selected entry wallet was the declared launch creator.
- Each policy receives the same 90 entries at every slippage setting.
- Event protocol + creator fees are used. Network cost is fixed at 65,000 lamports per side; stake is $1 at $58/SOL. Adverse slippage is tested at 50, 100 and 200 bps on each side.
- `exit-horizon-ms=0`: the strategy does not exit because a timer expired. Policies reassess on observed chain events. A trigger is filled only at the next eligible executable successor state. If no trigger or valid successor fill is observed by the end of the retained tape, the position remains unresolved.

## Main comparison

Resolved-only net returns are not portfolio returns when unresolved positions remain. The median is included because a small number of large winners can pull the mean upward.

| Policy | Slippage each side | Resolved / 90 | Unresolved | Mean net return (resolved only) | Median net return |
|---|---:|---:|---:|---:|---:|
| Fixed +8% / -5% | 50 bps | 82 | 8 | -0.96% | -6.55% |
| Fixed +8% / -5% | 100 bps | 87 | 3 | -2.55% | -5.83% |
| Fixed +8% / -5% | 200 bps | 88 | 2 | -4.52% | -7.07% |
| Adaptive combined v6, creator-aware | 50 bps | 81 | 9 | +0.56% | -4.83% |
| Adaptive combined v6, creator-aware | 100 bps | 81 | 9 | +0.10% | -5.75% |
| Adaptive combined v6, creator-aware | 200 bps | 84 | 6 | -1.76% | -7.68% |

At the 100 bps baseline, adaptive combined v6 resolved 81 of 90 entries. Its resolved-only mean was approximately +0.10%, but its median was -5.75%. That is not a demonstrated positive edge. At 200 bps it was negative on both mean and median. It is not robust to the tested execution-cost range.

The older v5 fee-independent combined policy was almost identical to v6 on this cohort. Adding immutable launch-creator awareness did not materially change the combined policy's aggregate outcome here. The identity correction is still necessary for correct classification; it should not be mistaken for a performance improvement.

## Why pure trailing and flow-exhaustion results are misleading

At 100 bps:
- Pure trailing resolved only 37/90 entries; 53/90 had no observed exit trigger. Its resolved-only mean was +7.18%.
- Pure flow exhaustion resolved only 40/90; 50/90 had no observed exit trigger. Its resolved-only mean was +41.56%.

Those high conditional means are not evidence of a profitable strategy. More than half of the positions have no observed exit and remain unresolved. We must not assign them a final mark, pretend they were liquidated, or introduce a timed exit merely to make the table complete. They are a materially selected subset of the entries.

## Trigger-to-fill attribution at the 100 bps baseline

Reproducible with `analysis/run13_dynamic_exit_attribution.py` against `policies-100bps.json`. The attribution separates the last observed mark before a trigger, the trigger mark, and the next executable fill.

| v6 exit reason | Count | Previous observed mark | Trigger mark | Previous-to-trigger change | Trigger-to-fill change | Final mean | Final median |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hard loss cap | 29 | -5.25% | -14.05% | -8.80 pp | +2.05 pp | -12.00% | -11.87% |
| Adaptive protective stop | 12 | -3.31% | -6.03% | -2.72 pp | -0.24 pp | -6.27% | -6.73% |
| Entry-thesis invalidation | 18 | -4.99% | -5.36% | -0.37 pp | -0.33 pp | -5.69% | -5.31% |
| Adaptive trailing stop | 17 | +12.59% | +8.06% | -4.54 pp | +0.20 pp | +8.25% | +4.38% |
| Positive-flow exhaustion | 5 | +79.81% | +78.43% | -1.38 pp | +0.24 pp | +78.67% | +15.14% |

Of the 81 resolved v6 exits, 41 had a worse next-state fill than the trigger mark and 40 had a better one. The mean trigger-to-fill change was +0.68 percentage points, while the median was effectively zero. The fill step is variable, but it is not the dominant average loss mechanism in this sample.

The larger issue is the hard-loss-cap group: its last observed mark averaged -5.25%, then the next trigger mark averaged -14.05%. That is an 8.80-point deterioration before the policy can react. The following executable fill recovered about 2.05 points on average, but the final mean remained -12.00%. This is consistent with very fast event-to-event repricing: an event-driven rule cannot react to a price move until an eligible trade state is observed.

The positive-flow-exhaustion group contains only five resolved exits and is heavily skewed: its mean final return (+78.67%) is far above its median (+15.14%). It should not be interpreted as a repeatable edge. The pure flow-exhaustion policy also left 50/90 entries unresolved at 100 bps.

There were nine unresolved v6 entries: six had no observed exit trigger and three had a trigger but no later executable successor. They remain unresolved; no timer or stale mark was added.

## Exact-chain audit of the 29 hard-loss sell events — 2026-12-28

Reconstructed the same complete-ten-minute Run 13 cohort from the original archive and matched each v6 hard-loss trigger back to its exact linear reserve-chain event. The reproducible audit is `analysis/run13_hard_loss_sell_event_audit.py`; its CI run is [52261111840](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52261111840), artifact `run13-hard-loss-sell-event-audit`.

| Measure | Result |
|---|---:|
| v6 hard-loss exits audited | 29 |
| Trigger events that were sells | 29 / 29 |
| Distinct transaction signatures | 29 |
| Same-mint reserve events from previous executable mark through trigger | Exactly 1 in all 29 |
| Trigger within 250ms of previous executable mark | 14 / 29 |
| Trigger within 1,000ms | 22 / 29 |
| Same-slot previous mark and trigger | 8 / 29 |
| Net-mark drop at least 5 percentage points | 19 / 29 |
| Net-mark drop at least 10 percentage points | 9 / 29 |
| Mean / median previous-mark-to-trigger deterioration | -8.80 / -6.28 percentage points |
| Trigger sell size, mean / median | 2.08 / 1.65 SOL |
| Trigger sell size, min / max | 0.43 / 6.54 SOL |
| Sell SOL as share of pre-trade virtual SOL reserve, mean / median / max | 4.73% / 3.36% / 12.17% |

The trigger was one observed sell transaction in each case, not a multi-event sell burst. Exact reserve continuity confirms the previous and trigger events are adjacent in the reconstructed observed curve path. This makes a missed *intermediate reserve-changing TradeEvent* an unlikely explanation for these particular adjacent transitions. It cannot prove that every off-chain notification or non-reserve event was delivered.

The result sharpens the interpretation: the dynamic policy often only sees the loss after a single sell has already moved the bonding curve sharply. The issue is not primarily that the bot waited for a timer. It is that the event-driven exit cannot act before the transaction that causes the move has been observed and incorporated into the curve state.

### What this does and does not tell us about entry selection

This is an outcome-selected sample of 29 losing exits from 90 matched entry attempts. It does **not** establish a pre-entry predictor, nor does it justify blocking coins based on a fixed sell-size threshold.

The research log already contains:
- single-sell and 250ms burst pressure versus virtual SOL depth;
- same-mint matched pressure comparisons;
- absorption and post-sell recovery tests;
- 500ms baseline pre-entry sell-pressure filters;
- buyer-concentration and second-wave persistence checks;
- creator, wallet, and sell-behaviour studies.

Those studies did not establish a profitable standalone sell-pressure or wallet-identity entry rule. Do not repeat those simple thresholds or promote the new 29-exit descriptive result as one. The next useful question is narrower: can information available **before entry** distinguish launches that are vulnerable to a single large curve-moving sell, after controlling for launch age and reserve depth? If the already-collected pre-entry features cannot do that on this cohort, we should not invent a new gate from the 29 post-entry sell events.

## Research decisions

1. **Do not promote any dynamic exit policy.** The integrated v6 policy is near flat on the resolved mean at 100 bps, has a negative median, and turns negative at 200 bps.
2. **Do not promote pure trailing or pure flow exhaustion.** Their unresolved rates make resolved-only returns strongly selection-biased.
3. **Do not tune thresholds from this one collection.** Keep all existing policy formulas frozen for the next diagnostic.
4. **Do not add a max-hold timer.** No-trigger positions remain unresolved. The ten-minute tape boundary is an observation limit, not a strategy exit.
5. **Do not repeat the prior S4/S5 dynamic-exit studies, creator-sell overlays, wallet heuristics, or pullback/reclaim grids.** This Run 13 comparison is new because it applies the already-built event-driven policies to a new archived cohort with corrected creator identity.
6. Keep Session 6 sealed. No new RPC collection, historical backfill, live signing or trading.

## Caveats

- Constant-product reserve quote approximation, not an official Pump SDK quote or confirmed execution.
- Fixed network fee omits priority-fee variability, ATA/rent and some instruction-specific costs.
- Receipt timestamps are observation timestamps, not chain execution timestamps; transaction-index coverage remains incomplete.
- Stop triggers and fills are distinct. The reported fill uses the next eligible state, and the gap can materially worsen realized net return.
- Unresolved paths are neither wins nor losses. Resolved-only summaries are selection-biased when unresolved coverage is material.
- Adaptive volatility/trailing formulas remain research prototypes, not approved risk controls.

## Next diagnostic

Before changing any rule, inspect the 90 entry-level traces for the integrated v6 policy: categorize whether losses came from entry-to-trigger deterioration, trigger-to-fill deterioration, hard-cap activation, thesis invalidation, or missing exit triggers. Report per-policy paired outcomes and coverage using the same 90 entries. This is attribution, not another threshold search.
