# First-10s Sell-Shock Recovery Audit — 2026-12-22

## Scope and question
Measure the immediate price damage from sells and how often the price returns to its pre-sell mark within short horizons. Mayhem-mode launches are excluded. This uses only the Dec 21 and Dec 22 datasets; no new collection.

## Method
- Decoded normal-mode TradeEvents from the Dec 21 reconstructed tape and Dec 22 session.
- Price mark = virtual SOL reserve / virtual token reserve.
- Reconstructed pre-sell reserves:
  - pre-sell virtual SOL = post-sell virtual SOL + SOL out
  - pre-sell virtual token = post-sell virtual token - token amount
- Sell size ratio = SOL out / reconstructed pre-sell virtual SOL reserve.
- Immediate impact compares post-sell price with reconstructed pre-sell price.
- Recovery means a later price mark with a strictly greater receipt timestamp returns to or exceeds the pre-sell price.
- Recovery horizons are 500ms, 1s, 2s and 5s from the sell receipt timestamp.

## Sample
- 3,391 sell events total.
- Dec 21: 2,903 sells across 258 mints.
- Dec 22: 488 sells across 140 mints.

Repeated sells from one mint are not independent observations. Event timestamps are local notification receipt times, not exact chain execution times. Transaction indices were unavailable, so same-slot ordering cannot be reconstructed.

## 1. Immediate impact and two-second recovery

| Sell size / pre-sell virtual SOL reserve | Dec 21 n | Dec 21 median impact | Dec 21 recovered ≤2s | Dec 22 n | Dec 22 median impact | Dec 22 recovered ≤2s |
|---|---:|---:|---:|---:|---:|---:|
| <0.1% | 279 | -0.01% | 65.6% | 33 | -0.01% | 30.3% |
| 0.1–0.5% | 415 | -0.55% | 50.8% | 85 | -0.49% | 35.3% |
| 0.5–1% | 568 | -1.51% | 52.8% | 84 | -1.34% | 25.0% |
| 1–2% | 820 | -3.20% | 49.0% | 96 | -2.80% | 38.5% |
| 2–5% | 640 | -5.91% | 47.7% | 144 | -6.23% | 24.3% |
| >5% | 181 | -13.76% | 43.6% | 46 | -14.85% | 30.4% |

Larger sells create larger immediate mechanical price damage relative to virtual SOL reserve. The largest bucket has a lower two-second recovery rate than the smallest bucket in both sessions, but the relationship is not perfectly monotonic.

## 2. Recovery timing

Percent recovered within 500ms / 1s / 2s / 5s:

### Dec 21
| Sell size | 500ms | 1s | 2s | 5s |
|---|---:|---:|---:|---:|
| <0.1% | 47.0% | 58.1% | 65.6% | 74.2% |
| 0.1–0.5% | 34.2% | 42.7% | 50.8% | 58.6% |
| 0.5–1% | 32.0% | 42.1% | 52.8% | 59.3% |
| 1–2% | 27.7% | 40.6% | 49.0% | 56.8% |
| 2–5% | 28.3% | 36.4% | 47.7% | 54.1% |
| >5% | 22.1% | 32.0% | 43.6% | 54.7% |

### Dec 22
| Sell size | 500ms | 1s | 2s | 5s |
|---|---:|---:|---:|---:|
| <0.1% | 9.1% | 21.2% | 30.3% | 36.4% |
| 0.1–0.5% | 12.9% | 24.7% | 35.3% | 38.8% |
| 0.5–1% | 9.5% | 16.7% | 25.0% | 34.5% |
| 1–2% | 14.6% | 30.2% | 38.5% | 49.0% |
| 2–5% | 9.7% | 15.3% | 24.3% | 28.5% |
| >5% | 15.2% | 21.7% | 30.4% | 37.0% |

Recovery rates are materially lower in Dec 22 across buckets. Treat this as session-regime variation, not a stable threshold effect.

## 3. Per-mint first-large-sell check
To reduce repeated-sell weighting, select only each mint's first sell of at least 1% of pre-sell virtual SOL reserve, no later than second 8, with a later event available:
- Dec 21: 199 mints; 82 (41.2%) recovered within two seconds.
- Dec 22: 56 mints; 17 (30.4%) recovered within two seconds.

Median delay to first subsequent external buy:
- Dec 21: recovered 233ms; not recovered 928ms.
- Dec 22: recovered 416.5ms; not recovered 388ms.

External buying within 500ms after the sell:
| Session / group | Mints with ≥1 external buy | Median external buy volume | Median distinct buyers |
|---|---:|---:|---:|
| Dec 21 recovered | 62.2% | 0.677 SOL | 1 |
| Dec 21 not recovered | 38.5% | 0 SOL | 0 |
| Dec 22 recovered | 47.1% | 0 SOL | 0 |
| Dec 22 not recovered | 35.9% | 0 SOL | 0 |

The Dec 21 timing association does not replicate in Dec 22. Buying in this 500ms window occurs after the sell and overlaps the recovery outcome; it is descriptive/confirmatory, not a pre-sell predictor.

## Limitations
- Reserve-ratio prices are spot marks, not guaranteed fills or executable quotes.
- No transaction index; same-slot ordering is unknown.
- Receipt-time latency and reconnect gaps can distort reaction timing.
- Repeated sell events from one mint create within-mint dependence.
- No exact $1 curve quote, priority fee, transaction landing, failed-sell, or sellability model.
- A 2.5 percentage-point round-trip cost proxy is not a substitute for execution simulation.

## Decision
Keep reserve-relative sell size as a mechanical curve-depth / risk descriptor. Do not promote a sell-size bucket or post-sell buying feature into an entry signal. The next test is a strict event-driven replay of post-sell confirmation and entry, with exits constrained to the first 10 seconds and explicit execution-cost sensitivity.