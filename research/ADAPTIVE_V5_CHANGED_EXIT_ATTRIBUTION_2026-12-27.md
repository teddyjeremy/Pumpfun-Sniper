# Adaptive v5 changed-exit attribution — 2026-12-27

## Purpose

This report isolates entries where v3 and fee-independent v5 produced different exit outcomes in the independent per-entry shadow replay. The source comparison uses the same candidate, equal stake, same exact reserve path, and full execution costs for both policies. It focuses on the changed subset rather than retuning every candidate.

A pair is included if policy status differs or both policies resolve but their net exit returns differ. The trigger-state fields are the last state observed by each policy; when triggers occur at different chain positions, their flow, volatility, and depth values naturally describe different moments. This is descriptive attribution, not causal proof.

## Fixed-fee mechanics at the shadow stake

All candidates in the equal-size shadow used 5,747,126 lamports. The fixed round-trip network fee share was 2.262% of stake.

Therefore, in this shadow:
- v5's -8% hard-loss threshold on the fee-independent risk mark corresponds to an economic net return of -10.262%.
- v5's +4% trailing activation threshold corresponds to an economic net peak of +1.738%.
- The fee add-back is constant within a position. At the same chain event, adding that constant does not itself change mark-to-mark volatility; it changes absolute return thresholds and peak activation.

This explains the intended mechanical trade-off: hard-loss/protective thresholds tolerate more economic loss before triggering, while the trailing activation condition can become active earlier on the economic-return scale.

## Session 4 — 73 candidates

- 14 candidates had a changed status or exit outcome.
- Of the 64 candidates resolved by both policies, 52 exits were identical, v5 was better on 5 and worse on 7. Mean paired return difference was +0.780 percentage points; median was zero.
- Two candidates resolved under v3 but had no v5 exit trigger observed. They remain unresolved under v5.
- Among 65 pairs with a trigger under both policies, v5 triggered later in chain-event index for 10, at the same index for 53, and earlier for 2. Median index difference was zero.
- The most frequent reason transition was v3 hard-loss-cap to v5 flow-thesis invalidation (3 cases). Two v3 hard-loss-cap cases had no v5 trigger observed; two remained hard-cap exits; one each moved to protective and trailing exits. Other changes were mostly within protective/trailing families.
- Paired return changes ranged from -10.53 pp to +52.36 pp. The large positive outlier does not represent a general improvement: 52 of 64 resolved pairs were unchanged, and more changed outcomes were worse than better.

## Session 5 — 54 candidates

- 18 candidates had a changed exit return; resolved/unresolved coverage was the same for both policies (50 resolved, 4 unresolved).
- Of the 50 jointly resolved entries, 32 exits were identical, v5 was better on 7 and worse on 11. Mean paired return difference was -0.254 percentage points; median was zero.
- Among 52 pairs with a trigger under both policies, v5 triggered later in chain-event index for 17, at the same index for 34, and earlier for 1. Median index difference was zero.
- Four v3 hard-loss-cap exits became v5 protective exits; four remained hard-cap exits. Four v3 protective exits remained protective; two changed to hard-cap, and isolated cases moved to trailing or flow-thesis invalidation.
- Paired return changes ranged from -5.87 pp to +5.10 pp. The changed subset favoured v3 (11 worse v5 outcomes vs 7 better).

## What the changed subset says

1. The fee-independent hard-loss basis is not neutral: it deliberately moves the economic hard-loss trigger farther into loss by the fixed-fee share. At this shadow stake that is 2.262 percentage points. This can delay exits and contribute to longer holding times and portfolio-slot occupancy.
2. The same fee add-back lowers the economic return required to activate trailing. This can make some v5 trailing exits earlier, while hard-cap and protective exits may occur later. The observed reason transitions show both effects.
3. Flow invalidation is path-dependent. It can replace a hard-cap exit when the policy remains open long enough for the rolling last-five external-flow window to change. Creator identity and user/creator classification limitations still apply.
4. The unchanged majority matters: most candidates did not produce a different exit return. Among changed paired exits, v5 did not consistently outperform—session 4 had 5 better vs 7 worse, session 5 had 7 better vs 11 worse.
5. No robust edge is demonstrated. The overall independent-shadow means remain negative in both sessions, and session 4 has two additional unresolved outcomes under v5.



