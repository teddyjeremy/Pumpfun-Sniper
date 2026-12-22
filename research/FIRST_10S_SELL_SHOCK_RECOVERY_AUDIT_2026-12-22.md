# First-10s Sell Shock and Recovery Audit — 2026-12-22

## Objective

Test whether sell pressure predicts recovery failure, and whether external buying observed immediately after a sell distinguishes recoveries from non-recoveries. This uses only the existing Dec 21 and Dec 22 datasets; no new collection.

## Data and ordering

- Dec 21: 2,903 sell TradeEvents.
- Dec 22: 488 sell TradeEvents.
- Mayhem-mode events excluded.
- Only events within the first 10 seconds of each launch window.
- Event time is local confirmed-notification receipt time, not exact chain execution time.
- Events with the same receipt timestamp are not ordered relative to one another.
- Repeated sell events from the same mint are included; observations are therefore not independent.

For each sell, the post-trade virtual reserves and sold token/received SOL amounts were used to reconstruct the pre-sell reserve ratio and pre-sell price. Sell size is received SOL divided by reconstructed pre-sell virtual SOL reserve. Immediate impact is post-sell reserve-ratio price divided by reconstructed pre-sell price minus one.

A recovery means a strictly later receipt-time price mark within the remaining first 10 seconds reaches or exceeds the reconstructed pre-sell price. This is a mark-based recovery definition, not an executable exit or a guarantee of sellability.

## 1. Immediate impact

| Sell size / pre-sell virtual SOL reserve | Dec 21 n | Dec 21 median impact | Dec 22 n | Dec 22 median impact |
|---|---:|---:|---:|---:|
| <0.1% | 279 | -0.01% | 33 | -0.01% |
| 0.1–0.5% | 415 | -0.55% | 85 | -0.49% |
| 0.5–1% | 568 | -1.51% | 84 | -1.34% |
| 1–2% | 820 | -3.20% | 96 | -2.80% |
| 2–5% | 640 | -5.91% | 144 | -6.23% |
| >5% | 181 | -13.76% | 46 | -14.85% |

This is the strongest replicated result: larger sells relative to curve reserve cause larger immediate mechanical price damage.

## 2. Recovery within two seconds

| Sell size / reserve | Dec 21 recovery rate | Dec 22 recovery rate |
|---|---:|---:|
| <0.1% | 65.6% | 30.3% |
| 0.1–0.5% | 50.8% | 35.3% |
| 0.5–1% | 52.8% | 25.0% |
| 1–2% | 49.0% | 38.5% |
| 2–5% | 47.7% | 24.3% |
| >5% | 43.6% | 30.4% |

The largest sell bucket had a lower two-second recovery rate than the smallest bucket in both sessions. The relationship is not perfectly monotonic, and overall recovery rates differ substantially between sessions. Do not interpret this as a stable predictive model.

## 3. Buying after the sell

Compare external buying during the 500ms strictly after the sell event, split by whether price recovered to the pre-sell level within two seconds.

| Dataset | Recovered within 2s? | n | Median external buy SOL in next 500ms | Median distinct buyers |
|---|---|---:|---:|---:|
| Dec 21 | No | 1,423 | 0.000 | 0 |
| Dec 21 | Yes | 1,480 | 1.023 | 2 |
| Dec 22 | No | 341 | 0.000 | 0 |
| Dec 22 | Yes | 147 | 0.056 | 1 |

This is descriptive, not a clean predictive result: the buying window occurs after the sell and overlaps the two-second recovery window. It therefore cannot be used as evidence that the flow predicts recovery before it happens. It does suggest that recovery marks are often accompanied by renewed external buying.

## 4. Important data and modelling caveats

1. The Dec 21 dataset is much larger, but the two sessions have very different recovery rates and event counts.
2. Repeated sells from one mint are correlated; the row counts are not independent sample sizes.
3. The reconstruction uses receipt-time order. Same-timestamp transactions may be in a different chain order.
4. Transaction indices are unavailable, so exact within-slot order cannot be established.
5. Reserve-ratio price marks are not guaranteed fills.
6. No fixed-$1 bonding-curve quote, priority fee, network latency, transaction failure, or sellability simulation is included.
7. Recovery is defined against the pre-sell mark, not a profitable entry price after costs.
8. A recovery later in the first 10 seconds may be irrelevant if the sell shock occurred near the end of the window.

## Decision

- **Keep:** reserve-relative sell size as a curve-damage / risk descriptor.
- **Do not promote:** a sell-size threshold as a standalone entry veto; the recovery relationship is not sufficiently stable.
- **Do not promote:** post-sell buying as a predictive entry signal; it is measured after the shock and overlaps the recovery outcome.
- **Next test:** evaluate recovery conditional on remaining time in the 10-second window and on the *first* subsequent external buy sequence. Use per-mint clustered summaries rather than treating every sell as independent. Require strictly later receipt timestamps and report sample coverage.

No approved profitable strategy module is added by this audit.
