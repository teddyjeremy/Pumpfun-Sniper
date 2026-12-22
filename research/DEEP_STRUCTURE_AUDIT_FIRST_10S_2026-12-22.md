# Deep first-10-second structure audit — 2026-12-22

## Objective

Investigate interactions among early price structure, external flow, wallet/slot arrival patterns, creator flow, bonding-curve depth and execution timing. Search for a selective first-10-second rule that transfers across the Dec 21 and Dec 22 collection sessions.

This is a research audit, not an approved strategy or live-trading specification.

## Data and limitations

- **Dec 21:** 364 normal-mode mints with usable decoded TradeEvent price data; 250 had at least two usable marks.
- **Dec 22:** 323 normal-mode launches were reported by the collector; 230 mints had usable normal-mode TradeEvent price sequences and 174 had at least two marks. The earlier collector audit identified 78 normal launches without compact-event coverage and 15 with insufficient usable price coverage.
- Mayhem events were excluded.
- Only the first 10 seconds after each launch were used.
- Both sources use local confirmed-notification receipt time. They do not provide a reliable transaction index for same-slot ordering.
- Price is the virtual SOL reserve / virtual token reserve ratio. It is a spot mark, not a guaranteed fill.
- The replay deducts a simplified 2.5 percentage-point round-trip cost proxy. It does not model actual $1 curve quotes, priority fees, failed execution, latency, or sellability.

The two sessions are not perfectly comparable in event coverage or market activity. All results are provisional.

## 1. Event-sequence patterns

A common exploratory signal was tested:

- Wait until at least 2 seconds after launch.
- Price crosses 0.5% above the highest observed price in the preceding 1 second.
- At least two successful external buys from at least two distinct external wallets occurred in the trailing 500ms.
- Net external buy flow in that 500ms is at least 0.15 SOL.
- Enter on the next external buy with a strictly later receipt timestamp.
- Exit at the first observed +8% target or -5% stop; otherwise use the last observed mark before 10 seconds.
- Deduct 2.5 percentage points.

| Session | Trades | Mean net | Median net | Positive | Worst |
|---|---:|---:|---:|---:|---:|
| Dec 21 | 69 | -1.36% | +0.90% | 50.7% | -36.14% |
| Dec 22 | 19 | -0.94% | -1.07% | 47.4% | -36.60% |

The breakout pattern does not have positive mean expectancy on either session under strict receipt-time ordering.

Other exploratory patterns also failed to transfer:

| Pattern | Dec 21 mean net | Dec 22 mean net |
|---|---:|---:|
| Pullback followed by reclaim | +1.98% | -1.11% |
| Sell absorption | -0.93% | -1.56% |
| Accelerating external buying | +0.44% | -0.73% |
| Broad short-window net buying | +1.06% | +0.15% |

These are spot-mark proxies, not executable returns.

### Important correction to the earlier breakout result

An earlier exploratory calculation showed a positive Dec 21 breakout mean. That calculation accepted a following buy event with the same receipt timestamp as the signal event. This can silently assume an event order that is not established by the data. Requiring a strictly later receipt timestamp changes the result to -1.36% on Dec 21 and -0.94% on Dec 22. The earlier positive figure should not be used.

## 2. A possible second-wave pattern — still not an edge

The most interesting remaining hypothesis is a **quiet start followed by a strong second-wave breakout**:

- First 2-second price change from the launch's first observed mark is no more than +5%.
- After 2 seconds, price breaks 0.5% above its preceding 1-second high.
- At least two external buys from at least two distinct external wallets occur in the trailing 500ms.
- Net external buying in that 500ms is at least 0.50 SOL.
- Enter on the next external buy with a strictly later receipt timestamp.
- TP +8% / SL -5%, with the same 2.5pp cost proxy.

| Session | Trades | Mean net | Median net | Positive | Worst |
|---|---:|---:|---:|---:|---:|
| Dec 21 | 19 | +0.91% | +5.75% | 68.4% | -36.14% |
| Dec 22 | 8 | +3.37% | +5.37% | 62.5% | -9.43% |

This is a research lead, not a demonstrated edge. It has very few trades, the Dec 21 sample includes large losses, and the result is highly execution-sensitive:

