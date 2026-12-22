# Dec 22 New 30-Minute Dataset: Winning-Rule Search (First 10s)

**Run:** GitHub Actions 51083999841  
**Collection window:** 2026-12-22 14:35:42.827Z–15:05:52.877Z  
**Mode:** Helius Parsed Streams, confirmed commitment; Mayhem excluded  
**Scope:** normal-mode Pump.fun launch first 10 seconds only

## Executive conclusion

The best candidate found in this session is an **early controlled-expansion filter**:

1. Measure the first 2,000ms from launch.
2. Exclude creator trades when calculating external flow.
3. Require external net buying between **0.75 and 3.0 SOL**.
4. Require at least **2 distinct external buyer wallets**.
5. Require reserve-derived price to rise at least **5%** from the first valid mark to the last valid mark in the first 2 seconds.
6. Enter at the first valid reserve mark at or after **2,100ms**.
7. Test an approximate +8% take-profit / -5% stop-loss using a reserve-based constant-product quote proxy and the recorded fee-bps field.

On this dataset, the rule generated **17 evaluable entries**. With a 100ms minimum entry wait after 2 seconds, it produced:
- Mean simulated net return: **+7.41%**
- Median: **+9.62%**
- Positive outcomes: **13/17 (76.5%)**
- Exit outcomes: 13 TP, 3 SL, 1 end-of-window
- Worst observed simulated outcome: **-9.06%**

This is the strongest candidate identified in this dataset so far, not a proven or executable edge. The rule was selected after inspecting the same sample; 17 trades are too few for validation. The execution proxy is not an SDK quote. It does, however, expose an important dynamic pattern: the strongest outcomes were associated with a moderate-to-strong but bounded early external flow, together with a positive initial price response.

## 1. Dataset coverage and quality

Collector status:
- 874 launches detected: 437 Mayhem and 437 normal mode.
- Mayhem launches excluded: 437.
- Retained normal-mode TradeEvents: 2,757 across 411 mints.
- Detailed transaction records retained: 2,118.
- 26 normal launches had no retained TradeEvent tape.
- All retained TradeEvents are marked non-Mayhem.
- 130 records have zero virtual-SOL reserve marks and cannot be used for reserve-derived price calculations.
- 223 mints had at least two positive reserve marks.
- 173 mints had a valid reserve mark at/after 2 seconds and sufficient earlier marks for first-2s features.
- 123 mints had an evaluable entry mark and at least one later valid mark for exit simulation.

Important limitations:
- All TradeEvents have `transaction_index=null`; exact ordering within the same slot is unavailable.
- Event times are local confirmed-notification receipt/collector elapsed times, not block timestamps.
- Reserve-derived prices are spot marks, not guaranteed fills.
- 411 mints with at least one TradeEvent are not equivalent to 411 fully observed first-10s tapes.

## 2. Baseline: buying every eligible coin is poor

Using the first valid reserve mark at/after 2.1s as the hypothetical entry, the 123 evaluable mints had a mean approximate net return of **-3.47%** under the same reserve-based execution proxy and +8%/-5% exit barriers. Only about **28%** finished positive.

The dataset therefore strongly argues against buying broadly at 2 seconds. The entry needs a state filter.

## 3. Candidate rule and results

### Signal features

For each mint, using events received in the first 2,000ms:
- External net SOL flow = external buy SOL minus external sell SOL; creator trades excluded.
- Distinct external buyer count = unique wallets among external buys.
- First-2s price change = last positive reserve-derived price mark in the first 2s divided by the first positive mark, minus one.

Candidate gate:
- `0.75 <= external_net_SOL <= 3.0`
- `distinct_external_buyers >= 2`
- `first_2s_price_change >= +5%`

Entry:
- First valid reserve mark at or after 2,100ms.
- The selected candidate's actual entry marks ranged from about 2.12s to 2.72s; median 2.36s.
- No future information is used in the signal features.

### Approximate execution model

To avoid treating reserve spot-price changes as executable fills, this pass used a constant-product reserve approximation:
- Hypothetical buy size: 0.00625 SOL, a convenient $1-scale proxy; exact USD/SOL conversion is not available in the artifact.
- Buy tokens estimated from virtual SOL/token reserves at the entry mark.
- Hypothetical sell proceeds estimated from later virtual reserves.
- The recorded `fee_basis_points` field is applied to buy and sell sides.
- TP at +8% net PnL; SL at -5% net PnL; otherwise exit at last valid mark in the first-10s tape.
- Stop-loss outcomes are not clipped to -5%; a price gap can produce a much larger realized proxy loss.

### Main results

| Entry wait after 2s | Trades | Mean | Median | Positive | TP / SL / end |
|---|---:|---:|---:|---:|---:|
| 0ms | 17 | +7.91% | +9.73% | 76.5% | 13 / 3 / 1 |
| 100ms | 17 | +7.41% | +9.62% | 76.5% | 13 / 3 / 1 |
| 250ms | 17 | +7.42% | +8.97% | 76.5% | 13 / 3 / 1 |
| 500ms | 17 | +7.61% | +9.62% | 76.5% | 13 / 3 / 1 |
| 750ms | 17 | +3.33% | +8.35% | 64.7% | 11 / 5 / 1 |
| 1,000ms | 17 | +2.26% | +8.32% | 58.8% | 10 / 6 / 1 |
| 1,500ms | 17 | -1.09% | +8.46% | 58.8% | 10 / 6 / 1 |

