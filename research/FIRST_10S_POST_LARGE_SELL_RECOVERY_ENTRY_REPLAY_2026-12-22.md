# First-10s Post-Large-Sell Recovery Entry Replay — 2026-12-22

## Objective
Test whether waiting for a large sell shock to recover to its pre-sell price, then entering on the first strictly later external buy, produces favourable outcomes before the launch's first 10 seconds end.

This is a retrospective mark-based replay on the existing Dec 21 and Dec 22 datasets. Mayhem-mode data is excluded. No new Helius collection was performed.

## Signal and execution proxy
1. For each mint, select its first sell of at least 1% of reconstructed pre-sell virtual SOL reserve, occurring by 8 seconds.
2. Require at least one later event. This yields 199 eligible mints on Dec 21 and 56 on Dec 22.
3. Define recovery as the first later price mark, at a strictly greater receipt timestamp and within two seconds of the sell, that returns to or exceeds the reconstructed pre-sell price.
4. After that recovery, enter at the first external buy with a strictly later receipt timestamp, no later than 10 seconds after launch. External means the event user differs from the recorded creator.
5. From the entry mark, monitor strictly later marks until 10 seconds after launch:
   - take profit at +8%;
   - stop loss at -5%;
   - otherwise exit at the last available mark before 10 seconds.
6. Deduct 2.5 percentage points from gross return as a simplified round-trip cost proxy.

The price mark is virtual SOL reserve / virtual token reserve. This is not an executable $1 bonding-curve quote.

## Results

| Metric | Dec 21 | Dec 22 |
|---|---:|---:|
| Eligible first-large-sell mints | 199 | 56 |
| Recovered to pre-sell mark within 2s | 82 | 17 |
| Recovery followed by a strictly later external buy before 10s | 70 | 15 |
| Entry coverage of eligible cohort | 35.2% | 26.8% |
| TP +8% | 35 | 4 |
| SL -5% | 27 | 9 |
| Time exits | 7 | 2 |
| Ambiguous same-receipt-time TP/SL cases excluded | 1 | 0 |
| Mean net proxy return on non-ambiguous entries | -0.43% | -3.27% |
| Median net proxy return | +5.50% | -7.50% |
| Positive net proxy outcomes | 50.7% | 26.7% |

The one Dec 21 ambiguous case had both TP and SL threshold marks sharing a receipt timestamp, so the event ordering was not resolvable. Same-timestamp threshold conflicts were handled as ambiguous rather than assuming a favourable ordering.

## Cost sensitivity

Mean return after applying alternative round-trip cost assumptions:

| Cost assumption | Dec 21 mean | Dec 22 mean |
|---|---:|---:|
| 1.5 percentage points | +0.57% | -2.27% |
| 2.5 percentage points | -0.43% | -3.27% |
| 4.0 percentage points | -1.93% | -4.77% |

The result is not robust to costs even in Dec 21, and Dec 22 is negative at every tested cost.

## Timing
Median delay from recovery mark to entry external buy:
- Dec 21: 582.5ms.
- Dec 22: 426ms.

Median time from the large sell to entry:
- Dec 21: 1,462.5ms.
- Dec 22: 1,393ms.

Mean remaining time from entry to the 10-second deadline:
- Dec 21: 6,585ms.
- Dec 22: 6,398ms.

The signal generally arrives with time remaining, but timing alone does not create positive expectancy.

## Interpretation
- The post-sell recovery plus external-buy confirmation is not a replicated edge.
- Dec 21 is close to flat at the 2.5pp cost proxy and turns negative at 2.5pp; Dec 22 is materially negative.
- The large difference in outcomes between sessions is a warning against selecting thresholds on one session.
- The +8% target is hit frequently in Dec 21 but rarely in Dec 22; the -5% stop dominates Dec 22.
- The strategy only produces entries for 35.2% and 26.8% of eligible sell-shock mints, respectively. This selectivity does not compensate for the lack of out-of-session consistency.

## Data caveats
- Receipt timestamps are local notification receipt times, not exact chain execution times.
- Transaction indices are unavailable. Same-slot ordering is unknown.
- Events sharing a receipt timestamp are not ordered. The replay requires strictly later timestamps for recovery and entry, and flags same-timestamp TP/SL conflicts as ambiguous.
- Reserve-ratio marks are not guaranteed fills. Exact curve quotes, slippage for a fixed $1 order, priority fees, transaction landing latency, failed transactions, and sellability are not modelled.
- The 2.5pp cost deduction is a proxy, not a measured execution cost.
- The cohorts are small and drawn from only two sessions.

## Decision
**Do not promote this module.** Keep it as a rejected/unvalidated research candidate. The immediate mechanical sell-impact relationship remains useful as a risk/depth descriptor, but the tested recovery-entry rule does not demonstrate repeatable positive expectancy. No live trading is justified by these results.


## Diagnostic: does stronger post-recovery buying distinguish TP from SL?

For the selected entries, measured external buy volume and distinct external buyers in the 500ms after the recovery mark. This window overlaps the subsequent TP/SL path, so it is descriptive and cannot be treated as an independent pre-entry predictor.

| Session / outcome | n | Median external buy SOL in 500ms after recovery | Median distinct external buyers | Median first-entry-buy size (SOL) |
|---|---:|---:|---:|---:|
| Dec 21 TP | 35 | 0.848 | 2 | 0.655 |
| Dec 21 SL | 27 | 0.049 | 1 | 0.621 |
| Dec 21 time exit | 7 | 0.000 | 0 | 0.193 |
| Dec 22 TP | 4 | 0.000 | 0 | 0.407 |
| Dec 22 SL | 9 | 0.055 | 1 | 0.121 |
| Dec 22 time exit | 2 | 0.102 | 1 | 0.102 |

Dec 21 winners had more observed post-recovery external flow than stops, but Dec 22 reverses that pattern: its four TP cases had zero median external buy volume in the 500ms window, while the SL group had some. First-buy size also does not show a stable cross-session separator.

**Decision:** do not add a post-recovery volume or buyer-count threshold. The sample is small, the window overlaps the outcome, and the apparent Dec 21 distinction fails replication in Dec 22.