| Additional delay after signal | Dec 21 mean | Dec 22 mean |
|---|---:|---:|
| 0ms | +0.91% | +3.37% |
| 100ms | -4.78% | +3.37% |
| 250ms | -6.06% | +3.37% |
| 500ms | +2.74% | -1.45% |

The result does not survive a common execution-delay assumption. In the Dec 21 candidate cohort, 11 of 19 signal-to-entry pairs are in the same slot. Dec 22 has 0 of 8 in the same slot. Transaction index is unavailable, so the actual chain order of same-slot transactions cannot be established.

**Decision:** retain the quiet-start / second-wave idea as a hypothesis for a better ordered dataset. Do not promote it.

## 3. Same-slot arrival and wallet concentration

In the broader breakout cohort, signal-to-entry same-slot cases were not numerous enough in Dec 22 to support a conclusion. The data does not establish wallet coordination or common ownership.

First-2-second concentration in the slot of the first external buy was a negative descriptive feature in the broad post-2-second entry cohort: the highest concentration quartile had worse median and positive-rate results in both sessions. But its interaction with breakout signals was inconsistent. It is not a reliable standalone veto.

Repeated external wallets buying more than once in the first 2 seconds were also inconsistent: Dec 21 had 13 cases with a negative median, while Dec 22 had 8 cases with a positive median. This is too small and too different to approve a repeat-wallet signal.

No common-owner or insider claim is made from co-arrival or repeated participation.

## 4. Sell pressure and curve depth

The immediate price impact of external sells scaled with sell size relative to the virtual SOL reserve in both datasets:

| Sell size / pre-sell virtual SOL reserve | Dec 21 median immediate impact | Dec 22 median immediate impact |
|---|---:|---:|
| 0–0.1% | -0.01% | -0.02% |
| 0.1–0.5% | -0.54% | -0.35% |
| 0.5–1% | -1.51% | -1.33% |
| 1–2% | -2.84% | -2.72% |
| 2–5% | -5.93% | -5.25% |
| 5%+ | -12.64% | -10.28% |

This is the clearest replicated relationship: reserve-relative sell size is a useful **mechanical depth / risk descriptor**. It does not yet predict which sell-offs will be absorbed or which launch will rise next. Keep it as a potential exit/risk feature, not an entry signal.

A reserve band that appeared attractive in an earlier grid search was rejected because the first version used post-entry reserves. That is look-ahead bias. When reserve is measured at the signal rather than after the entry transaction, the apparent result disappears. Do not use that 40–47 SOL band as a rule.

## 5. Cross-session model check

Shallow models trained on one session and evaluated on the other did not produce reliable continuous-return predictions. Out-of-session regression R² was negative in both directions. A simple logistic model for hitting +15% before -8% produced AUC 0.48 from Dec 21 to Dec 22 and 0.59 in the reverse direction. A shallow tree looked better in one direction only, which is not replication.

This supports the same conclusion as the hand-built rules: the features tested so far do not transfer reliably.

## 6. Fee and execution warning

Observed TradeEvent fee basis-point fields were predominantly 95 bps, with some 195 bps records. The 2.5pp round-trip deduction is only a coarse proxy. Actual entry and exit fees can vary, and priority fees, curve quote impact, transaction ordering, confirmation latency and failed sells remain unmodelled.

## Final decision

**No approved edge has been found across the two datasets.**

The most useful discoveries are:

1. Reserve-relative sell pressure consistently measures immediate curve impact and belongs in risk/exit research.
2. A quiet first 2 seconds followed by a strong 500ms external-buy burst is a small positive hypothesis at zero additional delay, but it fails common latency tests.
3. Same-slot ordering is a critical missing variable. Several apparent fast-breakout results depend on ordering that cannot be recovered from these artifacts.
4. Wallet repeat-buy and slot-concentration features are context, not validated standalone signals.
5. The earlier 40–47 SOL reserve filter was contaminated by post-entry information and is rejected.

## Next research requirement

The next useful improvement is not another threshold tweak. It is a dataset with exact chain ordering and lower-latency observations:

- transaction index within each slot;
- a consistent preconfirmation or processed event stream, with its own coverage audit;
- full per-mint TradeEvents for every admitted normal launch;
- pre-entry reserves and exact fee/quote fields;
- realistic fixed-$1 bonding-curve buy and sell simulation with latency and failed execution.

Until those are available, continue paper research and do not promote a candidate based on receipt-time ordering.
