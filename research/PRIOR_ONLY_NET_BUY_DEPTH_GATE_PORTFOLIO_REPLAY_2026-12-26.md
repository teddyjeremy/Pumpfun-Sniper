# Prior-only net-buy-depth gate: portfolio-level replay — sessions 4–5 (2026-12-26)

## Executive conclusion

The prior-only net-buy-depth gate was replayed **before entry construction and portfolio-capacity scheduling**, so filtered launches do not consume slots and later passing launches can use freed capacity.

The result is mixed and does not establish a robust edge:
- Session 4: the gate reduced activity but the v3 cohort performed worse than the fixed baseline, with a severe -54.54% tail loss.
- Session 5: the gate retained only six entry attempts. V3 resolved four (three wins, one loss) and left two unresolved; resolved-only mean was +6.86%. The fixed baseline resolved all six (three wins, three losses) with +1.06% mean.
- V3 had more unresolved exposure than fixed on session 5. The apparent positive v3 result is therefore not a complete outcome.
- V4 produced identical outcomes to v3 on both sessions.

**Decision: keep the gate as an unapproved selective-risk hypothesis. Do not promote it. Do not tune it further on sessions 4–5. Preserve session 6 as the untouched confirmation set.**

## Frozen rule tested

- Feature: external net SOL buying during the first two seconds, divided by the initial 30 SOL virtual reserve (`net_buy_depth`).
- Quantile: 67th percentile.
- Minimum history: 30 prior eligible launches.
- Session 4: threshold uses only earlier launches within session 4.
- Session 5: threshold uses all session-4 launches plus only earlier session-5 launches.
- Current launch is excluded from its own threshold.
- If current net-buy-depth is above the prior threshold: abstain.
- If feature or sufficient history is missing: abstain.
- Otherwise: pass to the ordinary entry confirmation and dynamic portfolio engine.
- The gate is applied before entry construction and portfolio capacity. No filtered candidate opens a position.

This is a point-in-time expanding threshold; it is not a full-session percentile.

## Reproducibility

- Workflow [51995660818](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51995660818) succeeded.
- Artifact [17929079997](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51995660818/artifacts/17929079997).
- Gate logic: `analysis/pre_entry_context_volatility_audit.py`.
- Portfolio replay wrapper: `analysis/pre_entry_gate_portfolio_replay.py`.
- Immutable inputs: final session-4 recovery artifact 17929202744, session-5 raw capture artifact from run 51939600353, and feature snapshots artifact 17912755706.
- Assumptions: event fees, 100 bps adverse slippage per side, $1,000 illustrative equity, 0.10% cumulative session-risk budget, 100% stress loss, three concurrent positions, $5 maximum stake, 20 bps max exit impact, no additional exit-delay states.
- The replay ran fixed +8/-5, adaptive v3 and precise-depth v4 on the same gated entry cohort per session.

## Gate coverage and admission

| Metric | Session 4 | Session 5 |
|---|---:|---:|
| Screen passes before gate | 246 | 112 |
| Passed after gate | 148 | 42 |
| High net-buy-depth filtered | 68 | 67 |
| Unknown / missing-history abstentions | 30 | 3 |
| No-entry candidates among passed | 120 | 36 |
| Matched entry attempts | 28 | 6 |
| Portfolio-capacity abstentions | 11 | 0 |

The gate was selective: it removed 98/246 session-4 screen passes and 70/112 session-5 screen passes. Only 28 and 6 respectively became entry attempts after the usual entry confirmation.

## Portfolio replay results

### Session 4 — final twenty-second recovery

| Policy | Entries | Resolved | Entered unresolved | Capacity abstained | Mean net | Median net | P10 net | Worst net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fixed +8/-5 | 28 | 14 | 3 | 11 | -8.01% | -6.99% | -11.48% | -11.81% |
| Adaptive v3 | 28 | 14 | 3 | 11 | -11.00% | -9.14% | -12.85% | -54.54% |
| Adaptive v4 precise depth | 28 | 14 | 3 | 11 | -11.00% | -9.14% | -12.85% | -54.54% |