The candidate tolerates a 100–500ms entry wait in this sample, but performance deteriorates when entry is delayed by 750–1,000ms and turns negative at 1,500ms. The 0ms row is only a reference, not a realistic execution assumption.

### Order-size sensitivity

At 100ms entry wait, the approximate result barely changed for 0.005, 0.00625, 0.01 and 0.02 SOL notional:
- Mean remained about +7.34% to +7.41%.
- Median remained about +9.56% to +9.62%.
- Positive share remained 13/17.
- Worst outcome remained about -9.1%.

This is expected because these order sizes are small relative to the virtual reserves in the evaluated candidates. It does not establish exact $1 execution.

## 4. Why the bounded-flow rule matters

Among candidates with at least +5% first-2s price change, net-flow bins behaved differently:
- 0–0.5 SOL: mixed, small sample.
- 0.5–0.75 SOL: poor; this small band included the session's catastrophic creator-dump loss.
- 0.75–1.0 SOL: modest.
- 1–2 SOL: strongest broad bin.
- 2–3 SOL: positive in a very small sample.
- Above 3 SOL: weak/negative on average.

This supports a hypothesis that the best state is not simply “the more buying the better”. Too little external flow can be fragile; excessive flow can indicate an already crowded or exhausted impulse. The 0.75–3 SOL band is a practical candidate range in this session, not a universal threshold.

The first-2s price response also matters. The positive-price-response filter separates the candidate from many flat or declining launches. It is not enough by itself; the combined flow/price gate is materially more selective.

## 5. Risk findings and failure anatomy

The broader `0.5–3 SOL` net-flow candidate without the 0.75 SOL lower bound included a severe failure:
- Creator sold approximately 19.23 SOL around 3.07s.
- The reserve-derived price collapsed immediately.
- The approximate $1 constant-product simulation recorded roughly **-62.8%**, despite a nominal -5% stop threshold.

Raising the lower flow bound to 0.75 SOL removed that specific mint from the 17-trade candidate cohort. The final cohort's worst observed loss was about -9.1%.

This is not proof that the lower bound protects against creator dumps. The same session contains other creator sells, including some on winning candidates. The important lesson is that stop-losses can gap badly in the first 10 seconds; a nominal stop percentage is not a guaranteed loss cap.

A creator-sell event monitor is a promising separate risk-control experiment, but it must be evaluated with realistic exit delay and reserve impact. Do not assume a creator sale can be exited at the pre-sale mark.

## 6. Exit sensitivity

For the same 17-entry cohort and 100ms entry wait:
- +5% TP / -5% SL: mean about +4.87%.
- +8% TP / -5% SL: mean about +7.41%.
- +10% TP / -5% SL: mean about +8.67%.
- +10% TP / -8% SL: mean about +8.51%.
- +15% TP / -8% SL: mean about +11.77%.
- +20% TP / -10% SL: mean about -1.48%, with worse tail risk.

The +15% result should not be treated as a new recommendation; it is an in-sample exit-grid result. The more important observation is that a very ambitious +20% target increased exposure to sharp reversals and performed poorly.

## 7. Prior candidate comparison

The prior quiet-start / second-wave strategy (quiet first 2s, then a breakout with a 500ms buyer/flow gate) produced only 5 entries in this dataset and all 5 hit the -5% stop under the previous simplified mark-return method. It did not replicate.

The newer early-flow + positive-price-response candidate is materially stronger in this session. The old candidate should not be carried forward unchanged.

## 8. What should be frozen for the next independent test

Do not continue searching thresholds on this same dataset. Freeze this as a candidate for the next untouched session:

- Normal Pump.fun mode only; exclude Mayhem.
- First 2s external net buying: 0.75–3.0 SOL.
- At least 2 distinct external buyers.
- First-2s reserve-derived price change >=+5%.
- Entry at first executable quote after 2s, with a realistic measured delay; 100–500ms are the current sensitivity band, not assumed guaranteed.
- Test +8% TP / -5% SL and retain gap losses rather than clipping them.
- Record exact-size SDK buy and sell quotes, fee components, price impact, priority fees, failed fills and sellability before calling it profitable.

Next session should be a true out-of-sample validation. Do not modify thresholds after seeing its results. If it fails, reject or revise only after recording the failure.

## 9. Final assessment

**Best in-sample candidate:** 0.75–3.0 SOL first-2s external net buying + at least 2 external buyers + at least +5% first-2s reserve-price response, entered at the first valid mark after 2.1s.

The result is promising on 17 entries and remains positive under 100–500ms entry waits in the approximate curve model. It is not yet a validated winning strategy because:
- the sample is small;
- thresholds were selected after inspecting this session;
- the candidate may be concentrated in one short-lived market regime;
- the curve model is approximate, not an SDK quote;
- local receipt timing and missing transaction indices limit ordering precision;
- stop-losses can gap substantially.

Research only; no live trading or signing.
