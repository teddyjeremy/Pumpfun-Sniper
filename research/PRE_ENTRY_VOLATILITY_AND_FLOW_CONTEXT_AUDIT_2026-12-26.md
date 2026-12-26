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


## Prior-only session-4 threshold test on session 5

To avoid choosing a cutoff from session-5 outcomes, the 67th, 80th and 90th percentiles of two-second net-buy-depth were calculated from **all 246 session-4 launches** and then applied unchanged to session-5 entry attempts. This is a prior-only historical-distribution test, not an expanding online percentile.

Session-4 distribution: median 0.0000, 67th percentile 0.00689, 80th percentile 0.03176, 90th percentile 0.10329. Session-5 launch distribution shifted upward (median 0.02509; 67th percentile 0.06568), which explains why the old session-4 67th-percentile threshold flags most session-5 entries.

| Session-4 prior quantile | Threshold | Session-5 flagged entries | Flagged resolved outcomes | Flagged mean / median | Unflagged entries with features | Unflagged resolved outcomes | Unflagged mean / median |
|---|---:|---:|---:|---:|---:|---:|---:|
| 67th | 0.00689 | 48 | 47 (4 wins / 43 losses) | -11.27% / -11.38% | 5 | 5 (3 wins / 2 losses) | +1.73% / +3.35% |
| 80th | 0.03176 | 41 | 40 (4 wins / 36 losses) | -10.80% / -10.84% | 12 | 12 (3 wins / 9 losses) | -7.43% / -10.07% |
| 90th | 0.10329 | 29 | 28 (3 wins / 25 losses) | -10.85% / -11.91% | 24 | 24 (4 wins / 20 losses) | -9.05% / -9.70% |

One additional session-5 entry had no 2s feature row and was a resolved hard-cap loss (-33.66%). It is **unknown**, not a pass; a safe implementation must abstain when the feature is missing. The flagged group also contains one entered-unresolved path at each cutoff.

The 67th-percentile cutoff is the most selective and gives a positive five-trade unflagged group in session 5, but it retains only 3 of 7 resolved winners and leaves only 5 classified opportunities. It excludes 43 of 46 resolved losses, but misses four winners and leaves one unresolved flagged. This is a potentially useful selective-abstention hypothesis, not a proven edge.

Applying the same 67th-percentile threshold to session-4 entry records is in-sample: 40 flagged entries included 17 resolved trades, all losses, one unresolved and 22 capacity abstentions; 33 unflagged entries included 15 resolved trades (2 wins / 13 losses), two unresolved and 16 capacity abstentions. It is descriptive only.

**Decision:** freeze the 67th-percentile prior-distribution cutoff as a candidate for a later independent test, with missing features treated as abstentions. Do not optimize it further on sessions 4–5. The cutoff is highly regime-sensitive: the session-4 distribution flagged 91% of session-5 entry attempts. A future online expanding threshold may adapt, but must be specified before any holdout is opened.


## Portfolio-level replay of the expanding gate

The 67th-percentile / 30-prior-launch rule was then applied before entry construction and portfolio capacity, with missing feature/history abstained. This is the more meaningful test because freed slots can be used by later passing launches.

- Workflow [51995660818](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51995660818) succeeded; artifact [17929079997](https://github.com/teddyjeremy/Pumpfun-Sniper/actions/runs/51995660818/artifacts/17929079997).
- Session 4: 246 screen passes → 148 passed gate; 68 high net-buy-depth and 30 unknown abstained; 28 entry attempts; 14 resolved, 3 entered unresolved, 11 capacity abstentions. V3 mean -11.00%, median -9.14%, worst -54.54%. Fixed baseline mean -8.01%, worst -11.81%. V3 was worse on 10/14 paired resolved exits.
- Session 5: 112 screen passes → 42 passed gate; 67 high and 3 unknown abstained; 6 entry attempts; 4 v3 resolved, 2 unresolved, no capacity abstentions. V3 resolved mean +6.86%, but only four exits resolved and $0.543 illustrative stress remained reserved on the two unresolved positions. Fixed baseline resolved all six with +1.06% mean.
- V4 and v3 outcomes were identical on both gated cohorts.
- The session-5 result is promising but tiny and incomplete; session 4 did not replicate. The gate is not approved.

Full portfolio-level accounting, paired results and limitations: `research/PRIOR_ONLY_NET_BUY_DEPTH_GATE_PORTFOLIO_REPLAY_2026-12-26.md`.