## Rolling external-flow window at changed exits

For jointly resolved entries whose exit returns differed, the last-five-event external-flow state often changed between the v3 and v5 trigger observations:

| Diagnostic | Session 4 (12 changed resolved pairs) | Session 5 (18 changed resolved pairs) |
|---|---:|---:|
| Changed into non-positive net flow + at least 2 external sells | 9 | 12 |
| Changed out of that condition | 2 | 1 |
| External sell count increased | 9 | 16 |
| External sell count unchanged | 2 | 1 |
| External sell count decreased | 2 | 1 |
| Median precise exit-impact ratio, v3 → v5 | 0.991 → 0.990 | 0.998 → 0.986 |
| Median volatility at trigger, v3 → v5 | 0.00 → 1.11 | 1.46 → 1.97 |

The net-flow sign flipped from positive to non-positive in 1 session-4 pair and 5 session-5 pairs; it flipped in the opposite direction in 3 and 1 pairs respectively. This supports a narrow descriptive observation: v5's later trigger state often contains more external sells in its rolling window, making the flow-thesis condition eligible more often. It does not show that the sell window predicts future returns. The windows are sampled at different times by design, and user/creator identity classification can misclassify creator trades as external or vice versa. The impact ratios remain close to their entry baselines in these changed subsets; broad depth deterioration is not the dominant common feature.

The volatility differences also describe different trigger times. A constant fee add-back does not itself increase volatility at the same chain state, because it cancels in mark-to-mark changes.



## Does the rolling flow flag correspond to worse immediate successor fills?

As a separate execution diagnostic, resolved trades were grouped by whether the trigger state's last-five-event external flow was non-positive with at least two external sells. The measured outcome is only the trigger-to-next-successor quote gap, not subsequent post-fill return.

| Session / policy | Flow condition | n | Median trigger-to-fill gap | Mean gap | Negative gap share |
|---|---|---:|---:|---:|---:|
| S4 v3 | Active | 37 | -0.042 pp | -1.053 pp | 59.5% |
| S4 v3 | Inactive | 29 | +0.183 pp | +0.471 pp | 34.5% |
| S4 v5 | Active | 44 | -0.000 pp | -0.826 pp | 54.5% |
| S4 v5 | Inactive | 20 | +0.139 pp | +0.210 pp | 45.0% |
| S5 v3 | Active | 15 | -0.674 pp | -4.045 pp | 53.3% |
| S5 v3 | Inactive | 35 | -1.878 pp | -1.943 pp | 74.3% |
| S5 v5 | Active | 26 | -0.128 pp | -2.363 pp | 50.0% |
| S5 v5 | Inactive | 24 | -1.874 pp | -1.536 pp | 79.2% |

The association reverses across sessions: in session 4 the active flow condition coincided with a more adverse immediate fill gap, while in session 5 the inactive group had the worse median and higher negative-gap share. The mean is also affected by a severe tail gap. This does not support using the last-five-event flow flag as a reliable standalone predictor of next-successor execution quality. It remains a descriptive participant-flow feature, with wallet/creator identity limitations and different trigger-time sampling.

## Decision

- Keep v5 research-only. Do not promote its hard cap, protective stop, trailing activation, or flow logic.
- Do not adjust the fee add-back, thresholds, or max-open-position count based on sessions 4/5.
- The fee-independent risk basis is a defensible accounting separation, but it is not a proven strategy improvement. If retained for further research, evaluate it only as a frozen candidate on genuinely separate data.
- Session 6 remains sealed; live signing/trading remain disabled.

## Reproducibility

- Attribution script: `analysis/adaptive_v5_changed_exit_attribution.py`.
- Tests: `tests/test_adaptive_v5_changed_exit_attribution.py`.
- Session 4 run [52070312978](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070312978).
- Session 5 run [52070312947](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070312947).
- Validation [52070313036](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/52070313036): 174 tests passed.