- V3 resolved outcomes: 1 win / 13 losses.
- V3 versus fixed on 14 paired resolved trades: v3 was better on 4 and worse on 10; mean paired difference -2.98 percentage points, median -0.71 pp.
- The -54.54% v3 outcome is a material tail failure. The hard cap is not a guaranteed execution boundary under reserve-chain gaps.
- Three entries remained unresolved due to no executable post-entry state. Eleven later candidates were capacity-abstained.

The gate reduced trade count but did not create a positive session-4 edge. V3 was worse than fixed on the same gated entries.

### Session 5 — archived capture

| Policy | Entries | Resolved | Entered unresolved | Capacity abstained | Mean net | Median net | P10 net | Worst net |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Fixed +8/-5 | 6 | 6 | 0 | 0 | +1.06% | -0.61% | -9.85% | -9.85% |
| Adaptive v3 | 6 | 4 | 2 | 0 | +6.86% | +8.22% | -7.03% | -7.03% |
| Adaptive v4 precise depth | 6 | 4 | 2 | 0 | +6.86% | +8.22% | -7.03% | -7.03% |

- V3 resolved outcomes: 3 wins / 1 loss; two additional positions remained unresolved (one trigger without a later executable successor, one with no exit trigger).
- V3 versus fixed on four paired resolved trades: v3 better on 2 and worse on 2; mean paired difference +1.18 pp, median +0.35 pp.
- V3 realized illustrative PnL: +$0.091; realized loss $0.023 plus unresolved reserved stress $0.543.
- Fixed realized illustrative PnL: +$0.024; realized loss $0.084 and no unresolved reserve.

The positive resolved-only v3 result is small-sample and incomplete. The two unresolved positions hold material reserved risk.

## Risk accounting

| Session / policy | Realized paper PnL | Realized losses | Unresolved reserved stress |
|---|---:|---:|---:|
| Session 4 fixed | -$0.293 | $0.293 | $0.505 |
| Session 4 v3/v4 | -$0.377 | $0.408 | $0.423 |
| Session 5 fixed | +$0.024 | $0.084 | $0.000 |
| Session 5 v3/v4 | +$0.091 | $0.023 | $0.543 |

These are illustrative paper figures under the fixed sizing/risk assumptions, not live PnL. Unresolved reserved stress is not a realized loss, but must not be treated as zero exposure.

## Interpretation

1. The early net-buy-depth gate is capable of sharply reducing the candidate set and can retain a small number of better outcomes in session 5.
2. Its session-4 results do not replicate the session-5 resolved-only improvement. On session 4, v3 was worse than fixed and suffered a severe tail loss.
3. Session 5's v3 mean is based on only four resolved exits with two unresolved positions. It is not a strategy edge.
4. V4 precise-depth correction made no difference to these gated portfolio outcomes.
5. The gate is a possible crowding / early-demand-exhaustion risk modifier, but the observed effect is regime-dependent.
6. The filter does not need 100% accuracy; nevertheless, it must demonstrate improved portfolio expectancy and tail risk across independent sessions, not only reduce trade count.

## Decisions and next steps

- Keep the rule frozen at expanding 67th percentile with 30-launch minimum history and missing-feature abstention.
- Do not change quantile or minimum history using sessions 4–5.
- Do not promote v3 or v4.
- Preserve the sixth session untouched. Use it only after the rule, comparison metrics and unresolved accounting are frozen.
- On the independent test, report admitted entries, high/unknown abstentions, capacity reallocation, resolved/unresolved outcomes, missed winners, avoided losses, realized PnL, reserved stress, and worst executable fill.
- No live signing or real-money trading.

## Limitations

- Only sessions 4 and 5; no independent holdout.
- Session 4 has 3 unresolved positions and 11 capacity abstentions; their eventual outcomes are unknown.
- Session 5 has 2 unresolved v3 positions with material reserved stress.
- Feature snapshots are local receipt-time causal snapshots, not exact transaction-time data.
- Session-4 early features come from the original feature snapshot artifact; final recovery backfills were targeted at later opened positions.
- Constant-product reserve quote approximation, not official Pump SDK quote.
- Network fee assumptions omit priority fees, ATA/rent and some instruction-specific costs.
- Missing transaction_index and creator identity mismatch limitations remain.
