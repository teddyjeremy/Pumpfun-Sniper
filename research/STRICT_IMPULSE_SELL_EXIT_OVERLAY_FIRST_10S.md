# Strict early-impulse strategy: reserve-relative sell exit overlay

Date: 2026-12-22  
Status: exploratory replay only; not approved for live use.

## Question

The prior sell-pressure audit showed that reserve-relative sell size describes immediate curve impact. This experiment asks a narrower operational question: after entering the frozen strict early-impulse candidate, can an observed sell exceeding a reserve-relative threshold justify exiting before the baseline +15% take-profit / -8% stop-loss event?

This is an **exit overlay**, not an entry filter. It uses only sells observed after entry and before the baseline exit.

## Frozen base and cohort

The original strict screen was left unchanged:

- Normal mode; Mayhem excluded.
- First 500 ms: at least five unique successful external buy transactions.
- At least four distinct external buyer wallets.
- Zero successful external sell transactions.
- At least 8 SOL external buy volume.
- Largest external buyer at least 4 SOL and at least 40% of external buy volume.
- Creator buy volume no greater than 1 SOL.

The existing profile reconstruction yields nine screen passes: eight entry-eligible launches and one no-entry. Entry is the first external buy at or after 500 ms. Baseline exit is the first observed +15% / -8% crossing, otherwise the last mark within 10 seconds. A simplified 2.5 percentage-point round-trip fee proxy is subtracted.

For each sell after entry, pressure is sell SOL divided by reconstructed pre-sell virtual SOL reserve. TradeEvent reserve values are post-trade, so pre-sell virtual SOL reserve is approximated as post-sell reserve plus the SOL amount paid out by the sell.

## Results

| Exit policy | Entries | Positive | Mean net | Median net | Worst net | Fixed-$1 proxy P&L |
|---|---:|---:|---:|---:|---:|---:|
| Baseline +15% / -8% | 8 | 7 | +17.96% | +17.81% | -12.07% | +$1.4365 |
| Exit on first sell ≥0.5% reserve | 8 | 5 | +13.09% | +12.05% | -4.35% | +$1.0472 |
| Exit on first sell ≥1% reserve | 8 | 6 | +15.65% | +17.81% | -4.35% | +$1.2522 |
| Exit on first sell ≥2% reserve | 8 | 7 | +17.33% | +17.81% | -1.88% | +$1.3867 |
| Exit on first sell ≥5% reserve | 8 | 7 | +17.96% | +17.81% | -12.07% | +$1.4365 |

The 2% trigger materially reduced the worst observed loss from -12.07% to -1.88%, while reducing the mean by only 0.62 percentage points in this tiny cohort. It did not improve total proxy P&L: it reduced it from +$1.4365 to +$1.3867.

## Trade-level interpretation

- **GRsLBC...** was the baseline stop-loss. A sell at about 1.58% of pre-sell reserve occurred while the position was still above entry; the 1% overlay exited at about +6.35% net. A later sell around 2.79% of reserve occurred at about +0.37% net. Thus the 2% trigger avoided the eventual -12.07% stop.
- **8xRHP...** later reached the baseline take-profit, but a sell around 4.95% of reserve occurred first, at about -1.88% net. The 2% overlay exited this future winner early. This is the main cost of the protective trigger.
- **Ai74...** had a sell around 1.44% of reserve while the mark was about -4.35% net. The 1% trigger exited early, but the baseline later reached its take-profit. This shows why a lower threshold can cut winners.
- Four other entry-eligible launches reached their baseline exits without a qualifying sell trigger at the tested threshold, or their qualifying sell occurred after the baseline exit.

## Decision

**Do not promote a reserve-relative sell exit rule yet.** The 2% threshold is worth retaining as a risk-control hypothesis because it improved the worst mark in this eight-trade sample, but it also prematurely exited a winner and slightly reduced aggregate proxy P&L. Thresholds of 0.5% and 1% cut more winners. The 5% trigger did not activate early enough to change the baseline outcomes.

This is a useful risk/return trade-off to investigate, not evidence of an optimal threshold. Do not retune the base strategy around these eight launches.

## Limitations

1. Eight entry-eligible launches from one short session; no independent holdout.
2. Reserve-derived spot marks are not executable $1 bonding-curve fills. A real exit after a sell can suffer additional curve impact, latency and priority fees.
3. The 2.5pp fee haircut is a simplified proxy, not actual fee accounting for each simulated transaction.
4. Receipt-time event ordering and same-slot ordering are not fully resolved.
5. This replay assumes an exit could be submitted immediately after the triggering sell; actual detection and landing delay could materially change the result.
6. Multiple events within one transaction and sparse marks can affect the first-crossing estimate.

## Reproduction

`python analysis/strict-impulse-sell-exit-audit.py price_movement_profile.json`

The script emits trade-level baseline and overlay outcomes plus cohort summaries.



## Benchmark: fixed price stops on the same eight entries

I also tested tighter fixed price stops with the same +15% target, same entry points, same first-crossing convention and same fee proxy. These are not additional data; they are alternative exit policies on the same eight launches.

| Fixed stop | Positive | Mean net | Median net | Worst net | Fixed-$1 proxy P&L |
|---|---:|---:|---:|---:|---:|
| -3% | 7/8 | +18.40% | +17.81% | -8.52% | +$1.472 |
| -4% | 7/8 | +18.40% | +17.81% | -8.52% | +$1.472 |
| -5% | 7/8 | +18.40% | +17.81% | -8.52% | +$1.472 |
| -6% | 7/8 | +18.40% | +17.81% | -8.52% | +$1.472 |
| -8% (baseline) | 7/8 | +17.96% | +17.81% | -12.07% | +$1.436 |
| -10% | 7/8 | +17.58% | +17.81% | -15.09% | +$1.406 |
| -12% | 7/8 | +17.58% | +17.81% | -15.09% | +$1.406 |

The -3% through -6% stops all hit the same observed selloff mark in the sole losing launch, so the observed net exit is -8.52% after the 2.5pp fee proxy. This is a discrete-event mark, not a guaranteed stop fill: the price jumped through the nominal stop level between observed trades.

Compared with these fixed stops, the 2% reserve-relative sell trigger had a less severe worst observed loss (-1.88%) but slightly lower mean and aggregate proxy P&L than the tighter fixed-stop policies. It may therefore be a more targeted risk-control signal, but the sample is far too small to select it over a fixed stop. All policies remain unvalidated.
