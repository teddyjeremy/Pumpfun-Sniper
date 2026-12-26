# Five-Session Dynamic Rule Walk-Forward and Fee-Sensitive Replay

Date: 2026-12-26
Workflow run: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51948355510
Artifact: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51948355510/artifacts/17912755706
Source commit: 850e9a3340686693f45d3cf5f95aef7ea14cb143

## Scope

This run extends the previous four-session chronological dynamic-regime experiment with the completed 2026-12-26 11:13 UTC collection (run 51939600353). It reuses archived data only; no new Helius collection was started.

Five chronological sessions:
1. 2026-12-22 14:35 UTC
2. 2026-12-22 16:19 UTC
3. 2026-12-22 17:19 UTC
4. 2026-12-25 07:51 UTC
5. 2026-12-26 11:13 UTC

The workflow reconstructed exact reserve transitions, generated causal first-10-second feature snapshots, produced strict-chain entry/exit labels at 50/100/200/300 bps adverse slippage per side, and ran the chronological walk-forward.

## Five-session coverage and decisions

Across the five sessions:
- 1,817 launches in collector records.
- 1,312 launches had first-10-second dynamic features.
- 505 launches had no feature rows.
- 26,212 feature snapshots were evaluated at each fee/slippage configuration.
- The policy emitted zero paper candidates and abstained on all 26,212 snapshots at all eight configurations (fixed/event fee mode × four slippage levels).

The fifth session contributed:
- 168 launch records.
- 111 feature-bearing launches and 57 without feature rows.
- 2,210 feature snapshots.

The zero-candidate result is not a reason to loosen the gate. It reflects the prior evidence available at each decision time and the conservative expected-utility rule. The fifth session's outcomes were only added to the evidence ledger after that session's predictions had been emitted, preserving chronological separation.

## Event-fee replay correction

The previous four-session artifact showed event-fee mode producing zero resolved exits. Inspection found that exit fee lookup relied on joining a reserve-chain event back to the raw TradeEvent by source line number. The chain records did not themselves preserve the event fee fields, making the join unnecessarily fragile.

Correction:
- reserve-chain event records now carry fee_basis_points, creator_fee_basis_points, buyback_fee_basis_points and quote-transfer-fee metadata;
- replay uses embedded event fee metadata as a fallback if the source-line join is unavailable;
- a regression test deliberately breaks the line-number join and verifies that event-fee replay still resolves correctly.

Validation passed:
- CI: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51948355417
- Five-session dynamic workflow: https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51948355510 (success).

## All-mint replay results with actual event fee schedules

The diagnostic entry rule is unchanged: after the first two seconds, wait at least two slots beyond the maximum observed first-two-second slot, then enter on the first later external buy. Exits are fixed +8% TP / -5% SL on a later-slot state in the same exact linear reserve chain. These are labels for comparison, not an approved strategy.

Feature-bearing cohort, 1,308 launch labels:

| Adverse slippage per side | Resolved | TP | SL | Unresolved | Mean resolved net | Median resolved net |
|---:|---:|---:|---:|---:|---:|---:|
| 0.5% | 86 | 17 | 69 | 1,222 | -8.32% | -7.14% |
| 1.0% | 120 | 16 | 104 | 1,188 | -6.17% | -5.29% |
| 2.0% | 138 | 8 | 130 | 1,170 | -7.65% | -7.14% |
| 3.0% | 140 | 7 | 133 | 1,168 | -9.13% | -8.98% |

At 1.0% adverse slippage per side, only 120 of 1,308 labels (9.2%) resolve to a continuous-chain TP/SL. The resolved subset has a 13.3% TP share and negative mean/median net outcomes. The remaining 90.8% are unresolved, so resolved-only statistics are selection-biased and are not an unbiased estimate of total expectancy.

The 1.0% result is particularly important: actual event-specific protocol + creator fees produce 104 stop labels and 16 take-profit labels. A constant 95-bps fee assumption would understate the number of stops (70 SL / 17 TP in the same feature-bearing cohort). The event-fee calculation is therefore necessary; a flat fee proxy can materially misstate the risk.

