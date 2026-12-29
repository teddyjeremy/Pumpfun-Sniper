# Run #15 — Creator Sell Absorption Replay

**Run:** [52605413809](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52605413809)  
**Raw artifact:** [pumpfun-raw-52605413809-1](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52605413809/artifacts/18183172109)  
**Reproduction:** `python analysis/run15_creator_sell_absorption_audit.py PATH_TO_RUN15_SESSION`

## Question

Does an original creator sell in the first 10 seconds behave as an automatic warning, or does the subsequent external market response distinguish absorption from distribution?

This is a descriptive, single-run replay. It does not fit thresholds, authorize entries, or establish profitability.

## Cohort and method

The collector recorded 1,068 launch-filter decisions. Of those, 496 mints had usable native-SOL quote TradeEvents and positive virtual reserve snapshots: 57 passed and 439 were rejected. The other decisions did not have a usable SOL reserve path for this comparison.

Creator identity is the original `creator_arg` in the launch record. The create transaction payer is tracked separately and excluded from external flow. The mutable TradeEvent creator field is not used as canonical creator identity.

Only the native-SOL quote sentinel `11111111111111111111111111111111` is included. Reserve-price proxy is `virtual_sol_reserves / virtual_token_reserves`; it is not an executable fill, net PnL, or proof of sellability.

For each mint with an original-creator sell in the first 10 seconds, the replay examines the next five seconds of external trades. It excludes events in the same slot as the creator sell because block time and transaction index are unavailable, so their transaction order cannot be established. Times are local confirmed-notification receipt times, not exact chain execution times.

## Main result: follow-through after creator sell

| Measure | Filter passed | Filter rejected |
|---|---:|---:|
| SOL-path mints | 57 | 439 |
| Original creator sold within first 10s | 22 | 210 |
| Median creator sell / post-sell virtual SOL reserve | 3.33% | 3.36% |
| Creator sells with an external follow-through window | 22 | 158 |
| Positive external net SOL in next 5s | 18/22 (81.8%) | 85/210 (40.5%) |
| Median external unique buyers in next 5s | 9.5 | 2 |
| Median reserve-proxy change in next 5s | +5.45% | -3.95% |
| Positive reserve-proxy change in observed follow-through windows | 15/22 (68.2%) | 65/158 (41.1%) |

The creator sell size relative to the post-sell virtual SOL reserve is nearly identical in the two cohorts. The observable difference is the external response: passed coins more often show positive net external SOL, more distinct external buyers, and a positive reserve-proxy response after the creator sells.

This argues against a blanket creator-sell veto. A more promising hypothesis is that creator distribution is dangerous when it is not absorbed by subsequent external demand. The data do not establish causality: the pass filter already selects coins with stronger early activity, so follow-through differences may partly reflect that selection.

## Broader reserve-proxy path after the 10-second reference

Returns below compare the last observed reserve state at or before each horizon with the last observed state at or before 10 seconds. A mint is included only if it has at least one event at or beyond the horizon.

| Horizon | Passed n | Passed median | Rejected n | Rejected median |
|---|---:|---:|---:|---:|
| 30s | 51 | +0.00% | 342 | +0.00% |
| 60s | 48 | -7.95% | 287 | +0.00% |
| 5m | 33 | -52.98% | 157 | -1.57% |
| 10m | 16 | -56.85% | 85 | -1.32% |
| 15m | 9 | -54.90% | 49 | -9.26% |
| 30m | 0 | — | 0 | — |

The zero medians reflect reserve states that can remain unchanged between trades; they are not evidence of a flat executable price. Long-horizon samples are smaller and selectively active. No 30-minute horizon is available for this run.

## Interpretation

1. **Do not veto solely because the original creator sells.** In the passed cohort, most observed first creator sells were followed by positive external net flow over the next five seconds.
2. **Measure absorption, not just the creator's action.** External net SOL, distinct external buyers, and the reserve response after the sell appear more discriminating than creator sell size alone in this sample.
3. **Do not promote a numeric absorption threshold yet.** This is one run and the pass cohort is only 57 mints with usable SOL reserve paths.
4. **The filter's longer path remains concerning.** The passed cohort's median reserve-proxy return deteriorates materially by five minutes, even though some creator sells are absorbed initially.
5. **No strategy rule is promoted.** These are reserve proxies without verified execution quotes, slippage, priority-fee estimates, or sellability.

## Next experiment

Use a chronological, point-in-time replay on the existing archive adapter and integrated rule strategy. For each eligible decision time, compare:
- no creator sell;
- creator sell followed by positive external net flow and multiple distinct buyers;
- creator sell followed by non-positive external net flow or no meaningful follow-through;
- creator sell followed by a reserve-price decline despite positive flow.

Measure entry opportunities only after the required follow-through has actually occurred, then evaluate the subsequent reserve path and unresolved coverage. Keep a separate chronological holdout. Preserve the distinction between original creator, create payer, current TradeEvent creator and fee payer. Do not use future trades to label a decision-time feature.

**Decision:** creator sell alone is not a veto. Creator sell plus the next observed external-flow response is a hypothesis worth testing; no threshold or entry rule is approved.
