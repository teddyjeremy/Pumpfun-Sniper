# Adaptive trailing stop-loss experiment — 2026-12-26

## Question

Can a trailing stop that adapts to peak executable net liquidation, recent volatility, position-specific sell impact and external sell-flow deterioration protect open Pump.fun positions better than the existing fixed and legacy trailing exits?

This is a research-only exit-policy comparison. It does not enable live execution or promote a rule.

## Implementation

Two new policies were added to `analysis/dynamic-exit-replay.py`:

### Adaptive trailing v1

- Initial hard loss floor: -8% net, including modeled fees, network costs and adverse slippage.
- Trailing activation: peak executable net liquidation reaches +2%.
- Base permitted peak giveback: 40% of peak, with at least a 1 percentage-point buffer.
- Tighten permitted giveback when recent mark volatility rises, when estimated immediate liquidation impact for the actual token position deteriorates versus entry, or when the last five external chain events show non-positive net SOL and at least two sells.
- Candidate boundary is the greater of the hard floor and peak minus permitted giveback.
- The active boundary is monotonic: it can tighten, never move down/widen.
- A trigger is evaluated on a chain state; simulated execution occurs only at the next eligible successor state.

### Adaptive trailing v2

Same state and safety logic, but delays trailing activation until +4% peak and starts from 35% permitted giveback. This tests whether v1 activated too early. It is a predeclared comparative variant, not a tuned optimum.

Both variants are compared with:
- Fixed +8% / -5% baseline.
- Legacy pure trailing (after +4% peak, 35% giveback, no hard loss cap).
- Existing integrated combined policy.

Position size, entry candidates, event-specific fees and chain execution assumptions are unchanged. Both archived sessions 4 and 5 were replayed at 50, 100, 200 and 300 bps adverse slippage per side.

## Results

### Pooled sessions 4 + 5

| Slippage per side | Policy | Resolved | Unresolved | Mean resolved net | Worst resolved |
|---:|---|---:|---:|---:|---:|
| 50 bps | Fixed +8/-5 | 59 | 68 | -6.02% | -52.09% |
| 50 bps | Legacy pure trailing | 28 | 99 | +8.22% | -2.75% |
| 50 bps | Adaptive v2 | 53 | 74 | -5.58% | -52.09% |
| 100 bps | Fixed +8/-5 | 67 | 60 | -3.30% | -25.85% |
| 100 bps | Legacy pure trailing | 27 | 100 | +7.06% | -5.28% |
| 100 bps | Adaptive v2 | 55 | 72 | -7.32% | -52.58% |
| 200 bps | Fixed +8/-5 | 72 | 55 | -5.21% | -27.35% |
| 200 bps | Legacy pure trailing | 26 | 101 | +8.65% | -5.68% |
| 200 bps | Adaptive v2 | 57 | 70 | -8.51% | -53.55% |
| 300 bps | Fixed +8/-5 | 73 | 54 | -7.36% | -23.70% |
| 300 bps | Legacy pure trailing | 26 | 101 | +5.48% | -7.61% |
| 300 bps | Adaptive v2 | 69 | 58 | -6.82% | -28.84% |

Means are only over resolved exits. The unresolved count is shown beside each mean and cannot be treated as flat or zero-return.

### Session-level detail at 100 bps

| Session | Policy | Resolved | Unresolved | Mean resolved net | Worst |
|---|---|---:|---:|---:|---:|
| 4 | Fixed +8/-5 | 15 | 58 | -5.56% | -9.96% |
| 4 | Legacy pure trailing | 0 | 73 | — | — |
| 4 | Adaptive v1 | 5 | 68 | -6.63% | -8.71% |
| 4 | Adaptive v2 | 5 | 68 | -6.63% | -8.71% |
| 5 | Fixed +8/-5 | 52 | 2 | -2.65% | -25.85% |
| 5 | Legacy pure trailing | 27 | 27 | +7.06% | -5.28% |
| 5 | Adaptive v1 | 50 | 4 | -7.21% | -52.58% |
| 5 | Adaptive v2 | 50 | 4 | -7.39% | -52.58% |

