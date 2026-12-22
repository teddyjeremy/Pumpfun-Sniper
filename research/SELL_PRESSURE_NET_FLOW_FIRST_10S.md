# Reserve-relative sell pressure and post-sell net flow — first 10 seconds

Date: 2026-12-22

## Question

After a sell hits a normal-mode bonding curve, do reserve-relative sell size and the next 250 ms of net buying / buyer breadth identify genuine absorption and predict the subsequent price path? All measurements are restricted to the first 10 seconds after launch.

## Dataset and method

- One historical replay session from 2026-12-21; this is not an independent-session validation.
- Reconstructed tape, normal mode only, Mayhem excluded.
- 382 mints had at least one valid normal-mode TradeEvent with positive SOL amount and positive virtual reserves.
- 2,650 sell events were usable for this analysis.
- Sell pressure = sell SOL amount divided by estimated pre-sell virtual SOL reserve. Event reserve fields are treated as post-sell state; pre-sell reserve is reconstructed by adding sell SOL back and subtracting sold tokens from virtual token reserve.
- Immediate curve impact compares reconstructed pre-sell and event post-sell reserve price.
- Post-sell net flow and distinct buyer breadth are measured in the next 250 ms. Forward outcomes are measured only after that observation window, using later reserve-derived marks (250 ms and 500 ms forward horizons).
- Event timestamps are collector receipt-relative elapsed times. Original tape does not provide reliable transaction indexes; same-time/same-slot ordering remains ambiguous.

## Mechanical sell impact

| Sell SOL / pre-sell virtual SOL reserve | Sells | Mean immediate impact | Median immediate impact | Median post-sell mark return at 500 ms | Positive at 500 ms |
|---|---:|---:|---:|---:|---:|
| 0–0.1% | 267 | -0.039% | -0.008% | 0.000% | 58.0% |
| 0.1–0.5% | 378 | -0.585% | -0.565% | -0.778% | 35.8% |
| 0.5–1% | 502 | -1.499% | -1.511% | -1.073% | 41.3% |
| 1–2% | 739 | -3.081% | -3.201% | -1.156% | 43.4% |
| 2–5% | 593 | -6.150% | -5.932% | +0.869% | 55.4% |
| >5% | 171 | -17.491% | -13.762% | +5.637% | 63.9% |

Immediate impact behaves as expected mechanically: larger reserve-relative sells produce larger instantaneous curve-price declines. But larger sells do not map monotonically to worse later marks in this sample. The >5% bucket has a better later median, which may reflect selective survival/recovery, event timing, or other confounding—not evidence that large sells are bullish.

## Net flow after the sell: avoid the same-window tautology

Within the 0.1–2% sell-pressure band, 250 ms post-sell net flow was positive for 450 sell events and non-positive for 1,169. If price is measured at the end of the same 250 ms window, positive net flow appears dramatically better. That is not a valid predictive result because the buys used to define net flow also move the price mark being measured.

The stricter test measures price only after the 250 ms flow-observation window:

| 250 ms post-sell condition | Sell events | Forward 250 ms marks | Mean forward return | Median forward return | Positive |
|---|---:|---:|---:|---:|---:|
| Net SOL flow positive | 450 | 283 | +3.418% | -0.318% | 45.9% |
| Net SOL flow non-positive | 1,169 | 368 | +0.519% | -1.577% | 33.7% |
| Positive net flow and ≥2 distinct buyers | 301 | 204 | +2.077% | -0.191% | 47.5% |
| Non-positive net flow and ≥2 distinct buyers | 161 | 124 | -0.365% | -0.358% | 48.4% |

At the 500 ms forward horizon, positive net flow had +0.180% mean, -1.083% median and 40.9% positive; non-positive net flow had +5.174% mean, -1.423% median and 39.9% positive. The mean flips because of a small number of large moves; medians remain negative. Adding a two-buyer breadth condition does not improve the result consistently.

## Decision

- **Reserve-relative sell size is a valid mechanical depth/impact descriptor**, but not yet a profitable entry filter.
- **250 ms positive net flow is a weak short-horizon candidate only**: its forward 250 ms positive rate is higher (45.9% vs 33.7%), but median forward returns are negative in both groups, and the difference is not stable at 500 ms.
- **Buyer breadth did not add reliable predictive value** to the net-flow condition.
- No absorption rule is promoted. Do not combine this module into the winning strategy yet.

## Important limitations

1. One short collection session; thousands of events do not equal thousands of independent launch environments.
2. Reconstructed event receipt order is not chain transaction order. Same-slot ordering and bundle sequencing are unresolved.
3. Outcomes are reserve-derived spot marks, not executable $1 fills; no entry/exit impact, fees, priority fees, latency, failed sell or sellability model is included.
4. The analysis conditions on a sell having occurred and on a later observable mark; this introduces selection and missing-mark effects.
5. This is descriptive event-level analysis, not a launch-level strategy backtest. Multiple sells from one mint are correlated.

## Reproduction

Run:

`python analysis/sell-pressure-netflow-first-10s.py reconstructed_tape.jsonl`

The script writes a JSON summary and JSONL event-level observations in the working directory. The source artifact used for this run was replay artifact 17475553911.
