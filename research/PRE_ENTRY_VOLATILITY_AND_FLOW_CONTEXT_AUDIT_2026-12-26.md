# Point-in-time pre-entry volatility and flow context audit — sessions 4–5 (2026-12-26)

## Executive conclusion

The current adaptive v3 stop often has no usable post-entry volatility estimate before an early loss. We tested whether the first two seconds of launch activity could provide that missing context.

**Early price volatility did not show a useful relationship with subsequent resolved exit return in these two sessions.** Its pooled Spearman association was -0.064 across 84 resolved entries, with near-zero / opposite signs in the individual sessions. Do not add this volatility feature as a stop-tightening rule on current evidence.

A different feature—two-second external net buy depth—showed a modest adverse association in both sessions. Higher early net buy depth was associated with more negative later resolved exits. This is a plausible crowding / early-flow-exhaustion hypothesis, but the sample is small, resolved-only and lacks a holdout. It is a candidate for a continuous risk modifier, not a hard veto or approved signal.

## Reproducibility

- Workflow: [51994464745](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51994464745) — success.
- Artifact: [17930225762](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51994464745/artifacts/17930225762).
- Validation: [51994464844](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51994464844) — success.
- Script: `analysis/pre_entry_context_volatility_audit.py`.
- Tests: `tests/test_pre_entry_context_volatility_audit.py`.
- Immutable inputs:
  - Five-session features artifact 17912755706, sessions 4 and 5 `dynamic_features.jsonl`.
  - Final recovered session-4 outcomes artifact 17929202744, `final-replay/session-risk-budget.json`.
  - Session-5 matched v3 outcomes artifact 17929278445, `session5-adaptive-v3-delay-0.json`.
- Entry-context cutoff: 2,000 ms. Price snapshots: 500, 1,000, 1,500 and 2,000 ms. Outcome policy: adaptive combined v3; next eligible exact-reserve successor fill.

## Coverage and accounting

| Session | Entry attempts | 2s feature rows | Resolved | Entered unresolved | Capacity abstentions |
|---|---:|---:|---:|---:|---:|
| 4, final recovery | 73 | 73 | 32 | 3 | 38 |
| 5, archived | 54 | 53 | 53 | 1 | 0 |
| Total | 127 | 126 | 85 | 4 | 38 |

The correlation sample contains 84 resolved entries with complete 2s features: 32 from session 4 and 52 from session 5. The one missing session-5 feature row is not imputed.

## Early price-volatility result

Volatility is calculated as the population standard deviation of three 500ms interval returns derived from the four cumulative reserve-based `price_impact` snapshots.

- Median early volatility: 0.00217 (fractional return units).
- 90th percentile: 0.06178.
- Zero volatility: 29/84 resolved entries.
- Pooled Spearman correlation with resolved net exit return: -0.064.
- Session 4: -0.0048 (n=32).
- Session 5: +0.0560 (n=52).

The relationship is effectively absent and changes sign between sessions. This feature is also a coarse receipt-time proxy, not tick volatility: unchanged 500ms snapshots can produce zero returns, and local receipt time is not exact transaction time.

**Decision:** do not use this early volatility measure to tighten initial stops. It does not currently solve the information-availability problem in early hard-cap paths.

## Two-second net-buy-depth result

Pooled resolved-only Spearman correlations:
- Net external buy depth / initial virtual SOL depth: -0.228 (n=84).
- Gross external buy depth / initial virtual SOL depth: -0.235 (n=84).
- Buy acceleration: +0.203 (n=84).
- Early price impact: -0.120 (n=84).

The net-buy-depth sign was consistent across the two sessions:
- Session 4: -0.209 (n=32).
- Session 5: -0.125 (n=52).

Within-session tertiles show the same directional pattern:

| Session | Early net-buy-depth group | n | Median resolved net return | Mean resolved net return |
|---|---|---:|---:|---:|
| 4 | Low | 11 | -9.10% | -5.40% |
| 4 | Middle | 11 | -8.58% | -8.54% |
| 4 | High | 10 | -12.50% | -12.05% |
| 5 | Low | 18 | -10.66% | -9.46% |
| 5 | Middle | 17 | -9.73% | -9.71% |
| 5 | High | 17 | -12.44% | -10.92% |

This is compatible with an early-crowding / flow-exhaustion hypothesis: unusually heavy external net buying in the first two seconds may indicate that much of the immediate buyer demand has already arrived, leaving a weaker marginal buyer base later.

It is not proof of that mechanism. The feature may also reflect launch speed, cohort composition, or unobserved chain/receipt-time effects.

## Illustrative sizing sensitivity — not a strategy result

If the highest within-session net-buy-depth tertile were assigned half stake rather than full stake:
- 27 high-tertile resolved trades: 25 losses and 2 wins; median -12.44%.
- Remaining 57 resolved trades: median -9.12%.
- Across these 84 resolved trades only, an illustrative $1 stake per trade produces -$7.95 summed realized PnL at equal size; halving the high-tertile stake changes this to -$6.42, a +$1.53 difference.

This is an ex-post sensitivity calculation. The tertile boundary was computed from the full session, not from a frozen prior-only online distribution. It omits the 4 entered-unresolved positions and 38 capacity abstentions, and it reduces exposure to both losses and winners. It must not be treated as validated PnL or an approved sizing rule.

## Research decision

1. Do not add early volatility as a stop-tightening input; the two-session evidence is null.
2. Keep two-second net-buy-depth as a candidate continuous risk modifier / caution feature, not a hard veto. The bot may still abstain, scale down, wait for confirmation or proceed depending on the combined evidence.
3. Test it with a strictly prior-only expanding percentile or robust normalizer, not a full-session tertile.
4. Compare the candidate modifier with a simple market/flow baseline on identical entries. Report false alarms, missed winners, unresolved exposure and portfolio capacity.
5. Freeze definitions before using the untouched sixth session for independent confirmation.

## Limitations

- Only sessions 4 and 5; no independent holdout.
- Resolved-only outcome correlations are selection-biased. Unresolved and capacity-abstained counts are shown separately and are not treated as flat.
- Feature snapshots use local receipt time, not exact chain-time.
- Early volatility uses cumulative reserve-derived price impact, not a full event-by-event tick or order-book series.
- No significance claim or threshold optimization is made.
- Creator identity mismatches and same-slot ordering limitations remain in the underlying event data.
- No live signing or real-money execution.
