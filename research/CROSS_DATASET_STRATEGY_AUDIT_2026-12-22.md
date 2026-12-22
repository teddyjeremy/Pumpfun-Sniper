> **Superseded for strategy decisions by** `research/DEEP_STRUCTURE_AUDIT_FIRST_10S_2026-12-22.md`. The earlier exploratory replay used a different event-entry convention. The deeper audit requires strictly later receipt timestamps, rejects post-entry reserve features, and reports same-slot ambiguity and latency sensitivity. Use the newer report's results when evaluating candidate edges.

# Cross-dataset first-10-second strategy audit — 2026-12-22

## Question

Find a selective first-10s Pump.fun strategy that works on both independent collection sessions, not one tuned to either session.

## Inputs and comparability

- **Session A — Dec 21 replay:** 364 explicit normal-mode launches with reconstructed TradeEvents and reserve marks; 230 had at least three marks.
- **Session B — Dec 22 Parsed Streams:** 323 explicit normal-mode launches were detected, but only 245 had any compact TradeEvent coverage; 230 had valid reserve-price marks for this audit, and 112 had at least three marks. The 78 normal launches without compact-event coverage are unknown, not inactive.
- Mayhem launches were excluded from both datasets.
- Only the first 10 seconds were evaluated.
- Ordering uses local confirmed-notification receipt time, not exact execution time. Same-slot transaction index is unavailable.
- Price uses virtual SOL / virtual token reserve ratio, not a guaranteed $1 fill.
- Results subtract a simplified 2.5 percentage-point round-trip cost proxy. This is not an executable fill model.

The datasets are not perfectly symmetric: Session A is a reconstructed, more complete replay; Session B is a lower-credit compact-event collection with known coverage gaps. This is an initial cross-session falsification test, not final validation.

## Strategy tests

Trades are limited to one per mint. Entry is the first eligible external buy after the signal time, unless noted. Exit is the first observed reserve mark crossing target or stop; otherwise the last mark before 10 seconds.

### Unfiltered post-2s external buy, TP +8% / SL -5%

| Session | Trades | Mean net | Median net | Positive | Worst |
|---|---:|---:|---:|---:|---:|
| A — Dec 21 | 143 | -3.47% | -4.61% | 32.9% | -61.42% |
| B — Dec 22 | 63 | -5.56% | -7.34% | 30.2% | -34.45% |

### First-2s external-flow filters, TP +8% / SL -5%

Require at least two distinct external buyers and two external buys by 2 seconds.

| Filter | Session | Trades | Mean net | Median net | Positive |
|---|---|---:|---:|---:|---:|
| Net external buy >=0.10 SOL | A | 135 | -3.39% | -5.62% | 34.1% |
| Net external buy >=0.10 SOL | B | 40 | -2.71% | -3.76% | 32.5% |
| Net external buy >=0.20 SOL | A | 129 | -3.47% | -5.81% | 34.9% |
| Net external buy >=0.20 SOL | B | 40 | -2.71% | -3.76% | 32.5% |

The flow filter improves the mean relative to the unfiltered baseline in Session B, but does not create positive expectancy in either session.

### Wider target/stop

With at least two external buyers, at least two external buys and positive net external SOL flow in the first 2 seconds:

| Exit | Session | Trades | Mean net | Median net | Positive |
|---|---|---:|---:|---:|---:|
| TP +15% / SL -8% | A | 138 | -3.92% | -6.08% | 29.0% |
| TP +15% / SL -8% | B | 41 | -0.04% | -3.62% | 34.1% |
| TP +25% / SL -12% | A | 138 | -1.96% | -5.61% | 30.4% |
| TP +25% / SL -12% | B | 41 | +4.32% | -2.40% | 41.5% |

The +25% / -12% configuration is positive by mean only in Session B. Its median remains negative and Session A loses. This is not a shared strategy; it is a session-specific result and should not be promoted.

### Rolling 500ms flow confirmation

Signal: after 2 seconds, require at least two distinct external buyers and two external buys in the trailing 500ms, with net external buy flow >=0.20 SOL. Enter at the next observed mark. Exit TP +8% / SL -5%.

| Session | Trades | Mean net | Median net | Positive | Worst |
|---|---:|---:|---:|---:|---:|
| A — Dec 21 | 91 | -1.38% | -5.59% | 42.9% | -22.85% |
| B — Dec 22 | 26 | +0.59% | +4.40% | 53.8% | -36.60% |

This is the strongest small candidate in Session B among these tests, but it fails in Session A. Its 26-trade Session B result is too small to establish an edge, and its worst observed loss remains large.

## Decision

**No strategy tested so far has positive mean net results on both datasets. Do not promote or combine one as the winning strategy.**

The frozen Strict Early Impulse v0.3 also failed independent replication in Session B (0/323 normal-mode launches passed), so it cannot be used as the common base.

What improved:
- Requiring external breadth and positive flow reduced some losses in Session B.
- A trailing 500ms confirmation improved the Session A mean relative to the unfiltered post-2s baseline, but remained negative.
- A wider target/stop helped Session B's mean but did not transfer to Session A.
- No creator-sell veto or wallet-identity feature has been established as an independent edge.

## Why this is not a final profitability verdict

1. Session B compact TradeEvent coverage is incomplete: 78 normal-mode launches have no compact event coverage, and another 15 do not have usable reserve marks.
2. Receipt-time order can differ from chain execution order, especially for same-slot events.
3. The 2.5pp cost is a simple haircut, not a transaction-level $1 bonding-curve execution simulation.
4. The sessions differ in collection and reconstruction method, so some apparent differences may be pipeline differences.
5. Multiple configurations were examined; the best observed configuration is subject to selection bias.

## Next experiment

Do not retune thresholds again yet. First make the data pipeline comparable:
- Reconstruct both sessions using the same event normalization and price calculation.
- Compare coverage, launch-age distribution, trade counts, creator attribution and same-slot ambiguity.
- Then run a fixed $1 curve-quote simulation with a fixed execution delay and exact per-side fees.
- Keep a third untouched collection session as final holdout.

Until that passes, the honest conclusion is: **we have useful filters to investigate, but no demonstrated strategy that works across both datasets.**
