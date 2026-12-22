# Sell Size Relative to Bonding-Curve Depth: First-10-Second Cross-Section

Date: 2026-12-22  
Source: replay artifact 17475553911, run 50889905667  
Scope: normal-mode only; Mayhem excluded; successful external sells in the first 10 seconds.

## Question

Does sell size relative to bonding-curve depth predict the next 250ms, 500ms or 1,000ms of observed spot-price movement?

For each sell:
- pre-sell virtual SOL reserve = decoded post-sell virtual SOL reserve + SOL amount sold;
- sell/depth = SOL sold / pre-sell virtual SOL reserve;
- reserve-implied instantaneous curve price change is reconstructed from pre/post virtual SOL and token reserves;
- forward spot movement is measured from the last observed spot-price mark at or before the sell receipt time to the first observed mark at or after the stated horizon.

## Coverage

- 466 normal-mode launches in the replay.
- 2,376 successful external sell TradeEvents.
- 217 distinct mints with at least one external sell.
- Mayhem and creator trades excluded; create transactions excluded.
- Individual sells are not independent: multiple events can come from the same mint and wallet.

## Sell size/depth buckets

| SOL sold / pre-sell virtual SOL reserve | Sell events | Mints | Median instantaneous curve impact | +250ms median spot move | +500ms median | +1,000ms median |
|---|---:|---:|---:|---:|---:|---:|
| 0–0.1% | 277 | 120 | -0.008% | -0.01% | -3.16% | -6.55% |
| 0.1–0.5% | 403 | 138 | -0.54% | -1.86% | -2.43% | -3.51% |
| 0.5–1% | 542 | 127 | -1.51% | -1.89% | -2.12% | -3.49% |
| 1–2% | 536 | 123 | -2.84% | -1.88% | -2.61% | -2.93% |
| 2–5% | 491 | 132 | -5.93% | -1.52% | -1.93% | -1.79% |
| 5%+ | 127 | 72 | -12.64% | +0.59% | +0.24% | +0.11% |

The number of events with a usable forward price mark varies by horizon; the complete counts are 237/236/219, 371/348/318, 490/464/424, 480/455/422, 431/421/392 and 113/108/104 respectively for +250ms/+500ms/+1,000ms across the six buckets.

## Main result

Sell size relative to reserve depth is strongly related to the **immediate mechanical curve impact**. Median impact becomes progressively more negative as the sell/depth ratio increases, from essentially zero in the smallest bucket to -12.64% for sells exceeding 5% of pre-sell virtual SOL reserves.

But the subsequent spot-price path is not monotonic. The largest sell/depth bucket has a median post-event move of +0.59% at +250ms, +0.24% at +500ms and +0.11% at +1,000ms. In contrast, some smaller sell buckets have more negative forward medians.

This is not evidence that large sells are bullish. The high-ratio bucket contains only 127 events across 72 mints, and sell events are endogenous: large sells may occur after an upward move, may be absorbed by fresh buying, or may be followed by rapid repricing. The data also has sparse price marks and multiple events per mint.

## Implication for the fresh-buyer exit hypothesis

The fresh buyer's sell does not appear uniquely harmful once compared with ordinary sells of similar size and curve depth. The broader cross-section reinforces the distinction:
- sell/depth is a useful proxy for immediate curve impact;
- it is not, by itself, a reliable predictor of the next 250ms–1,000ms direction.

A more useful future feature would combine sell/depth with subsequent absorption: whether independent buys arrive after the sell, whether the curve price recovers, and whether sell pressure continues. That must be tested without looking beyond the first 10 seconds.

## Limitations

- Receipt times are local confirmed-notification times, not exact chain execution times; same-slot ordering is unavailable.
- Forward movement starts at the last observed spot-price mark at/before the sell and ends at the first mark at/after the horizon; observations are irregular and sparse.
- Multiple sells from the same mint are correlated; these are event-level descriptive statistics, not independent trade samples.
- Reserve-derived instantaneous impact is a curve-state proxy, not an executable quote for a $1 swap.
- No actual $1 swap impact, route latency, priority fees, failed transactions, sellability or taxes are modeled.

## Decision

Do not use a simple sell/depth threshold as a directional exit rule. Keep it as a mechanical impact feature. The next useful research question is whether post-sell buy absorption and price recovery within the first 10 seconds distinguish temporary impact from sustained selling pressure.