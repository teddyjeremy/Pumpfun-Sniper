# First-10-Second Collection Filter v0.2

## Evidence used

Replay artifact `17465994662`, containing 1,373 launch windows. The replay uses local confirmed-notification receipt times, not exact chain execution order.

## First-two-second distribution

| Metric | Median | P90 |
|---|---:|---:|
| Successful non-creator buy transactions with matching mint transfer and buyer native outflow | 1 | 5 |
| Distinct qualifying buyers | 1 | 6 |
| Successful non-creator sells with matching mint transfer | 0 | 2 |

39.8% of launches had zero qualifying buys in the first two seconds. 54.0% had zero qualifying sells.

## Threshold comparison

| Rule (first 2s) | Candidates | Retention | Median 10s buys | Median 10s sells | Median 10s net buy count | Positive 10s net buy count |
|---|---:|---:|---:|---:|---:|---:|
| At least 3 buys, 3 buyers, at most 1 sell | 127 | 9.25% | 10 | 7 | 3 | 72.4% |
| At least 5 buys, 4 buyers, at most 1 sell | 58 | 4.22% | 14 | 6.5 | 7.5 | 89.7% |

Across all 1,373 launches, median 10s net buy count was 0 and 49.2% had more qualifying buys than sells. The stricter first-two-second screen selects a smaller cohort with stronger subsequent buy-count imbalance in this sample.

## Collection behavior

- Retain each launch record.
- Retain detailed transaction payloads for every launch during its first 2 seconds.
- At the first observed transaction after the 2-second decision point, evaluate the threshold.
- Retain detailed transaction payloads after the decision only for launches that pass.
- Keep rejected launches' first-two-second evidence so the filter can be audited and recalibrated.

## Interpretation limits

- This reduces detailed transaction retention and replay volume. The program-wide Helius subscription still receives notifications, so it does not by itself reduce subscription traffic or provider usage.
- The first 2 seconds are measured using local confirmed-notification receipt timestamps; same-slot chain ordering is unavailable.
- Native outflow from a token recipient is a buyer-evidence proxy, not verified swap cost.
- Buy/sell counts are transaction classifications with matching mint-transfer evidence, not exact traded SOL/token amounts.
- Positive buy-count imbalance is not price appreciation, executable return, or profitability. Price reconstruction and execution-cost validation are still required.

## Selected experimental filter

Use at least 5 successful non-creator buy transactions, at least 4 distinct qualifying buyers, and no more than 1 successful non-creator sell transaction within the first 2,000 ms. This is a research cohort filter, not a live trading instruction.