Adaptive v2 is no better than v1 at the main 100 bps setting. Delaying activation to +4% did not fix the poor session-5 resolved outcomes. Session 4 had no trailing exits from either adaptive variant; its five resolved trades were all hard-cap exits.

## Important interpretation

1. **The adaptive trailing prototype is not profitable in these tests.** At 100 bps its pooled resolved mean is -7.32%, worse than the fixed baseline's -3.30%.
2. **Legacy pure trailing's positive resolved mean is misleading if read alone.** It resolves only 27 of 54 session-5 entries and zero of 73 session-4 entries. At 100 bps, its 27 unresolved session-5 positions had a median last observed mark around -30.27%. The positive mean is therefore a severe unresolved-position selection effect, not evidence of an edge.
3. **A hard stop is not a guaranteed fill price.** Adaptive v1/v2 hit -52.58% worst resolved in session 5 at 100 bps because the next eligible chain state after the stop trigger was materially worse. The nominal -8% boundary cannot prevent an intervening reserve gap or successor-state collapse.
4. **The next-state gap is the main risk.** A stop can identify a problem but cannot guarantee execution inside the boundary when the chain jumps or the executable sell quote collapses between observed states.
5. **No rule promotion.** Keep adaptive trailing as a prototype only. Do not enable it as an automatic trade rule or loosen it to improve historical averages.

## What this teaches us about a real dynamic trailing stop

A useful trailing stop must have two separate components:
- **Decision boundary:** a monotonic, peak-relative net-liquidation boundary that tightens with volatility, sell-depth deterioration and flow deterioration.
- **Execution-risk control:** position sizing small enough that a successor-state reserve shock does not destroy the account, plus an explicit emergency/unpriceable state when there is no trustworthy successor quote.

The second component is not solved by a more elaborate percentage formula. We need position-size-aware loss-at-next-state analysis, reserve-gap distributions and portfolio risk budgets. A trailing stop must never be described as a guaranteed maximum loss.

## Reproduction and workflow results

- Code: `analysis/dynamic-exit-replay.py`
- Tests: `tests/test_adaptive_trailing_stop.py`
- Session 4 v1: [run 51969812890](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51969812890), artifact 17920123094.
- Session 5 v1: [run 51969812916](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51969812916), artifact 17920755457.
- Session 4 v2: [run 51969983424](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51969983424), artifact 17920611705.
- Session 5 v2: [run 51969983413](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51969983413), artifact 17920286951.
- Validation including the adaptive trailing unit tests: [run 51969983353](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51969983353), successful.

## Next experiment

Do not continue tuning the trailing percentage. Next measure the distribution of trigger-to-successor loss gaps and simulate smaller position sizes under fixed portfolio risk budgets. Test whether a dynamic stop plus depth-constrained sizing can keep worst-case next-state loss within a tolerable account-level budget. Keep session 6 untouched for confirmation after all definitions are frozen.


### Three session-4 portfolio positions recovered — 2026-12-26

- [Three-position recovery and dynamic-stop findings](research/SESSION4_THREE_POSITION_RECOVERY_AND_DYNAMIC_STOP_FINDINGS_2026-12-26.md) documents 113 newly recovered TradeEvents across the three positions actually opened by the portfolio replay, using 102 Helius credits across three bounded runs.
- D6f recovered 17 events and exited at -69.44% net; the previous observed mark was -7.83%, then the next observed state was -69.91% (a -62.08 pp jump).
- Dkfz recovered 67 events and exited at -10.48% after a +413.83% peak. Its trailing boundary was +351.75%, but the next observed mark was already -10.25% (a -370.86 pp jump from the prior mark).
- SqBri recovered 29 events; adaptive trailing triggered at +1.19% after a +4.12% peak, but next-state execution was -4.28% (a -5.47 pp trigger-to-fill gap).
- Portfolio replay now has 3 resolved, 3 unresolved/open and 67 abstentions; maximum concurrent positions remained 3. Resolved mean was -28.07%.
- The risk percentage is a maximum concurrent open stress budget, not a cumulative daily loss limit. A separate cumulative session drawdown circuit breaker remains required.
- Next historical backfill targets the earliest unresolved position. No live trading or strategy promotion.
