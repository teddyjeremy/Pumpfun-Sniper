# Run #15 — Creator Sell Absorption and Persistence Replay

**Run:** [52605413809](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52605413809)  
**Raw artifact:** [pumpfun-raw-52605413809-1](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52605413809/artifacts/18183172109)  
**Reproduction:**
- `python analysis/run15_creator_sell_absorption_audit.py PATH_TO_RUN15_SESSION`
- `python analysis/run15_creator_sell_persistence_audit.py PATH_TO_RUN15_SESSION`

## Question

Does an original creator sell in the first 10 seconds behave as an automatic warning, or does the subsequent external market response distinguish absorption from distribution? If early external buying follows the sell, does that demand persist long enough to matter?

This is a descriptive, single-run replay. It does not fit thresholds, authorize entries, or establish profitability.

## Cohort and method

The collector recorded 1,068 launch-filter decisions. Of those, 496 mints had usable native-SOL quote TradeEvents and positive virtual reserve snapshots: 57 passed and 439 were rejected. The other decisions did not have a usable SOL reserve path for this comparison.

Creator identity is the original `creator_arg` in the launch record. The create transaction payer is tracked separately and excluded from external flow. The mutable TradeEvent creator field is not used as canonical creator identity.

Only the native-SOL quote sentinel `11111111111111111111111111111111` is included. Reserve-price proxy is `virtual_sol_reserves / virtual_token_reserves`; it is not an executable fill, net PnL, or proof of sellability.

Times are local confirmed-notification receipt times, not exact chain execution times. For post-sell analysis, events in the same slot as the creator sell are excluded because block time and transaction index are unavailable and same-slot transaction order cannot be established.

## Initial five-second response after creator sell

| Measure | Filter passed | Filter rejected |
|---|---:|---:|
| SOL-path mints | 57 | 439 |
| Original creator sold within first 10s | 22 | 210 |
| Median creator sell / post-sell virtual SOL reserve | 3.33% | 3.36% |
| Mints with external trades in the next 5s | 22 | 158 |
| Positive external net SOL in next 5s | 18/22 (81.8%) | 85/210 (40.5%) |
| Median external unique buyers in next 5s | 9.5 | 2 |
| Median reserve-proxy change in next 5s | +5.45% | -3.95% |
| Positive reserve-proxy change in observed windows | 15/22 (68.2%) | 65/158 (41.1%) |

Creator sell size relative to post-sell virtual SOL reserves is nearly identical in both cohorts. The immediate external response differs: passed coins more often show positive net external SOL, more distinct buyers, and a positive reserve-proxy response.

This argues against a blanket creator-sell veto. But it does not yet prove that the sell was absorbed in a durable way.

## Persistence check: early buying can still precede a collapse

The second replay divides the post-creator-sell period into three receipt-time windows: 0–5 seconds, 5–15 seconds, and 15–30 seconds. It then compares the reserve proxy with the 10-second reference. Horizon samples require at least one observed trade at or beyond the horizon.

Among passed coins with a creator sell in the first 10 seconds:
- 18 had positive external net SOL in the first five seconds.
- 13 of those 18 also had positive external net SOL in the following ten seconds.
- 10 of those 13 still had positive external net SOL during seconds 15–30.

Despite that apparent persistence, the 13-coin group had a **−52.36% median reserve-proxy return at 60 seconds** (13 observations) and **−67.97% at five minutes** (10 observations).

For rejected coins with a creator sell:
- 47 had positive external net SOL in both the first five seconds and the following ten seconds.
- Their median reserve-proxy return was −12.12% at 60 seconds (42 observations) and −56.08% at five minutes (27 observations).

This is a major caution: positive external flow for 15 seconds, and even through the 30-second post-sell window for many coins, did not guarantee durable price support. The first buying response may be a short-lived rebound inside a larger distribution sequence. Do not call it confirmed absorption from a five- or fifteen-second flow check alone.

The passed group is very small. Its 60-second mean was positive despite its negative median, showing that a few large outcomes materially affect averages. The median and full distribution must remain visible.

## Broader reserve-proxy path after the 10-second reference

| Horizon | Passed n | Passed median | Rejected n | Rejected median |
|---|---:|---:|---:|---:|
| 30s | 51 | +0.00% | 342 | +0.00% |
| 60s | 48 | -7.95% | 287 | +0.00% |
| 5m | 33 | -52.98% | 157 | -1.57% |
| 10m | 16 | -56.85% | 85 | -1.32% |
| 15m | 9 | -54.90% | 49 | -9.26% |
| 30m | 0 | — | 0 | — |

Returns compare the last observed reserve state at or before each horizon with the last observed state at or before 10 seconds. Zero medians can reflect unchanged reserve states between trades; they are not evidence of a flat executable price. Long-horizon samples are smaller and selectively active. No 30-minute horizon is available for this run.

## Interpretation

1. **Do not veto solely because the original creator sells.** Creator sell size alone does not distinguish the cohorts here.
2. **Do not treat an immediate positive response as durable absorption.** Even positive external net flow across the first 15–30 seconds was followed by severe median reserve-proxy deterioration in the passed subset.
3. **The next feature to test is demand persistence plus price/reserve response.** Net external SOL must be interpreted together with subsequent sell pressure, reserve impact, and whether the reserve-price path continues to hold.
4. **Do not promote a numeric threshold.** The relevant passed creator-sell subset contains only 22 coins, and the persistent-flow subgroup only 13.
5. **No strategy rule is promoted.** These are reserve proxies without verified execution quotes, slippage, priority-fee estimates, or sellability.

## Next experiment

Use a chronological, point-in-time replay on the existing archive adapter and integrated rule strategy. At each possible decision time, distinguish:
- no creator sell;
- creator sell followed by immediate positive external flow that then fades;
- creator sell followed by sustained external flow with stable/improving reserves;
- creator sell followed by sustained external flow but deteriorating reserves;
- creator sell followed by non-positive external flow.

The entry decision must use only information observed by that decision time. Then evaluate later reserve path, exact successor-state execution where supported, costs, and unresolved coverage. Keep a chronological holdout and do not select thresholds on the same observations used to claim performance. Preserve original creator, create payer, current TradeEvent creator and fee payer as separate identities.

**Decision:** creator sell alone is not a veto. Short-window external buying is not sufficient confirmation either. No entry or exit threshold is approved.
