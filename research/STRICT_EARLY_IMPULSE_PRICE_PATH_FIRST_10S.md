# Strict early-impulse price-path audit — first 10 seconds

Date: 2026-12-22  
Status: historical diagnostic; no live-trading approval.

## Purpose and data

Completed the pending price-path study using existing replay artifact `17475553911` and `price_movement_profile.json`. No new collection was started. All timestamps are local confirmed-notification receipt times, not exact chain execution times.

## Strict screen reconstructed

Normal-mode only; Mayhem excluded. During the first 500ms after launch:
- at least 5 unique successful external buy transactions;
- at least 4 distinct external buyer wallets;
- zero successful external sell transactions;
- at least 8 SOL external buy volume;
- largest external buyer at least 4 SOL and at least 40% of external buy volume;
- creator buy volume no greater than 1 SOL.

Independent TradeEvent reconstruction found **9 screen passes**. One had no subsequent external buy in the retained 10-second tape, leaving **8 entry-eligible launches**. This explains the earlier eight-trade simulation cohort: the ninth screen pass was not an entry under the first-subsequent-external-buy proxy.

## Entry and exit reconstruction

Entry: first external buy after the 500ms decision point. Exit: first observed reserve-derived spot-price mark reaching +15% or −8% relative to entry; otherwise the last observed mark inside the first 10 seconds. Subtract a simplified 2.5-percentage-point round-trip fee proxy.

This is not an actual $1 swap fill simulation. It omits simulated order curve impact, priority fees, failed transactions, sellability, transaction landing time and exact chain ordering. Price marks are irregular and sparse.

## Zero-delay result

| Measure | Result |
|---|---:|
| Screen passes | 9 |
| Entry-eligible launches | 8 |
| TP first | 7/8 |
| SL first | 1/8 |
| Average net return | +17.96% |
| Median net return | +17.81% |
| Aggregate fixed-$1 proxy P&L | +$1.437 |

This closely reproduces the earlier 8-trade result (7/8 positive, approximately +17.90% mean and +$1.432 aggregate). The small difference is from the independent reconstruction's first-observed reserve-spot mark convention, not a second sample.

| Mint prefix | Entry receipt time | First exit | Net proxy return |
|---|---:|---|---:|
| GQ3WhX1d | 3,757ms | TP at 4,151ms | +17.87% |
| 8xRHP2Jy | 1,264ms | TP at 2,060ms | +15.54% |
| Ai74E3BT | 851ms | TP at 2,578ms | +15.07% |
| GRsLBCkM | 1,746ms | SL at 4,161ms | −12.07% |
| FgTDPZHe | 623ms | TP at 843ms | +17.75% |
| CshpoA8G | 641ms | TP at 1,070ms | +29.53% |
| 2Wfx5MxF | 597ms | TP at 998ms | +29.74% |
| 2sopmvY1 | 623ms | TP at 1,058ms | +30.21% |

The ninth screen pass, `4jsDxQbuS`, had no subsequent external buy in the retained tape and is a no-entry.

## Price-path findings

- 7/8 entry-eligible launches experienced at least one 8% drawdown from a post-entry observed high before the 10-second window ended.
- Only 3 of those 7 subsequently reclaimed the prior high within the retained window.
- The single stop-loss case did not reclaim its prior high.
- Several winning trades reached +15% before later sharp reversals. FgTDPZHe, CshpoA8G and 2sopmvY1 are clear examples: the early target was hit, then the later path deteriorated sharply.
- 8xRHP2Jy pulled back and later reclaimed its prior high; the TP was reached at that recovery.
- A general “wait for pullback then buy recovery” rule is not supported: most observed pullbacks did not reclaim their prior highs in the 10-second window.

The useful observation is that a fast exit can capture an impulse before later deterioration. This does not prove +15% is optimal.

## Entry-delay sensitivity

For each delay, entry was moved to the first external buy at or after `500ms + delay`; the same exits and fee proxy were retained.

| Added delay | Eligible entries | TP / SL | Mean net | Median net | Aggregate $1 proxy P&L |
|---|---:|---:|---:|---:|---:|
| 0ms | 8 | 7 / 1 | +17.96% | +17.81% | +$1.437 |
| 100ms | 8 | 7 / 1 | +15.95% | +16.65% | +$1.276 |
| 250ms | 8 | 6 / 2 | +2.65% | +13.89% | +$0.212 |
| 500ms | 7 | 6 / 1 | +12.22% | +13.87% | +$0.855 |

The 250ms result is fragile: one delayed entry moves into a rapid collapse and records approximately −56.58% net under this spot-mark proxy. The 500ms average rises again partly because one launch no longer has a qualifying subsequent buy and is excluded, while another enters at a different point in its path. These rows are not a smooth latency curve and do not prove 500ms is better than 250ms.

On the same seven launches eligible at every delay, mean net proxy returns are +17.99%, +15.69%, +11.11% and +12.22%. This remains a tiny sample with irregular marks and no real transaction fills.

## Decision

1. Keep the strict early-impulse screen frozen as the primary candidate. Do not add pullback/recovery or wallet-cluster rules based on this sample.
2. Keep +15% / −8% as the existing diagnostic exit pair; do not call it optimal.
3. Treat 100ms as a meaningful stress case and 250ms as a severe warning.
4. A screen pass without a subsequent external buy is a no-entry, not a forced trade.
5. Record the first TP/SL crossing and exit time; do not judge a scalp by the final 10-second return after its exit target has already been reached.
6. The decisive next test is an unchanged independent collection session with the same frozen screen and exits, plus actual simulated $1 bonding-curve fills and explicit latency. Do not retune against this session.

## Limitations

One collection session; eight entry-eligible launches; provisional receipt-time ordering; sparse irregular price marks; reserve-derived spot price rather than executable $1 fills; simplified fee proxy; no failed-transaction or sellability modelling. No statistical claim of profitability or optimality is justified.
