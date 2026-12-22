# Fresh-Buyer Exit vs Ordinary Sell: Matched Same-Mint Audit

Date: 2026-12-22  
Source: replay artifact 17475553911, collection run 50889905667  
Scope: normal-mode launches only, Mayhem excluded, first 10 seconds only.

## Question

When the one fresh buyer in the 250–500ms interval later sells, does that sell produce a more adverse price response than an ordinary external sell of similar size on the same mint and at similar bonding-curve depth?

## Target cohort

The exact-one-fresh-buyer condition reproduces 10 candidates from the baseline cohort. Seven of those fresh buyers have a decoded later sell within the 10-second window. The first qualifying-wallet sell after its 250–500ms purchase is the target event.

| Target sells | Result |
|---|---:|
| Exact-one fresh-buyer launches | 10 |
| With later qualifying-wallet sell | 7 |
| Without decoded later sell by 10s | 3 |
| Median sell delay from qualifying buy | 2,625ms |
| Median sell size | 0.0758 SOL |
| Largest sell | 2.3383 SOL |

The largest sell was about 4.95% of pre-sell virtual SOL reserves and implied an approximately 9.65% instantaneous bonding-curve price decline. Yet the observed spot-price path rose about 18.74% over the following 500ms. This illustrates why reserve-implied immediate impact and later market price movement must be kept separate.

Across all seven target sells:
- Median reserve-implied instantaneous curve price change: -0.331%; mean -1.929%.
- Median observed spot-price change from the last mark at/before the sell to the first mark at/after +250ms: -0.093%.
- At +500ms: -0.485%.
- At +1,000ms: -0.163%.

The mean forward returns are sensitive to a few large positive observations. Medians are close to flat/slightly negative.

## Matched ordinary-sell controls

For each target, the control was an external sell on the same mint by another wallet, after 500ms, satisfying:
- sell SOL amount between 0.5x and 2x target size;
- pre-sell virtual SOL reserve depth within 20%;
- event-time distance no greater than the specified symmetric window;
- nearest eligible event selected, with sell-size difference as tie-breaker.

Because the time window is symmetric, a control can occur before the target event. Controls are not randomized. This is a small, descriptive comparison; matched price paths can overlap.

| Maximum event-time distance | Matched pairs | +250ms median paired difference | +500ms median paired difference | +1,000ms median paired difference |
|---:|---:|---:|---:|---:|
| ±250ms | 2 | +6.94 pp | -2.29 pp | -3.05 pp |
| ±500ms | 3 | +4.21 pp | +2.08 pp | -0.15 pp |
| ±1,000ms | 5 | +5.71 pp | +2.08 pp | +0.72 pp |

For the ±500ms match:
- At +250ms, target median forward price change was -0.09%, control median -2.61%; target was higher in all 3 pairs.
- At +500ms, target median was -0.48%, control median -2.57%; target was higher in 2/3 pairs.
- At +1,000ms, target median was -4.95%, control median -5.44%; target was higher in only 1/3 pairs.

At ±1,000ms, five matches were available. Target-vs-control medians were:
- +250ms: +0.88% vs -4.28%;
- +500ms: -0.48% vs +0.13%;
- +1,000ms: +1.95% vs -4.07%.

The longer matching window is less temporally precise and the matched samples at different windows are not identical.

Reserve-implied instantaneous price impact was similar for target and controls:
- ±250ms: target median -1.48%, control median -1.93% (n=2);
- ±500ms: target median -1.19%, control median -1.51% (n=3);
- ±1,000ms: target median -1.19%, control median -1.51% (n=5).

This does not support the idea that the fresh buyer's first exit has uniquely severe instantaneous impact after matching sell size and reserve depth.

## Interpretation

1. The qualifying fresh buyer often exits its measured position within the 10-second window, but that exit is not consistently followed by a worse price path than an ordinary same-mint sell.
2. Matched instantaneous curve impact is similar. The size of a sell relative to bonding-curve depth appears more relevant than the identity of the seller.
3. The apparent advantage for target sells at some forward horizons is not stable across horizons and is based on only 2–5 matched pairs. It is not evidence of a reliable predictive signal.
4. The 2.3383 SOL outlier has substantial instantaneous reserve impact but is followed by an upward observed spot-price path. A simple sell-size alarm would have produced a false positive in this case.

## Limitations

- Seven target sells only; matching yields 2, 3 or 5 pairs depending on the time window.
- Same-mint matching controls for token-specific context but not buyer composition, exact trade ordering, market regime or hidden wallet relationships.
- The symmetric event-time match can select controls before the target; price windows overlap and observations are not independent.
- Receipt timestamps are local confirmed-notification times, not exact chain execution timestamps; same-slot transaction index is unavailable.
- Price marks are sparse and the forward path uses last price at/before the event and first price at/after the horizon.
- Reserve-implied price impact is reconstructed from decoded post-trade virtual reserves and trade amounts; it is not an actual executable quote for a $1 order.
- No $1 execution simulation, priority fees, route latency, failed transactions, sellability or taxes are modeled.

## Decision

Do not create a fresh-buyer-specific sell-exit alarm. The evidence does not show that the qualifying wallet's sell is more harmful than a comparable ordinary sell. Retain sell size relative to virtual SOL reserve depth as a general descriptive feature for future work, not as a validated trading rule.

No new collection or live trading was started.