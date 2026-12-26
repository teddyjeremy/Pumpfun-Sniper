# Dynamic-stop execution latency sensitivity — 2026-12-26

## Question

How much do dynamic trailing and hard-stop outcomes change if the bot cannot sell at the first eligible reserve-chain successor after a stop trigger?

This is a stress test, not a claim that one successor equals a fixed number of milliseconds. The test counts additional **eligible exact-reserve successor states** skipped after the trigger:
- Delay 0: sell at the next eligible successor (current conservative baseline).
- Delay 1: skip one eligible successor, sell at the following one.
- Delay 2 or 3: skip two or three eligible successors before selling.

No receipt-time sorting is used. Missing successor states remain unresolved and keep portfolio capacity reserved.

## Session 4 — recovered historical paths

Illustrative $1,000 account, 0.10% risk budget, 100% stake-loss stress, three maximum open positions, event-specific fees and 100 bps adverse slippage.

### Cumulative session-risk budget

| Extra successor states skipped | Resolved | Unresolved | Abstained | Mean resolved net % | Realized net PnL | Unpriced unresolved stake |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 14 | 3 | 56 | -13.80% | -$0.425 | $0.447 |
| 1 | 14 | 3 | 56 | -13.09% | -$0.404 | $0.457 |
| 2 | 14 | 3 | 56 | -10.18% | -$0.338 | $0.466 |
| 3 | 14 | 3 | 56 | -9.60% | -$0.320 | $0.463 |

All 14 resolved exits in this small-stake cumulative-budget configuration were hard-loss-cap exits; the +4% trailing activation was never reached. Paired resolved-trade deltas versus delay 0 were positive on average: +0.71, +3.62 and +4.20 percentage points for delays 1, 2 and 3. For those same 14 paired trades, more delayed fills were better/worse in 8/6, 9/5 and 8/6 cases.

This is not evidence that waiting is safer. A later reserve state sometimes rebounded after a stop trigger, but a later state can also deteriorate. The 14-trade sample is small and session-specific.

### Concurrent open-risk budget

| Extra successor states skipped | Resolved | Unresolved | Abstained | Mean resolved net % | Realized net PnL |
|---:|---:|---:|---:|---:|---:|
| 0 | 14 | 3 | 56 | -19.86% | -$0.927 |
| 1 | 14 | 3 | 56 | -20.92% | -$0.976 |
| 2 | 14 | 3 | 56 | -20.18% | -$0.942 |
| 3 | 12 | 3 | 58 | -21.18% | -$0.847 |

The extra delay of three states reduced resolved entries because positions retained their slots for longer. The lower dollar loss at delay 3 comes with fewer entries and two additional abstentions; it is not a per-trade expectancy improvement.

## Session 5 — independent archived comparison, not the sixth-session holdout

Same cumulative risk budget and execution assumptions.

| Extra successor states skipped | Resolved | Unresolved | Abstained | Mean resolved net % | Realized net PnL | Trailing exits | Hard-loss exits |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 53 | 1 | 0 | -11.32% | -$0.592 | 10 | 43 |
| 1 | 53 | 1 | 0 | -13.82% | -$0.602 | 9 | 44 |
| 2 | 37 | 3 | 14 | -9.84% | -$0.542 | 9 | 28 |
| 3 | 33 | 3 | 18 | -11.71% | -$0.503 | 9 | 24 |

Paired resolved-trade return differences versus delay 0:
- Delay 1: mean -2.51 pp, median -1.67 pp; 15 improved and 38 worsened.
- Delay 2: mean -2.39 pp, median -0.59 pp; 15 improved and 21 worsened.
- Delay 3: mean -4.67 pp, median -4.38 pp; 9 improved and 24 worsened.

The lower total realized loss at delays 2 and 3 is primarily associated with fewer entries and more abstentions as unresolved positions occupy all three slots. It must not be read as improved strategy expectancy. The worst resolved loss remained approximately -54% across these settings.

## Interpretation

1. **There is no universal “wait longer” or “sell immediately” edge in these two sessions.** Delayed fills improved the paired mean on session 4 but worsened it on session 5.
2. **The trailing stop is not a guaranteed fill price.** A trigger is only a decision point. The fill depends on the next available executable reserve state and may be materially worse.
3. **Latency changes portfolio admission.** If a position has not been confirmed exited, its slot remains occupied; this correctly creates more abstentions under longer delays.
4. **Dollar loss comparisons are selection-sensitive.** Lower realized loss can simply mean fewer entries. Paired trade deltas and resolved/unresolved/abstained counts must be read together.
5. **Do not tune delay from these sessions.** Keep delay 0 (next eligible successor) as the conservative baseline until actual bot submission/confirmation latency can be measured. The 1–3 successor tests are stress sensitivities, not wall-clock latency estimates.
6. **No positive edge has been established.** All portfolio configurations remain net negative, and unresolved exposure persists.

## Implementation and validation

- analysis/dynamic-exit-replay.py: --exit-delay-states skips a configurable number of eligible reserve-chain successors after the trigger; skipped-state marks are retained for unresolved valuation.
- tests/test_dynamic_exit_replay.py: tests delayed fills, unresolved delayed exits, and preservation of the latest observed mark.
- Session 4 recovered-path replay: [run 51980279719](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51980279719), artifact 17924284110.
- Session 5 archived replay: [run 51979868846](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979868846), artifact 17924122956.
- Validation: [run 51979882417](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51979882417), successful.

No live trading. Sixth session remains untouched for independent confirmation.