No configuration produced positive resolved mean net returns. Higher slippage increases the number of stop labels and reduces the TP share. This is not evidence of a profitable high-slippage setting.

## Latest session as the fifth chronological test

For the 2026-12-26 session alone, the all-mint event-fee replay at 1.0% adverse slippage per side produced:
- 112 entry attempts.
- 53 resolved exits: 15 TP and 38 SL.
- 59 unresolved exits.
- Mean resolved net: -2.41%.
- Median resolved net: -5.27%.
- TP share among resolved exits: 28.3%.

This is a useful increase in observed exit evidence compared with the earlier sessions, but the resolved subset remains negative and more than half the attempts are unresolved. It does not validate the entry rule.

### Regime breakdown in the latest session

Regime attribution uses the causal 2-second checkpoint (or first available snapshot at/after 1.5 seconds). Event-fee replay at 1.0% slippage:

| Regime at checkpoint | Attempts | TP | SL | Unresolved |
|---|---:|---:|---:|---:|
| Organic expansion | 46 | 6 | 24 | 16 |
| Whale impulse | 35 | 6 | 9 | 20 |
| Exhaustion | 6 | 3 | 3 | 0 |
| Unknown | 20 | 0 | 1 | 19 |
| Coordinated accumulation | 1 | 0 | 0 | 1 |
| Distribution | 1 | 0 | 0 | 1 |

The exhaustion cohort's 3 TP / 3 SL result is only six attempts and is not evidence of a profitable regime. Whale impulse has 15 resolved outcomes and 20 unresolved; organic expansion is negative on its resolved subset. These groups remain research hypotheses, not rules.

## Why this still is not a dynamic strategy

The current evaluator is a dynamic regime classifier and causal normalization harness, but the actual replay labels still use:
- one prescribed entry family;
- a single first-buy-after-two-second-wait entry point;
- fixed +8% TP / -5% SL;
- a fixed hypothetical stake;
- no dynamic trailing, thesis-invalidation or flow-exhaustion exit;
- no volatility/depth-aware position sizing;
- no portfolio exposure or correlated-mint controls.

Therefore, the 26,212 abstentions do not prove dynamic rules cannot work. They show that this specific fixed-entry/fixed-exit label set and current hand-weighted regime experts have not demonstrated positive conservative utility.

## Next experiments — dynamic rules, not threshold tweaking

1. Build a full-lifecycle causal feature tape from the complete captured reserve chains, not just first-10-second snapshots. Include buy/sell intensity, net flow, buyer/seller breadth, flow acceleration/decay, creator/participant flow, reserve depth, price impact, volatility and drawdown as-of each event.
2. On exact linear reserve chains, replay the same entry candidates with several exit families:
   - fixed TP/SL baseline;
   - thesis invalidation (the entry condition ceases to hold);
   - flow reversal / buyer exhaustion;
   - volatility- and depth-aware stop;
   - peak-relative trailing protection;
   - combined exit with explicit maximum-loss safety cap.
3. For each exit, quote the same hypothetical position against the exact reserve state with event-specific fees and multiple slippage assumptions. Preserve unresolved paths as unresolved.
4. Compare fixed stake against depth/volatility/uncertainty-aware sizing and drawdown-based risk reduction.
5. Run market-only, flow-only, regime-only, participant-only, creator-only, execution-only and combined ablations. Participant features must demonstrate incremental value over market/flow baselines.
6. Freeze the five existing sessions for design and validation; use a genuinely later sixth session as the untouched confirmation set. No threshold selection on the sixth session.

## Status

- Five-session chronological dynamic walk-forward: completed successfully.
- Latest 2026-12-26 session integrated: completed.
- Event-fee reserve-chain metadata fallback: implemented and regression-tested.
- Positive paper candidate: none.
- Profitable strategy: not established.
- Dynamic exit families and adaptive sizing: not yet implemented/tested; next core work.
